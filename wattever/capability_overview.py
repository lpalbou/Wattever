"""Cached capability summaries and the cross-configuration overview.

Capability result files hold every question and answer (up to tens of MB each).
The overview and the result lists only need summaries, per-question outcomes and
timings, so those are extracted once per file and kept in results/.index/,
keyed by file modification time and size. Only changed files are re-read.
"""
import copy
import datetime
import json
import os
import statistics
import tempfile
import threading

from . import capabilities, evaluations, store

INDEX_VERSION = 2
_LOCK = threading.Lock()
_MEMORY = {}

# The six suites of the quick and full evaluation profiles, in display order.
SUITES = [
    {"key": "ifeval", "title": "IFEval", "suite_ids": ["ifeval-v2"]},
    {"key": "mmlu_pro", "title": "MMLU-Pro", "suite_ids": ["mmlu-pro-direct-balanced1400-v2"]},
    {"key": "longbench", "title": "LongBench v2", "suite_ids": ["longbench-v2-le64k-v3", "longbench-v2-le64k-v2"]},
    {"key": "aime", "title": "AIME", "suite_ids": ["aime-2025-2026-v2"]},
    {"key": "bfcl", "title": "BFCL", "suite_ids": ["bfcl-v4-ast600-v2"]},
    {"key": "supergpqa", "title": "SuperGPQA", "suite_ids": ["supergpqa-hard600-v2"]},
]
SUITE_KEY = {suite_id: suite["key"] for suite in SUITES for suite_id in suite["suite_ids"]}
LEGACY_SUITES = {"longbench-v2-le64k-v2"}  # Older LongBench grading; the v3 reference extractor is preferred.
SPEED_SIZES = (5000, 80000)
GPU_VENDORS = ("nvidia", "apple", "amd", "radeon", "intel arc")


def _index_path(kind):
    """results/.index/<kind>.json beside results/capabilities; None (memory only) for any other layout."""
    parent = os.path.dirname(os.path.abspath(capabilities.RUNS_DIR))
    return os.path.join(parent, ".index", kind + ".json") if os.path.basename(parent) == "results" else None


def _parse_time(value):
    try:
        return datetime.datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def outcome_code(row):
    """One character per question: 1 correct, 0 scored wrong, x answered but ungraded, - no observation."""
    if not isinstance(row, dict):
        return "-"
    scoring = row.get("scoring") if isinstance(row.get("scoring"), dict) else {}
    if scoring.get("scored") and isinstance(scoring.get("correct"), bool):
        return "1" if scoring["correct"] else "0"
    if row.get("status") in ("ok", "error", "failed", "timeout"):
        return "x"
    return "-"


def capability_entry(run):
    """The compact, cacheable view of one capability result file."""
    protocol = run.get("protocol") if isinstance(run.get("protocol"), dict) else {}
    rows = [row for row in run.get("results") or [] if isinstance(row, dict)]
    first = {}
    for row in rows:
        if (row.get("repeat") or 0) == 0 and isinstance(row.get("item_id"), str):
            first.setdefault(row["item_id"], row)
    selected = [item for item in protocol.get("selected_item_ids") or [] if isinstance(item, str)] or sorted(first)
    codes = "".join(outcome_code(first.get(item)) for item in selected)
    truncated = "".join("t" if (first.get(item) or {}).get("finish_reason") == "length" or
                        ((first.get(item) or {}).get("scoring") or {}).get("truncated") else "." for item in selected)
    elapsed = [_number(row.get("elapsed_s")) for row in rows if row.get("status") != "cancelled"]
    tokens = [_number((row.get("usage") or {}).get("completion_tokens")) for row in rows if isinstance(row.get("usage"), dict)]
    started, finished = _parse_time(run.get("created_at")), _parse_time(run.get("finished_at"))
    wall = (finished - started).total_seconds() if started and finished else None
    # Each request records its own duration, and requests run one at a time, so the sum is
    # the evaluation time. It survives resumes (retained answers keep their timings), where
    # created_at/finished_at only cover the last session.
    duration = sum(value for value in elapsed if value is not None)
    timing = {"duration_s": round(duration, 1) if elapsed else None, "wall_s": round(wall, 1) if wall is not None else None,
              "timed_rows": sum(value is not None for value in elapsed), "rows": len(elapsed),
              "wall_differs": bool(wall is not None and duration > 60 and abs(wall - duration) > 0.1 * duration)}
    sampling = protocol.get("sampling") if isinstance(protocol.get("sampling"), dict) else {}
    regrade = run.get("regrade") if isinstance(run.get("regrade"), dict) else None
    return {
        "kind": run.get("benchmark_kind"),
        "summary_view": capabilities.CapabilityRunner._summary(run),
        "suite_id": run.get("suite_id"),
        "status": run.get("status"),
        "n_items": len(selected),
        "max_tokens": protocol.get("max_tokens"),
        "temperature": sampling.get("temperature"),
        "suite_digest": protocol.get("suite_digest"),
        "scoring_version": protocol.get("scoring_version"),
        "answer_review": protocol.get("answer_review"),
        "regraded_from": (regrade or {}).get("source_run_id"),
        "resumed": bool(run.get("resumed_from")),
        "timing": timing,
        "out_tokens": sum(value for value in tokens if value is not None) if tokens else None,
        "items": {"ids": selected, "codes": codes, "truncated": truncated},
        "gpus": [gpu.get("name") for gpu in ((run.get("inference_hardware") or {}).get("gpus") or []) if isinstance(gpu, dict)],
        "inference_local": (run.get("config") or {}).get("endpoint_inference_local"),
    }


