"""Local HTTP server: JSON API + the single-page UI.

Standard library only, so the launcher works on any Python 3.9+ install with no
pip step. Binds to localhost only.
"""
import json
import copy
import errno
import hashlib
import mimetypes
import os
import re
import socket
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from wattever import __version__, corpus, endpoints, hardware, lmstudio, platform_util, power, runner, store
else:
    from . import __version__, corpus, endpoints, hardware, lmstudio, platform_util, power, runner, store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(ROOT, "web")
from wattever.privacy import public_projection
from wattever.system_monitor import SystemMonitor
from wattever import keepawake, localnet

localnet.install()  # Local inference servers bypass system proxies; on Windows, localhost goes to 127.0.0.1.
STATIC_TYPES = {".js": "application/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/json",
                ".svg": "image/svg+xml", ".png": "image/png"}
DEFAULT_PORT = 8713

# The four models this was built for. Matching is loose because publishers
# rename and quantisation suffixes vary; a model still downloading simply will
# not appear in LM Studio's list yet, and the UI says so.
# Each entry lists patterns in order of preference, because publishers ship the
# same model at several quantisations under different ids and the difference
# decides whether it fits in VRAM at all: the 27B is 17.7 GB at Q4_K_M and
# 15.2 GB at IQ4_XS, which is the difference between fitting in 16 GB and not.
DEFAULT_MODEL_PATTERNS = [
    ("google/gemma-4-e4b", [r"gemma-?4.*e4b"]),
    ("qwen/qwen3.5-9b", [r"qwen3\.5-9b"]),
    ("qwen/qwen3.6-35b-a3b", [r"qwen3\.6-35b-a3b"]),
    ("unsloth/Qwen3.8-27B-GGUF (IQ4_XS)",
     [r"unsloth.*qwen3\.8.*27b", r"qwen3\.8.*27b"]),
]

BENCH = runner.BenchRunner()
CAP_BENCH = None
WORK_LOCK = threading.RLock()
CAP_SAMPLER = None


def _benchmark_sampler():
    """A running benchmark's own sampler. System reads it instead of starting a second sensor stream."""
    for sampler in (getattr(BENCH, "sampler", None), CAP_SAMPLER):
        if isinstance(sampler, power.PowerSampler) and sampler._thread is not None:
            return sampler
    return None


SYSTEM_MONITOR = SystemMonitor(borrow=_benchmark_sampler)


def telemetry_dir():
    """Local-only rolling System log; gitignored and never part of shared or published results."""
    return os.environ.get("GPU_BENCH_TELEMETRY_DIR") or os.path.join(os.path.dirname(store.RUNS_DIR), ".telemetry")


def build_id():
    """Identify the Python/UI build, including unreleased working-tree edits."""
    from pathlib import Path
    digest = hashlib.sha256()
    for folder in (Path(ROOT) / "wattever", Path(WEB_DIR)):
        for path in sorted(folder.iterdir()):
            if path.suffix in (".py", ".js", ".html", ".css"):
                digest.update(path.name.encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()[:20]


BUILD_ID = build_id()


def _cap_bench():
    global CAP_BENCH
    with WORK_LOCK:
        if CAP_BENCH is None:
            from . import capabilities, datasets
            datasets.register_bundled_suites()
            CAP_BENCH = capabilities.CapabilityRunner(on_run_start=_cap_telemetry_start,
                                                      on_run_finish=_cap_telemetry_finish)
    return CAP_BENCH


def _cap_telemetry_start(run, cfg):
    client = hardware.inventory()
    selected = next((g for g in client.get("gpus", []) if g.get("sensor_index") == cfg.get("gpu_index", 0)), None)
    metadata = {"hardware": client, "gpu": selected}
    runner._attach_transfer_profile(metadata, dict(cfg, hardware_probe_policy="defer"))
    run["hardware_probe"] = metadata["hardware_probe"]
    run["hardware_probe"]["reason"] = "Capability evaluations never launch RAM/storage/CUDA transfer microbenchmarks beside a loaded model."
    run["measurement_client"] = {"hardware": client, "scope": "load-generating benchmark client"}
    run["measurement_scope"] = {"inference_hardware_source": "user_reported_local" if cfg.get("endpoint_inference_local") else "unknown",
                                "inference_hardware_verified": False,
                                "power_boundary": "selected GPU and whole-client CPU/RAM; other workloads may contribute" if cfg.get("endpoint_inference_local") else "unavailable for remote/unverified inference"}
    if not cfg.get("endpoint_inference_local"):
        run["inference_hardware"] = None
        return None
    run["inference_hardware"] = client
    sampler = power.PowerSampler(interval_ms=cfg.get("power_interval_ms", 500),
                                 gpu_index=cfg.get("gpu_index", 0))
    sampler.start()
    global CAP_SAMPLER
    CAP_SAMPLER = sampler
    if hasattr(sampler, 'measurement_scope'):
        run['measurement_scope'].update(sampler.measurement_scope())
    return sampler


def _cap_telemetry_finish(run, sampler):
    global CAP_SAMPLER
    if sampler is not None:
        sampler.stop()
        if CAP_SAMPLER is sampler:
            CAP_SAMPLER = None
        run["telemetry"] = {"history": sampler.history(), "summary": sampler.summary()}


EVAL_QUEUE = None


def _eval_queue():
    global EVAL_QUEUE
    if EVAL_QUEUE is None:
        with WORK_LOCK:
            if EVAL_QUEUE is None:
                from . import evaluations
                EVAL_QUEUE = evaluations.EvaluationQueue(BENCH, _cap_bench)
    return EVAL_QUEUE


def _any_running():
    return BENCH.running or bool(CAP_BENCH and CAP_BENCH.running) or bool(EVAL_QUEUE and EVAL_QUEUE.running)


def _evaluation_sets():
    from . import evaluations
    queue = _eval_queue()
    sets = evaluations.list_sets()
    active = queue.active_ids()
    for item in sets:
        if evaluations.interrupted(item) and item["id"] not in active:
            item["status"] = "interrupted"  # The helper stopped mid-set or before a queued set; resume runs the unfinished steps.
    return sets


def _other_helper_running(current_port):
    """A preview must not interfere with an active default helper instance."""
    if current_port == DEFAULT_PORT: return False
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/status" % DEFAULT_PORT, timeout=2) as response:
            if not response.headers.get("Server", "").startswith(("Wattever/", "GpuBench/")): return False
            status = json.load(response)
        return bool(status.get("running") or status.get("capability_running") or status.get("evaluation_running"))
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _helper_activity(port, timeout=0.6):
    """What another Wattever helper on this computer is running, or None when it is idle or absent."""
    def get(path):
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=timeout) as response:
            if not response.headers.get("Server", "").startswith(("Wattever/", "GpuBench/")): raise ValueError("not a helper")
            return json.load(response)
    try:
        status = get("/api/status")
        if status.get("running"):
            models = ((status.get("run") or {}).get("config") or {}).get("models") or []
            return {"port": port, "kind": "speed", "model": public_projection(", ".join(map(str, models[:3])))}
        if status.get("capability_running"):
            cap = get("/api/capabilities/status")
            run, live = cap.get("run") or {}, cap.get("live") or {}
            model = ((run.get("model_configuration") or {}).get("model") or {}).get("value") or ""
            return {"port": port, "kind": "capability", "model": public_projection(str(model)), "suite_id": run.get("suite_id"),
                    "done": live.get("done"), "total": live.get("total")}
        if status.get("evaluation_running"):
            return {"port": port, "kind": "evaluation"}
    except (urllib.error.URLError, OSError, ValueError, AttributeError, TypeError):
        return None
    return None


