"""Evaluation sets: one setup's speed benchmark and capability suites, run, saved and shared together.

A setup is one model on one engine and machine with fixed settings. An evaluation set runs a versioned
profile for it, "quick" or "full", step by step: an optional speed sweep, then each capability suite.
Every result keeps its own file and schema (`results/runs/` for speed, `results/capabilities/` for
capability suites); each one carries a small public `evaluation_set` tag with the set ID. A manifest in
`results/evaluations/<id>.json` lists the steps and their result IDs. Sharing a set exports the speed
result, the capability results, or both, with the manifest restricted to what is shared.
"""
import copy
import datetime
import json
import math
import os
import re
import tempfile
import threading
import time
import uuid

from . import capabilities, endpoints, lmstudio, runner, store
from .privacy import public_projection

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS_DIR = os.path.join(ROOT, "results", "evaluations")
PROFILE_VERSION = 5
SET_ID = re.compile(r"set-\d{8}-\d{6}-[0-9a-f]{8}")
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}")
KINDS = ("speed", "capability")

# Reasoning-on sampling follows the model cards of the Qwen-family models this profile was tuned on.
REASONING_SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "send_seed": True}
SPEED_SIZES = {"quick": [512, 5000, 20000, 80000],
               "full": [512, 5000, 10000, 20000, 40000, 80000, 120000]}
SPEED_CONCURRENCY = [1, 2]
SPEED_REPEATS = {"quick": 1, "full": 2}
CAPABILITY_OUTPUT_MIN = 16_384
CAPABILITY_CONTEXT_HEADROOM = 1024
CAPABILITY_CONTEXT_INCREMENT = 4096
# Per suite: (suite ID, questions with reasoning off, budget off, questions with reasoning on, budget on, repeats on).
# 0 questions = the whole suite. Subsets come from the seeded ranking in capabilities.select_item_ids, so a
# smaller subset is always contained in a larger one: reasoning-on quick items are a subset of reasoning-off items.
# Quick sizes were checked against seven full local runs (2026-11-28): the subset kept every model's rank on
# MMLU-Pro, AIME, BFCL and SuperGPQA, and shifted IFEval by 2 points on average. LongBench at 100 questions
# reordered models, so it runs in full when reasoning is off.
PROFILES = {
    "quick": {"title": "Quick evaluation",
              "description": "Same deterministic subsets for every model; separates model tiers, not models within ~3–5 points.",
              "suites": [("ifeval-v2", 200, 4096, 200, 16384, 1),
                         ("mmlu-pro-direct-balanced1400-v2", 400, 16384, 200, 32768, 1),
                         ("longbench-v2-le64k-v3", 0, 16384, 100, 32768, 1),
                         ("aime-2025-2026-v2", 0, 16384, 0, 40960, 1),
                         ("bfcl-v4-ast600-v2", 300, 2048, 300, 16384, 1),
                         ("supergpqa-hard600-v2", 200, 16384, 100, 32768, 1)]},
    "full": {"title": "Full evaluation",
             "description": "Every question of each suite (SuperGPQA: its fixed 200-question subset), AIME twice with reasoning.",
             "suites": [("ifeval-v2", 0, 4096, 0, 16384, 1),
                        ("mmlu-pro-direct-balanced1400-v2", 0, 16384, 0, 32768, 1),
                        ("longbench-v2-le64k-v3", 0, 16384, 0, 32768, 1),
                        ("aime-2025-2026-v2", 0, 16384, 0, 40960, 2),
                        ("bfcl-v4-ast600-v2", 0, 2048, 0, 16384, 1),
                        ("supergpqa-hard600-v2", 200, 16384, 200, 32768, 1)]},
}
# Connection and run settings the caller may send with a set; profile-controlled keys are set per step.
PROFILE_KEYS = {"suite_id", "sample_size", "max_tokens", "repeats", "temperature", "top_p", "top_k", "send_seed", "models"}
SET_KEYS = {"profile", "include_speed", "include_capabilities", "resume_set_id", "resume_set_ids", "upgrade_unstarted", "label"}
MAX_MODELS = 16


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def reasoning_on(effort):
    return effort not in (None, "none")


def plan(profile, reasoning_effort="none", include_speed=True, include_capabilities=True):
    """The ordered steps of a profile, with question counts and budgets resolved. The profile also sets the speed sizes."""
    if profile not in PROFILES: raise ValueError("Unknown evaluation profile. Use quick or full.")
    if type(include_speed) is not bool: raise ValueError("include_speed must be true or false.")
    if type(include_capabilities) is not bool: raise ValueError("include_capabilities must be true or false.")
    if not include_speed and not include_capabilities: raise ValueError("Choose speed, capabilities or both.")
    on = reasoning_on(reasoning_effort)
    steps = []
    if include_speed:
        steps.append({"kind": "speed", "step": "speed", "sizes": list(SPEED_SIZES[profile]),
                      "concurrency_levels": list(SPEED_CONCURRENCY), "max_tokens": 256, "repeats": SPEED_REPEATS[profile],
                      "warmup_target_tokens": 512})
    for suite_id, n_off, budget_off, n_on, budget_on, repeats_on in (PROFILES[profile]["suites"] if include_capabilities else ()):
        manifest = capabilities.suite_manifest(suite_id)
        total = len(manifest["tasks"])
        size = n_on if on else n_off
        steps.append({"kind": "capability", "step": suite_id, "suite_id": suite_id, "suite_name": manifest["name"], "sample_size": size,
                      "questions": min(size, total) if size else total,
                      "max_tokens": max(CAPABILITY_OUTPUT_MIN, budget_on if on else budget_off),
                      "repeats": repeats_on if on else 1})
    return steps