def speed_entry(run):
    rows = []
    for row in run.get("results") or []:
        if not isinstance(row, dict) or row.get("status") != "ok" or row.get("target_tokens") not in SPEED_SIZES:
            continue
        if (row.get("concurrency") or 1) != 1:
            continue
        engine = ((row.get("model_configuration") or {}).get("engine") or {}).get("value")
        rows.append({"model": row.get("model"), "engine": engine, "target_tokens": row["target_tokens"], "mtp": bool(row.get("mtp")),
                     "prefill_tps": _number(row.get("prefill_tps")), "decode_tps": _number(row.get("decode_tps")),
                     "ttft_s": _number(row.get("ttft_s"))})
    return {"id": run.get("id"), "label": run.get("label"), "created_at": run.get("created_at"),
            "gpus": gpu_signature((run.get("classification") or {}).get("gpu_names") or []), "rows": rows}


def _read_disk(kind, directory):
    path = _index_path(kind)
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        valid = data.get("version") == INDEX_VERSION and data.get("directory") == os.path.abspath(directory)
        return data["entries"] if valid and isinstance(data.get("entries"), dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _write_disk(kind, directory, entries):
    path = _index_path(kind)
    name = None
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=os.path.dirname(path), prefix=".index-", suffix=".tmp",
                                         delete=False) as fh:
            name = fh.name
            json.dump({"version": INDEX_VERSION, "directory": os.path.abspath(directory), "entries": entries}, fh, ensure_ascii=False, separators=(",", ":"))
        os.chmod(name, 0o644)
        os.replace(name, path)
        name = None
    except OSError:
        pass  # A read-only checkout still works; the index is rebuilt in memory.
    finally:
        if name:
            try: os.unlink(name)
            except OSError: pass


def _refresh(kind, directory, build, load):
    memory_key = (kind, directory)
    cached = _MEMORY.get(memory_key)
    if cached is None:
        cached = _read_disk(kind, directory)
    fresh, changed = {}, False
    names = sorted(os.listdir(directory)) if os.path.isdir(directory) else []
    for name in names:
        if not name.endswith(".json") or name.startswith("."):
            continue
        try:
            info = os.stat(os.path.join(directory, name))
        except OSError:
            continue
        key = [info.st_mtime_ns, info.st_size]
        previous = cached.get(name)
        if previous and previous.get("key") == key:
            fresh[name] = previous
            continue
        changed = True
        run = load(name[:-5])
        fresh[name] = {"key": key, "entry": build(run) if isinstance(run, dict) else None}
    if changed or set(fresh) != set(cached):
        _write_disk(kind, directory, fresh)
    _MEMORY[memory_key] = fresh
    return {name[:-5]: value["entry"] for name, value in fresh.items() if value.get("entry")}


def _load_capability(run_id):
    try:
        with open(capabilities._path(run_id), encoding="utf-8") as fh:
            run = json.load(fh)
    except (OSError, ValueError):
        return None
    return run if isinstance(run, dict) else None


def capability_entries():
    """{run_id: entry} for every capability result, re-reading only files that changed."""
    with _LOCK:
        return _refresh("capabilities", capabilities.RUNS_DIR, capability_entry, _load_capability)


def speed_entries():
    with _LOCK:
        return _refresh("speed", store.RUNS_DIR, speed_entry, store.load)


