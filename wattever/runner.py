"""Benchmark orchestration.

All workloads for one model finish before moving to the next model. By default,
each context/concurrency combination gets its own load-time KV allocation.
The optional fixed policy reuses the largest allocation throughout a model's
MTP mode; its different memory conditions are recorded with every result.

A load that fails is a result, not an error: "this card cannot hold this model at
this context" is precisely what the user is trying to find out.

The same holds on an external endpoint: a model it cannot serve is recorded and
skipped, and the other models still run. Only an endpoint that is gone, that
rejects the credentials or whose state is unknown stops the benchmark, with the
unmeasured tests left for a later continuation.
"""
import datetime
import copy
import math
import uuid
import threading
import time

from . import corpus, endpoints, lmstudio, power, store
from .platform_util import IS_MAC

FAIL_LOAD = "load_failed"
FAIL_CONTEXT = "context_overflow"
FAIL_TIMEOUT = "timeout"
FAIL_UNSUPPORTED = "exceeds_model_context"
FAIL_ERROR = "error"
FAIL_SKIPPED = "skipped_after_failure"
FAIL_MTP = "mtp_unsupported"
# An external endpoint that is up but cannot serve one model, and one that is gone.
FAIL_UNAVAILABLE = "model_unavailable"
FAIL_ENDPOINT = "endpoint_unreachable"

WARMUP_PROMPT = "Reply with the single word: ready."
# How long a vanished endpoint may take to come back (a restart) before the run stops.
ENDPOINT_GRACE_S = 60
ENDPOINT_RETRY_S = 3
CONTINUE_HINT = "then continue this benchmark with Add / rerun tests."


class RecoveryError(RuntimeError):
    """The provider could not be brought to a verified quiescent state."""

DEFAULT_CONFIG = {
    "provider": "lmstudio",
    "endpoint_label": "",
    "endpoint_inference_local": False,
    "endpoint_reasoning_effort": None,
    "models": [],
    "concurrency_levels": [1],
    "sizes": [512, 5000, 10000, 20000, 40000],
    "max_tokens": 256,
    "repeats": 1,
    # "max" rather than "auto": LM Studio's automatic placement is deliberately
    # conservative and will leave several GB of VRAM unused on a model that only
    # just fits, which costs an order of magnitude on decode. Measured on a
    # 5060 Ti with a 14.1 GB model: auto used 12.9 of 16.3 GB and gave 2.9 tk/s,
    # max used 15.4 GB and gave 23.4 tk/s. A benchmark should report what the
    # card can do; the fallback ladder covers the case where max does not fit.
    "gpu_offload": "max",
    "fallback_on_failure": True,
    "stop_model_after_failure": True,
    "skip_after_timeout": False,
    "context_headroom": 512,
    # Token counts are estimated before inference. Reserve proportional space
    # too, rather than turning a small tokenizer error into a false capacity limit.
    "context_safety_fraction": 0.05,
    "context_policy": "per_test",
    "context_planner_version": 1,
    "per_test_timeout_s": 1800,
    "load_timeout_s": 900,
    "warmup": True,
    "warmup_target_tokens": None,
    # Reasoning is off by default: with it on, almost the whole output budget is
    # spent on a chain of thought, so "decode tk/s" would describe thinking
    # rather than the answer, and the figure stops being comparable between
    # models that think by default and models that do not.
    "disable_thinking": True,
    # MTP speculative decoding. Off by default because only a GGUF with a
    # bundled MTP head supports it, and because it changes what decode tk/s
    # means; ["off", "on"] measures both in one session.
    "mtp_modes": ["off"],
    "power_interval_ms": 150,
    "hardware_probe_policy": "auto",
    # Everything that is not the GPU. On macOS the CPU rail is measured
    # directly, so this covers only display, storage, fans and DRAM; on a
    # desktop PC it has to stand in for the idle CPU and board as well.
    "other_idle_w": 10.0 if IS_MAC else 60.0,
    # Only used when the CPU rail cannot be measured (Windows/Linux), where the
    # CPU side is inferred as TDP x measured load.
    "cpu_tdp_w": 25.0 if IS_MAC else 140.0,
    "label": "",
    "notes": "",
    "gpu_index": 0,
}

FALLBACK_LADDER = ["auto", "0.5", "off"]


def context_budget(size, cfg, concurrency, model_max=None):
    """Return (per-request capacity, shared KV capacity) in tokens.

    LM Studio's unified KV pool must accommodate every simultaneous request.
    Model context limits apply to one request, not to the whole shared pool.
    """
    minimum = size + int(cfg["max_tokens"]) + int(cfg["context_headroom"])
    if model_max and minimum > model_max:
        return None, None
    per_request = minimum + math.ceil(size * float(cfg.get("context_safety_fraction", 0.05)))
    if model_max:
        per_request = min(per_request, int(model_max))
    return per_request, per_request * concurrency


def request_deadline(run, cfg, model, size, concurrency):
    """Honor the requested budget: long-context prefill need not scale linearly."""
    return float(cfg["per_test_timeout_s"]), "configured per-test timeout"


def completed_cases(run, cfg):
    """Identify checkpoints without rerunning measured failures or completed work."""
    cases = set()
    for row in run.get("results") or []:
        if row.get("status") not in ("ok", "failed", "skipped"):
            continue
        if (row.get("model") not in cfg["models"] or row.get("target_tokens") not in cfg["sizes"]
                or row.get("concurrency", 1) not in cfg.get("concurrency_levels", [1])
                or bool(row.get("mtp")) not in _mtp_modes(cfg, row.get("model"))):
            continue
        legacy_repeats = row.get("legacy_repeat_count", (run.get("config") or {}).get("repeats", cfg["repeats"]))
        repeats = [row["repeat"]] if "repeat" in row else range(min(int(cfg["repeats"]), int(legacy_repeats)))
        for repeat in repeats:
            if not isinstance(repeat, int) or not 0 <= repeat < int(cfg["repeats"]):
                continue
            cases.add((row.get("model"), bool(row.get("mtp")), row.get("concurrency", 1),
                       row.get("target_tokens"), repeat))
    return cases & planned_cases(cfg)


def _mtp_modes(cfg, model=None):
    """Config carries strings ("off"/"on") so it round-trips through JSON cleanly."""
    modes = (cfg.get("model_modes") or {}).get(model) if model else None
    modes = modes or cfg.get("mtp_modes") or ["off"]
    out = []
    for mode in modes:
        flag = mode is True or str(mode).lower() in ("on", "true", "1", "mtp")
        if flag not in out:
            out.append(flag)
    return out or [False]


def planned_cases(cfg):
    cases = {(model, mtp, concurrency, size, rep)
            for model in cfg["models"] for mtp in _mtp_modes(cfg, model)
            for concurrency in cfg["concurrency_levels"] for size in cfg["sizes"]
            for rep in range(int(cfg["repeats"]))}
    if cfg.get("selected_cases") is not None:
        cases &= {tuple(case) for case in cfg["selected_cases"]}
    return cases


def extension_base(source, selection):
    """Select an execution engine; connection secrets are supplied afresh."""
    connection = selection.get("connection") or {}
    if not isinstance(connection, dict):
        raise ValueError("Connection must be an endpoint configuration object.")
    provider = connection.get("provider", "lmstudio")
    if provider not in ("lmstudio", "openai"):
        raise ValueError("Choose an LM Studio or OpenAI-compatible connection.")
    groups = source.get("engine_groups") or []
    group_id = selection.get("engine_group_id")
    candidates = [g for g in groups if g["config"].get("provider", "lmstudio") == provider
                  and (not group_id or g["id"] == group_id)]
    if len(candidates) > 1:
        candidates = [g for g in candidates if g["config"].get("endpoint_id") == connection.get("endpoint_id")]
    if len(candidates) > 1 or (group_id and not candidates):
        raise ValueError("Select the saved engine and reconnect its endpoint.")
    if candidates:
        cfg = copy.deepcopy(candidates[0]["config"])
        cfg["engine_group_id"] = candidates[0]["id"]
    elif not groups and source["config"].get("provider", "lmstudio") == provider:
        cfg = copy.deepcopy(source["config"])
    else:
        # A new engine is added to this machine benchmark, never a new file.
        cfg = {k:copy.deepcopy(source["config"][k]) for k in
               ("sizes", "concurrency_levels", "repeats", "max_tokens", "gpu_index") if k in source["config"]}
        cfg.update(provider=provider, models=[], mtp_modes=["off"])
    latest = next((s.get("config", {}) for s in reversed(source.get("sessions", []))
                   if s.get("config", {}).get("provider", "lmstudio") == provider
                   and (not cfg.get("engine_group_id") or s.get("engine_group_id") == cfg["engine_group_id"])), {})
    for key in ("per_test_timeout_s", "fallback_on_failure", "skip_after_timeout"):
        if key in latest:
            cfg[key] = copy.deepcopy(latest[key])
    chosen = list((selection.get("model_modes") or {}).keys())
    if chosen and (len(chosen) != 1 or chosen[0] not in cfg.get("models", [])):
        # A served alias, model source or model-specific quant/KV declaration
        # from a previous model must never silently describe a new variant.
        for key in ("canonical_model_id", "model_source"):
            cfg.pop(key, None)
        if any(model not in cfg.get("models", []) for model in chosen):
            for key in ("reported_mtp", "reported_reasoning"):
                cfg.pop(key, None)
            cfg["reproducibility"] = {k:v for k,v in (cfg.get("reproducibility") or {}).items()
                                      if k in ("engine", "engine_version")}
    if len(chosen) == 1 and chosen[0] in cfg.get("models", []):
        previous = next((s.get("config", {}) for s in reversed(source.get("sessions", []))
                         if chosen[0] in s.get("config", {}).get("models", [])
                         and s.get("config", {}).get("provider", "lmstudio") == provider), {})
        for key in ("reproducibility", "reported_mtp", "reported_reasoning", "canonical_model_id", "model_source"):
            if key in previous:
                cfg[key] = copy.deepcopy(previous[key])
    saved_endpoint = cfg.get("endpoint_id")
    if provider == "openai":
        if not connection.get("endpoint_base_url"):
            raise ValueError("Reconnect the external endpoint in Run first. Connection details are not stored.")
        fresh = dict(DEFAULT_CONFIG, **connection)
        endpoints.validate(fresh)
        endpoints.resolve_identity(fresh)
        if saved_endpoint and saved_endpoint != fresh.get("endpoint_id"):
            raise ValueError("The connected endpoint differs from the saved engine.")
        # Keep recorded workload/metadata; only refresh connection information.
        cfg.update({k:v for k,v in fresh.items() if k in connection or k in
                    ("endpoint_base_url", "endpoint_id", "endpoint_identity", "endpoint_label")})
        cfg.update(mtp_modes=["off"], fallback_on_failure=False)
    return dict(DEFAULT_CONFIG, **cfg)


