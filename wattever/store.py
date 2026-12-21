"""Run persistence.

One JSON file per run under results/runs/. The cache exists because each card
has to be benchmarked in a separate session -- you shut the machine down, swap
the GPU, relaunch -- so results have to survive the process and stay keyed to
the card that produced them.
"""
import ctypes
import json
import os
import platform
import re
import subprocess
import time
import uuid
import hashlib
import shutil
import tempfile

from .platform_util import IS_MAC, IS_WINDOWS, platform_label, run as prun, sysctl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS_DIR = os.path.join(ROOT, "results", "runs")
CONFIG_PATH = os.path.join(ROOT, "results", "last-config.json")
TRASH_DIR = os.path.join(ROOT, "results", ".trash")
SCHEMA_VERSION = 2

_host_cache = None


def _ram_gb():
    class MemStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    if IS_MAC:
        raw = sysctl("hw.memsize")
        if raw and raw.isdigit():
            return round(int(raw) / (1024 ** 3), 1)
        return None
    try:
        st = MemStatus()
        st.dwLength = ctypes.sizeof(MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return round(st.ullTotalPhys / (1024 ** 3), 1)
    except (AttributeError, OSError):
        pass
    return None


def host_info():
    """Static machine description, cached -- the CPU query is slow."""
    global _host_cache
    if _host_cache is not None:
        return _host_cache
    cpu = platform.processor() or ""
    if IS_MAC:
        # On Apple Silicon this is the chip name ("Apple M4 Pro"); on Intel Macs
        # it is the usual Intel marketing string.
        cpu = sysctl("machdep.cpu.brand_string") or cpu
    elif IS_WINDOWS:
        try:
            p = prun(["powershell", "-NoProfile", "-Command",
                      "(Get-CimInstance Win32_Processor | Select-Object -First 1).Name"],
                     timeout=25)
            if p.returncode == 0 and p.stdout.strip():
                cpu = re.sub(r"\s+", " ", p.stdout.strip())
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    os_name = "%s %s" % (platform.system(), platform.release())
    if IS_MAC:
        os_name = "macOS %s" % (sysctl("kern.osproductversion") or platform.mac_ver()[0] or "")
    from .hardware import inventory
    machine = inventory()
    cpu_info = machine.get("cpu") or {}
    system_info = machine.get("system") or {}
    _host_cache = {
        "cpu": cpu_info.get("name") or cpu.strip(),
        "cores_physical": cpu_info.get("physical_cores"),
        "cores_logical": os.cpu_count(),
        "ram_gb": round(system_info["memory_bytes"] / (1024 ** 3), 1) if system_info.get("memory_bytes") else _ram_gb(),
        "os": os_name.strip(),
        "os_build": platform.version(),
        "python": platform.python_version(),
        "platform": platform_label(),
        "machine_model": system_info.get("model") or sysctl("hw.model") or "",
    }
    return _host_cache


def _slug(text):
    text = re.sub(r"(?i)\b(nvidia|geforce)\b", "", text or "gpu")
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return text or "gpu"


def ensure_dirs():
    if not os.path.isdir(RUNS_DIR):
        os.makedirs(RUNS_DIR)


def new_run_id(gpu_name):
    return "%s_%s_%s" % (time.strftime("%Y%m%d-%H%M%S", time.gmtime()),
                          _slug(gpu_name), uuid.uuid4().hex[:10])


def path_for(run_id):
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}", run_id):
        raise ValueError("Invalid benchmark ID.")
    return os.path.join(RUNS_DIR, "%s.json" % run_id)


def prepare_run(run):
    """Attach versioned, public machine/protocol metadata to a new session."""
    from . import __version__, PHASE_PROTOCOL, corpus, hardware
    machine = hardware.inventory()
    run["schema_version"] = SCHEMA_VERSION
    run["$schema"] = "../benchmark.schema.json"
    run["application"] = {"name": "Wattever", "version": __version__,
                          "protocol_version": "2"}
    run["hardware"] = machine
    # Retain the legacy GPU block without publishing a device's unique ID.
    run["gpu"] = {k: v for k, v in (run.get("gpu") or {}).items() if k != "uuid"}
    cfg = run.get("config") or {}
    run["measurement_scope"] = {
        "phase_protocol": PHASE_PROTOCOL,
        "power_gpu_sensor_index": cfg.get("gpu_index", 0),
        "power_boundary": "selected GPU only; not the sum of all connected GPUs",
        "runtime_gpu_placement": cfg.get("runtime_gpu_placement") or "unknown; managed by LM Studio",
        "runtime_gpu_placement_source": "user_reported" if cfg.get("runtime_gpu_placement") else "unknown",
    }
    run["corpus"]["sha256"] = hashlib.sha256(corpus.load_master().encode("utf-8")).hexdigest()
    run["classification"] = classification(machine, (run.get("host") or {}).get("platform"))
    return run