def gpu_signature(names):
    return sorted(name for name in names if isinstance(name, str) and any(vendor in name.lower() for vendor in GPU_VENDORS))


def engine_key(value):
    if not isinstance(value, str) or not value.strip() or value.strip().lower() == "unknown":
        return None
    return value.split("(")[0].strip().lower()


def wilson(correct, n):
    interval = capabilities.wilson(correct, n)
    return [interval["low"], interval["high"]] if n else None


def _cell(run_id, entry):
    summary = entry["summary_view"].get("summary") or {}
    scored, correct = summary.get("scored") or 0, summary.get("correct") or 0
    return {"run_id": run_id, "suite_id": entry["suite_id"], "status": entry["status"],
            "accuracy": summary.get("accuracy"), "correct": correct, "scored": scored, "planned": summary.get("planned"),
            "truncated": summary.get("truncated") or 0, "errors": summary.get("errors") or 0,
            "n_items": entry["n_items"], "max_tokens": entry["max_tokens"], "temperature": entry["temperature"],
            "ci": wilson(correct, scored), "duration_s": entry["timing"]["duration_s"], "wall_s": entry["timing"]["wall_s"],
            "wall_differs": entry["timing"]["wall_differs"], "out_tokens": entry["out_tokens"],
            "provisional": bool(entry.get("answer_review")), "legacy_grading": entry["suite_id"] in LEGACY_SUITES,
            "regraded_from": entry.get("regraded_from"), "suite_digest": entry.get("suite_digest"),
            "scoring_version": entry.get("scoring_version")}


def _preferred(current, candidate):
    """Which result fills a suite column when a card has several runs of that suite."""
    rank = lambda cell: (cell["status"] == "completed", cell["suite_id"] not in LEGACY_SUITES, cell["scored"] or 0)
    return candidate if current is None or rank(candidate) > rank(current) else current


def _median(values):
    values = [value for value in values if value is not None]
    return statistics.median(values) if values else None


def _speed(card, speeds):
    """Join a card to speed rows: same model, same GPUs (local) and same engine when both record it."""
    engine = engine_key(card["engine"])
    candidates = []
    for run in speeds.values():
        rows = [row for row in run["rows"] if row["model"] == card["model"]]
        if not rows:
            continue
        if not card["cloud"] and run["gpus"] != card["gpus"]:
            continue
        engines = {engine_key(row["engine"]) for row in rows}
        if engine and engine in engines:
            level, rows = "exact", [row for row in rows if engine_key(row["engine"]) == engine]
        elif engine is None:
            level = "model_only"  # The card does not record its engine: any engine of this model on these GPUs.
        elif None in engines:
            level, rows = "model_only", [row for row in rows if engine_key(row["engine"]) is None]
        else:
            continue
        if rows:
            candidates.append((level == "exact", run.get("created_at") or "", run, rows, level))
    if not candidates:
        return {"match": "none", "cloud": card["cloud"],
                "reason": "No speed benchmark of this model" + ("" if card["cloud"] else " on this machine and engine") + "."}
    _, _, run, rows, level = max(candidates, key=lambda item: (item[0], item[1]))
    plain = [row for row in rows if not row["mtp"]]
    rows = plain or rows
    out = {"match": level, "cloud": card["cloud"], "source_run_id": run["id"], "source_label": run.get("label"), "mtp": not plain}
    for size, name in ((5000, "5k"), (80000, "80k")):
        sized = [row for row in rows if row["target_tokens"] == size]
        out["prefill_" + name] = _median([row["prefill_tps"] for row in sized])
        out["decode_" + name] = _median([row["decode_tps"] for row in sized])
        out["ttft_" + name] = _median([row["ttft_s"] for row in sized])
        out["rows_" + name] = len(sized)
    return out


def _card_machine(label, cloud):
    if cloud:
        return "Cloud API"
    head = str(label or "").split(" · ")[0].strip()
    return head or "Unknown machine"