def extension_config(source, selection):
    """Add or repair workloads, recording a selected timeout in the new session."""
    modes = selection.get("model_modes")
    if not isinstance(modes, dict) or not modes:
        raise ValueError("Choose at least one model and its Standard or MTP mode.")
    for model, values in modes.items():
        if (not isinstance(model, str) or not model or not isinstance(values, list)
                or not values or any(mode not in ("off", "on") for mode in values)):
            raise ValueError("Each model needs Standard (off), MTP (on), or both.")
    cfg = extension_base(source, selection)
    storage = {key: selection[key] for key in ("storage_probe_directory", "storage_probe_directories") if key in selection}
    if storage:
        endpoints.validate(dict(storage, provider="lmstudio"))
        cfg.update(storage)
    other_models = set(source["config"].get("models", [])) - set(cfg["models"])
    if other_models.intersection(modes):
        raise ValueError("These model IDs belong to another engine. Reconnect that engine to repair them; use distinct served IDs for new variants.")
    if cfg.get("provider") == "openai" and any(values != ["off"] for values in modes.values()):
        raise ValueError("MTP is provider controlled on external endpoints.")
    cfg.pop("selected_cases", None)
    repeats = selection.get("repeats", cfg["repeats"])
    if type(repeats) is not int or not int(cfg["repeats"]) <= repeats <= 100:
        raise ValueError("Total repeats must be between the saved repeat count and 100.")
    cfg["repeats"] = repeats
    timeout = selection.get("per_test_timeout_s", cfg["per_test_timeout_s"])
    if type(timeout) is not int or not 1 <= timeout <= 7200:
        raise ValueError("Per-test timeout must be an integer between 1 and 7,200 seconds.")
    cfg["per_test_timeout_s"] = timeout
    for key in ("fallback_on_failure", "skip_after_timeout"):
        value = selection.get(key, cfg.get(key, False))
        if type(value) is not bool:
            raise ValueError("%s must be true or false." % key)
        cfg[key] = value
    cfg.update(models=list(modes), model_modes=copy.deepcopy(modes),
               context_planner_version=DEFAULT_CONFIG["context_planner_version"])
    # Legacy runs inherit the corrected planner, not an accidental zero margin.
    if not (source.get("config") or {}).get("context_planner_version"):
        cfg["context_safety_fraction"] = DEFAULT_CONFIG["context_safety_fraction"]
    for key in ("sizes", "concurrency_levels"):
        values = selection.get(key, cfg[key])
        if not isinstance(values, list) or not values or any(type(v) is not int for v in values):
            raise ValueError("Choose valid prompt sizes and simultaneous query counts.")
        cfg[key] = sorted(set(values))
    if any(size <= 0 or size > 1000000 for size in cfg["sizes"]):
        raise ValueError("Prompt sizes must be between 1 and 1,000,000 tokens.")
    if any(level < 1 or level > 100 for level in cfg["concurrency_levels"]):
        raise ValueError("Simultaneous query counts must be between 1 and 100.")
    if "selected_cases" in selection:
        selected = selection["selected_cases"]
        allowed = planned_cases(cfg)
        if (not isinstance(selected, list) or not selected or len(selected) > 100000
                or any(not isinstance(case, list) or len(case) != 5
                       or not isinstance(case[0], str) or type(case[1]) is not bool
                       or any(type(v) is not int for v in case[2:])
                       or tuple(case) not in allowed for case in selected)):
            raise ValueError("Select valid individual tests within the chosen workload.")
        cfg["selected_cases"] = selected
    return cfg


def extension_plan(source, cfg, retry_failed=False, rerun_existing=False):
    cases = planned_cases(cfg)
    completed = completed_cases(source, cfg)
    successful = completed_cases({"results": [row for row in source.get("results", [])
                                               if row.get("status") == "ok"]}, cfg)
    retries = (completed - successful) if retry_failed or rerun_existing else set()
    reruns = successful if rerun_existing else set()
    return {"existing": len(completed - retries - reruns), "new_tests": len(cases - completed),
            "retry_tests": len(retries), "rerun_tests": len(reruns),
            "total_tests": len(cases - completed) + len(retries) + len(reruns),
            "warnings": (["Earlier results used the legacy context planner. New tests use corrected memory allocation; each session's settings are recorded."]
                         if not (source.get("config") or {}).get("context_planner_version") else [])}


def merged_config(source_cfg, added_cfg):
    """Describe the full benchmark while execution_config records the current selection."""
    merged = copy.deepcopy(source_cfg)
    merged.pop("selected_cases", None)
    merged["repeats"] = max(int(source_cfg["repeats"]), int(added_cfg["repeats"]))
    merged["models"] = list(dict.fromkeys(source_cfg["models"] + added_cfg["models"]))
    for key in ("sizes", "concurrency_levels"):
        merged[key] = sorted(set(source_cfg.get(key, [1]) + added_cfg[key]))
    merged["model_modes"] = {}
    for model in merged["models"]:
        modes = (_mtp_modes(source_cfg, model) if model in source_cfg["models"] else [])
        if model in added_cfg["models"]:
            modes += _mtp_modes(added_cfg, model)
        merged["model_modes"][model] = ["on" if mode else "off" for mode in dict.fromkeys(modes)]
    merged["mtp_modes"] = ["on" if mode else "off" for mode in dict.fromkeys(
        mode for model in merged["models"] for mode in _mtp_modes(merged, model))]
    return merged


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _hardware_probe_policy(value):
    if not isinstance(value, str) or value not in ("auto", "defer"):
        raise ValueError("hardware_probe_policy must be auto or defer.")
    return value


def _attach_transfer_profile(run, cfg):
    """Attach a measured or verified saved capture without inventing freshness."""
    from . import bandwidth
    policy = _hardware_probe_policy(cfg.get("hardware_probe_policy", "auto"))
    if policy == "defer":
        active = next((s for s in run.get("sessions", []) if s.get("id") == run.get("active_session_id")), None)
        current_hardware = (active or {}).get("hardware") or run.get("hardware") or {}
        profile = bandwidth.saved_capture(current_hardware, run.get("gpu"))
        run["hardware_probe"] = {
            "policy": policy, "status": "reused_saved_capture" if profile is not None else "deferred",
            "source": "saved_capture" if profile is not None else "not_measured",
            "measured_this_session": False,
            "reason": "Transfer microbenchmarks deferred; only a verified matching saved capture may be reused.",
        }
        if profile is not None:
            run["hardware_probe"]["captured_at"] = profile.get("captured_at")
            bandwidth.attach(run, profile, provenance="reused_compatible_saved_capture")
        if active is not None:
            active["hardware_probe"] = copy.deepcopy(run["hardware_probe"])
        return profile
    profile = bandwidth.measure(cfg["gpu_index"], directory=cfg.get("storage_probe_directory") or None,
                                **({"directories": cfg["storage_probe_directories"]} if cfg.get("storage_probe_directories") else {}))
    bandwidth.attach(run, profile)
    run["hardware_probe"] = {"policy": policy, "status": "measured", "source": "new_capture",
                             "measured_this_session": True, "captured_at": profile.get("captured_at")}
    return profile


def _classify(message):
    low = (message or "").lower()
    if "context" in low and ("exceed" in low or "larger" in low or "overflow" in low
                             or "too long" in low or "maximum" in low):
        return FAIL_CONTEXT
    if "timed out" in low or "timeout" in low:
        return FAIL_TIMEOUT
    if "memory" in low or "oom" in low or "allocate" in low or "vram" in low:
        return FAIL_LOAD
    return FAIL_ERROR