def activity(current_port, span=20):
    """This helper's work and the work of other helpers on nearby ports, so a new run does not skew a running one."""
    from concurrent.futures import ThreadPoolExecutor
    ports = [port for port in range(DEFAULT_PORT, DEFAULT_PORT + span) if port != current_port]
    with ThreadPoolExecutor(max_workers=len(ports) or 1) as pool:
        others = [item for item in pool.map(_helper_activity, ports) if item]
    here = None
    if EVAL_QUEUE and EVAL_QUEUE.running: here = "evaluation"
    elif BENCH.running: here = "speed"
    elif CAP_BENCH and CAP_BENCH.running: here = "capability"
    return {"busy": bool(here or others), "here": here, "other_helpers": others}


def _mark_interrupted(run):
    """Relabel a run left stuck on "running" by a hard kill.

    The final status is stamped at the end of the benchmark loop, so closing the
    console window or pulling the power leaves the file saying "running" forever
    even though every completed test in it is intact. This is corrected for
    display only -- nothing is rewritten, so there is no chance of stamping over
    a run that some other server instance is genuinely still executing.
    """
    if not run or run.get("status") != "running":
        return run
    if BENCH.running and (BENCH.run or {}).get("id") == run.get("id"):
        # This one really is in progress. A name or description edited meanwhile
        # is held by the benchmark thread until its next write.
        return dict(run, **{key: BENCH.run[key] for key in ("label", "notes") if key in BENCH.run})
    run = dict(run)
    run["status"] = "interrupted"
    run["interrupted_note"] = ("The benchmark was stopped before it finished "
                               "(console closed, or the machine went down). "
                               "Every test listed below completed and is valid.")
    return run


def default_selection(models):
    """Return (selected ids, descriptions of defaults that are not installed yet)."""
    ids = [m["id"] for m in models if m.get("type") != "embeddings"]
    selected, missing = [], []
    for label, patterns in DEFAULT_MODEL_PATTERNS:
        hit = None
        for pattern in patterns:          # first pattern that matches anything wins
            hit = next((i for i in ids if re.search(pattern, i, re.I)), None)
            if hit:
                break
        if hit:
            selected.append(hit)
        else:
            missing.append(label)
    return selected, missing