_PROFILES_CACHE = {}


def describe_profiles():
    """Profiles with their resolved plans. Plans depend only on the bundled suites, so they are computed once."""
    key = (id(PROFILES), PROFILE_VERSION)
    if key not in _PROFILES_CACHE: _PROFILES_CACHE.clear(); _PROFILES_CACHE[key] = _describe_profiles()
    return copy.deepcopy(_PROFILES_CACHE[key])


def _describe_profiles():
    out = {}
    for name, profile in PROFILES.items():
        out[name] = {"title": profile["title"], "description": profile["description"], "version": PROFILE_VERSION,
                     "speed_sizes": SPEED_SIZES[name], "speed": plan(name, include_capabilities=False)[0],
                     "reasoning_sampling": REASONING_SAMPLING,
                     "plans": {"none": plan(name, "none", False), "on": plan(name, "low", False)}}
    return out


def validate_tag(tag):
    """The public tag stored in each result file of a set."""
    if not isinstance(tag, dict): raise ValueError("evaluation_set must be an object.")
    unknown = set(tag) - {"id", "profile", "profile_version", "step", "label"}
    if unknown: raise ValueError("Unknown evaluation_set fields: " + ", ".join(sorted(unknown)))
    if not isinstance(tag.get("id"), str) or not SET_ID.fullmatch(tag["id"]): raise ValueError("Invalid evaluation set ID.")
    if tag.get("profile") not in (*PROFILES, "custom"): raise ValueError("Invalid evaluation set profile.")
    if type(tag.get("profile_version")) is not int or not 0 <= tag["profile_version"] <= 1000:
        raise ValueError("Invalid evaluation set profile version.")
    if not isinstance(tag.get("step"), str) or not 1 <= len(tag["step"]) <= 80 or not re.fullmatch(r"[A-Za-z0-9_.-]+", tag["step"]):
        raise ValueError("Invalid evaluation set step.")
    label = tag.get("label", "")
    if not isinstance(label, str) or len(label) > 160: raise ValueError("Evaluation set label must be text of at most 160 characters.")
    clean = {key: tag[key] for key in ("id", "profile", "profile_version", "step")}
    if label: clean["label"] = public_projection(label)
    return clean


def _path(set_id):
    if not isinstance(set_id, str) or not SET_ID.fullmatch(set_id): raise ValueError("Invalid evaluation set ID.")
    return os.path.join(SETS_DIR, set_id + ".json")


def save_manifest(manifest):
    os.makedirs(SETS_DIR, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=SETS_DIR, prefix=".wattever-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=1, ensure_ascii=False, allow_nan=False)
        delays = (0.025, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6)
        for attempt in range(len(delays) + 1):
            try:
                os.replace(tmp, _path(manifest["id"]))  # Windows refuses while a reader, an indexer or antivirus holds the file.
                break
            except PermissionError:
                if attempt == len(delays): raise
                time.sleep(delays[attempt])
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return manifest


def load_manifest(set_id):
    try:
        with open(_path(set_id), encoding="utf-8") as fh: return json.load(fh)
    except FileNotFoundError:
        return None


def validate_manifest(manifest):
    """Shape and privacy checks for a manifest from a file or a bundle. Referenced results are checked by the caller."""
    if not isinstance(manifest, dict) or manifest.get("benchmark_kind") != "evaluation_set": raise ValueError("Not an evaluation set manifest.")
    if manifest.get("schema_version") != 1: raise ValueError("Unsupported evaluation set schema version.")
    _path(manifest.get("id"))
    validate_tag({"id": manifest["id"], "profile": manifest.get("profile"), "profile_version": manifest.get("profile_version"),
                  "step": "manifest", "label": manifest.get("label", "")})
    steps = manifest.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64: raise ValueError("An evaluation set has 1..64 steps.")
    for step in steps:
        if not isinstance(step, dict) or step.get("kind") not in KINDS: raise ValueError("Invalid evaluation set step.")
        run_id = step.get("run_id")
        if run_id is not None and (not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id)): raise ValueError("Invalid step result ID.")
    clean = public_projection(copy.deepcopy(manifest))
    if json.dumps(clean, sort_keys=True) != json.dumps(manifest, sort_keys=True):
        raise ValueError("Evaluation set manifest contains private URLs, addresses, credentials or local paths.")
    return manifest