class BenchRunner:
    def __init__(self):
        self.cli = lmstudio.LmsCli()
        self.lock = threading.Lock()
        self.thread = None
        self.cancel_event = threading.Event()
        self.sampler = None
        self.run = None
        self.events = []
        self._next_event_seq = 0
        self._start_lock = threading.Lock()
        self.live = {}
        self._responses = set()
        self._responses_lock = threading.Lock()
        self._request_workers = set()
        self._request_workers_lock = threading.Lock()

    # -- event plumbing ----------------------------------------------------
    def emit(self, kind, **payload):
        with self.lock:
            self.events.append(dict(payload, kind=kind, seq=self._next_event_seq,
                                    t=time.time()))
            self._next_event_seq += 1
            if len(self.events) > 4000:
                del self.events[:1000]

    def events_since(self, cursor):
        with self.lock:
            return [e for e in self.events if e["seq"] >= cursor], self._next_event_seq

    def log(self, message, level="info"):
        self.emit("log", message=message, level=level)

    @property
    def running(self):
        workers = self._live_request_workers()
        return bool(self.thread and self.thread.is_alive() or workers)

    def _live_request_workers(self):
        with self._request_workers_lock:
            self._request_workers = {worker for worker in self._request_workers if worker.is_alive()}
            return tuple(self._request_workers)

    def _start_request_worker(self, thread):
        # Register after start: pruning an unstarted thread could otherwise lose
        # it before the request begins. The owner runner is still alive here.
        thread.start()
        with self._request_workers_lock:
            self._request_workers = {worker for worker in self._request_workers if worker.is_alive()}
            self._request_workers.add(thread)

    def status(self):
        live = dict(self.live)
        workers = self._live_request_workers()
        owner_running = bool(self.thread and self.thread.is_alive())
        busy = bool(owner_running or workers)
        if workers and not owner_running:
            live.update(phase="waiting for request workers; endpoint cancellation unverified",
                        pending_request_workers=len(workers))
        if live.get("timeout_started_at") and live.get("phase") in ("prefill", "decode"):
            live["timeout_elapsed_s"] = max(0.0, time.time() - live["timeout_started_at"])
        if self.sampler:
            telemetry = self.sampler.now()
            if telemetry:
                live["telemetry"] = telemetry
        return {
            "running": busy,
            "run_id": (self.run or {}).get("id"),
            "run": store.summarise(self.run) if self.run else None,
            "live": live,
            "cancelling": self.cancel_event.is_set() and busy,
        }

    # -- lifecycle ---------------------------------------------------------
    def start(self, config, evaluation_set=None, checkpoint=None):
        with self._start_lock:
            return self._start(config, evaluation_set=evaluation_set, checkpoint=checkpoint)

    def resume(self, run_id):
        """Continue missing cases in a new self-contained file; preserve the source."""
        with self._start_lock:
            if self.running:
                raise RuntimeError("A benchmark is already running.")
            source = store.load(run_id)
            if not source:
                raise ValueError("No such benchmark.")
            if (source.get("config") or {}).get("provider") == "openai":
                raise ValueError("Reconnect the external endpoint and start a new run. Connection details are not stored.")
            from .consolidation import managed_config
            return self._start(managed_config(source) if source.get("engine_groups") else
                               source.get("execution_config") or source.get("config"), resume_source=source)

    def extension_options(self, run_id, selection=None):
        source = store.load(run_id)
        if not source:
            raise ValueError("No such benchmark.")
        cfg = extension_base(source, selection or {})
        catalog = endpoints.list_models(cfg) if cfg.get("provider") == "openai" else lmstudio.list_models()
        return {"models": [m for m in catalog if m.get("type") != "embeddings"],
                "config": endpoints.public_config(cfg), "engine_group_id": cfg.get("engine_group_id"),
                "sizes": cfg["sizes"], "concurrency_levels": cfg["concurrency_levels"]}

    def plan_extension(self, selection):
        source = store.load(selection.get("run_id"))
        if not source:
            raise ValueError("No such benchmark.")
        for key in ("retry_failed", "rerun_existing"):
            if type(selection.get(key, False)) is not bool:
                raise ValueError("%s must be true or false." % key)
        cfg = extension_config(source, selection)
        plan = extension_plan(source, cfg, selection.get("retry_failed", False), selection.get("rerun_existing", False))
        if self.running:
            plan["warnings"].append("A benchmark is running. Wait for it to stop before adding tests.")
        return plan

    def extend(self, selection):
        with self._start_lock:
            if self.running:
                raise RuntimeError("Wait for the running benchmark to stop before adding tests.")
            source = store.load(selection.get("run_id"))
            if not source:
                raise ValueError("No such benchmark.")
            for key in ("retry_failed", "rerun_existing"):
                if type(selection.get(key, False)) is not bool:
                    raise ValueError("%s must be true or false." % key)
            cfg = extension_config(source, selection)
            catalog = [m for m in (endpoints.list_models(cfg) if cfg.get("provider") == "openai" else lmstudio.list_models()) if m.get("type") != "embeddings"]
            self._model_catalog = {m["id"]: m for m in catalog}
            installed = set(self._model_catalog)
            missing = set(cfg["models"]) - installed
            if missing:
                raise ValueError("Models are not installed: " + ", ".join(sorted(missing)))
            for row in source.get("results", []):
                current = self._model_catalog.get(row.get("model"))
                if not current or row.get("model") not in cfg["models"]:
                    continue
                for key in ("quantization", "quantization_method"):
                    if row.get(key) and current.get(key) and row[key] != current[key]:
                        raise ValueError("Quantization differs for %s. Start a new benchmark to keep configurations separate." % row["model"])
            return self._start(cfg, resume_source=source, extend_in_place=True,
                               retry_failed=selection.get("retry_failed", False),
                               rerun_existing=selection.get("rerun_existing", False))

    def _start(self, config, resume_source=None, extend_in_place=False, retry_failed=False,
               rerun_existing=False, evaluation_set=None, checkpoint=None):
        if self.running:
            raise RuntimeError("A benchmark is already running.")
        cfg = dict(DEFAULT_CONFIG)
        # External requested_mtp records operator intent; it is never an inference parameter.
        allowed = set(DEFAULT_CONFIG) | {"endpoint_base_url", "endpoint_api_key", "endpoint_api_key_env", "endpoint_id", "canonical_model_id", "model_modes",
                                        "runtime_gpu_placement", "reproducibility", "performance_claims",
                                        "requested_mtp", "reported_mtp", "reported_reasoning", "model_source", "temperature", "token_limit_field",
                                        "endpoint_identity", "endpoint_name_override", "selected_cases", "storage_probe_directory", "storage_probe_directories", "engine_group_id"}
        cfg.update({k: v for k, v in (config or {}).items() if k in allowed})
        cfg["hardware_probe_policy"] = _hardware_probe_policy(cfg["hardware_probe_policy"])
        if "selected_cases" in cfg and resume_source is None:
            raise ValueError("Individual test selection requires an existing benchmark. Use Add / rerun tests.")
        # An endpoint serves its models as it chooses; only a model the helper loads can be
        # launched with MTP. Resolve the request here, before validate() files it as "off".
        self._mtp_pass_not_run = False
        if cfg.get("provider") == "openai" and isinstance(cfg.get("mtp_modes"), list) and True in _mtp_modes(cfg):
            if False not in _mtp_modes(cfg):
                raise ValueError(endpoints.MTP_NOT_LAUNCHABLE + " Choose Off or Compare both for this endpoint.")
            self._mtp_pass_not_run = True
        endpoints.validate(cfg)
        endpoints.resolve_identity(cfg)
        self._runtime_config = cfg
        self._model_catalog = {}
        self._endpoint_model_catalog = {}
        if cfg.get("provider") == "openai":
            if not isinstance(self.cli, endpoints.ExternalControl): self._managed_cli = self.cli
            self.cli = endpoints.ExternalControl()
        elif isinstance(self.cli, endpoints.ExternalControl):
            self.cli = getattr(self, "_managed_cli", None) or lmstudio.LmsCli()
        cfg["context_planner_version"] = DEFAULT_CONFIG["context_planner_version"]
        if not cfg["models"]:
            raise ValueError("Select at least one model.")
        cfg["models"] = list(dict.fromkeys(cfg["models"]))
        if cfg.get("canonical_model_id") and len(cfg["models"]) != 1:
            raise ValueError("A canonical model ID applies to one selected model. Clear it for a multi-model run.")
        sizes = sorted({int(s) for s in cfg["sizes"] if int(s) > 0})
        if not sizes:
            raise ValueError("Select at least one prefill size.")
        cfg["sizes"] = sizes
        warmup_target = cfg["warmup_target_tokens"]
        if warmup_target is not None and (type(warmup_target) is not int or warmup_target <= 0):
            raise ValueError("warmup_target_tokens must be a positive integer or null.")
        levels = sorted({int(n) for n in cfg.get("concurrency_levels", [1])})
        if not levels or any(n < 1 or n > 100 for n in levels):
            raise ValueError("Concurrency levels must be between 1 and 100.")
        cfg["concurrency_levels"] = levels

        for key in ("max_tokens", "repeats", "per_test_timeout_s", "load_timeout_s", "power_interval_ms"):
            try:
                cfg[key] = int(cfg[key])
            except (TypeError, ValueError, OverflowError):
                raise ValueError("%s must be a positive integer." % key)
            if cfg[key] < 1:
                raise ValueError("%s must be a positive integer." % key)
        for key in ("context_headroom", "gpu_index"):
            try:
                cfg[key] = int(cfg[key])
            except (TypeError, ValueError, OverflowError):
                raise ValueError("%s must be a non-negative integer." % key)
            if cfg[key] < 0:
                raise ValueError("%s must be a non-negative integer." % key)
        for key in ("other_idle_w", "cpu_tdp_w"):
            try:
                cfg[key] = float(cfg[key])
            except (TypeError, ValueError, OverflowError):
                raise ValueError("%s must be a finite non-negative number." % key)
            if not math.isfinite(cfg[key]) or cfg[key] < 0:
                raise ValueError("%s must be a finite non-negative number." % key)
        fraction = float(cfg["context_safety_fraction"])
        if not math.isfinite(fraction) or not 0 <= fraction <= 0.5:
            raise ValueError("Context safety fraction must be between 0 and 0.5.")
        cfg["context_safety_fraction"] = fraction
        if cfg["context_policy"] not in ("per_test", "fixed", "provider_managed"):
            raise ValueError("Context policy must be per_test, fixed or provider_managed.")
        gpu = power.gpu_info(cfg["gpu_index"])
        default_label = (cfg.get("endpoint_label") or "External endpoint") if cfg.get("provider") == "openai" and not cfg.get("endpoint_inference_local") else gpu.get("name") or "Unknown GPU"
        run = {
            "id": store.new_run_id(gpu.get("name") or "cpu"),
            "created_at": _now_iso(),
            "label": cfg["label"] or default_label,
            "notes": cfg["notes"],
            "gpu": gpu,
            "host": store.host_info(),
            "lms_version": self.cli.version(),
            "config": endpoints.public_config(cfg),
            "status": "running",
            "results": [],
            "corpus": corpus.master_stats(),
        }
        store.prepare_run(run)
        endpoints.describe_run(run, cfg)
        if self._mtp_pass_not_run:
            run["measurement_scope"]["mtp_pass"] = "requested but not run: " + endpoints.MTP_NOT_LAUNCHABLE
        from .identity import build_model_configuration
        run["model_configurations"] = [build_model_configuration(cfg, model=model, require_endpoint=False)
                                       for model in cfg["models"]]
        run["reproducibility"] = {"source": "user_reported", "settings": endpoints.public_config(cfg.get("reproducibility") or {})}
        from .privacy import public_projection
        run["performance_claims"] = public_projection({"performance_claims": cfg.get("performance_claims") or []})["performance_claims"]
        current_application = copy.deepcopy(run["application"])
        current_hardware = copy.deepcopy(run.get("hardware") or {})
        current_measurement_scope = copy.deepcopy(run.get("measurement_scope") or {})
        if resume_source:
            prior_execution = resume_source.get("execution_config") or resume_source.get("config") or {}
            if not extend_in_place and prior_execution.get("context_planner_version") != DEFAULT_CONFIG["context_planner_version"]:
                raise ValueError("This run used an older context planner. Start a new benchmark to keep measurements comparable.")
            had_managed = resume_source["config"].get("provider", "lmstudio") == "lmstudio" or any(
                g["config"].get("provider") == "lmstudio" for g in resume_source.get("engine_groups", []))
            if cfg.get("provider") != "openai" and had_managed and resume_source.get("lms_version") != run["lms_version"]:
                raise ValueError("LM Studio version differs. Start a new benchmark.")
            old_class = (resume_source.get("classification") or {}).get("hardware_class")
            if not old_class or old_class != run["classification"]["hardware_class"]:
                raise ValueError("Hardware differs or cannot be verified. Start a new benchmark.")
            # Compare with what this session records, not with the client's own card: an
            # endpoint whose hardware is unverified stores a placeholder, and its
            # identity was already matched against the saved engine.
            if any((resume_source.get("gpu") or {}).get(key) != (run.get("gpu") or {}).get(key)
                   for key in ("name", "vram_total_mb", "driver")):
                raise ValueError("The selected GPU or driver differs. Start a new benchmark.")
            old_hash = (resume_source.get("corpus") or {}).get("sha256")
            if not old_hash or old_hash != run["corpus"]["sha256"]:
                raise ValueError("The corpus differs or cannot be verified. Start a new benchmark.")
            plan = extension_plan(resume_source, cfg, retry_failed, rerun_existing)
            if not plan["total_tests"]:
                raise ValueError("This benchmark has no unfinished tests.")
            current_application = run["application"]
            current_id, current_created = run["id"], run["created_at"]
            run = copy.deepcopy(resume_source)
            if cfg.get("provider") == "lmstudio" and not had_managed:
                run["lms_version"] = self.cli.version()
            run["sessions"] = run.get("sessions") or [{
                "id": "initial", "started_at": run.get("created_at"), "config": copy.deepcopy(run["config"]),
                "application": copy.deepcopy(run.get("application")), "status": run.get("status"),
                "idle": copy.deepcopy(run.get("idle")), "finished_at": run.get("finished_at"),
            }]
            for row in run["results"]:
                row.setdefault("session_id", "initial")
                if "repeat" not in row:
                    row.setdefault("legacy_repeat_count", int(resume_source["config"].get("repeats", 1)))
            retry_cases = set()
            if rerun_existing:
                retry_cases = completed_cases(run, cfg)
            elif retry_failed:
                retry_cases = completed_cases(run, cfg) - completed_cases(
                    {"results": [row for row in run["results"] if row.get("status") == "ok"]}, cfg)
            kept = []
            for row in run["results"]:
                selected_retry = bool(completed_cases({"results": [row]}, cfg) & retry_cases)
                selected_cancelled = (row.get("status") == "cancelled" and
                                      (row.get("model"), bool(row.get("mtp")), row.get("concurrency", 1),
                                       row.get("target_tokens"), row.get("repeat", 0)) in planned_cases(cfg))
                if (selected_retry and (rerun_existing or row.get("status") != "ok")) or selected_cancelled:
                    run.setdefault("previous_attempts", []).append(dict(row, archived_at=current_created,
                        archive_reason="rerun" if rerun_existing else "cancelled" if selected_cancelled else "retry"))
                else:
                    kept.append(row)
            run["results"] = kept
            run["execution_config"] = endpoints.public_config(cfg)
            run["config"] = endpoints.public_config(merged_config(resume_source["config"], cfg))
            from .model_actions import update_engine
            update_engine(run, cfg, resume_source, measurement_scope=current_measurement_scope)
            run["status"] = "running"
            run["updated_at"] = current_created
            run.pop("finished_at", None)
            run.pop("error", None)
            run.pop("interrupted_note", None)
            run["resume_history"] = copy.deepcopy(resume_source.get("resume_history", [])) + [{
                "source_id": resume_source["id"], "resumed_at": _now_iso(),
                "application": current_application, "preserved_results": len(run["results"]),
                "source_status": resume_source.get("status"),
                "source_idle": resume_source.get("idle"),
            }]
            if extend_in_place:
                store.backup(resume_source["id"])
            else:
                run["id"], run["created_at"] = current_id, current_created
                run["resumed_from"] = resume_source["id"]
                run["label"] = (resume_source.get("label") or gpu.get("name") or "Benchmark") + " (resumed)"
        for session in run.get("sessions", []):
            if session.get("status") == "running":
                session["status"] = "interrupted"
                session["interrupted_note"] = "The previous execution ended without a final status. Completed results were preserved."
        session_id = uuid.uuid4().hex[:12]
        run.setdefault("measurement_mode", "helper")
        run["active_session_id"] = session_id
        run.setdefault("sessions", []).append({
            "id": session_id, "started_at": _now_iso(), "status": "running",
            "config": endpoints.public_config(cfg), "application": current_application,
            "hardware": current_hardware,
            "measurement_scope": current_measurement_scope,
            "lms_version": self.cli.version(), "retry_failed": retry_failed,
            "rerun_existing": rerun_existing,
        })
        if run.get("engine_groups"):
            group = next(g for g in run["engine_groups"] if g["id"] == cfg.get("engine_group_id"))
            run["sessions"][-1].update(engine_group_id=group["id"], source_run_id=run["id"])
        if evaluation_set is not None and resume_source is None:
            from .evaluations import validate_tag
            run["evaluation_set"] = validate_tag(evaluation_set)  # Links this speed run to the setup's capability suites.
        store.save(run)
        store.save_config(endpoints.public_config(cfg))

        with self.lock:
            self.events = []
            self._next_event_seq = 0
        self.run = run
        self.cancel_event.clear()
        self.live = {"phase": "starting", "done": len(completed_cases(run, cfg)),
                     "total": len(planned_cases(cfg))}
        self.thread = threading.Thread(target=self._run, args=(run, cfg, checkpoint), daemon=True)
        self.thread.start()
        return run["id"]

    def cancel(self):
        with self._start_lock:
            self._cancel_current()

    def cancel_if_current(self, expected_run_id):
        """Cancel only this run, atomically with respect to start/resume/extend."""
        if not isinstance(expected_run_id, str) or not expected_run_id.strip():
            raise ValueError("expected_run_id must be a non-empty string.")
        with self._start_lock:
            if (self.run or {}).get("id") != expected_run_id:
                return False
            self._cancel_current()
            return True

    def _cancel_current(self):
        self.cancel_event.set()
        with self._responses_lock:
            responses = list(self._responses)
        for resp in responses:
            threading.Thread(target=resp.close, daemon=True).start()

    # -- the actual work ---------------------------------------------------
    def _run(self, run, cfg, checkpoint=None):
        sampler_class = endpoints.UnavailableSampler if cfg.get("provider") == "openai" and not cfg.get("endpoint_inference_local") else power.PowerSampler
        sampler = sampler_class(interval_ms=cfg["power_interval_ms"],
                                     gpu_index=cfg["gpu_index"],
                                     other_idle_w=cfg["other_idle_w"],
                                     cpu_tdp_w=cfg["cpu_tdp_w"])
        self.sampler = sampler
        sampler.start()
        if hasattr(sampler, 'measurement_scope'):
            run.setdefault('measurement_scope', {}).update(sampler.measurement_scope())
            if run.get('sessions'):
                run['sessions'][-1].setdefault('measurement_scope', {}).update(sampler.measurement_scope())
        try:
            self.log("Run %s started on %s" % (run["id"], run["gpu"].get("name", "unknown GPU")))
            if getattr(self, "_mtp_pass_not_run", False):
                self.log("MTP pass not run; the standard pass continues. " + endpoints.MTP_NOT_LAUNCHABLE, level="warn")
            if cfg.get("provider") == "openai":
                try:
                    self._endpoint_model_catalog = {m["id"]: m for m in endpoints.list_models(cfg)}
                except ValueError as exc:
                    self._endpoint_model_catalog = {}
                    self.log(str(exc), level="warn")
            if not self.cli.server_running():
                self.log("LM Studio API not responding - starting it")
                if not self.cli.start_server():
                    raise RuntimeError("Could not start the LM Studio server (`lms server start`).")

            self.live["phase"] = "idle baseline"
            self.emit("phase", phase="idle baseline")
            self.cli.unload_all()
            self.live["phase"] = "using saved transfer capture or deferring probes" if cfg.get("hardware_probe_policy") == "defer" else "measuring transfer bandwidth"
            self.emit("phase", phase=self.live["phase"])
            profile = _attach_transfer_profile(run, cfg)
            for name in ("storage_to_ram", "ram_to_vram"):
                value = (profile or {}).get(name, {})
                self.log("%s: %s" % (name.replace("_", " "),
                    "%.2f GB/s" % (value["bytes_per_second"] / 1e9) if value.get("status") == "ok"
                    else value.get("reason", "deferred; no compatible saved capture" if profile is None else "unavailable")))
            self.live["phase"] = "idle baseline"
            idle = sampler.measure_idle(2.5)
            run["idle"] = {
                "gpu_w": idle.get("gpu_w_avg"),
                "system_w_est": idle.get("system_w_est"),
                "cpu_util": idle.get("cpu_util_avg"),
                "cpu_w": idle.get("cpu_w_avg"),
                "vram_mb": idle.get("vram_mb_max"),
                "source": sampler.source,
                "baseline_kind": "externally managed model remains loaded; no verified idle baseline" if cfg.get("provider") == "openai" else "models unloaded",
            }
            run["power_source"] = sampler.source
            for session in run.get("sessions", []):
                if session["id"] == run.get("active_session_id"):
                    session["idle"] = copy.deepcopy(run["idle"])
                    session["power_source"] = sampler.source
            if idle.get("gpu_w_avg") is not None:
                self.log("Idle: %.1f W GPU, %.0f W system (estimated), via %s"
                         % (idle["gpu_w_avg"], idle.get("system_w_est") or 0,
                            sampler.source))
            else:
                self.log("Power measurement unavailable (%s) - speed will still be "
                         "measured, wattage will be blank."
                         % (sampler.error or "no supported sensor"), level="warn")
            store.save(run)

            checkpoints = completed_cases(run, cfg)
            scheduled = planned_cases(cfg)
            done = len(checkpoints)
            self.live["done"] = done
            reps = int(cfg["repeats"])
            fixed = cfg.get("context_policy") == "fixed"
            external = cfg.get("provider") == "openai"
            for model in cfg["models"]:
                if self.cancel_event.is_set():
                    break
                # Set once the endpoint is known to be up yet unable to serve this model.
                unavailable = None
                cpt = corpus.DEFAULT_CHARS_PER_TOKEN
                for previous in run["results"]:
                    if (previous.get("model") == model and previous.get("status") == "ok"
                            and previous.get("concurrency", 1) == 1):
                        cpt = previous.get("chars_per_token_after") or corpus.refine_chars_per_token(
                            previous.get("prompt_chars"), previous.get("prompt_tokens"), cpt)
                model_max_ctx = self._model_max_context(model)
                for mtp in _mtp_modes(cfg, model):
                    if self.cancel_event.is_set():
                        break
                    loaded = None
                    eligible = [size for size in cfg["sizes"] if context_budget(size, cfg, 1, model_max_ctx)[0] is not None]
                    for concurrency in cfg["concurrency_levels"]:
                        mode_failed = False
                        for size in cfg["sizes"]:
                            if self.cancel_event.is_set():
                                break
                            pending = [rep for rep in range(reps)
                                       if (model, mtp, concurrency, size, rep) in scheduled
                                       and (model, mtp, concurrency, size, rep) not in checkpoints]
                            for previous in run["results"]:
                                if (previous.get("model") == model and bool(previous.get("mtp")) == mtp
                                        and previous.get("concurrency", 1) == concurrency
                                        and previous.get("target_tokens") == size
                                        and previous.get("chars_per_token_after")):
                                    cpt = previous["chars_per_token_after"]
                            if not pending:
                                # A prior capacity failure still governs unmeasured larger sizes.
                                prior_failure = next((row.get("fail_kind") for row in run["results"]
                                       if row.get("model") == model and bool(row.get("mtp")) == mtp
                                       and row.get("concurrency", 1) == concurrency and row.get("target_tokens") == size
                                       and (row.get("session_id") == run.get("active_session_id")
                                            or row.get("manually_interrupted"))
                                       and row.get("status") == "failed"
                                       and (row.get("fail_kind") in (FAIL_LOAD, FAIL_CONTEXT, FAIL_UNSUPPORTED)
                                            or cfg.get("skip_after_timeout") and row.get("fail_kind") == FAIL_TIMEOUT)
                                       ), None)
                                if prior_failure:
                                    mode_failed = prior_failure
                                continue
                            if checkpoint and not checkpoint():
                                self.cancel_event.set()
                            if self.cancel_event.is_set():
                                break
                            tag = {"model": model, "target_tokens": size, "mtp": mtp, "concurrency": concurrency}
                            if unavailable:
                                for rep in pending:
                                    done += 1
                                    self._record(run, dict(tag, repeat=rep, status="skipped", fail_kind=FAIL_SKIPPED,
                                                          message=unavailable), done)
                                continue
                            if mode_failed and (cfg["stop_model_after_failure"] or
                                                cfg.get("skip_after_timeout") and mode_failed == FAIL_TIMEOUT):
                                for rep in pending:
                                    done += 1
                                    self._record(run, dict(tag, repeat=rep, status="skipped", fail_kind=FAIL_SKIPPED,
                                                          message="Skipped: a smaller context already failed for this model and concurrency."), done)
                                continue
                            per_request, needed = context_budget(size, cfg, concurrency, model_max_ctx)
                            if per_request is None:
                                for rep in pending:
                                    done += 1
                                    self._record(run, dict(tag, repeat=rep, status="failed", fail_kind=FAIL_UNSUPPORTED,
                                                          message="Prompt plus output and headroom exceeds the model context limit."), done)
                                continue
                            parallel = concurrency
                            if fixed:
                                parallel = max(cfg["concurrency_levels"])
                                per_request, needed = context_budget(max(eligible), cfg, parallel, model_max_ctx)
                            load_key = (model, mtp, needed, parallel)
                            reused = bool(loaded and loaded["key"] == load_key)
                            if reused:
                                ok, detail, offload = loaded["ok"], dict(loaded["detail"], load_s=0), loaded["offload"]
                            else:
                                ok, detail, offload = self._load_with_fallback(model, needed, cfg, mtp, parallel)
                                loaded = {"key": load_key, "ok": ok, "detail": detail, "offload": offload}
                            if self.cancel_event.is_set():
                                break
                            if not ok:
                                mode_failed = FAIL_LOAD
                                unsupported = bool(detail.get("mtp_unsupported"))
                                for rep in pending:
                                    done += 1
                                    self._record(run, dict(tag, repeat=rep, status="skipped" if unsupported else "failed",
                                                          fail_kind=FAIL_MTP if unsupported else FAIL_LOAD,
                                                          requested_context=needed, per_request_context_length=per_request,
                                                          load_parallel_capacity=parallel, context_policy=cfg["context_policy"],
                                                          message=detail.get("error", "load failed")[:600], load_s=detail.get("load_s")), done)
                                continue
                            vram_loaded = (sampler.now() or {}).get("vram_mb")
                            warmup_case = cfg["warmup"] and size == cfg["warmup_target_tokens"]
                            if cfg["warmup"] and not reused and not warmup_case:
                                self._warmup(model, cfg)
                            for index, rep in enumerate(pending):
                                if index and checkpoint and not checkpoint():
                                    self.cancel_event.set()
                                if self.cancel_event.is_set():
                                    break
                                reloaded = loaded is None
                                if loaded is None:
                                    ok, detail, offload = self._load_with_fallback(model, needed, cfg, mtp, parallel)
                                    if not ok:
                                        done += 1
                                        self._record(run, dict(tag, repeat=rep, status="failed", fail_kind=FAIL_LOAD,
                                                              message=detail.get("error", "reload failed")), done)
                                        continue
                                    loaded = {"key": load_key, "ok": ok, "detail": detail, "offload": offload}
                                    reused = False
                                    vram_loaded = (sampler.now() or {}).get("vram_mb")
                                    if cfg["warmup"] and not warmup_case:
                                        self._warmup(model, cfg)
                                done += 1
                                prime = warmup_case and (not index or reloaded)
                                warmup_failure = self._warmup_case(model, cfg, size, cpt, concurrency) if prime else None
                                if warmup_failure and (warmup_failure["fail_kind"] == FAIL_TIMEOUT or warmup_failure["status"] == "cancelled"
                                                       or warmup_failure.get("recovery_error")):
                                    result = dict(tag, repeat=rep, load_s=detail.get("load_s"), **warmup_failure)
                                else:
                                    if warmup_failure:
                                        self.log(warmup_failure["message"], level="warn")
                                    result = self._one_test(run, cfg, model, size, rep, reps, detail, offload,
                                                            needed, vram_loaded, cpt, mtp, concurrency)
                                if prime:
                                    result["representative_warmup"] = warmup_failure["status"] if warmup_failure else "completed"
                                result.update(per_request_context_length=per_request, requested_total_context=needed,
                                              load_parallel_capacity=parallel, context_policy=cfg["context_policy"],
                                              load_reused=reused)
                                cpt = result.pop("_cpt", cpt)
                                result["chars_per_token_after"] = cpt
                                if external and result.get("status") == "failed" and result.get("fail_kind") == FAIL_ERROR:
                                    unavailable = self._settle_endpoint(model, cfg, result)
                                self._record(run, result, done)
                                if result.get("recovery_error"):
                                    raise RecoveryError(result["recovery_error"])
                                if result.get("status") == "cancelled":
                                    break
                                if unavailable:
                                    for later in pending:
                                        if later <= rep:
                                            continue
                                        done += 1
                                        self._record(run, dict(tag, repeat=later, status="skipped", fail_kind=FAIL_SKIPPED,
                                                              message=unavailable), done)
                                    break
                                if result.get("fail_kind") == FAIL_TIMEOUT:
                                    loaded = None  # timeout recovery unloaded the model
                                elif result.get("status") == "failed" and result.get("fail_kind") == FAIL_ERROR:
                                    # A broken stream can indicate a failed engine. Do not reuse
                                    # its load or let a provider silently reload default settings.
                                    # An external endpoint has nothing to unload: it was checked above.
                                    if not external and not self.cli.unload_confirmed(model):
                                        raise RecoveryError("Could not verify model unload after a request error.")
                                    loaded = None
                                if result.get("status") != "ok" and (result.get("fail_kind") in (FAIL_LOAD, FAIL_CONTEXT, FAIL_UNSUPPORTED)
                                        or cfg.get("skip_after_timeout") and result.get("fail_kind") == FAIL_TIMEOUT):
                                    mode_failed = result.get("fail_kind")
                                    for later in pending:
                                        if later <= rep:
                                            continue
                                        done += 1
                                        self._record(run, dict(tag, repeat=later, status="skipped", fail_kind=FAIL_SKIPPED,
                                                              message="Skipped after an earlier repeat failed."), done)
                                    break
                            if not fixed:
                                self.cli.unload_all()
                                loaded = None
                    self.cli.unload_all()

            run["status"] = "cancelled" if self.cancel_event.is_set() else "completed"
            run["finished_at"] = _now_iso()
            self._finish_session(run)
            store.save(run)
            self.log("Run %s: %s" % (run["id"], run["status"]),
                     level="warn" if run["status"] == "cancelled" else "ok")
            self.emit("done", run_id=run["id"], status=run["status"])
        except Exception as exc:                     # noqa: BLE001 - surfaced to the UI
            run["status"] = "error"
            run["error"] = str(exc)
            run["finished_at"] = _now_iso()
            self._finish_session(run)
            store.save(run)
            self.log("Run failed: %s" % exc, level="error")
            self.emit("done", run_id=run["id"], status="error", error=str(exc))
        finally:
            self.live["phase"] = "idle"
            try:
                self.cli.unload_all()
            except Exception:                        # noqa: BLE001
                pass
            sampler.stop()
            if hasattr(sampler, "history") and hasattr(sampler, "summary"):
                history, summary = sampler.history(), sampler.summary()
                if isinstance(history, dict) and isinstance(summary, dict):
                    run["telemetry"] = {"history": history, "summary": summary}
                    store.save(run)

    def _model_max_context(self, model):
        if getattr(self, "_runtime_config", {}).get("provider") == "openai":
            return None
        try:
            catalog = lmstudio.list_models()
            self._model_catalog = {m["id"]: m for m in catalog}
            for m in catalog:
                if m.get("id") == model:
                    return m.get("max_context_length")
        except Exception:                            # noqa: BLE001
            pass
        return None

    def _load_with_fallback(self, model, needed, cfg, mtp=False, concurrency=1):
        """Try the configured placement, then progressively more CPU offload.

        Recording *which* placement worked is half the point: "ran, but only with
        half the layers on the CPU" is a different answer from "ran on the GPU".
        """
        if cfg.get("provider") == "openai":
            return True, {"identifier": model, "context_length": None, "load_s": None,
                          "externally_managed": True}, "externally_managed"
        attempts = [cfg["gpu_offload"]]
        if cfg["fallback_on_failure"]:
            attempts += [a for a in FALLBACK_LADDER if a != cfg["gpu_offload"]]
        last = {}
        for attempt in attempts:
            if self.cancel_event.is_set():
                return False, {"error": "cancelled"}, attempt
            self.live.update({"phase": "loading", "model": model, "mtp": mtp,
                              "offload": attempt, "context": needed})
            self.emit("phase", phase="loading", model=model, offload=attempt,
                      context=needed, mtp=mtp)
            self.log("Loading %s at ctx=%s (offload=%s, mtp=%s)"
                     % (model, format(needed, ","), attempt, "on" if mtp else "off"))
            ok, detail = self.cli.load(model, needed, gpu=attempt, parallel=concurrency,
                                       timeout=cfg["load_timeout_s"], mtp=mtp)
            if ok:
                return True, detail, attempt
            last = detail
            if detail.get("mtp_unsupported"):
                # no amount of CPU offload will add an MTP head to the file
                self.log("%s has no MTP head - skipping its MTP pass" % model, level="warn")
                return False, detail, attempt
            self.log("Load failed at offload=%s: %s"
                     % (attempt, (detail.get("error") or "")[:200]), level="warn")
        return False, last, attempts[-1]

    def _warmup_case(self, model, cfg, size, cpt, concurrency):
        """Prime the first workload shape with a fresh prompt outside the measured request."""
        self.live.update(phase="warmup", size=size, concurrency=concurrency)
        self.emit("phase", phase="warmup", model=model, size=size, concurrency=concurrency)
        prompt, meta = corpus.build_prompt(size, chars_per_token=cpt)
        return self._concurrent_test({"nonce": meta["nonce"]}, dict(cfg, max_tokens=8),
                                     model, prompt, concurrency, None, warmup=True)

    def _warmup(self, model, cfg):
        """Send a small request after loading the engine."""
        self.live["phase"] = "warmup"
        self.emit("phase", phase="warmup", model=model)
        try:
            self._measure_completion(
                cfg, model, WARMUP_PROMPT, 8,
                timeout=min(300, cfg["per_test_timeout_s"]),
                cancel=self.cancel_event,
                disable_thinking=cfg["disable_thinking"])
        except Exception as exc:                     # noqa: BLE001 - warmup is best effort
            if cfg.get("provider") == "openai" and _classify(str(exc)) == FAIL_TIMEOUT:
                raise RecoveryError("External warmup timed out; check the inference server before starting again.") from None
            if not isinstance(exc, lmstudio.Cancelled) and not self.cancel_event.is_set():
                self.log("Warmup request failed for %s: %s" % (model, str(exc)[:200]), level="warn")

    def _check_endpoint(self, model, cfg):
        """Find out what a failed external request means for the rest of the benchmark.

        Nothing can be unloaded or restarted on an endpoint this program does not
        manage, so the only evidence is whether it still answers. Returns
        (verdict, reason, HTTP status): "ok" when the model answers a short
        request, "model" when the endpoint is up but cannot serve this model, and
        another verdict when continuing would only record failures that the
        remaining tests did not earn.
        """
        self.live["phase"] = "checking endpoint"
        self.emit("phase", phase="checking endpoint", model=model)
        deadline = time.monotonic() + ENDPOINT_GRACE_S
        fine = ("ok", None, None)
        gone = ("endpoint", "The endpoint stopped responding and did not return within %d seconds. "
                            "Restart the inference server, %s" % (ENDPOINT_GRACE_S, CONTINUE_HINT), None)
        announced = False
        while not endpoints.reachable(cfg):
            if self.cancel_event.is_set():
                return fine
            if time.monotonic() >= deadline:
                return gone
            if not announced:
                self.log("The endpoint is not responding - waiting up to %d s for it to return"
                         % ENDPOINT_GRACE_S, level="warn")
                announced = True
            self.cancel_event.wait(ENDPOINT_RETRY_S)
        try:
            self._measure_completion(cfg, model, WARMUP_PROMPT, 8,
                                     timeout=min(300, cfg["per_test_timeout_s"]),
                                     cancel=self.cancel_event, disable_thinking=cfg["disable_thinking"])
            return fine
        except lmstudio.Cancelled:
            return fine
        except Exception as exc:                     # noqa: BLE001 - every outcome is a verdict
            message, status = str(exc), getattr(exc, "status", None)
            if self.cancel_event.is_set():
                return fine
            if _classify(message) == FAIL_TIMEOUT:
                return "unknown", ("The endpoint did not answer a short check after a failed test, so its state is "
                                   "unknown. Check the inference server, %s" % CONTINUE_HINT), status
            if isinstance(exc, lmstudio.Unreachable):
                return gone
            if status == 401:
                return "credentials", ("The endpoint rejected the API key (HTTP 401). Reconnect with a valid key, %s"
                                       % CONTINUE_HINT), status
            return "model", message, status

    def _settle_endpoint(self, model, cfg, result):
        """Classify a failed external test. Returns why to skip the model, or None."""
        verdict, reason, status = self._check_endpoint(model, cfg)
        if verdict == "ok":
            return None
        if verdict == "model":
            result.update(fail_kind=FAIL_UNAVAILABLE,
                          endpoint_check={"verdict": "model_unavailable", "http_status": status})
            self.log("The endpoint cannot serve %s (%s) - skipping its remaining tests"
                     % (model, reason[:200]), level="warn")
            return "Skipped: the endpoint could not serve this model."
        if verdict == "endpoint":
            result["fail_kind"] = FAIL_ENDPOINT
        result.update(recovery_error=reason, endpoint_check={"verdict": verdict, "http_status": status})
        return None

    def _recover_requests(self, model, threads, responses):
        """Do not start another case until both model and HTTP workers stopped."""
        for response in responses:
            threading.Thread(target=response.close, daemon=True).start()
        if isinstance(self.cli, endpoints.ExternalControl):
            raise RecoveryError("External endpoint request timed out. Server-side cancellation cannot be verified; benchmark stopped. Check the inference server before starting again.")
        if not self.cli.unload_confirmed(model):
            raise RecoveryError("Could not confirm model unload after timeout; stop and recover LM Studio manually.")
        deadline = time.perf_counter() + 10
        for thread in threads:
            thread.join(timeout=max(0, deadline - time.perf_counter()))
        if any(thread.is_alive() for thread in threads):
            raise RecoveryError("Request workers did not stop after model unload; recover LM Studio manually.")

    def _one_test(self, run, cfg, model, size, rep, reps, load_detail, offload,
                  needed, vram_loaded, cpt, mtp=False, concurrency=1):
        prompt, meta = corpus.build_prompt(size, chars_per_token=cpt)
        label = "%s @ %s%s" % (model, format(size, ","), " +MTP" if mtp else "")
        self.live.update({"phase": "prefill", "model": model, "size": size,
                          "rep": rep + 1, "reps": reps, "ttft_s": None,
                          "output_chunks": 0, "decode_chunks_per_s_live": None,
                          "offload": offload, "mtp": mtp})
        self.emit("phase", phase="prefill", model=model, size=size,
                  rep=rep + 1, reps=reps, mtp=mtp)
        self.log("Testing %s (rep %d/%d, %s chars)"
                 % (label, rep + 1, reps, format(len(prompt), ",")))

        base = {
            "model": model,
            "target_tokens": size,
            "mtp": mtp,
            "concurrency": concurrency,
            "repeat": rep,
            "requested_context": needed,
            "context_length": load_detail.get("context_length") or needed,
            "gpu_offload": offload,
            "quantization": load_detail.get("quantization"),
            "quantization_source": load_detail.get("quantization_source"),
            "quantization_method": load_detail.get("quantization_method"),
            "quantization_method_source": load_detail.get("quantization_method_source") if load_detail.get("quantization_method") else None,
            "architecture": load_detail.get("architecture"),
            "params": load_detail.get("params"),
            "load_s": load_detail.get("load_s"),
            "prompt_chars": len(prompt),
            "corpus_wraps": meta["corpus_wraps"],
            "nonce": meta["nonce"],
            "max_tokens": cfg["max_tokens"],
            "reasoning_disabled": bool(cfg["disable_thinking"]),
            "timestamp": _now_iso(),
            "_cpt": cpt,
        }

        budget, reason = request_deadline(run, cfg, model, size, concurrency)
        base.update(timeout_budget_s=budget, timeout_reason=reason)
        self.live.update(timeout_budget_s=budget, timeout_started_at=time.time(), timeout_reason=reason)

        if concurrency > 1:
            return self._concurrent_test(base, cfg, model, prompt, concurrency, vram_loaded, budget)

        progress = {"last": None}
        def on_first(ttft):
            progress["last"] = time.perf_counter()
            self.live.update({"phase": "decode", "ttft_s": ttft})
            self.emit("phase", phase="decode", model=model, size=size, ttft_s=ttft)

        def on_progress(count, elapsed):
            progress["last"] = time.perf_counter()
            self.live.update({"output_chunks": count,
                              "decode_chunks_per_s_live": ((count - 1) / elapsed) if elapsed > 0 else None})

        def keep_response(resp):
            with self._responses_lock:
                self._responses.add(resp)

        try:
            result = {}
            def worker():
                try:
                    result["value"] = self._measure_completion(
                        cfg, model, prompt, cfg["max_tokens"], timeout=budget,
                        on_first_token=on_first, on_progress=on_progress,
                        cancel=self.cancel_event, disable_thinking=cfg["disable_thinking"],
                        on_response=keep_response)
                except Exception as exc:
                    result["error"] = exc
            thread = threading.Thread(target=worker, daemon=True)
            self._start_request_worker(thread)
            started = time.perf_counter()
            # A long concurrent prefill can pause another stream's decode.
            # Do not introduce a hidden deadline shorter than the whole case.
            stall = budget
            while (thread.is_alive() and not self.cancel_event.is_set() and
                   time.perf_counter() - started < budget and
                   (progress["last"] is None or time.perf_counter() - progress["last"] < stall)):
                thread.join(timeout=0.1)
            if thread.is_alive():
                deadline_reason = "decode inactivity" if progress["last"] is not None and time.perf_counter() - progress["last"] >= stall else "configured deadline"
                with self._responses_lock:
                    responses = list(self._responses)
                try:
                    self._recover_requests(model, [thread], responses)
                except RecoveryError as exc:
                    base.update(status="failed", fail_kind=FAIL_TIMEOUT,
                                message="Request timed out; recovery could not be verified.",
                                timeout_elapsed_s=time.perf_counter() - started,
                                timeout_trigger=deadline_reason, recovery_error=str(exc))
                    return base
                if self.cancel_event.is_set():
                    raise lmstudio.Cancelled()
                base.update(status="failed", fail_kind=FAIL_TIMEOUT,
                            message="Request exceeded %s; model unloaded before continuing." % deadline_reason,
                            timeout_elapsed_s=time.perf_counter() - started, timeout_trigger=deadline_reason)
                return base
            if "error" in result:
                if _classify(str(result["error"])) == FAIL_TIMEOUT:
                    try:
                        self._recover_requests(model, [thread], [])
                    except RecoveryError as exc:
                        base.update(status="failed", fail_kind=FAIL_TIMEOUT,
                                    message="Request timed out; recovery could not be verified.",
                                    timeout_elapsed_s=time.perf_counter() - started,
                                    timeout_trigger="socket timeout", recovery_error=str(exc))
                        return base
                raise result["error"]
            m = result["value"]
        except lmstudio.Cancelled:
            base.update({"status": "cancelled", "fail_kind": "cancelled",
                         "message": "Cancelled by the user."})
            return base
        except RecoveryError:
            raise
        except Exception as exc:                     # noqa: BLE001
            message = str(exc)
            if self.cancel_event.is_set():
                # closing the response to abort a blocked read surfaces as an
                # I/O error rather than Cancelled
                base.update({"status": "cancelled", "fail_kind": "cancelled",
                             "message": "Cancelled by the user."})
                return base
            base.update({"status": "failed", "fail_kind": _classify(message),
                         "message": message[:800]})
            self.log("%s failed: %s" % (label, message[:300]), level="error")
            return base
        finally:
            with self._responses_lock:
                self._responses.clear()

        prefill = self.sampler.window(m["t_start"], m["t_first_token"])
        # Energy and throughput must cover the same observed output interval.
        decode_end = m.get("t_last_output")
        if decode_end is None and m.get("decode_s") is not None:
            decode_end = m["t_first_token"] + m["decode_s"]
        decode = (self.sampler.window(m["t_first_token"], decode_end)
                  if decode_end is not None else {"available": False})
        whole_case = self.sampler.window(m["t_start"], m["t_end"])
        cpt_new = corpus.refine_chars_per_token(len(prompt), m["prompt_tokens"], cpt)

        prompt_tokens = m["prompt_tokens"] or 0
        completion_tokens = m.get("decode_token_count", m["completion_tokens"]) or 0
        prefill_j = prefill.get("gpu_energy_j")
        decode_j = decode.get("gpu_energy_j")
        prefill_sys_j = prefill.get("system_energy_j_est")
        decode_sys_j = decode.get("system_energy_j_est")

        base.update({
            "status": "ok",
            "_cpt": cpt_new,
            "prompt_tokens": m["prompt_tokens"],
            "completion_tokens": m["completion_tokens"],
            "completion_tokens_estimated": m.get("completion_tokens_estimated", False),
            "cached_prompt_tokens": m.get("cached_prompt_tokens"),
            "metric_sources": m.get("metric_sources"),
            "reported_timings": m.get("reported_timings"),
            "timing_scope": m.get("timing_scope"),
            "phase_protocol": (m.get("timing_scope") or {}).get("phase_protocol"),
            "decode_token_count": m.get("decode_token_count"),
            "reasoning_tokens": m["reasoning_tokens"],
            "target_error_pct": (100.0 * (prompt_tokens - size) / size) if size and m["prompt_tokens"] is not None else None,
            "ttft_s": m["ttft_s"],
            "decode_s": m["decode_s"],
            "wall_s": m["wall_s"],
            "response_tail_s": m.get("response_tail_s"),
            "prefill_tps": m["prefill_tps"],
            "decode_tps": m["decode_tps"],
            "group_power": whole_case,
            "finish_reason": m["finish_reason"],
            "sample_text": m["sample_text"],
            "vram_after_load_mb": vram_loaded,
            "vram_peak_mb": max([v for v in (prefill.get("vram_mb_max"),
                                             decode.get("vram_mb_max"), vram_loaded)
                                 if v is not None] or [None]) if any(
                v is not None for v in (prefill.get("vram_mb_max"),
                                        decode.get("vram_mb_max"), vram_loaded)) else None,
            "power": {
                "scope": prefill.get('scope'),
                "gpu_indices": prefill.get('gpu_indices'),
                "prefill_gpu_power_complete": prefill.get('gpu_power_complete'),
                "decode_gpu_power_complete": decode.get('gpu_power_complete'),
                "available": bool(prefill.get("available") or decode.get("available")),
                "low_confidence": bool(prefill.get("low_confidence") or decode.get("low_confidence")),
                # which tool produced these watts: nvidia-smi reports board power
                # for the card alone, powermetrics reports SoC rails. Recorded so
                # a cross-platform comparison can say what it is comparing.
                "source": prefill.get("source") or decode.get("source"),
                "prefill_cpu_w": prefill.get("cpu_w_avg"),
                "decode_cpu_w": decode.get("cpu_w_avg"),
                "prefill_gpu_w": prefill.get("gpu_w_avg"),
                "prefill_gpu_w_max": prefill.get("gpu_w_max"),
                "decode_gpu_w": decode.get("gpu_w_avg"),
                "decode_gpu_w_max": decode.get("gpu_w_max"),
                "prefill_system_w_est": prefill.get("system_w_est"),
                "decode_system_w_est": decode.get("system_w_est"),
                "prefill_energy_j": prefill_j,
                "decode_energy_j": decode_j,
                "prefill_system_energy_j_est": prefill_sys_j,
                "decode_system_energy_j_est": decode_sys_j,
                "j_per_1k_prefill": (prefill_j / prompt_tokens * 1000.0)
                                    if (prefill_j is not None and prompt_tokens) else None,
                "j_per_1k_prefill_system_est": (prefill_sys_j / prompt_tokens * 1000.0)
                                               if (prefill_sys_j is not None and prompt_tokens) else None,
                "j_per_token_decode": (decode_j / completion_tokens)
                                      if (decode_j is not None and completion_tokens) else None,
                "j_per_token_decode_system_est": (decode_sys_j / completion_tokens)
                                                 if (decode_sys_j is not None and completion_tokens) else None,
                "prefill_gpu_util": prefill.get("gpu_util_avg"),
                "decode_gpu_util": decode.get("gpu_util_avg"),
                "prefill_cpu_util": prefill.get("cpu_util_avg"),
                "decode_cpu_util": decode.get("cpu_util_avg"),
                "temp_c_max": max([t for t in (prefill.get("temp_c_max"),
                                               decode.get("temp_c_max"))
                                   if t is not None] or [None]) if any(
                    t is not None for t in (prefill.get("temp_c_max"),
                                            decode.get("temp_c_max"))) else None,
                "clock_mhz_avg": decode.get("clock_mhz_avg"),
                "samples": (prefill.get("samples", 0) or 0) + (decode.get("samples", 0) or 0),
                "decode_energy_token_scope": "same timed token scope as decode_token_count; unavailable when hidden reasoning count is unknown",
            },
        })
        if prefill.get('gpus') or decode.get('gpus'):
            phases = {card['index']: {'index':card['index'],'name':card['name'],'prefill':card}
                      for card in prefill.get('gpus', [])}
            for card in decode.get('gpus', []):
                phases.setdefault(card['index'], {'index':card['index'],'name':card['name']})['decode'] = card
            for card in phases.values():
                first, last = card.get('prefill',{}), card.get('decode',{})
                card['j_per_1k_prefill'] = first['gpu_energy_j']/prompt_tokens*1000 if first.get('gpu_energy_j') is not None and prompt_tokens else None
                card['j_per_token_decode'] = last['gpu_energy_j']/completion_tokens if last.get('gpu_energy_j') is not None and completion_tokens else None
                card['vram_peak_mb'] = max([phase['vram_mb_max'] for phase in (first,last) if phase.get('vram_mb_max') is not None] or [None])
            base['power']['gpus'] = list(phases.values())
        self.log("%s  prefill %s tk/s  decode %s tk/s  %s"
                 % (label,
                    "%.0f" % m["prefill_tps"] if m["prefill_tps"] else "n/a",
                    "%.1f" % m["decode_tps"] if m["decode_tps"] else "n/a",
                    "%.0f W GPU" % prefill["gpu_w_avg"] if prefill.get("gpu_w_avg") else ""),
                 level="ok")
        return base

    def _concurrent_test(self, base, cfg, model, prompt, concurrency, vram_loaded, budget=None, warmup=False):
        """Run a group of streams together; group power covers the entire window."""
        base["concurrency"] = concurrency
        from . import PHASE_PROTOCOL
        base["phase_protocol"] = PHASE_PROTOCOL
        results = [None] * concurrency
        # A unique leading nonce prevents prefix cache reuse between requests.
        prompts = []
        for _ in range(concurrency):
            nonce = uuid.uuid4().hex[:12]
            prompts.append((prompt.replace("Benchmark request " + base["nonce"],
                                           "Benchmark request " + nonce, 1), nonce))
        gate = threading.Event()
        group_cancel = threading.Event()
        class CancelView:
            def is_set(inner):
                return self.cancel_event.is_set() or group_cancel.is_set()
        cancel = CancelView()
        response_lock = threading.Lock()
        responses = set()
        progress = [None] * concurrency
        finished = [None] * concurrency
        def worker(index):
            def register(resp):
                with response_lock:
                    responses.add(resp)
                with self._responses_lock:
                    self._responses.add(resp)
                if cancel.is_set():
                    resp.close()
            gate.wait()
            request_start = time.perf_counter()
            try:
                if cancel.is_set():
                    raise lmstudio.Cancelled()
                m = self._measure_completion(
                    cfg, model, prompts[index][0], cfg["max_tokens"], timeout=budget or cfg["per_test_timeout_s"],
                    cancel=cancel, disable_thinking=cfg["disable_thinking"],
                    on_first_token=lambda _: progress.__setitem__(index, time.perf_counter()),
                    on_progress=lambda *_: progress.__setitem__(index, time.perf_counter()),
                    on_response=register)
                results[index] = {"status": "ok", "nonce": prompts[index][1], **{k: v for k, v in m.items()
                                  if not k.startswith("t_")}}
            except Exception as exc:
                message = str(exc)
                results[index] = {"nonce": prompts[index][1], "status": "cancelled" if self.cancel_event.is_set() else "failed",
                                  "fail_kind": "cancelled" if self.cancel_event.is_set() else FAIL_TIMEOUT if group_cancel.is_set() else _classify(message),
                                  "message": "Cancelled by the user." if self.cancel_event.is_set() else
                                             "Request stopped during group deadline recovery." if group_cancel.is_set() else message[:800]}
            finally:
                finished[index] = time.perf_counter()
                if results[index] is not None:
                    results[index]["start_offset_s"] = max(0.0, (m.get("t_start", request_start) if results[index]["status"] == "ok" else request_start) - start)
        threads = [threading.Thread(target=worker, args=(i,), daemon=True)
                   for i in range(concurrency)]
        for thread in threads:
            self._start_request_worker(thread)
        start = time.perf_counter()
        gate.set()
        deadline = start + float(budget or cfg["per_test_timeout_s"])
        stalled = False
        while any(t.is_alive() for t in threads):
            stalled = any(t.is_alive() and progress[i] is not None and
                          time.perf_counter() - progress[i] >= float(budget or cfg["per_test_timeout_s"])
                          for i, t in enumerate(threads))
            if self.cancel_event.is_set() or time.perf_counter() >= deadline or stalled:
                group_cancel.set()
                with response_lock:
                    active = list(responses)
                # Closing a response may block on an in-flight socket read.
                for resp in active:
                    threading.Thread(target=resp.close, daemon=True).start()
                break
            for thread in threads:
                thread.join(timeout=min(0.02, max(0, deadline - time.perf_counter())))
        end = time.perf_counter()
        with self._responses_lock:
            self._responses.difference_update(responses)
        timed_out = not self.cancel_event.is_set() and (any(t.is_alive() for t in threads) or
                    any(r and r.get("fail_kind") == FAIL_TIMEOUT for r in results))
        recovery_error = None
        if any(t.is_alive() for t in threads) or timed_out:
            try:
                self._recover_requests(model, threads, list(responses))
            except RecoveryError as exc:
                recovery_error = str(exc)
        end = max((t for t in finished if t is not None), default=end) if not any(t.is_alive() for t in threads) else time.perf_counter()
        snapshot = [r if r is not None else {
            "nonce": prompts[i][1], "status": "cancelled" if self.cancel_event.is_set() else "failed",
            "fail_kind": "cancelled" if self.cancel_event.is_set() else FAIL_TIMEOUT,
            "message": "Cancelled by the user." if self.cancel_event.is_set() else "Group timed out."}
            for i, r in enumerate(results)]
        successes = [r for r in snapshot if r["status"] == "ok"]
        if warmup:
            if len(successes) == concurrency and not self.cancel_event.is_set():
                return None
            failure = next((r for r in snapshot if r["status"] != "ok"), {})
            return {"status": "cancelled" if self.cancel_event.is_set() else "failed",
                    "fail_kind": FAIL_TIMEOUT if timed_out else failure.get("fail_kind", FAIL_ERROR),
                    "message": "Warm-up: " + failure.get("message", "Requests were cancelled."),
                    "recovery_error": recovery_error}
        from .collective_metrics import _sum_int
        completion_total = _sum_int(r.get("completion_tokens") for r in successes)
        window = self.sampler.window(start, end)
        wall = end - start
        base.update({"status": "cancelled" if self.cancel_event.is_set() else
                     ("ok" if len(successes) == concurrency else "failed"),
                     "requests": snapshot, "completed_requests": len(successes),
                     "wall_s": wall, "aggregate_completion_tokens": completion_total,
                     "aggregate_completion_tokens_estimated": any(r.get("completion_tokens_estimated") for r in successes) if completion_total is not None else None,
                     "vram_after_load_mb": vram_loaded,
                     "vram_peak_mb": max([v for v in (window.get('vram_mb_max'),vram_loaded) if v is not None] or [None]),
                     "group_power": window})
        if recovery_error:
            base["recovery_error"] = recovery_error
        from .collective_metrics import enrich_result_row
        enrich_result_row(base, partial=True)
        if base["status"] != "ok":
            failure = next((r for r in snapshot if r["status"] != "ok"), {})
            base.update({"fail_kind": FAIL_TIMEOUT if timed_out else failure.get("fail_kind", FAIL_ERROR),
                         "message": failure.get("message", "One or more requests failed.")})
            if timed_out:
                recovery_note = ("server-side cancellation could not be verified; benchmark stopped"
                                 if cfg.get("provider") == "openai" else
                                 "managed model unload and request-worker exit could not be verified; benchmark stopped"
                                 if recovery_error else "managed model unloaded and request-workers exited")
                base.update(timeout_trigger="decode inactivity" if stalled else "configured deadline",
                            timeout_elapsed_s=wall,
                            message="Group exceeded %s; %s." %
                                    ("decode inactivity limit" if stalled else "configured per-test timeout", recovery_note))
        return base

    def _record(self, run, result, done):
        # A scheduling case can have different managed MTP/placement from the
        # overall form. Preserve the effective per-case configuration key.
        from .identity import build_model_configuration
        from .model_metadata import quantization_metadata
        cfg = getattr(self, "_runtime_config", run.get("config", {}))
        catalog = (getattr(self, "_endpoint_model_catalog", {}) if cfg.get("provider") == "openai"
                   else getattr(self, "_model_catalog", {})).get(result.get("model"), {})
        metadata = dict(catalog)
        metadata.update({k: v for k, v in result.items() if v is not None and k in
                         ("quantization", "quantization_source", "quantization_method", "quantization_method_source")})
        metadata["id"] = result.get("model")
        result.update(quantization_metadata(metadata))
        case_cfg = dict(cfg)
        if cfg.get("provider") != "openai" and type(result.get("mtp")) is bool:
            case_cfg["requested_mtp"] = "on" if result["mtp"] else "off"
        effective = {"quantization": result.get("quantization"),
                     "quantization_source": result.get("quantization_source"),
                     "quantization_method": result.get("quantization_method"),
                     "quantization_method_source": result.get("quantization_method_source"),
                     "mtp": result.get("mtp_verified"),
                     "reasoning_disabled": result.get("reasoning_disabled") if cfg.get("provider") != "openai" else None}
        result["model_configuration"] = build_model_configuration(case_cfg, model=result.get("model"),
                                                                    effective=effective, require_endpoint=False)
        result["configuration_id"] = result["model_configuration"]["configuration_id"]
        configurations = {row["configuration_id"]: row["model_configuration"] for row in run["results"]
                          if row.get("model_configuration") and row.get("configuration_id")}
        configurations[result["configuration_id"]] = result["model_configuration"]
        run["model_configurations"] = list(configurations.values())
        if self.sampler and hasattr(self.sampler, "summary"):
            summary = self.sampler.summary()
            if isinstance(summary, dict): run["telemetry"] = {"summary": summary}
        if cfg.get("provider") == "openai":
            result.update(mtp=None, mtp_source="unknown; externally managed", context_length=None,
                          context_control="external", reasoning_disabled=None,
                          reasoning_control="effective setting unknown; explicit standard effort request only" if cfg.get("endpoint_reasoning_effort") is not None else "unknown; no reasoning control parameter sent",
                          load_parallel_capacity=None, context_budget_source="client planning estimate; not a verified server allocation")
        if run.get("active_session_id"):
            result["session_id"] = run["active_session_id"]
        run["results"].append(result)
        store.save(run)
        self.live["done"] = done
        self.emit("result", result=result, done=done,
                  total=self.live.get("total"), run_id=run["id"])

    def _measure_completion(self, cfg, *args, **kwargs):
        if "temperature" in cfg: kwargs["temperature"] = cfg["temperature"]
        if "token_limit_field" in cfg: kwargs["token_limit_field"] = cfg["token_limit_field"]
        if cfg.get("endpoint_reasoning_effort") is not None:
            kwargs["reasoning_effort"] = cfg["endpoint_reasoning_effort"]
        if cfg.get("provider") != "openai":
            return lmstudio.measure_completion(*args, **kwargs)
        kwargs.update(base=cfg["endpoint_base_url"], api_base=True,
                      api_key=endpoints.api_key(cfg), provider_name="external endpoint",
                      disable_thinking=False, reasoning_effort=cfg.get("endpoint_reasoning_effort"))
        try:
            return lmstudio.measure_completion(*args, **kwargs)
        except lmstudio.Cancelled:
            raise
        except Exception as exc:
            # Keep what kind of failure this was; only the text needs redacting.
            message = endpoints.sanitize_error(exc, cfg)
            if isinstance(exc, lmstudio.Refused):
                raise lmstudio.Refused(message, exc.status) from None
            if isinstance(exc, lmstudio.Unreachable):
                raise lmstudio.Unreachable(message) from None
            raise RuntimeError(message) from None

    def _finish_session(self, run):
        for session in run.get("sessions", []):
            if session["id"] == run.get("active_session_id"):
                session.update(status=run["status"], finished_at=run.get("finished_at"))
                if run.get("error"):
                    session["error"] = run["error"]
        # A selected addition may finish while another session still has missing cases.
        requested = set()
        for session in run.get("sessions", []):
            cfg = session.get("config")
            if cfg:
                requested.update(planned_cases(dict(DEFAULT_CONFIG, **cfg)))
        if requested:
            present = completed_cases(run, dict(DEFAULT_CONFIG, **run["config"]))
            run["remaining_tests"] = len(requested - present)
            if run["status"] == "completed" and run["remaining_tests"]:
                run["status"] = "interrupted"
                run["interrupted_note"] = "The selected tests finished. Other requested tests remain unfinished; use Add tests to continue them."