class Handler(BaseHTTPRequestHandler):
    server_version = "Wattever/" + __version__
    protocol_version = "HTTP/1.1"

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

    # -- helpers -----------------------------------------------------------
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body)
        except OSError as exc:
            if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)) or exc.errno in (errno.EPIPE, errno.ECONNRESET, errno.ECONNABORTED) or getattr(exc, "winerror", None) in (10053, 10054):
                self.close_connection = True
                return False
            raise
        return True

    def _json(self, payload, code=200):
        self._send(code, json.dumps(payload, allow_nan=False, default=str))

    def _error(self, code, message):
        # A rejected request can still have an unread body. Closing avoids
        # interpreting it as the next request on an HTTP/1.1 connection.
        self.close_connection = True
        self._send(code, json.dumps({"error":message}), extra={"Connection":"close"})

    def _work_conflict(self):
        if _any_running(): return "A benchmark is already running."
        if _other_helper_running(self.server.server_port):
            return "The helper on port %d is benchmarking. Finish that run before starting another helper job." % DEFAULT_PORT
        return None

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Invalid Content-Length.") from None
        if length < 0 or length > 32 * 1024 * 1024:
            raise ValueError("Request body must be at most 32 MiB.")
        if not length:
            return {}
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(value, dict): raise ValueError("Expected a JSON object.")
            return value
        except (ValueError, OSError):
            raise ValueError("Request body must be valid JSON.") from None

    def _mutation_guard(self):
        """Permit CLI clients and this helper's own browser origin only.

        Endpoint credentials live in the helper process. An unrelated webpage
        must not be able to forward a typed or environment-named secret to its
        server.
        """
        host = urllib.parse.urlsplit("http://" + self.headers.get("Host", ""))
        try: port = host.port or 80
        except ValueError: return "Invalid local Host."
        if host.hostname not in ("localhost", "127.0.0.1", "::1") or port != self.server.server_port:
            return "This helper accepts loopback Host names only."
        origin = self.headers.get("Origin")
        if origin:
            parsed = urllib.parse.urlsplit(origin)
            try: origin_port = parsed.port or (443 if parsed.scheme == "https" else 80)
            except ValueError: return "Invalid request Origin."
            if parsed.scheme != "http" or parsed.hostname != host.hostname or origin_port != port:
                return "Cross-origin changes to the local helper are not allowed."
        if self.command == "POST" and self.headers.get("Content-Length", "0") != "0":
            if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                return "JSON requests require Content-Type: application/json."
        return None

    def _static(self, rel):
        rel = rel.lstrip("/\\") or "index.html"
        path = os.path.normpath(os.path.join(WEB_DIR, rel))
        # A prefix test alone would accept a sibling folder whose name starts with "web" (web_evil/x).
        if os.path.commonpath([WEB_DIR, path]) != WEB_DIR or not os.path.isfile(path):
            return self._error(404, "not found")
        # The Windows registry can map .js to text/plain; the web files' types are fixed here.
        ctype = STATIC_TYPES.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        with open(path, "rb") as fh:
            self._send(200, fh.read(), ctype)

    # -- routes ------------------------------------------------------------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if route in ("/", "/index.html"):
                return self._static("index.html")
            if route.startswith("/static/"):
                return self._static(route[len("/static/"):])
            if route == "/api/env":
                # connect=0: describe this computer and the saved form without contacting any
                # inference engine. The page asks this way; it connects only when told to.
                connect = (query.get("connect") or ["1"])[0].lower() not in ("0", "false", "no")
                return self._json(self.env_payload((query.get("provider") or [None])[0], connect=connect))
            if route == "/api/system":
                return self._json(SYSTEM_MONITOR.snapshot())
            if route == "/api/system/cpu-sensor":
                from .cpu_sensor_setup import SETUP
                return self._json(SETUP.status())
            if route == "/api/system/history":
                def number(name, default=None):
                    raw = (query.get(name) or [None])[0]
                    if raw in (None, ""): return default
                    value = float(raw)
                    if value != value or value in (float("inf"), float("-inf")): raise ValueError(name)
                    return value
                try:
                    start, end, limit = number("start"), number("end"), number("max_points", 900)
                except ValueError:
                    return self._error(400, "start, end and max_points must be numbers (Unix seconds for start and end).")
                if start is not None and end is not None and end < start:
                    return self._error(400, "end must not be earlier than start.")
                return self._json(SYSTEM_MONITOR.history(start, end, limit))
            if route == "/api/bench/extend-plan":
                return self._json(BENCH.extension_options((query.get("run_id") or [None])[0]))
            if route == "/api/version":
                return self._json({"application": "Wattever", "version": __version__, "build_id": BUILD_ID,
                                   "api_schema_version": 3,
                                   "features": {"atomic_expected_run_id_cancel": True,
                                                "external_requested_mtp_metadata": True,
                                                "capability_start_transfer_probes": False,
                                                "hardware_probe_policy": ["auto", "defer"]}})
            if route == "/api/capabilities/suites":
                from . import capabilities
                _cap_bench()
                return self._json({"suites": capabilities.list_suites(), "runner": {
                    "completion_policy": capabilities.COMPLETION_POLICY,
                    "defaults": {key: capabilities.DEFAULT_CONFIG[key] for key in ("max_tokens", "timeout_s")},
                    "limits": {"max_tokens": {"min": 1, "max": 131072},
                               "timeout_s": {"min": 0, "max": 86400}},
                }})
            if route == "/api/capabilities/status":
                return self._json(_cap_bench().status())
            if route == "/api/capabilities/events":
                events, cursor = _cap_bench().events_since(int((query.get("cursor") or ["0"])[0]))
                return self._json({"events": events, "cursor": cursor, "status": _cap_bench().status()})
            if route == "/api/capabilities/runs":
                return self._json({"runs": _cap_bench().list_runs()})
            if route == "/api/capabilities/overview":
                from . import capability_overview
                _cap_bench()  # Registers the bundled suites before summaries are read.
                return self._json(capability_overview.overview())
            if route.startswith("/api/capabilities/runs/"):
                run_id = urllib.parse.unquote(route[len("/api/capabilities/runs/"):])
                download = run_id.endswith("/download")
                run_id = run_id[:-len("/download")] if download else run_id
                run = _cap_bench().load(run_id)
                if run is None: return self._error(404, "No such capability run.")
                if download:
                    return self._send(200, json.dumps(_cap_bench().export(run_id), ensure_ascii=False, allow_nan=False),
                                      extra={"Content-Disposition": 'attachment; filename="%s.json"' % run_id})
                return self._json(run)
            if route == "/api/evaluations":
                from . import evaluations
                _cap_bench()  # Registers the bundled suites that profiles reference.
                return self._json({"profiles": evaluations.describe_profiles(), "sets": _evaluation_sets(),
                                   "status": _eval_queue().status()})
            if route == "/api/activity":
                return self._json(activity(self.server.server_port))
            if route == "/api/evaluations/status":
                return self._json(_eval_queue().status())
            if route.startswith("/api/evaluations/") and route.endswith("/export"):
                from . import evaluations
                set_id = urllib.parse.unquote(route[len("/api/evaluations/"):-len("/export")])
                include = [part for part in (query.get("include") or ["speed,capability"])[0].split(",") if part]
                bundle = evaluations.export(set_id, include)
                name = set_id + "-" + "-".join(include) + ".json"
                return self._send(200, json.dumps(bundle, ensure_ascii=False, allow_nan=False),
                                  extra={"Content-Disposition": 'attachment; filename="%s"' % name})
            if route == "/api/capabilities/export.json":
                ids = (query.get("ids") or [""])[0].split(",")
                runs = [_cap_bench().export(r["id"]) for r in _cap_bench().list_runs() if not ids[0] or r["id"] in ids]
                return self._json({"capability_runs": runs})
            if route == "/api/models":
                cfg = {k: v[0] for k, v in query.items()}
                if cfg.get("endpoint_api_key_env") or cfg.get("endpoint_api_key"):
                    # A credential in a URL would reach history and logs.
                    return self._error(400, "Use same-origin POST /api/endpoint/check for authenticated discovery.")
                if cfg.get("provider") == "openai":
                    cfg.pop("endpoint_inference_local", None)
                    return self._json(self.endpoint_payload(cfg))
                return self._json({"models": self.models_payload()})
            if route == "/api/status":
                return self._json(dict(BENCH.status(), capability_running=bool(CAP_BENCH and CAP_BENCH.running),
                                       evaluation_running=bool(EVAL_QUEUE and EVAL_QUEUE.running)))
            if route == "/api/events":
                cursor = int((query.get("cursor") or ["0"])[0])
                events, total = BENCH.events_since(cursor)
                return self._json({"events": events, "cursor": total,
                                   "status": BENCH.status()})
            if route == "/api/runs":
                from . import consolidation
                runs = [_mark_interrupted(r) for r in store.list_runs()]
                for run in runs:
                    if run.get("merge"):
                        run["merge"] = dict(run["merge"], undo=consolidation.undo_available(run))
                return self._json({"runs": runs})
            if route == "/api/bench/merge-suggestions":
                from . import consolidation
                return self._json({"suggestions": consolidation.suggestions()})
            if route.startswith("/api/runs/"):
                run_id = urllib.parse.unquote(route[len("/api/runs/"):])
                download = run_id.endswith("/download")
                if download:
                    run_id = run_id[:-len("/download")]
                run = store.load(run_id)
                if run and download:
                    return self._send(200, json.dumps(store.export_projection(run), indent=1, ensure_ascii=False,
                                                     allow_nan=False),
                                      extra={"Content-Disposition": 'attachment; filename="%s.json"' % run_id})
                return self._json(_mark_interrupted(run)) if run else self._error(404, "no such run")
            if route == "/api/export.csv":
                runs = public_projection(self._selected_runs(query))
                return self._send(200, store.to_csv(runs), "text/csv; charset=utf-8",
                                  {"Content-Disposition": "attachment; filename=gpu-bench.csv"})
            if route == "/api/export.json":
                runs = [store.export_projection(run) for run in self._selected_runs(query)]
                return self._send(200, json.dumps({"runs": runs}, indent=1, default=str),
                                  "application/json; charset=utf-8",
                                  {"Content-Disposition": "attachment; filename=gpu-bench.json"})
            if route == "/api/preview":
                target = int((query.get("tokens") or ["512"])[0])
                prompt, meta = corpus.build_prompt(target)
                return self._json({"meta": meta, "head": prompt[:1800],
                                   "tail": prompt[-700:]})
            return self._error(404, "not found")
        except (ValueError, RuntimeError) as exc:
            return self._error(400, str(exc))
        except Exception as exc:                     # noqa: BLE001
            return self._error(500, str(exc))

    def do_POST(self):
        route = urllib.parse.urlparse(self.path).path
        denied = self._mutation_guard()
        if denied:
            self.close_connection = True
            return self._error(403, denied)
        try:
            if route == "/api/system/cpu-sensor":
                # Optional and explicit: installs nothing until the user clicks and approves UAC.
                from .cpu_sensor_setup import SETUP
                return self._json(SETUP.start(self._body().get("action")))
            if route == "/api/hardware/gpu-setup":
                with WORK_LOCK:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before changing GPU placement.")
                    from . import gpu_setup
                    return self._json(gpu_setup.stage(self._body()))
            if route == "/api/bench/merge-plan":
                from . import consolidation
                body = self._body()
                return self._json(consolidation.merge_plan(body.get("run_ids"), body.get("assume_local")))
            if route == "/api/bench/consolidate":
                with WORK_LOCK, BENCH._start_lock:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before consolidating results.")
                    from . import consolidation
                    body = self._body()
                    merged = consolidation.consolidate(body.get("run_ids"), body.get("label"),
                                                       assume_local=body.get("assume_local"),
                                                       overlap=body.get("overlap", "error"))
                    self._forget(body["run_ids"], merged["id"])
                    summary = store.summarise(merged)
                    summary["merge"] = dict(summary["merge"], undo=consolidation.undo_available(summary))
                    return self._json(summary)
            if route == "/api/bench/merge-undo":
                with WORK_LOCK, BENCH._start_lock:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before undoing a merge.")
                    from . import consolidation
                    run_id = self._body().get("run_id")
                    restored = consolidation.undo_merge(run_id)
                    self._forget(restored["restored"], run_id)
                    return self._json(restored)
            if route == "/api/bench/link":
                with WORK_LOCK:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before linking results.")
                    body = self._body()
                    return self._json(store.link_runs(body.get("run_ids"), body.get("label", "Machine benchmark")))
            if route == "/api/hardware/memory":
                with WORK_LOCK:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before detecting memory topology.")
                    from . import memory_topology
                    body = self._body()
                    gpu_index = body.get("gpu_index", 0)
                    if type(gpu_index) is not int or not 0 <= gpu_index <= 255:
                        raise ValueError("GPU sensor index must be an integer in 0..255.")
                    target = store.load(body["run_id"]) if body.get("run_id") else None
                    if body.get("run_id") and target is None:
                        return self._error(404, "no such run")
                    current = {"hardware": hardware.inventory(), "gpu": power.gpu_info(gpu_index)}
                    topology = current["hardware"]["memory"]["channel_topology"]
                    if target:
                        memory_topology.backfill(copy.deepcopy(target), current, topology)
                        store.backup(target["id"])
                        memory_topology.backfill(target, current, topology)
                        store.save(target)
                    return self._json({"memory": current["hardware"]["memory"], "run_id": body.get("run_id")})
            if route == "/api/hardware/bandwidth":
                with WORK_LOCK:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before measuring transfers.")
                    from . import bandwidth
                    body = self._body()
                    folder = body.get("storage_probe_directory")
                    if folder not in (None, "") and (not isinstance(folder, str) or not os.path.isdir(folder)):
                        raise ValueError("Storage test folder must be an existing local directory.")
                    folders = body.get("storage_probe_directories")
                    endpoints.validate(dict(provider="lmstudio", storage_probe_directories=folders))
                    gpu_index = body.get("gpu_index", 0)
                    if type(gpu_index) is not int or not 0 <= gpu_index <= 255:
                        raise ValueError("GPU sensor index must be an integer in 0..255.")
                    target = store.load(body["run_id"]) if body.get("run_id") else None
                    if body.get("run_id") and target is None:
                        return self._error(404, "no such run")
                    current = {"config": {}, "corpus": {}, "gpu": power.gpu_info(gpu_index), "host": store.host_info()}
                    if target:
                        store.prepare_run(current)
                        # Validate before doing resource-consuming work or making a backup.
                        bandwidth.backfill(copy.deepcopy(target), current,
                                           {"captured_at": "validation"})
                    profile = bandwidth.measure(gpu_index, directory=folder or None,
                                                **({"directories": folders} if folders else {}))
                    if target:
                        store.backup(target["id"])
                        bandwidth.backfill(target, current, profile)
                        store.save(target)
                    coverage = bandwidth.storage_coverage(hardware.inventory(), profile)
                    return self._json({"transfer_bandwidth": profile, "transfer_coverage": coverage,
                                       "run_id": body.get("run_id")})
            if route == "/api/capabilities/start":
                with WORK_LOCK:
                    conflict = self._work_conflict()
                    if conflict: return self._error(409, conflict)
                    return self._json({"run_id": _cap_bench().start(self._body())})
            if route == "/api/evaluations/start":
                with WORK_LOCK:
                    conflict = self._work_conflict()
                    if conflict: return self._error(409, conflict)
                    queue = _eval_queue()
                    set_id = queue.start(self._body())
                    return self._json({"set_id": set_id, "set_ids": queue.status()["set_ids"]})
            if route in ("/api/evaluations/pause", "/api/evaluations/resume", "/api/evaluations/cancel"):
                queue = _eval_queue()
                batch_id = self._body().get("batch_id")
                action = route.rsplit("/", 1)[1]
                if (action != "cancel" or batch_id is not None) and (not isinstance(batch_id, str) or not batch_id):
                    return self._error(400, "A batch ID is required.")
                if not getattr(queue, action)(batch_id):
                    return self._error(409, "The batch is no longer in a state that accepts this action.")
                return self._json({"ok": True})
            if route == "/api/evaluations/group":
                from . import evaluations
                with WORK_LOCK:
                    active = {run_id for run_id in ((BENCH.run or {}).get("id") if BENCH.running else None,
                                                    (CAP_BENCH.run or {}).get("id") if CAP_BENCH and CAP_BENCH.running else None) if run_id}
                    return self._json(evaluations.group(self._body(), running_ids=active))
            if route == "/api/evaluations/import":
                from . import evaluations
                with WORK_LOCK:
                    if _any_running(): return self._error(409, "Wait for the benchmark to finish before importing.")
                    return self._json(evaluations.import_bundle(self._body(), _cap_bench()))
            if route == "/api/capabilities/cancel":
                body = self._body()
                if "expected_run_id" in body:
                    if not _cap_bench().cancel_if_current(body["expected_run_id"]):
                        return self._error(409, "The requested capability run is no longer current.")
                else:
                    _cap_bench().cancel()
                return self._json({"ok": True})
            if route == "/api/capabilities/import":
                with WORK_LOCK:
                    if _any_running(): return self._error(409, "Wait for the benchmark to finish before importing.")
                    return self._json({"imported": _cap_bench().import_run(self._body())})
            if route == "/api/bench/start":
                with WORK_LOCK:
                    conflict = self._work_conflict()
                    if conflict: return self._error(409, conflict)
                    run_id = BENCH.start(self._body())
                return self._json({"run_id": run_id})
            if route == "/api/endpoint/check":
                return self._json(self.endpoint_payload(self._body()))
            if route == "/api/bench/cancel":
                body = self._body()
                if "expected_run_id" in body:
                    if not BENCH.cancel_if_current(body["expected_run_id"]):
                        return self._error(409, "The requested benchmark run is no longer current.")
                else:
                    BENCH.cancel()
                return self._json({"ok": True})
            if route == "/api/bench/resume":
                with WORK_LOCK:
                    conflict = self._work_conflict()
                    if conflict: return self._error(409, conflict)
                    run_id = BENCH.resume(self._body().get("run_id"))
                return self._json({"run_id": run_id})
            if route == "/api/bench/extend-plan":
                return self._json(BENCH.plan_extension(self._body()))
            if route == "/api/bench/extend-options":
                body = self._body()
                return self._json(BENCH.extension_options(body.get("run_id"), body))
            if route == "/api/bench/extend":
                with WORK_LOCK:
                    conflict = self._work_conflict()
                    if conflict: return self._error(409, conflict)
                    return self._json({"run_id": BENCH.extend(self._body())})
            if route == "/api/lmstudio/start":
                conflict = self._work_conflict()
                if conflict: return self._error(409, conflict)
                return self._json({"ok": lmstudio.LmsCli().start_server()})
            if route == "/api/lmstudio/unload":
                conflict = self._work_conflict()
                if conflict: return self._error(409, conflict)
                lmstudio.LmsCli().unload_all()
                return self._json({"ok": True})
            if route.endswith("/models/delete") and route.startswith("/api/runs/"):
                body = self._body()
                run_id = urllib.parse.unquote(route[len("/api/runs/"):-len("/models/delete")])
                with WORK_LOCK, BENCH._start_lock:
                    if _any_running():
                        return self._error(409, "Wait for the benchmark to finish before removing a model.")
                    from .model_actions import remove_models
                    result = remove_models(run_id, body.get("models"))
                    if (BENCH.run or {}).get("id") == run_id:
                        BENCH.run = store.load(run_id)
                    return self._json(result)
            if route.endswith("/meta") and route.startswith("/api/runs/"):
                run_id = urllib.parse.unquote(route[len("/api/runs/"):-len("/meta")])
                body = self._body()
                with BENCH._start_lock:
                    live = BENCH.run if BENCH.running and (BENCH.run or {}).get("id") == run_id else None
                    if live is None:
                        run = store.set_meta(run_id, body.get("label"), body.get("notes"))
                    elif "label" not in live or "notes" not in live:
                        return self._error(409, "Wait for this benchmark to stop before editing it.")
                    else:
                        # The benchmark thread owns this record and writes the whole file
                        # after each test. Replacing two existing values is safe beside
                        # that write; saving from here would race it.
                        run = store.apply_meta(live, body.get("label"), body.get("notes"))
                return self._json(store.summarise(run)) if run else self._error(404, "no such run")
            if route == "/api/shutdown":
                self._json({"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return None
            return self._error(404, "not found")
        except (ValueError, RuntimeError) as exc:
            return self._error(400, str(exc))
        except Exception as exc:                     # noqa: BLE001
            return self._error(500, str(exc))

    def do_DELETE(self):
        route = urllib.parse.urlparse(self.path).path
        denied = self._mutation_guard()
        if denied:
            self.close_connection = True
            return self._error(403, denied)
        if route.startswith("/api/runs/"):
            run_id = urllib.parse.unquote(route[len("/api/runs/"):])
            try:
                with BENCH._start_lock:
                    if BENCH.running and (BENCH.run or {}).get("id") == run_id:
                        return self._error(409, "Stop the active benchmark before deleting it.")
                    deleted = store.delete(run_id)
                    if deleted and (BENCH.run or {}).get("id") == run_id:
                        BENCH.run = None
                return self._json({"deleted": deleted}) if deleted else self._error(404, "no such run")
            except ValueError as exc:
                return self._error(400, str(exc))
            except OSError as exc:
                return self._error(500, str(exc))
        return self._error(404, "not found")

    # -- payloads ----------------------------------------------------------
    def _forget(self, run_ids, kept_id):
        """The last benchmark shown as "this run" may just have been merged or restored."""
        current = (BENCH.run or {}).get("id")
        if current == kept_id or current in run_ids:
            BENCH.run = store.load(current)  # None when that file no longer exists

    def _selected_runs(self, query):
        ids = [i for i in (query.get("ids") or [""])[0].split(",") if i]
        if not ids:
            return store.list_runs(full=True)
        return [r for r in (store.load(i) for i in ids) if r]

    def models_payload(self):
        try:
            return lmstudio.list_models()
        except (urllib.error.URLError, OSError, ValueError):
            return []

    def endpoint_payload(self, cfg):
        cfg = dict(cfg, provider="openai")
        endpoints.validate(cfg)
        try:
            models = endpoints.list_models(cfg)
            endpoints.resolve_identity(cfg)
            return {"models": models, "ok": True, "provider": endpoints.public_provider(cfg),
                    # This computer's own LM Studio: the page connects it as managed, so its
                    # models can be loaded with a chosen context, GPU placement and MTP.
                    "helper_lmstudio": endpoints.helper_lmstudio(cfg, models),
                    "endpoint_identity": dict(cfg["endpoint_identity"], id=cfg["endpoint_id"], label=cfg["endpoint_label"]),
                    "manual_model_ids": True,
                    "note": "Models discovered. Effective inference settings remain unverified."}
        except ValueError as exc:
            endpoints.resolve_identity(cfg)
            return {"models": [], "ok": False, "error": str(exc), "manual_model_ids": True,
                    "endpoint_identity": dict(cfg["endpoint_identity"], id=cfg["endpoint_id"], label=cfg["endpoint_label"]),
                    "provider": endpoints.public_provider(cfg)}

    def env_payload(self, provider=None, connect=True):
        """`provider="lmstudio"` asks for LM Studio's own catalog. Without it the last saved
        connection decides, and a saved endpoint that is offline would empty the model list.

        `connect=False` contacts no inference engine: no model is listed and whether LM Studio
        is running is left unknown (`lms.server` is None). The saved endpoint address is still
        returned so the form can be filled in."""
        from . import bandwidth, memory_topology, gpu_setup
        last = store.load_config() or {}
        models = self.models_payload() if connect else []
        endpoint_connection = None
        saved_endpoint = provider != "lmstudio" and last.get("provider") == "openai"
        if saved_endpoint and last.get("endpoint_id"):
            base = endpoints.lookup_base_url(last.get("endpoint_id"))
            if base and endpoints._location(base) == "local":
                endpoint_connection = {"base_url": base, "endpoint_id": last.get("endpoint_id")}
                if connect:
                    cfg = dict(runner.DEFAULT_CONFIG, provider="openai", endpoint_base_url=base,
                               endpoint_id=last.get("endpoint_id", ""),
                               endpoint_label=last.get("endpoint_label", ""))
                    if isinstance(last.get("endpoint_inference_local"), bool):
                        cfg["endpoint_inference_local"] = last["endpoint_inference_local"]
                    if last.get("endpoint_reasoning_effort") is not None:
                        cfg["endpoint_reasoning_effort"] = last["endpoint_reasoning_effort"]
                    try:
                        models = endpoints.list_models(cfg)
                        endpoints.resolve_identity(cfg, probe=False)
                        endpoint_connection["endpoint_identity"] = cfg.get("endpoint_identity")
                    except ValueError:
                        models = []
        selected, missing = default_selection(models)
        if saved_endpoint and models:
            selected = [m["id"] for m in models if m.get("type") != "embeddings"]
            missing = []
        if not connect:
            selected, missing = [], []      # unknown until an engine is connected
        cli = lmstudio.LmsCli()
        server_up = cli.server_running() if connect else None
        gpu = power.gpu_info(0)
        sensors = power.list_gpus()
        machine = hardware.inventory()
        profile = bandwidth.latest(machine, sensors=sensors)
        if profile is None:
            profile = bandwidth.saved_capture(machine, gpu, sensors=sensors)
        return {
            "gpus": sensors,
            "gpu_setup": gpu_setup.status(),
            "gpu": gpu,
            "platform": platform_util.platform_label(),
            "power": {
                "source": gpu.get("power_source") or power.SRC_NONE,
                "readable": bool(gpu.get("power_readable")),
                "note": gpu.get("power_note"),
                # macOS only: watts need root, and the launcher is what arranges it
                "needs_sudo": platform_util.IS_MAC and not gpu.get("power_readable"),
            },
            "host": store.host_info(),
            "hardware": dict(machine, transfer_bandwidth=profile,
                             transfer_coverage=bandwidth.storage_coverage(machine, profile)),
            "hardware_follow_ups": memory_topology.pending(store.list_runs(full=True), sensors),
            "lms": {"cli": cli.available, "exe": cli.exe,
                    "server": server_up, "version": cli.version() if connect else None},
            "models": models,
            "default_models": selected,
            "missing_defaults": missing,
            "corpus": corpus.master_stats(),
            "defaults": runner.DEFAULT_CONFIG,
            "capabilities": {"resume": True, "extend": True, "context_planning": True, "context_planner_version": 1,
                             "multi_gpu_telemetry": True,
                             "providers": ["lmstudio", "openai"], "external_model_management": False,
                             "capability_benchmarks": True, "transfer_bandwidth": True,
                             "memory_topology": True, "merge": True},
            "size_presets": [512, 5000, 10000, 20000, 40000, 80000,
                             100000, 120000, 150000, 200000, 260000],
            "concurrency_presets": list(range(1, 11)) + [15, 20, 30, 40, 50, 75, 100],
            "last_config": last if last else store.load_config(),
            "endpoint_connection": endpoint_connection,
            "running": BENCH.running,
        }


def find_port(start=DEFAULT_PORT, tries=20):
    """The first port near `start` that nothing answers on and that can be bound.
    Binding matters on Windows, where Hyper-V and WSL reserve port ranges that refuse connections but cannot be used."""
    for offset in range(tries):
        port = start + offset
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                continue
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1", port))
        except OSError:
            continue
        return port
    raise RuntimeError("No free port found near %d" % start)


def reuse_existing(port):
    """Keep the desktop launcher on one instance and replace idle old versions."""
    url = "http://127.0.0.1:%d/" % port
    try:
        with urllib.request.urlopen(url + "api/status", timeout=3) as response:
            identity = response.headers.get("Server", "")
            if not identity.startswith(("Wattever/", "GpuBench/")):
                return False
            status = json.load(response)
        try:
            with urllib.request.urlopen(url + "api/version", timeout=3) as response:
                information = json.load(response)
                version = information.get("version")
                remote_build = information.get("build_id")
        except (urllib.error.URLError, OSError, ValueError):
            version = remote_build = None
        same_build = version == __version__ and remote_build == BUILD_ID
        if same_build or status.get("running") or status.get("capability_running") or status.get("evaluation_running"):
            print("Wattever is already running at %s" % url)
            if not same_build:
                print("An older version is benchmarking. Relaunch after it finishes to update.")
            if os.environ.get("GPU_BENCH_NO_BROWSER") != "1":
                webbrowser.open(url)
            return True
        # Only an identified Wattever instance with no active benchmark is replaced.
        request = urllib.request.Request(url + "api/shutdown", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=5):
            pass
        for _ in range(30):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                if sock.connect_ex(("127.0.0.1", port)) != 0:
                    return False
            time.sleep(0.1)
        raise RuntimeError("The old Wattever instance is still stopping. Relaunch in a moment.")
    except (urllib.error.URLError, OSError, ValueError):
        return False


def main():
    # the launcher window is the only place errors surface, so do not buffer it
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, OSError):
        pass
    requested_port = int(os.environ.get("GPU_BENCH_PORT", DEFAULT_PORT))
    if reuse_existing(requested_port):
        return
    port = find_port(requested_port)
    url = "http://127.0.0.1:%d/" % port
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.daemon_threads = True
    awake = keepawake.KeepAwake(_any_running).start()
    print("=" * 62)
    print("  LLM GPU Benchmark  --  %s" % url)
    print("=" * 62)
    gpu = power.gpu_info(0)
    if gpu:
        unified = gpu.get("memory_architecture") == "unified"
        print("  GPU      : %s (%s MB %s, %s)"
              % (gpu.get("name"), int(gpu.get("vram_total_mb") or 0),
                 "unified memory" if unified else "VRAM",
                 gpu.get("driver") or "no driver string"))
        if gpu.get("power_readable"):
            print("  Power    : measured via %s" % gpu.get("power_source"))
        elif platform_util.IS_MAC:
            print("  Power    : NOT measured. To record watts, relaunch with: ./Wattever.command --power")
        else:
            print("  Power    : NOT measured (this GPU reports no power draw)")
    else:
        print("  GPU      : no supported accelerator detected (power unavailable)")
    print("  LM Studio: %s" % ("API up" if BENCH.cli.server_running() else
                               "not running (the app will start it)"))
    sensors = power.list_gpus()
    if len(sensors) > 1:
        print("  Telemetry: all %d NVIDIA GPUs, per card and combined" % len(sensors))
    print("\n  Leave this window open. Press Ctrl+C to stop the server.\n")
    SYSTEM_MONITOR.start(telemetry_dir())
    log = SYSTEM_MONITOR.log.status()
    print("  History  : %s" % ("last 24 h recorded locally, whether or not System is open" if log["mode"] == "owner"
                               else log["reason"]))
    if os.environ.get("GPU_BENCH_NO_BROWSER") != "1":
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        awake.stop()
        SYSTEM_MONITOR.stop(final=True)
        BENCH.cancel()
        if CAP_BENCH: CAP_BENCH.cancel()
        httpd.server_close()


if __name__ == "__main__":
    main()