def validate_manifest_files(manifest, results_root):
    """Contribution check: a published manifest lists only results present next to it, each tagged with the set."""
    validate_manifest(manifest)
    errors = []
    for step in manifest["steps"]:
        if not step.get("run_id"):
            errors.append("published steps need a result ID"); continue
        folder = "runs" if step["kind"] == "speed" else "capabilities"
        path = os.path.join(results_root, folder, step["run_id"] + ".json")
        try:
            with open(path, encoding="utf-8") as fh: run = json.load(fh)
        except (OSError, ValueError):
            errors.append("missing %s/%s.json" % (folder, step["run_id"])); continue
        if (run.get("evaluation_set") or {}).get("id") != manifest["id"]:
            errors.append("%s is not tagged with this set" % step["run_id"])
    return errors


def _tag(manifest, step):
    return validate_tag({"id": manifest["id"], "profile": manifest["profile"], "profile_version": manifest["profile_version"],
                         "step": step, "label": manifest.get("label", "")})


def _load_result(step):
    if not step.get("run_id"): return None
    if step["kind"] == "speed": return store.load(step["run_id"])
    path = capabilities._path(step["run_id"])
    try:
        with open(path, encoding="utf-8") as fh: return json.load(fh)
    except FileNotFoundError:
        return None


def _step_summary(step, run):
    """Live state of a step from its result file; the manifest only stores IDs."""
    out = dict(step)
    if run is None: return out
    out["status"] = run.get("status") or out.get("status")
    if step["kind"] == "capability":
        summary = run.get("summary") or {}
        out["result"] = {key: summary.get(key) for key in ("accuracy", "attempts", "scored", "planned", "errors", "truncated")}
    else:
        rows = run.get("results") or []
        ok = [row for row in rows if row.get("status") == "ok"]
        out["result"] = {"cases": len(rows), "ok": len(ok)}
    return out


def describe(manifest, index=None):
    """index: {run_id: capability index entry}; capability steps then avoid reading whole result files."""
    out = copy.deepcopy(manifest)
    steps = []
    for step in manifest["steps"]:
        entry = (index or {}).get(step.get("run_id")) if step["kind"] == "capability" else None
        run = {"status": entry["status"], "summary": entry["summary_view"].get("summary")} if entry else _load_result(step)
        steps.append(_step_summary(step, run))
    out["steps"] = steps
    return out


def list_sets():
    if not os.path.isdir(SETS_DIR): return []
    from . import capability_overview
    index = capability_overview.capability_entries()
    sets = []
    for name in os.listdir(SETS_DIR):
        if not name.endswith(".json") or not SET_ID.fullmatch(name[:-5]): continue
        try:
            sets.append(describe(load_manifest(name[:-5]), index))
        except (OSError, ValueError):
            continue
    return sorted(sets, key=lambda item: item.get("created_at", ""), reverse=True)


def _stamp(step, tag):
    """Record the set tag in an existing result file, keeping a backup of speed results."""
    run = _load_result(step)
    if run is None: raise ValueError("No such %s result: %s" % (step["kind"], step["run_id"]))
    current = run.get("evaluation_set")
    if current and current.get("id") != tag["id"]:
        raise ValueError("%s already belongs to evaluation set %s." % (step["run_id"], current["id"]))
    run["evaluation_set"] = tag
    if step["kind"] == "speed":
        store.backup(run["id"])
        store.save(run)
    else:
        capabilities._save(run)
    return run


def group(body, running_ids=()):
    """Create a custom set from results that already exist (for example a speed sweep and suites run separately)."""
    if not isinstance(body, dict): raise ValueError("Body must be an object.")
    speed_ids, cap_ids = body.get("benchmark_run_ids") or [], body.get("capability_run_ids") or []
    if not isinstance(speed_ids, list) or not isinstance(cap_ids, list) or not 1 <= len(speed_ids) + len(cap_ids) <= 64:
        raise ValueError("Group 1..64 results.")
    steps = [{"kind": "speed", "step": "speed", "run_id": run_id} for run_id in speed_ids] + \
            [{"kind": "capability", "run_id": run_id} for run_id in cap_ids]
    for step in steps:
        if not isinstance(step["run_id"], str) or not RUN_ID.fullmatch(step["run_id"]): raise ValueError("Invalid result ID.")
        if step["run_id"] in running_ids: raise ValueError("Wait for %s to finish before grouping it." % step["run_id"])
        run = _load_result(step)
        if run is None: raise ValueError("No such %s result: %s" % (step["kind"], step["run_id"]))
        if step["kind"] == "capability": step["step"] = run.get("suite_id") or "capability"
        current = (run.get("evaluation_set") or {}).get("id")
        if current: raise ValueError("%s already belongs to evaluation set %s." % (step["run_id"], current))
        path = store.path_for(step["run_id"]) if step["kind"] == "speed" else capabilities._path(step["run_id"])
        if not os.access(path, os.W_OK):  # Check every file before tagging any of them.
            raise ValueError("Cannot update %s: the file is read-only or owned by another user." % os.path.basename(path))
    set_id = "set-%s-%s" % (datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8])
    manifest = {"benchmark_kind": "evaluation_set", "schema_version": 1, "id": set_id, "created_at": _now(),
                "status": "completed", "label": str(body.get("label") or "")[:160], "profile": "custom",
                "profile_version": PROFILE_VERSION, "steps": steps}
    validate_manifest(manifest)
    for step in steps: _stamp(step, _tag(manifest, step["step"]))
    save_manifest(manifest)
    return describe(manifest)