def hardware_class(machine):
    """A configuration grouping key, never a unique machine identifier.

    Two inventories of one computer give the same key, so it also recognizes the
    machine that launched an endpoint benchmark (see consolidation.facts).
    """
    cards = [{k: g.get(k) for k in ("name", "vendor", "memory_bytes")}
             for g in machine.get("gpus", [])]
    stable_cpu = {key: (machine.get("cpu") or {}).get(key) for key in ("name", "physical_cores", "logical_cores")}
    descriptor = {"cpu": stable_cpu, "system": machine.get("system"),
                  "gpus": sorted(cards, key=lambda g: json.dumps(g, sort_keys=True)),
                  "os": machine.get("os")}
    return hashlib.sha256(json.dumps(descriptor, sort_keys=True).encode()).hexdigest()[:20]


def classification(machine, platform_name):
    return {
        "hardware_class": hardware_class(machine),
        "gpu_names": sorted(g.get("name", "") for g in machine.get("gpus", [])),
        "platform": platform_name,
    }


def save(run):
    ensure_dirs()
    destination = path_for(run["id"])
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=RUNS_DIR,
                                         prefix=".wattever-", suffix=".tmp", delete=False) as fh:
            tmp = fh.name
            json.dump(run, fh, indent=1, ensure_ascii=False, allow_nan=False)
        delays = (0.025, 0.05, 0.1, 0.2, 0.4, 0.8)
        for attempt in range(len(delays) + 1):
            try:
                os.replace(tmp, destination)
                break
            except PermissionError:
                if attempt == len(delays):
                    raise
                time.sleep(delays[attempt])
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            except OSError:
                # Preserve the original save error if cleanup is also blocked.
                pass
    return run


def backup(run_id):
    """Keep the exact pre-extension file outside the shared benchmark library."""
    source = path_for(run_id)
    history_dir = os.path.join(os.path.dirname(RUNS_DIR), ".history")
    os.makedirs(history_dir, exist_ok=True)
    target = os.path.join(history_dir, "%s_%s.json" % (run_id, uuid.uuid4().hex))
    shutil.copyfile(source, target)
    return target


def load(run_id):
    path = path_for(run_id)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            run = json.load(fh)
        if not isinstance(run, dict) or run.get("id") != run_id or not isinstance(run.get("results", []), list):
            return None
        if any(not isinstance(row, dict) for row in run.get("results", [])):
            return None
        if any(not isinstance(run.get(key, {}), dict) for key in ("gpu", "host", "config")):
            return None
        for row in run.get("results", []):
            if row.get("model") is not None and not isinstance(row["model"], str):
                return None
            if row.get("target_tokens") is not None and type(row["target_tokens"]) is not int:
                return None
            if type(row.get("concurrency", 1)) is not int:
                return None
        return run
    except (OSError, ValueError):
        return None


def list_runs(full=False):
    ensure_dirs()
    runs = []
    for name in os.listdir(RUNS_DIR):
        if not name.endswith(".json"):
            continue
        try:
            run = load(name[:-5])
        except ValueError:
            continue
        if not run:
            continue
        runs.append(run if full else summarise(run))
    runs.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return runs


