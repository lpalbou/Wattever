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
import os
import re
import tempfile
import threading
import time
import uuid

from . import capabilities, store
from .privacy import public_projection

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS_DIR = os.path.join(ROOT, "results", "evaluations")
PROFILE_VERSION = 2
SET_ID = re.compile(r"set-\d{8}-\d{6}-[0-9a-f]{8}")
RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}")
KINDS = ("speed", "capability")

# Reasoning-on sampling follows the model cards of the Qwen-family models this profile was tuned on.
REASONING_SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "send_seed": True}
SPEED_SIZES = {"quick": [512, 5000, 20000, 80000],
               "full": [512, 5000, 10000, 20000, 40000, 80000, 120000]}
SPEED_CONCURRENCY = [1, 2]
SPEED_REPEATS = {"quick": 1, "full": 2}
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
                         ("longbench-v2-le64k-v2", 0, 16384, 100, 32768, 1),
                         ("aime-2025-2026-v2", 0, 16384, 0, 40960, 1),
                         ("bfcl-v4-ast600-v2", 300, 2048, 300, 16384, 1),
                         ("supergpqa-hard600-v2", 200, 16384, 100, 32768, 1)]},
    "full": {"title": "Full evaluation",
             "description": "Every question of each suite (SuperGPQA: its fixed 200-question subset), AIME twice with reasoning.",
             "suites": [("ifeval-v2", 0, 4096, 0, 16384, 1),
                        ("mmlu-pro-direct-balanced1400-v2", 0, 16384, 0, 32768, 1),
                        ("longbench-v2-le64k-v2", 0, 16384, 0, 32768, 1),
                        ("aime-2025-2026-v2", 0, 16384, 0, 40960, 2),
                        ("bfcl-v4-ast600-v2", 0, 2048, 0, 16384, 1),
                        ("supergpqa-hard600-v2", 200, 16384, 200, 32768, 1)]},
}
# Connection and run settings the caller may send with a set; profile-controlled keys are set per step.
PROFILE_KEYS = {"suite_id", "sample_size", "max_tokens", "repeats", "temperature", "top_p", "top_k", "send_seed", "models"}
SET_KEYS = {"profile", "include_speed", "include_capabilities", "resume_set_id", "label"}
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
                      "concurrency_levels": list(SPEED_CONCURRENCY), "max_tokens": 256, "repeats": SPEED_REPEATS[profile]})
    for suite_id, n_off, budget_off, n_on, budget_on, repeats_on in (PROFILES[profile]["suites"] if include_capabilities else ()):
        manifest = capabilities.suite_manifest(suite_id)
        total = len(manifest["tasks"])
        size = n_on if on else n_off
        steps.append({"kind": "capability", "step": suite_id, "suite_id": suite_id, "suite_name": manifest["name"], "sample_size": size,
                      "questions": min(size, total) if size else total, "max_tokens": budget_on if on else budget_off,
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
        out["result"] = {key: summary.get(key) for key in ("accuracy", "scored", "planned", "errors", "truncated")}
    else:
        rows = run.get("results") or []
        ok = [row for row in rows if row.get("status") == "ok"]
        out["result"] = {"cases": len(rows), "ok": len(ok)}
    return out


def describe(manifest):
    out = copy.deepcopy(manifest)
    out["steps"] = [_step_summary(step, _load_result(step)) for step in manifest["steps"]]
    return out


def list_sets():
    if not os.path.isdir(SETS_DIR): return []
    sets = []
    for name in os.listdir(SETS_DIR):
        if not name.endswith(".json") or not SET_ID.fullmatch(name[:-5]): continue
        try:
            sets.append(describe(load_manifest(name[:-5])))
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


class EvaluationQueue:
    """Runs one set's steps in order on the helper's speed and capability runners."""

    def __init__(self, bench, cap_bench):
        self.bench, self.cap_bench = bench, cap_bench  # cap_bench: zero-argument callable returning the runner.
        self.thread, self.manifest, self.current = None, None, None
        self.queue = []  # [(manifest, base)] in run order; one set per model.
        self.cancel_event = threading.Event()
        self.lock = threading.RLock()

    @property
    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def status(self):
        with self.lock:
            manifest = describe(self.manifest) if self.manifest else None
            ids = [item[0]["id"] for item in self.queue]
            position = ids.index(self.manifest["id"]) if self.manifest and self.manifest["id"] in ids else None
            return {"running": self.running, "set_id": (self.manifest or {}).get("id"), "current_step": self.current,
                    "evaluation_set": manifest, "cancelling": self.cancel_event.is_set() and self.running,
                    "set_ids": ids, "position": position}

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
        if body.get("resume_set_id") and len(models) != 1: raise ValueError("Resume one evaluation set at a time.")
        queue = [self._prepare(body, model) for model in models]  # Everything is checked before any set is saved.
        for manifest, _ in queue: save_manifest(manifest)
        with self.lock:
            self.queue, self.manifest, self.current = queue, queue[0][0], None
        self.cancel_event.clear()
        self.thread = threading.Thread(target=self._run_queue, daemon=True)
        self.thread.start()
        return queue[0][0]["id"]

    def cancel(self):
        self.cancel_event.set()
        if self.current and self.current.get("kind") == "speed": self.bench.cancel()
        elif self.current: self.cap_bench().cancel()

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
                    label=" · ".join(filter(None, [manifest.get("label"), manifest["profile"], "speed"])))

    def _wait(self, runner):
        time.sleep(0.05)
        while runner.running: time.sleep(0.5)

    def _run_queue(self):
        for manifest, base in list(self.queue):
            try:
                if self.cancel_event.is_set():
                    manifest.update(status="cancelled", finished_at=_now()); save_manifest(manifest); continue
                with self.lock: self.manifest = manifest
                self._run(manifest, base)
            except OSError:  # A manifest that cannot be saved ends that set, not the models queued after it.
                continue

    def _run(self, manifest, base):
        manifest["status"] = "running"
        save_manifest(manifest)
        try:
            for step in manifest["steps"]:
                if self.cancel_event.is_set(): break
                if step.get("status") == "completed": continue
                with self.lock: self.current = step
                step["status"] = "running"
                save_manifest(manifest)
                try:
                    if step["kind"] == "speed":
                        step["run_id"] = self.bench.start(self._speed_config(base, step, manifest), evaluation_set=_tag(manifest, "speed"))
                        save_manifest(manifest)
                        self._wait(self.bench)
                        run = store.load(step["run_id"]) or {}
                    else:
                        runner = self.cap_bench()
                        step["run_id"] = runner.start(self._capability_config(base, step, manifest), evaluation_set=_tag(manifest, step["step"]))
                        save_manifest(manifest)
                        self._wait(runner)
                        run = runner.load(step["run_id"]) or {}
                    step["status"] = run.get("status") or "error"
                except Exception as exc:  # One failed step does not stop the remaining suites.
                    step.update(status="error", diagnostic=public_projection(str(exc))[:300])
                save_manifest(manifest)
            done = all(step.get("status") == "completed" for step in manifest["steps"])
            manifest["status"] = "completed" if done else "cancelled" if self.cancel_event.is_set() else "partial"
        finally:
            manifest["finished_at"] = _now()
            with self.lock: self.current = None
            save_manifest(manifest)


def interrupted(manifest):
    """A manifest left running by a stopped helper."""
    return manifest.get("status") in ("running", "queued")