def export(set_id, include=KINDS):
    """A bundle with the manifest and the chosen result families, each in its public export projection."""
    include = tuple(include)
    if not include or any(kind not in KINDS for kind in include): raise ValueError("Include speed, capability or both.")
    manifest = load_manifest(set_id)
    if manifest is None: raise ValueError("No such evaluation set.")
    shared = copy.deepcopy(manifest)
    shared["steps"] = [step for step in manifest["steps"] if step["kind"] in include and step.get("run_id")]
    if not shared["steps"]: raise ValueError("This evaluation set has no saved %s results." % " or ".join(include))
    bundle = {"benchmark_kind": "evaluation_set_bundle", "schema_version": 1, "evaluation_set": shared,
              "benchmark_runs": [], "capability_runs": []}
    for step in shared["steps"]:
        run = _load_result(step)
        if run is None: raise ValueError("Missing result file: " + step["run_id"])
        if step["kind"] == "speed": bundle["benchmark_runs"].append(store.export_projection(run))
        else: bundle["capability_runs"].append(capabilities.export_run(run))
    return bundle


def import_bundle(bundle, cap_runner):
    """Validate and save a shared set. Capability results are re-scored; speed results pass the contribution validator."""
    from .validation import validate_run
    if not isinstance(bundle, dict) or bundle.get("benchmark_kind") != "evaluation_set_bundle" or bundle.get("schema_version") != 1:
        raise ValueError("Not an evaluation set bundle.")
    manifest = validate_manifest(copy.deepcopy(bundle.get("evaluation_set")))
    speed, caps = bundle.get("benchmark_runs") or [], bundle.get("capability_runs") or []
    if not isinstance(speed, list) or not isinstance(caps, list): raise ValueError("Bundle result lists must be arrays.")
    by_kind = {"speed": {run.get("id"): run for run in speed if isinstance(run, dict)},
               "capability": {run.get("id"): run for run in caps if isinstance(run, dict)}}
    if any(step.get("run_id") not in by_kind[step["kind"]] for step in manifest["steps"]) or \
            len(speed) + len(caps) != len(manifest["steps"]):
        raise ValueError("Bundle results do not match the evaluation set manifest.")
    for kind, runs in by_kind.items():
        for run in runs.values():
            if (run.get("evaluation_set") or {}).get("id") != manifest["id"]:
                raise ValueError("Result %s is not tagged with this evaluation set." % run.get("id"))
    for run in speed:
        errors = validate_run(run)
        if errors: raise ValueError("Speed result %s: %s" % (run.get("id"), "; ".join(errors[:3])))
        prior = store.load(run["id"])
        if prior and json.dumps(store.export_projection(prior), sort_keys=True) != json.dumps(run, sort_keys=True):
            raise ValueError("A different speed result already uses ID %s." % run["id"])
    existing = load_manifest(manifest["id"])
    if existing:
        known = {(s["kind"], s.get("run_id")) for s in existing["steps"]}
        manifest["steps"] = existing["steps"] + [s for s in manifest["steps"] if (s["kind"], s.get("run_id")) not in known]
    imported = cap_runner.import_run({"capability_runs": caps}) if caps else []
    for run in speed:
        if not store.load(run["id"]): store.save(run)
    save_manifest(manifest)
    return {"evaluation_set": manifest["id"], "benchmark_runs": [run["id"] for run in speed], "capability_runs": imported}


def _prompt_estimate(task, cfg):
    messages = capabilities._messages(task, cfg)
    text = task["prompt"] if messages is None else json.dumps(messages, ensure_ascii=False)
    if task.get("tools"):
        text += json.dumps(task["tools"], ensure_ascii=False)
    wide = len(re.findall(r"[^\x00-\x7f]", text))
    return math.ceil((len(text) - wide) / 3.2 + wide / 1.3)


def _round_context(tokens):
    return math.ceil(tokens / CAPABILITY_CONTEXT_INCREMENT) * CAPABILITY_CONTEXT_INCREMENT