def summarise(run):
    results = run.get("results") or []
    ok = [r for r in results if r.get("status") == "ok"]
    merges = [entry for entry in run.get("consolidation_history") or [] if isinstance(entry, dict)]
    return {
        "id": run.get("id"),
        "label": run.get("label"),
        "notes": run.get("notes"),
        "created_at": run.get("created_at"),
        "updated_at": run.get("updated_at"),
        # The most recent merge, so the library can say where a benchmark came from.
        "merge": {"sources": len(merges[-1].get("source_run_ids") or []), "at": merges[-1].get("at")} if merges else None,
        "status": run.get("status"),
        # Why a benchmark stopped and how much of it is still owed.
        "error": run.get("error"),
        "remaining_tests": run.get("remaining_tests"),
        "gpu": run.get("gpu") or {},
        "host": run.get("host") or {},
        "hardware": run.get("hardware") or {},
        # Where requests were sent and the computer that sent them, so the library
        # can describe the machine of an endpoint benchmark saved as remote.
        "provider": run.get("provider") or {},
        "measurement_client": run.get("measurement_client"),
        "classification": run.get("classification") or {},
        "comparison_group": run.get("comparison_group"),
        "evaluation_set": run.get("evaluation_set"),
        "hardware_follow_ups": run.get("hardware_follow_ups", []),
        "schema_version": run.get("schema_version", 1),
        "concurrency_levels": sorted({r.get("concurrency", 1) for r in results}),
        "models": sorted({r.get("model") for r in results if r.get("model")}),
        "sizes": sorted({r.get("target_tokens") for r in results
                         if r.get("target_tokens")}),
        "mtp_modes": sorted({"on" if r.get("mtp") else "off" for r in results}),
        # the settings that decide whether this run can be compared with another
        "max_tokens": (run.get("config") or {}).get("max_tokens"),
        "reasoning_disabled": (run.get("config") or {}).get("disable_thinking"),
        "gpu_offload": (run.get("config") or {}).get("gpu_offload"),
        "n_results": len(results),
        "n_ok": len(ok),
        "n_failed": sum(r.get("status") == "failed" for r in results),
        "n_skipped": sum(r.get("status") == "skipped" for r in results),
        "n_cancelled": sum(r.get("status") == "cancelled" for r in results),
        "idle": run.get("idle") or {},
    }


def link_runs(run_ids, label="Machine benchmark"):
    """Group engine-specific runs without changing their settings or measurements."""
    if not isinstance(run_ids, list) or not 2 <= len(run_ids) <= 100 or any(
            not isinstance(i, str) for i in run_ids) or len(set(run_ids)) != len(run_ids):
        raise ValueError("Provide 2..100 distinct benchmark IDs.")
    if not isinstance(label, str) or not label.strip() or len(label) > 160:
        raise ValueError("Comparison label must contain 1..160 characters.")
    runs = [load(i) for i in run_ids]
    if any(r is None for r in runs):
        raise ValueError("A selected benchmark does not exist.")
    first = runs[0]
    hardware_class = (first.get("classification") or {}).get("hardware_class")
    if not hardware_class or hardware_class == "remote-unverified":
        raise ValueError("Verified matching client hardware is required for a machine comparison.")
    for run in runs:
        if run.get("status") == "running":
            raise ValueError("Wait for selected benchmarks to stop before linking them.")
        if (run.get("classification") or {}).get("hardware_class") != hardware_class or any(
                (run.get("gpu") or {}).get(k) != (first.get("gpu") or {}).get(k)
                for k in ("name", "vram_total_mb", "driver")):
            raise ValueError("Selected benchmarks have different hardware or GPU drivers.")
        if run.get("config", {}).get("provider") == "openai" and not run["config"].get("endpoint_inference_local"):
            raise ValueError("Confirm local inference hardware before linking an endpoint benchmark.")
    group = {"id": (first.get("comparison_group") or {}).get("id") or "machine-" + uuid.uuid4().hex[:16],
             "label": label.strip(), "root_run_id": first["id"], "run_ids": list(run_ids)}
    for run in runs:
        backup(run["id"])
    for run in runs:
        run["comparison_group"] = group
        save(run)
    return group


def delete(run_id):
    path = path_for(run_id)
    if os.path.isfile(path):
        os.makedirs(TRASH_DIR, exist_ok=True)
        os.replace(path, os.path.join(TRASH_DIR, "%s_%s.json" % (run_id, uuid.uuid4().hex[:10])))
        return True
    return False


LABEL_MAX, NOTES_MAX = 160, 5000


def clean_meta(label=None, notes=None):
    """Validate a benchmark name and description; None leaves a field unchanged."""
    if label is not None:
        if not isinstance(label, str) or not label.strip() or len(label.strip()) > LABEL_MAX:
            raise ValueError("Benchmark name must contain 1..%d characters." % LABEL_MAX)
        label = label.strip()
    if notes is not None:
        if not isinstance(notes, str) or len(notes.strip()) > NOTES_MAX:
            raise ValueError("Description must contain at most %d characters." % NOTES_MAX)
        notes = notes.strip()
    return label, notes


