# Getting started

For hosted use without installing Wattever, see [Browser mode](browser.md). The instructions below cover the full local helper.

Install Python 3.9 or newer. Wattever does not need Python packages or a JavaScript build. Choose a provider mode:

- **OpenAI-compatible endpoint:** start an inference engine such as Strata, llama.cpp or LM Studio and load your model there. Wattever needs streaming Chat Completions; model discovery is optional. Other OpenAI API surfaces are not required or implemented by this integration.
- **LM Studio (managed):** install [LM Studio](https://lmstudio.ai/), download models and run `lms bootstrap`. Start LM Studio's local server, then click **Connect** in Benchmarks; Wattever contacts no engine before that. It can then load/unload models and schedule context and MTP settings through its CLI. The API defaults to `http://127.0.0.1:1234`; `LMS_BASE_URL` changes that managed connection. Explicit configured URLs and saved measurements keep their original addresses and timing provenance.

Download and extract the [Wattever 2.7.0 source archive](https://github.com/lpalbou/Wattever/releases/download/v2.7.0/Wattever-2.7.0.zip), or clone the repository. Use documentation matching that source version. Start `Wattever.bat` on Windows, `Wattever.command` on macOS, or `sh Wattever.sh` on Linux. You can also run `python -m wattever.server` in the extracted folder or repository. The server listens on loopback and prints its URL; keep its window open. `GPU_BENCH_PORT` sets the starting port (default 8713); `GPU_BENCH_NO_BROWSER=1` suppresses automatic browser opening.

### Guided benchmark

The helper opens on **System**. Under **Benchmark this machine**, pick **Speed**, **Capabilities** or **Speed + capabilities** to open a four-step guide:

1. **Measure:** what to measure, **Quick** or **Full** (question counts are shown), and, for capabilities, the reasoning effort (**Off** is fastest and the fairest comparison).
2. **Connect:** **LM Studio on this computer** (Wattever loads each model itself) or an **OpenAI-compatible server** such as llama.cpp, Ollama, vLLM or oMLX. Presets fill the usual addresses; an API key is optional and never saved. Keep **The server runs on this computer** ticked only when it does, so power and hardware are attributed correctly.
3. **Models:** tick up to 16 models; each gets its own evaluation and they run one after another.
4. **Review:** check the plan, name the setup (the name is public) and start.

Progress appears on System with a **Stop** button; details stream in Benchmarks and Capabilities. Each model's speed benchmark and capability suites are saved as one evaluation set: **Share → Evaluation sets** downloads the speed results, the capability results or both, and **Resume** continues an interrupted set. The helper keeps the computer from sleeping while anything runs (the display can still turn off). See [quick and full evaluations](capabilities.md#quick-and-full-evaluations) for the question counts and what a quick result can and cannot separate.

### Windows notes

- Use `http://127.0.0.1:PORT/v1` for servers on this computer. The helper also sends `localhost` to 127.0.0.1 when a server listens there, because Windows tries IPv6 first and a refused attempt adds about two seconds to every request.
- Requests to this computer and to private network addresses bypass any system proxy (VPN clients, Clash, Fiddler, corporate settings); cloud endpoints keep it.
- vLLM in WSL: reach it through `127.0.0.1` (WSL forwards localhost by default). A WSL `172.x` address counts as another machine unless you tick **The server runs on this computer**.
- If Hyper-V or WSL reserved port 8713, the helper moves to the next free port and prints it. To choose a port: `set GPU_BENCH_PORT=9713` in Command Prompt, or `$env:GPU_BENCH_PORT=9713` in PowerShell, before starting.
- Keep the repository out of OneDrive-synced folders such as Desktop or Documents: syncing locks result files while they are written.

### Manual benchmarks

On **Benchmarks**, choose your provider. For a generic endpoint, enter your engine's API base URL, such as `http://127.0.0.1:8000/v1` (a root URL also works), and, under **Connection options**, its API key if it needs one. The key is sent only to that endpoint and is never saved, so enter it again after reloading the page. Click **Connect**. Wattever supplies a display name and an opaque route identity automatically; no label or ID is required. Model discovery lists the IDs exposed by the connected endpoint. If the provider does not expose `/models`, supply its exact served model ID manually. The Python helper connects directly, so browser CORS permission is only needed in hosted browser mode.

Endpoint names come from recognized public cloud hosts or explicit service metadata when available. Local/private metadata probes are bounded, read-only requests; Wattever does not identify software from a port number or model name. If the software cannot be established, it uses an honest **Local endpoint**, **Private endpoint** or **Remote endpoint** fallback. An optional advanced **Display name** override is the only naming field you need to edit. Detected route location does not establish where inference runs; the local-inference confirmation remains a separate assertion.

Select models, prompt sizes, query counts and repeats. Configure quantization, context allocation, KV cache, placement and MTP in the external engine. **Requested reasoning** defaults to **None** in the UI and sends `reasoning_effort`; choose **Provider default** to omit it. Unsupported values fail visibly, and accepted requests do not verify effective behavior. Reproducibility fields and reported MTP/reasoning record operator knowledge; they do not change the engine. A canonical model ID can identify a checkpoint behind a served alias. To add or repair models inside an existing GPU benchmark, reconnect its endpoint and choose **Add / rerun tests** in Results. External model loading stays under the engine's control. LM Studio also supports automatic load/unload and separate-file resume.

With Strata Control, start the Strata server and load your chosen model in that application before connecting. Wattever does not start, switch or restore Strata models. Multiple detected GPUs do not establish that a model uses every card: supported placement, tensor parallelism and KV-cache modes depend on the serving engine and model architecture. Record the effective settings reported by the backend; a requested or accepted mode alone is not proof of its execution.

Hardware discovery describes the benchmark client. Leave **Inference runs on this computer** unchecked for remote or uncertain deployments. Checking it explicitly attributes local sensors to inference; it does not verify the server's hardware. Telemetry does not select execution placement. On supported NVIDIA systems, the helper records every detected card's power, utilization, VRAM, clocks and available temperature, together with combined GPU board power. Missing readings remain unavailable. Concurrent workloads use one group energy window, retaining per-card contributions without adding overlapping request energy. CPU/system estimates are separate from measured GPU power and do not replace a wall meter. Record placement and other relevant settings, and close competing workloads for comparisons. The macOS launcher offers optional authorization for `powermetrics`; throughput measurements work without it.

Use **Results** to select benchmarks: click a name to open one, tick several to compare machines. **Overview** shows the system and each model's peak speeds, trends and limits. In **Graphs & comparisons**, tick the metrics, models and query counts to draw; every choice is a visible toggle. Prompt length is the default horizontal axis, and **Concurrent queries** is offered when more than one query count was recorded. Colour the curves by model or by benchmark. **Tables & CSV** comes last and retains exact measurements, raw repeats and downloads. See [measurements](measurements.md) before comparing and [troubleshooting](troubleshooting.md) if setup fails. Return to [overview](../README.md); see [API](api.md) for integration.

Benchmarks measured on one machine, such as an LM Studio run and a Strata run, can become one benchmark so engines compare side by side. Tick them and choose **Merge into one…**, or use the **Same machine** suggestion the library shows when it recognizes such a group. The dialog says which benchmarks can join and why another cannot, and asks you to confirm **Inference ran on this machine** for an endpoint benchmark that was saved as remote. A test measured more than once keeps its completed, most recent measurement; the others stay in the benchmark's history. The originals move to the local archive, and **Undo merge** on the merged benchmark brings them back unchanged, as long as no tests were added to or removed from it since.

Keep manufacturer/model/memory board annotations when comparing cards with the same GPU chip. Consolidation rejects conflicting known board identities or known variants while retaining compatibility with legacy unknown metadata; it preserves the original measurement rows and source evidence.

For controlled GPU transfer and placement experiments, see the [multi-GPU engineering study](dual-gpu-communication-and-placement.md). Its diagnostic captures, profiling overhead and study tools have separate protocols and requirements; they are not added to normal benchmark aggregates.

Use **Capabilities** for task accuracy after connecting in **Benchmarks**. Select a model, suite and question count, review the answer budget and timeout, then start. Full suites can be lengthy; subsets record their exact seeded selection. Capability tests and validated imports require the helper. The hosted site supports their shared result library/export/comparison. See [capability evaluation](capabilities.md).

After updating Python or UI files, restart the helper and reload its page to use the complete build. The launcher identifies builds with `/api/version` `build_id`, reuses the same build, and can replace an identified idle older build even when the release version is unchanged. Active speed or capability runs are preserved. Use the printed helper URL; its port is separate from your model server's port, and restarting Wattever does not require stopping the inference engine.

After a timeout or cancellation, the helper remains busy while outstanding request workers are alive. Its status explains that it is waiting; new speed and capability runs become available when those workers exit. An external server may still be computing after a client request ends, so check its state before restarting a comparison.