def overview():
    caps = capability_entries()
    speeds = speed_entries()
    union = {suite["key"]: set() for suite in SUITES}
    cards = []
    for manifest in _manifests():
        steps = [step for step in manifest.get("steps") or [] if step.get("kind") == "capability" and step.get("run_id") in caps]
        if not steps:
            continue
        first = caps[steps[0]["run_id"]]["summary_view"]
        configuration = first.get("model_configuration") or {}
        value = lambda field: (configuration.get(field) or {}).get("value") if isinstance(configuration.get(field), dict) else None
        label = manifest.get("label") or ""
        gpus = gpu_signature(caps[steps[0]["run_id"]].get("gpus") or [])
        cloud = label.startswith("Cloud API") or (not gpus and caps[steps[0]["run_id"]].get("inference_local") is False)
        cells, others = {}, []
        for step in steps:
            entry = caps[step["run_id"]]
            cell = _cell(step["run_id"], entry)
            key = SUITE_KEY.get(entry["suite_id"])
            if key:
                cells[key] = _preferred(cells.get(key), cell)
            else:
                others.append({"run_id": step["run_id"], "suite_id": entry["suite_id"], "accuracy": cell["accuracy"],
                               "duration_s": cell["duration_s"]})
        for key, cell in cells.items():
            union[key].update(caps[cell["run_id"]]["items"]["ids"])
        card = {"id": manifest["id"], "label": label, "created_at": manifest.get("created_at"),
                "model": manifest.get("model") or value("model") or "unknown",
                "reasoning": manifest.get("reasoning_effort") or (configuration.get("reasoning") or {}).get("requested") or "unknown",
                "engine": value("engine") or "unknown", "quant": value("quantization") or "unknown",
                "cloud": cloud, "gpus": gpus, "machine": _card_machine(label, cloud),
                "suites": cells, "other_suites": others}
        _finalize(card)
        card["speed"] = _speed(card, speeds)
        cards.append(card)
    items = {key: sorted(ids) for key, ids in union.items()}
    positions = {key: {item: index for index, item in enumerate(ids)} for key, ids in items.items()}
    for card in cards:
        for key, cell in card["suites"].items():
            entry = caps[cell["run_id"]]["items"]
            codes, truncated = [" "] * len(items[key]), [" "] * len(items[key])
            for item, code, trunc in zip(entry["ids"], entry["codes"], entry["truncated"]):
                codes[positions[key][item]] = code
                truncated[positions[key][item]] = trunc
            cell["codes"], cell["truncation_marks"] = "".join(codes), "".join(truncated)
    cards.sort(key=lambda card: (not card["complete"], -(card["mean"] or 0), card["label"]))
    return {"version": 1, "suites": copy.deepcopy(SUITES), "items": items, "cards": cards,
            "code_legend": {"1": "correct", "0": "scored incorrect", "x": "answered, not graded (counts as incorrect)",
                            "-": "selected, no answer recorded", " ": "not selected in this run"}}


def _finalize(card):
    """Suite count, own-subset mean ± SE, evaluation time and output tokens from the card's cells."""
    cells = card["suites"]
    completed = [key for key, cell in cells.items() if cell["status"] == "completed" and cell["scored"]]
    card["suite_count"], card["complete"] = len(completed), len(completed) == len(SUITES)
    card["mean"] = card["mean_se"] = None
    if card["complete"]:
        rates = [cells[key]["accuracy"] for key in completed]
        card["mean"] = sum(rates) / len(rates)
        # Suites are independent samples: SE of the mean = sqrt(sum p(1-p)/n) / k.
        card["mean_se"] = (sum(cells[key]["accuracy"] * (1 - cells[key]["accuracy"]) / cells[key]["scored"]
                               for key in completed) ** 0.5) / len(rates)
    durations = [cell["duration_s"] for cell in list(cells.values()) + card["other_suites"] if cell.get("duration_s") is not None]
    tokens = [cell["out_tokens"] for cell in cells.values() if cell.get("out_tokens") is not None]
    card["eval_time_s"] = round(sum(durations), 1) if durations else None
    card["out_tokens"] = sum(tokens) if tokens else None
    return card


def restrict(data, run_ids):
    """The overview limited to published results (GitHub Pages): other cells and empty cards are dropped."""
    run_ids, out = set(run_ids), copy.deepcopy(data)
    cards = []
    for card in out["cards"]:
        card["suites"] = {key: cell for key, cell in card["suites"].items() if cell["run_id"] in run_ids}
        card["other_suites"] = [item for item in card["other_suites"] if item["run_id"] in run_ids]
        if card["suites"] or card["other_suites"]:
            cards.append(_finalize(card))
    out["cards"] = cards
    return out


def _manifests():
    if not os.path.isdir(evaluations.SETS_DIR):
        return []
    out = []
    for name in sorted(os.listdir(evaluations.SETS_DIR)):
        if not name.endswith(".json") or not evaluations.SET_ID.fullmatch(name[:-5]):
            continue
        try:
            out.append(evaluations.load_manifest(name[:-5]))
        except (OSError, ValueError):
            continue
    return out