def apply_meta(run, label=None, notes=None):
    label, notes = clean_meta(label, notes)
    if label is not None:
        run["label"] = label
    if notes is not None:
        run["notes"] = notes
    return run


def set_meta(run_id, label=None, notes=None):
    run = load(run_id)
    if not run:
        return None
    return save(apply_meta(run, label, notes))


def save_config(cfg):
    ensure_dirs()
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=1)
    except OSError:
        pass


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _csv_rate(row, key):
    if (row.get("concurrency") or 1) <= 1:
        if key in ("prefill_tps", "decode_tps"):
            return _csv_phase(row, key.removesuffix("_tps")).get("tps")
        return row.get(key)
    from .collective_metrics import collective_row_metrics
    return collective_row_metrics(row, partial=True).get(key)


def _csv_completion_count(row):
    if (row.get("concurrency") or 1) <= 1:
        from .collective_metrics import _sum_int
        if row.get("status") != "ok":
            return None
        requests = row.get("requests")
        if isinstance(requests, list) and requests:
            if len(requests) != 1 or not isinstance(requests[0], dict) or requests[0].get("status") != "ok":
                return None
            request = requests[0]
        else:
            request = row
        return _sum_int([request.get("completion_tokens")])
    from .collective_metrics import collective_row_metrics
    return collective_row_metrics(row, partial=True).get("completion_tokens")


def _csv_group_output_rate(row):
    if (row.get("concurrency") or 1) > 1:
        return _csv_rate(row, "group_output_tps")
    from .collective_metrics import _finite
    count = _csv_completion_count(row)
    wall = row.get("wall_s")
    import math
    return count / wall if count is not None and len(_finite([wall])) == 1 and wall > 0 and math.isfinite(count / wall) else None


def _csv_request_time(row):
    from .collective_metrics import collective_row_metrics, request_time
    concurrency = row.get("concurrency") or 1
    if concurrency <= 1:
        if row.get("status") != "ok":
            return {}
        requests = [row]
    else:
        if not collective_row_metrics(row, partial=True):
            return {}
        requests = [request for request in row.get("requests", [])
                    if isinstance(request, dict) and request.get("status") == "ok"]
    return request_time(requests, concurrency=concurrency) or {}


def _csv_phase(row, phase):
    from .collective_metrics import collective_decode_phase, collective_prefill_phase, collective_row_metrics
    if (row.get("concurrency") or 1) <= 1:
        if row.get("status") != "ok":
            return {}
        requests = [dict(row, start_offset_s=0)]
    else:
        metrics = collective_row_metrics(row, partial=True)
        if phase + "_tps" not in metrics:
            return {}
        requests = [request for request in row.get("requests", [])
                    if isinstance(request, dict) and request.get("status") == "ok"]
    helper = collective_prefill_phase if phase == "prefill" else collective_decode_phase
    return helper(requests) or {}


def _csv_derived_sources(row):
    from .collective_metrics import observed_output_protocol
    if (row.get("concurrency") or 1) <= 1:
        sources = {}
        if _csv_phase(row, "prefill"):
            sources["prefill_tps"] = "client_ttft_prefill_proxy; prompt_tokens/ttft_s; includes queue and network"
        if _csv_phase(row, "decode"):
            sources["decode_tps"] = "decode_token_count/recorded_decode_s; first-chunk token count is an estimate"
            if not observed_output_protocol(row):
                sources["decode_tps"] += "; approximate: historical timing may include trailing transport and yield a lower rate"
        return sources
    from .collective_metrics import _SOURCES, collective_row_metrics
    metrics = collective_row_metrics(row, partial=True)
    sources = {key: value for key, value in _SOURCES.items() if key in metrics}
    if "decode_tps" in sources:
        if any(not observed_output_protocol(request) for request in row.get("requests", [])
               if isinstance(request, dict) and request.get("status") == "ok"):
            sources["decode_tps"] += "; approximate: historical timing may include trailing transport and yield a lower rate"
    if row.get("status") != "ok":
        sources = {key: value + "; successful requests only" for key, value in sources.items()}
    return sources


def export_projection(run):
    """Public export with explicit derived phases; never mutate the saved run."""
    from .privacy import public_projection
    from .collective_metrics import _walk_result_rows, collective_row_metrics, enrich_run
    projected = public_projection(run)
    enrich_run(projected, partial=True)
    for row in _walk_result_rows(projected):
        if (row.get("concurrency") or 1) <= 1:
            continue
        metrics = collective_row_metrics(row, partial=True)
        row["derived_metrics"] = {
            "prefill_tps": metrics.get("prefill_tps"),
            "decode_tps": metrics.get("decode_tps"),
            "group_output_tps": metrics.get("group_output_tps"),
            "metric_sources": _csv_derived_sources(row),
            "scope": "Derived from recorded successful request observations; null means insufficient phase evidence. Unmarked historical decode_s may include trailing transport and is approximate.",
        }
    return projected