class GuidedCapabilityContext:
    """Keep managed context allocations scoped to one model in a guided set."""

    def __init__(self, base, cancelled):
        self.base = base
        self.cancelled = cancelled
        self.model = base["model"]
        self.cli = None
        self.catalog = None
        self.owned = None
        self.placement = None

    def close(self):
        if self.owned:
            if not self.cli.unload_confirmed(self.owned):
                raise RuntimeError("LM Studio could not confirm unload of the guided capability model.")
            self.owned = None

    def _catalog(self, cfg):
        if self.catalog is None:
            try:
                models = lmstudio.list_models() if self.cli else endpoints.list_models(dict(cfg), timeout=3)
            except (OSError, ValueError):
                models = []
            self.catalog = next((model for model in models if model.get("id") == self.model), {})
        return self.catalog

    def prepare(self, cfg, tasks, setup):
        supplied_base = cfg["endpoint_base_url"]
        managed = (cfg["provider"] == "lmstudio" and endpoints.is_loopback(supplied_base)
                   and supplied_base == endpoints.normalize_base(lmstudio.DEFAULT_BASE))
        if managed and self.cli is None:
            self.cli = lmstudio.LmsCli()
        output = cfg["max_tokens"]
        prompt = max(_prompt_estimate(task, cfg) for task in tasks)
        target = _round_context(prompt + output + CAPABILITY_CONTEXT_HEADROOM)
        catalog = self._catalog(cfg)
        model_max = endpoints._positive_context(catalog.get("max_context_length"))
        loaded = endpoints._positive_context(catalog.get("loaded_context_length"))
        setup.update(estimated_prompt_tokens=prompt, output_tokens=output, target_context_tokens=target,
                     model_max_context_tokens=model_max, context_source="unreported")
        if not managed:
            reported = endpoints._positive_context((cfg.get("reproducibility") or {}).get("context_tokens"))
            limit = loaded or reported or model_max
            source = ("endpoint_reported" if loaded else "user_reported" if reported else
                      "advertised_model_limit" if model_max else "unreported")
            setup.update(context_tokens=limit, context_source=source)
            if limit and limit <= output:
                raise ValueError("The endpoint reports %s context tokens. This suite plans for up to about %s prompt tokens plus %s output tokens. Increase the server context and resume the suite."
                                 % (format(limit, ","), format(prompt, ","), format(output, ",")))
            return
        if model_max and model_max <= output:
            raise ValueError("This model supports %s context tokens, which cannot fit prompts plus the %s-token output budget."
                             % (format(model_max, ","), format(output, ",")))
        self._load(cfg, setup, min(target, model_max) if model_max else target)

    def _load(self, cfg, setup, target):
        if self.cancelled():
            raise lmstudio.Cancelled()
        current = next((item for item in self.cli.ps() if item.get("modelKey") == self.model
                        or item.get("identifier") == self.model), None)
        current_size = endpoints._positive_context((current or {}).get("contextLength"))
        if current_size == target:
            cfg["model"] = current.get("identifier") or self.model
            setup.update(context_tokens=current_size, context_source="lmstudio_loaded",
                         requested_context_tokens=target, gpu_offload=self.placement if self.owned == cfg["model"] else None)
            return
        if current:
            identifier = current.get("identifier") or self.model
            if not self.cli.unload_confirmed(identifier):
                raise RuntimeError("LM Studio could not unload the existing model to change its context.")
            self.owned = None
        offload = self.base.get("gpu_offload", runner.DEFAULT_CONFIG["gpu_offload"])
        placements = [offload]
        if self.base.get("fallback_on_failure", True):
            placements += [value for value in runner.FALLBACK_LADDER if value != offload]
        setup["requested_context_tokens"] = target
        timeout = int(self.base.get("load_timeout_s", runner.DEFAULT_CONFIG["load_timeout_s"]))
        for placement in placements:
            if self.cancelled():
                raise lmstudio.Cancelled()
            ok, detail = self.cli.load(self.model, target, gpu=placement, parallel=1, timeout=timeout)
            if ok:
                self.owned = cfg["model"] = detail.get("identifier") or self.model
                self.placement = placement
                length = endpoints._positive_context(detail.get("context_length"))
                setup.update(context_tokens=length, context_source="lmstudio_loaded" if length else "unreported", gpu_offload=placement)
                if length is None or length < target:
                    self.close()
                    raise RuntimeError("LM Studio did not confirm the requested %s-token context (reported %s)."
                                       % (format(target, ","), length or "unknown"))
                return
        raise RuntimeError("LM Studio could not load a %s-token context. %s" % (format(target, ","), detail.get("error", "")))

    def expand(self, cfg, setup, error):
        """Use tokenizer evidence from a rejected request to retry at a larger load."""
        if self.cli is None:
            return False
        current = setup["context_tokens"]
        match = re.search(r'"n_prompt_tokens"\s*:\s*(\d+)', str(error))
        observed = getattr(error, "prompt_tokens", None) or (int(match[1]) if match else 0)
        needed = observed + cfg["max_tokens"] + CAPABILITY_CONTEXT_HEADROOM if observed else 0
        target = _round_context(max(needed, current * 1.25))
        maximum = setup["model_max_context_tokens"]
        if maximum:
            target = min(target, maximum)
        if target <= current:
            return False
        setup["previous_context_tokens"] = current
        self._load(cfg, setup, target)
        return True