CSV_COLUMNS = [
    ("run_id", lambda r, run: run.get("id")),
    ("run_label", lambda r, run: run.get("label")),
    ("gpu", lambda r, run: (run.get("gpu") or {}).get("name")),
    ("vram_total_mb", lambda r, run: (run.get("gpu") or {}).get("vram_total_mb")),
    ("driver", lambda r, run: (run.get("gpu") or {}).get("driver")),
    ("created_at", lambda r, run: run.get("created_at")),
    ("model", lambda r, _: r.get("model")),
    ("quantization", lambda r, _: r.get("quantization")),
    ("quantization_method", lambda r, _: r.get("quantization_method")),
    ("quantization_source", lambda r, _: r.get("quantization_source")),
    ("quantization_method_source", lambda r, _: r.get("quantization_method_source")),
    ("mtp", lambda r, _: "unknown" if r.get("mtp") is None else "on" if r.get("mtp") else "off"),
    ("reasoning", lambda r, _: "unknown" if r.get("reasoning_disabled") is None else "off" if r.get("reasoning_disabled") else "on"),
    ("target_tokens", lambda r, _: r.get("target_tokens")),
    ("prompt_tokens", lambda r, _: r.get("prompt_tokens")),
    ("status", lambda r, _: r.get("status")),
    ("fail_reason", lambda r, _: r.get("fail_kind")),
    ("context_length", lambda r, _: r.get("context_length")),
    ("gpu_offload", lambda r, _: r.get("gpu_offload")),
    ("load_s", lambda r, _: r.get("load_s")),
    ("ttft_s", lambda r, _: r.get("ttft_s")),
    ("phase_protocol", lambda r, _: r.get("phase_protocol") or (r.get("timing_scope") or {}).get("phase_protocol")),
    ("prefill_s", lambda r, _: _csv_phase(r, "prefill").get("prefill_s")),
    ("prefill_tokens", lambda r, _: _csv_phase(r, "prefill").get("prefill_tokens")),
    ("decode_s", lambda r, _: _csv_phase(r, "decode").get("decode_s")),
    ("decode_tokens", lambda r, _: _csv_phase(r, "decode").get("decode_tokens")),
    ("prefill_tps", lambda r, _: _csv_rate(r, "prefill_tps")),
    ("decode_tps", lambda r, _: _csv_rate(r, "decode_tps")),
    ("group_output_tps", lambda r, _: _csv_group_output_rate(r)),
    ("completion_tokens", lambda r, _: r.get("completion_tokens")),
    ("reasoning_tokens", lambda r, _: r.get("reasoning_tokens")),
    ("prefill_gpu_w", lambda r, _: (r.get("power") or {}).get("prefill_gpu_w")),
    ("decode_gpu_w", lambda r, _: (r.get("power") or {}).get("decode_gpu_w")),
    ("prefill_system_w_est", lambda r, _: (r.get("power") or {}).get("prefill_system_w_est")),
    ("decode_system_w_est", lambda r, _: (r.get("power") or {}).get("decode_system_w_est")),
    ("j_per_1k_prefill", lambda r, _: (r.get("power") or {}).get("j_per_1k_prefill")),
    ("j_per_token_decode", lambda r, _: (r.get("power") or {}).get("j_per_token_decode")),
    ("vram_peak_mb", lambda r, _: r.get("vram_peak_mb")),
    ("gpu_util_prefill", lambda r, _: (r.get("power") or {}).get("prefill_gpu_util")),
    ("cpu_util_prefill", lambda r, _: (r.get("power") or {}).get("prefill_cpu_util")),
    # appended, so a CSV from an earlier version still parses identically
    ("power_source", lambda r, run: (r.get("power") or {}).get("source")
                                    or run.get("power_source")),
    ("memory_architecture", lambda r, run: (run.get("gpu") or {}).get("memory_architecture")
                                           or "discrete"),
    ("platform", lambda r, run: (run.get("host") or {}).get("platform") or "windows"),
    ("prefill_cpu_w", lambda r, _: (r.get("power") or {}).get("prefill_cpu_w")),
    ("decode_cpu_w", lambda r, _: (r.get("power") or {}).get("decode_cpu_w")),
    ("concurrency", lambda r, _: r.get("concurrency", 1)),
    ("aggregate_completion_tokens", lambda r, _: _csv_completion_count(r)),
    ("completed_requests", lambda r, _: r.get("completed_requests")),
    ("wall_s", lambda r, _: r.get("wall_s")),
    ("request_s", lambda r, _: _csv_request_time(r).get("request_s")),
    ("last_token_s", lambda r, _: _csv_request_time(r).get("last_token_s") if (r.get("concurrency") or 1) > 1 else None),
    ("response_tail_s", lambda r, _: r.get("response_tail_s")),
    ("completion_tokens_estimated", lambda r, _: r.get("completion_tokens_estimated")),
    ("aggregate_completion_tokens_estimated", lambda r, _: r.get("aggregate_completion_tokens_estimated")),
    ("hardware_class", lambda r, run: (run.get("classification") or {}).get("hardware_class")),
    ("runtime_gpu_placement", lambda r, run: (run.get("measurement_scope") or {}).get("runtime_gpu_placement")),
    ("session_id", lambda r, _: r.get("session_id")),
    ("measurement_mode", lambda r, run: run.get("measurement_mode", "helper")),
    ("context_planner_version", lambda r, run: _session_config(r, run).get("context_planner_version", "legacy")),
    ("context_policy", lambda r, run: _session_config(r, run).get("context_policy", "per_test")),
    ("context_safety_fraction", lambda r, run: _session_config(r, run).get("context_safety_fraction", 0)),
    ("per_request_context_length", lambda r, _: r.get("per_request_context_length")),
    ("requested_total_context", lambda r, _: r.get("requested_total_context", r.get("requested_context"))),
    ("storage_to_ram_bytes_per_second", lambda r, run: _transfer_profile(r, run).get("storage_to_ram", {}).get("bytes_per_second")),
    ("ram_to_vram_bytes_per_second", lambda r, run: _transfer_profile(r, run).get("ram_to_vram", {}).get("bytes_per_second")),
    ("ram_copy_single_bytes_per_second", lambda r, run: _transfer_profile(r, run).get("ram_copy_single", {}).get("bytes_per_second")),
    ("ram_copy_parallel_bytes_per_second", lambda r, run: _transfer_profile(r, run).get("ram_copy_parallel", {}).get("bytes_per_second")),
    ("ram_configured_clock_mhz_reported", lambda r, run: json.dumps(_session_hardware(r, run).get("memory", {}).get("configured_clock_mhz_reported", []))),
    ("ram_channel_count", lambda r, run: _memory_topology(r, run).get("channel_count")),
    ("ram_active_channel_count", lambda r, run: _memory_topology(r, run).get("active_channel_count")),
    ("ram_channel_source", lambda r, run: _memory_topology(r, run).get("source")),
    ("ram_channel_method", lambda r, run: _memory_topology(r, run).get("method")),
    ("ram_channel_captured_at", lambda r, run: _memory_topology(r, run).get("captured_at")),
    ("ram_channel_provenance", lambda r, run: _memory_topology(r, run).get("provenance", "session_inventory")),
    ("additional_storage_volumes", lambda r, run: json.dumps(_transfer_profile(r, run).get("storage_volumes", []))),
    ("transfer_bandwidth_captured_at", lambda r, run: _transfer_profile(r, run).get("captured_at")),
    ("transfer_bandwidth_provenance", lambda r, run: _transfer_profile(r, run).get("provenance")),
    ("engine_provider", lambda r, run: _session_config(r, run).get("provider", "lmstudio")),
    ("engine_group_id", lambda r, run: next((s.get("engine_group_id") for s in run.get("sessions", []) if s.get("id") == r.get("session_id")), None)),
    ("source_run_id", lambda r, run: next((s.get("source_run_id") for s in run.get("sessions", []) if s.get("id") == r.get("session_id")), run.get("id"))),
    ("power_boundary", lambda r, run: (r.get('power') or r.get('group_power') or {}).get('scope') or (run.get('measurement_scope') or {}).get('power_boundary')),
    ("per_gpu_power_json", lambda r, run: json.dumps((r.get('power') or r.get('group_power') or {}).get('gpus', []))),
    ("whole_case_gpu_w", lambda r, run: (r.get('group_power') or {}).get('gpu_w_avg')),
    ("whole_case_gpu_energy_j", lambda r, run: (r.get('group_power') or {}).get('gpu_energy_j')),
    ("prefill_gpu_energy_j", lambda r, run: (r.get('power') or {}).get('prefill_energy_j')),
    ("decode_gpu_energy_j", lambda r, run: (r.get('power') or {}).get('decode_energy_j')),
    ("recorded_prefill_tps", lambda r, _: r.get("recorded_prefill_tps", r.get("prefill_tps"))),
    ("recorded_decode_tps", lambda r, _: r.get("recorded_decode_tps", r.get("decode_tps"))),
    ("recorded_aggregate_completion_tokens", lambda r, _: r.get("aggregate_completion_tokens")),
    ("metric_sources_json", lambda r, _: json.dumps(r.get("metric_sources") or {})),
    ("recorded_metric_sources_json", lambda r, _: json.dumps(r.get("recorded_metric_sources") or {})),
    ("derived_metric_sources_json", lambda r, _: json.dumps(_csv_derived_sources(r))),
    ("request_metrics_json", lambda r, _: json.dumps([
        {key: request[key] for key in (
            "status", "prompt_tokens", "completion_tokens", "cached_prompt_tokens",
            "start_offset_s", "wall_s", "response_tail_s", "ttft_s", "decode_s", "prefill_tps", "decode_tps",
            "completion_tokens_estimated", "reasoning_tokens", "decode_token_count", "timing_scope", "metric_sources", "reported_timings"
        ) if request.get(key) is not None}
        for request in (r.get("requests") or [r]) if isinstance(request, dict)
    ])),
]


def _transfer_profile(row, run):
    session = next((s for s in run.get("sessions", []) if s.get("id") == row.get("session_id")), {})
    group = next((g for g in run.get("engine_groups", []) if g.get("id") == session.get("engine_group_id")), {})
    return session.get("transfer_bandwidth") or group.get("hardware", {}).get("transfer_bandwidth") or (run.get("hardware") or {}).get("transfer_bandwidth") or {}


def _session_config(row, run):
    return next((session.get("config", {}) for session in run.get("sessions", [])
                 if session.get("id") == row.get("session_id")), run.get("config") or {})


def _memory_topology(row, run):
    recorded = _session_hardware(row, run).get("memory", {}).get("channel_topology") or {}
    return recorded if recorded.get("channel_count") else (run.get("hardware") or {}).get("memory", {}).get("channel_topology") or {}


def _session_hardware(row, run):
    session = next((s for s in run.get("sessions", []) if s.get("id") == row.get("session_id")), {})
    return session.get("hardware") or run.get("hardware") or {}


def to_csv(runs):
    import csv
    import io
    runs=list(runs)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    indices=sorted({card['index'] for run in runs for row in run.get('results',[])
                    for card in (row.get('power') or row.get('group_power') or {}).get('gpus',[])
                    if type(card.get('index')) is int})
    device_fields=('name','prefill_w','decode_w','prefill_energy_j','decode_energy_j',
                   'whole_case_w','whole_case_energy_j','vram_peak_mib','temp_peak_c','clock_decode_mhz',
                   'prefill_util_percent','decode_util_percent')
    writer.writerow([name for name, _ in CSV_COLUMNS]+['gpu_%d_%s'%(i,field) for i in indices for field in device_fields])
    for run in runs:
        for r in run.get("results") or []:
            extra=[]
            for index in indices:
                card=next((g for g in (r.get('power') or r.get('group_power') or {}).get('gpus',[]) if g.get('index')==index),{})
                pre,dec=card.get('prefill',{}),card.get('decode',{})
                temperatures=[p['temp_c_max'] for p in (pre,dec,card) if p.get('temp_c_max') is not None]
                extra += [card.get('name'),pre.get('gpu_w_avg'),dec.get('gpu_w_avg'),pre.get('gpu_energy_j'),dec.get('gpu_energy_j'),
                          card.get('gpu_w_avg'),card.get('gpu_energy_j'),card.get('vram_peak_mb',card.get('vram_mb_max')),
                          max(temperatures) if temperatures else None,dec.get('clock_mhz_avg'),pre.get('gpu_util_avg'),dec.get('gpu_util_avg')]
            writer.writerow([fn(r, run) for _, fn in CSV_COLUMNS]+extra)
    return buf.getvalue()