class EvaluationQueue:
    """Runs one set's steps in order on the helper's speed and capability runners."""

    def __init__(self, bench, cap_bench):
        self.bench, self.cap_bench = bench, cap_bench  # cap_bench: zero-argument callable returning the runner.
        self.thread, self.manifest, self.current = None, None, None
        self.current_runner = None
        self.queue = []  # [(manifest, base)] in run order; one set per model.
        self.cancel_event = threading.Event()
        self.lock = threading.RLock()
        self.control = threading.Condition(self.lock)
        self.pause_requested = False
        self.paused_at = None
        self.pause_seconds = 0
        self.started = self.ended = None
        self.model_windows = {}
        self.step_windows = {}
        self.summaries = {}

    @property
    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def status(self):
        with self.lock:
            now = self._active_clock()
            manifest = copy.deepcopy(self.manifest)
            current = self._step_view(self.current) if self.current else None
            if manifest:
                for step, view in zip(self.manifest["steps"], manifest["steps"]):
                    view.update(current if step is self.current else self.summaries.get(id(step), {}))
            ids = [item[0]["id"] for item in self.queue]
            position = ids.index(self.manifest["id"]) if self.manifest and self.manifest["id"] in ids else None
            return {"running": self.running, "set_id": (self.manifest or {}).get("id"), "current_step": current,
                    "evaluation_set": manifest, "cancelling": self.cancel_event.is_set() and self.running,
                    "set_ids": ids, "position": position, "batch_id": ids[0] if ids else None,
                    "batch_models": [{"set_id": item["id"], "model": item.get("model"), "status": item["status"],
                                      "reasoning_effort": item.get("reasoning_effort"), "profile": item.get("profile")}
                                     for item, _ in self.queue],
                    "pausing": self.pause_requested and self.paused_at is None, "paused": self.paused_at is not None,
                    "progress": self._progress(now, current)}

    def _active_clock(self):
        end = self.ended if self.ended is not None else self.paused_at
        return (time.monotonic() if end is None else end) - self.pause_seconds

    def _step_view(self, step):
        view = dict(step)
        runner = self.current_runner
        run = getattr(runner, "run", None)
        if run and run.get("id") == step["run_id"]:
            view.update(self._result_fields(step, run))
            live = dict(runner.live)
            view.update(done=live.get("done"), total=live.get("total"), phase=live.get("phase"))
        return view

    @staticmethod
    def _result_fields(step, run):
        elapsed = None
        if run.get("created_at") and run.get("finished_at"):
            try:
                started, finished = (datetime.datetime.fromisoformat(run[key].replace("Z", "+00:00"))
                                     for key in ("created_at", "finished_at"))
                elapsed = max(0, (finished - started).total_seconds())
            except (TypeError, ValueError, AttributeError):
                pass
        return {"result": _step_summary(step, run)["result"],
                "retained_answers": (run.get("resumed_from") or {}).get("retained_answers", 0),
                "saved_elapsed_s": elapsed}

    @staticmethod
    def _units(step):
        if step["kind"] == "capability":
            return step.get("questions", 0) * step.get("repeats", 1)
        return len(step.get("sizes", ())) * len(step.get("concurrency_levels", ())) * step.get("repeats", 1)

    def _progress(self, now, current):
        if self.started is None:
            return None
        models = []
        rates = {}
        for manifest, _ in self.queue:
            units = []
            for step in manifest["steps"]:
                view = current if step is self.current else self.summaries.get(id(step), {})
                total = view.get("total") or (view.get("result") or {}).get("planned") or self._units(step)
                terminal = step["status"] in ("completed", "error", "cancelled", "interrupted")
                attempted = view.get("done")
                if attempted is None:
                    result = view.get("result") or {}
                    attempted = result.get("cases") or result.get("attempts") or (total if step["status"] == "completed" else 0)
                done = min(total, max(0, attempted))
                kind = step["kind"]
                key = step.get("suite_id", kind)
                window = self.step_windows.get(id(step))
                measured = max(0, done - view.get("retained_answers", 0))
                duration = view.get("saved_elapsed_s") or 0
                if window:
                    begin, end = window
                    duration = max(0, (now if end is None else end) - begin)
                minimum = 1 if kind == "speed" else min(3, total)
                if duration > 0 and measured >= minimum and measured:
                    for bucket in (key, kind) if key != kind else (key,):
                        elapsed, count = rates.get(bucket, (0, 0))
                        rates[bucket] = elapsed + duration, count + measured
                units.append((key, kind, total, total if terminal and step["status"] != "cancelled" else done))
            models.append((manifest, units))

        def totals(units):
            remaining_s = 0
            for key, kind, total, done in units:
                if total <= done:
                    continue
                rate = rates.get(key) or rates.get(kind)
                if not rate:
                    remaining_s = None
                    break
                remaining_s += (total - done) * rate[0] / rate[1]
            return {"done": sum(unit[3] for unit in units), "total": sum(unit[2] for unit in units),
                    "remaining_s": remaining_s if self.running and not self.cancel_event.is_set() else None}

        batch = totals([unit for _, units in models for unit in units])
        batch["elapsed_s"] = max(0, now - self.started)
        model = {}
        for manifest, units in models:
            if manifest is self.manifest:
                model = totals(units)
                begin, end = self.model_windows.get(manifest["id"], (now, None))
                model["elapsed_s"] = max(0, (now if end is None else end) - begin)
                break
        return {"batch": batch, "model": model}

    def active_ids(self):
        with self.lock:
            return {item[0]["id"] for item in self.queue} if self.running else set()

    def _prepare(self, body, model):
        """One set's manifest and connection settings, validated before anything runs."""
        base = {key: value for key, value in body.items() if key not in PROFILE_KEYS | SET_KEYS | {"model"}}
        base["model"] = model
        effort = base.get("endpoint_reasoning_effort", "none")
        resume_id = body.get("resume_set_id")
        if resume_id:
            manifest = load_manifest(resume_id)
            if manifest is None: raise ValueError("No such evaluation set.")
            if manifest.get("model") != capabilities.identity.public_request_model(model)["value"]:
                raise ValueError("Resume this evaluation set with the same model.")
            effort = manifest.get("reasoning_effort", effort)
            base["endpoint_reasoning_effort"] = effort
            if body.get("upgrade_unstarted") and all(not step.get("run_id") and step.get("status") == "pending"
                                                     for step in manifest["steps"]):
                kinds = {step["kind"] for step in manifest["steps"]}
                steps = plan(manifest["profile"], effort, "speed" in kinds, "capability" in kinds)
                manifest.update(profile_version=PROFILE_VERSION,
                                steps=[dict(step, status="pending", run_id=None) for step in steps])
            manifest.pop("finished_at", None)
        else:
            steps = plan(body.get("profile"), effort, body.get("include_speed", True), body.get("include_capabilities", True))
            set_id = "set-%s-%s" % (datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:8])
            manifest = {"benchmark_kind": "evaluation_set", "schema_version": 1, "id": set_id, "created_at": _now(),
                        "status": "queued", "label": public_projection(str(body.get("label") or "")[:160]),
                        "profile": body["profile"], "profile_version": PROFILE_VERSION, "reasoning_effort": effort,
                        "model": capabilities.identity.public_request_model(model)["value"],
                        "reasoning_sampling": REASONING_SAMPLING if reasoning_on(effort) and any(step["kind"] == "capability" for step in steps) else None,
                        "steps": [dict(step, status="pending", run_id=None) for step in steps]}
        for step in manifest["steps"]:
            if step["kind"] == "capability" and step.get("status") != "completed":
                capabilities._validate_config(self._capability_config(base, step, manifest))
        manifest["status"] = "queued"
        validate_manifest(manifest)
        return manifest, base

    def start(self, body):
        """Start one set, or one set per model in `models` run one after another. Returns the first set ID."""
        if not isinstance(body, dict): raise ValueError("Body must be an object.")
        if self.running: raise RuntimeError("An evaluation set is already running.")
        self.cap_bench()  # Registers the bundled suites before planning.
        models = body.get("models")
        if body.get("model"): models = [body["model"]]
        if not isinstance(models, list) or not models or any(not isinstance(item, str) or not item for item in models):
            raise ValueError("Select a model.")
        if len(set(models)) != len(models): raise ValueError("Each model can be listed once.")
        if len(models) > MAX_MODELS: raise ValueError("Select at most %d models." % MAX_MODELS)
        resume_id, resume_ids = body.get("resume_set_id"), body.get("resume_set_ids")
        if resume_id and resume_ids is not None:
            raise ValueError("Choose either one set ID or a list of set IDs.")
        if resume_id and len(models) != 1:
            raise ValueError("Provide the model belonging to this evaluation set.")
        if resume_ids is None:
            resume_ids = [resume_id] * len(models)
        elif (not isinstance(resume_ids, list) or len(resume_ids) != len(models)
              or any(not isinstance(item, str) or not SET_ID.fullmatch(item) for item in resume_ids)
              or len(set(resume_ids)) != len(resume_ids)):
            raise ValueError("Provide one distinct set ID per model, in the same order.")
        upgrade = body.get("upgrade_unstarted", False)
        if type(upgrade) is not bool or (upgrade and not all(resume_ids)):
            raise ValueError("upgrade_unstarted is a boolean option for resuming saved sets.")
        # Everything is checked before any set is saved.
        queue = [self._prepare(dict(body, resume_set_id=set_id), model) for model, set_id in zip(models, resume_ids)]
        for manifest, _ in queue: save_manifest(manifest)
        with self.lock:
            self.queue, self.manifest, self.current = queue, queue[0][0], None
            self.pause_requested = False
            self.paused_at = self.ended = None
            self.pause_seconds = 0
            self.started = time.monotonic()
            self.model_windows = {}
            self.step_windows = {}
            self.summaries = {id(step): self._result_fields(step, run) for manifest, _ in queue
                              for step in manifest["steps"] if step["status"] == "completed"
                              and (run := _load_result(step))}
            self.cancel_event.clear()
            self.thread = threading.Thread(target=self._run_queue, daemon=True)
            self.thread.start()
        return queue[0][0]["id"]

    def _matches(self, batch_id):
        return self.running and bool(self.queue) and batch_id == self.queue[0][0]["id"]

    def pause(self, batch_id):
        with self.control:
            if not self._matches(batch_id) or self.cancel_event.is_set():
                return False
            self.pause_requested = True
            return True

    def resume(self, batch_id):
        with self.control:
            if not self._matches(batch_id) or self.cancel_event.is_set() or not self.pause_requested:
                return False
            self.pause_requested = False
            if self.paused_at is not None:
                self.pause_seconds += time.monotonic() - self.paused_at
                self.paused_at = None
            self.control.notify_all()
            return True

    def cancel(self, batch_id=None):
        with self.control:
            if batch_id is not None and not self._matches(batch_id):
                return False
            self.cancel_event.set()
            self.pause_requested = False
            if self.paused_at is not None:
                self.pause_seconds += time.monotonic() - self.paused_at
                self.paused_at = None
            if self.current and self.current.get("run_id"):
                self.current_runner.cancel()
            self.control.notify_all()
            return True

    def _checkpoint(self, save=None):
        with self.control:
            if self.pause_requested:
                if save:
                    save()
                self.paused_at = time.monotonic()
                self.control.wait_for(lambda: not self.pause_requested)
            return not self.cancel_event.is_set()

    @staticmethod
    def _capability_config(base, step, manifest):
        cfg = dict(base, suite_id=step["suite_id"], sample_size=step["sample_size"], max_tokens=step["max_tokens"],
                   repeats=step["repeats"], seed=0, temperature=0, top_p=None, send_seed=False)
        if reasoning_on(manifest.get("reasoning_effort")): cfg.update(REASONING_SAMPLING)
        cfg["label"] = " · ".join(filter(None, [manifest.get("label"), manifest["profile"], step["suite_id"]]))
        return cfg

    @staticmethod
    def _speed_config(base, step, manifest):
        keep = {key: value for key, value in base.items() if key not in ("model", "label")}
        return dict(keep, models=[base["model"]], sizes=step["sizes"], concurrency_levels=step["concurrency_levels"],
                    max_tokens=step["max_tokens"], repeats=step["repeats"], temperature=0, warmup=True,
                    warmup_target_tokens=step.get("warmup_target_tokens") if manifest["profile_version"] >= 3 else None,
                    label=" · ".join(filter(None, [manifest.get("label"), manifest["profile"], "speed"])))

    def _wait(self, runner):
        if self.cancel_event.is_set() and runner.running:
            runner.cancel()
        time.sleep(0.05)
        while runner.running: time.sleep(0.1)

    def _run_queue(self):
        try:
            for manifest, base in self.queue:
                try:
                    self._checkpoint()
                    if self.cancel_event.is_set():
                        manifest.update(status="cancelled", finished_at=_now())
                        save_manifest(manifest)
                        continue
                    with self.lock:
                        self.manifest = manifest
                        self.model_windows[manifest["id"]] = (self._active_clock(), None)
                    self._run(manifest, base)
                except OSError:  # A manifest that cannot be saved ends that set, not the queued models.
                    continue
                finally:
                    with self.lock:
                        if manifest["id"] in self.model_windows:
                            start, _ = self.model_windows[manifest["id"]]
                            self.model_windows[manifest["id"]] = (start, self._active_clock())
        finally:
            with self.lock:
                self.ended = time.monotonic()
                self.pause_requested = False

    def _run(self, manifest, base):
        context = GuidedCapabilityContext(base, self.cancel_event.is_set)
        manifest["status"] = "running"
        save_manifest(manifest)
        try:
            for step in manifest["steps"]:
                self._checkpoint()
                if self.cancel_event.is_set(): break
                if step.get("status") == "completed": continue
                with self.lock:
                    self.current = step
                    self.step_windows[id(step)] = (self._active_clock(), None)
                    step["status"] = "running"
                save_manifest(manifest)
                try:
                    speed = step["kind"] == "speed"
                    runner = self.bench if speed else self.cap_bench()
                    config = self._speed_config(base, step, manifest) if speed else self._capability_config(base, step, manifest)
                    controls = {"evaluation_set": _tag(manifest, step["step"]), "checkpoint": self._checkpoint}
                    if not speed:
                        controls["context"] = context
                        controls["resume_from"] = _load_result(step)
                    run_id = runner.start(config, **controls)
                    with self.lock:
                        self.current_runner = runner
                        step["run_id"] = run_id
                    try:
                        save_manifest(manifest)
                    finally:
                        self._wait(runner)
                    run = _load_result(step) or {}
                    with self.lock:
                        self.summaries[id(step)] = self._result_fields(step, run)
                        step["status"] = run.get("status") or "error"
                        if run.get("diagnostic"):
                            step["diagnostic"] = public_projection(run["diagnostic"])[:500]
                        else:
                            step.pop("diagnostic", None)
                except Exception as exc:  # One failed step does not stop the remaining suites.
                    with self.lock:
                        step.update(status="error", diagnostic=public_projection(str(exc))[:300])
                finally:
                    with self.lock:
                        start, _ = self.step_windows[id(step)]
                        self.step_windows[id(step)] = (start, self._active_clock())
                        self.current = self.current_runner = None
                save_manifest(manifest)
            done = all(step.get("status") == "completed" for step in manifest["steps"])
            manifest["status"] = "completed" if done else "cancelled" if self.cancel_event.is_set() else "partial"
        finally:
            try:
                context.close()
            except RuntimeError as exc:
                manifest.update(status="partial", diagnostic=str(exc))
                self.cancel_event.set()
            manifest["finished_at"] = _now()
            with self.lock: self.current = None
            save_manifest(manifest)


def interrupted(manifest):
    """A manifest left running by a stopped helper."""
    return manifest.get("status") in ("running", "queued")
