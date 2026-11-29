# Wattever

Wattever benchmarks LLM endpoints across prompt sizes, models and simultaneous query counts, and compares successes and failures in a browser UI. Connect the local Python helper or hosted browser to an OpenAI-compatible streaming Chat Completions endpoint, including Strata, llama.cpp and LM Studio. The helper also offers managed LM Studio model loading and optional local GPU power measurements. Wattever uses Python 3.9+, the Python standard library and local JavaScript without a package installation or CDN.

The interface has five tabs: **System** for hardware inventory and live readings, **Benchmarks** for configuring and running workloads, **Results** for analysis, **Capabilities** for task evaluations, and **Share** for result exchange. System monitoring is independent of the inference connection in the local helper. See [sharing results](docs/sharing-results.md) for JSON and GitHub contributions.

## Browser quick start

Open [Wattever on GitHub Pages](https://lpalbou.github.io/Wattever/), start an OpenAI-compatible server, enable its CORS support, and use **Connect** to select models and run tests. Browser and server permissions can affect access to a local endpoint. See [Browser mode](docs/browser.md) for settings, storage, privacy and measurement limits.

## Full local helper quick start

1. Start your inference engine and load a model. For managed LM Studio operation, install LM Studio, download models and run `lms bootstrap` once. Other endpoints do not need LM Studio.
2. Download and extract the [Wattever 2.7.0 source archive](https://github.com/lpalbou/Wattever/releases/download/v2.7.0/Wattever-2.7.0.zip), or clone the repository. Use the matching documentation and source version.
3. On Windows run `Wattever.bat`; on macOS run `Wattever.command`; on Linux run `sh Wattever.sh`. Alternatively run `python -m wattever.server` from the repository.
4. Open the displayed local URL. It opens on **System**, where **Benchmark this machine** guides you in four steps: measure speed, capabilities or both (quick or full); connect LM Studio on this computer or an OpenAI-compatible server; tick one or more models; review and start. Each model's results are saved together as one evaluation that you can share. For every option, use **Benchmarks** directly: choose **OpenAI-compatible endpoint**, enter your API base URL and use **Connect**. Wattever identifies the endpoint where evidence is available and supplies its display name automatically; no manual label or ID is required. Enter a model ID manually if discovery is unavailable. Select each desired prompt size and concurrent query count independently, then start. Leave the server running until the benchmark finishes.

See [Getting started](docs/getting-started.md) for both provider modes and [Measurements and sessions](docs/measurements.md) for interpretation. The external inference engine controls model loading, quantization, context, KV cache, GPU placement and speculative decoding. With Strata Control, start the server and load the model there; connecting Wattever does not start or switch Strata models. Generic endpoint power measurements require an explicit assertion that inference runs on the benchmark computer; remote inference power remains unavailable.

**Results** has three views in order. **Overview** describes the selected system and, for each model, its peak prefill and decode speed, how both change as prompts grow, the longest prompt that completed, and what happens with concurrent queries; any figure opens its graph. **Graphs & comparisons** is driven by a control panel of toggle buttons: tick any metrics (each gets its own chart), choose whether to plot against prompt length or concurrent queries, tick the query counts or prompt lengths to draw as separate lines, tick models, and colour the curves by model or by benchmark. Hover a chart to compare every line at that point. **Tables & CSV** exposes numerical results and raw repeats. See [Concurrency comparisons](docs/concurrency.md).

The local helper supports **Add / rerun tests** for managed LM Studio and reconnected external endpoints. One JSON file stores each benchmark. Review it before publication; see [results guidance](results/README.md).

Benchmarks of one machine merge into one: tick them in Results and choose **Merge into one…**. Wattever recognizes the machine, including for endpoint benchmarks saved as remote, explains what cannot join, and can undo the merge. Consolidation preserves engine/session settings and exact measurement rows. Conflicting known GPU board identities remain separate even when the GPU chip name matches; legacy unknown board metadata stays unknown.

The **System** tab's collapsed **This machine** header shows CPU, GPU, RAM and per-card VRAM. Expand it for grouped compute, storage, transfer and platform cards; full names and probe methods stay accessible. Compatible saved transfer captures retain their original date and are labeled **Saved capture**.

System also provides colored utilization and memory gauges with sparklines and a history explorer. The helper records the machine every second for as long as it runs, whether or not System is open, and keeps the last 24 hours on this computer in the gitignored `results/.telemetry/`, so you can check what happened at a given time. Select metrics or a preset, choose a window from 1 minute to 24 hours, step to an earlier interval or go to a date and time, overlay compatible units, pause history, or inspect samples with the pointer or time slider. Axes and readouts show local clock times, with the date when it is not today. Long windows average the 1-second readings and the readout adds the peak. Relative overlay scales each metric to its own visible peak; it compares trends rather than physical magnitudes. Sampling gaps and times when the helper was not running remain empty. The browser-only site requires the local helper for sensors.

GPU, memory, storage and engine-setting badges summarize recorded conditions. Storage types use **HDD**, **SSD** and **NVMe**; unknown types stay unclassified. If an experiment contains alternative storage observations, **Compare recorded storage** selects the measured variants. Installed drives and storage probes alone do not create inference variants. See the [RTX 5060 Ti Strata comparison](docs/5060-ti-storage-comparison.md) for the measured gains and conditions.

The [two RTX 5070 Ti comparison](docs/two-5070-ti-comparison.md) records 180 normal cases across LM Studio and native Strata, with matched throughput, energy, drafting and per-card thermal observations.

The [vLLM on two RTX 5070 Ti cards](docs/vllm-two-5070-ti.md) study serves NVIDIA's NVFP4 Qwen3.8-27B with vLLM against LM Studio, with the memory settings for a 188,832-token context pool, prefix reuse, tensor versus pipeline parallelism and energy per batch.

The separate [prefill scheduling study](docs/prefill-scheduling-and-concurrency.md) measures fair-admission tradeoffs, independent GPU replicas and Q8-cache context capacity, with raw diagnostic timing/power evidence and reproducible configurations.

The [GLM-5.3-Flash study](docs/glm53-flash-comparison.md) reports preliminary Maya-XS measurements from the existing NVMe, actual pinned expert memory and descriptive Flash-Next comparisons. Optimization and quality results remain separate.

The [multi-GPU communication and placement study](docs/dual-gpu-communication-and-placement.md) examines execution strategies with separate diagnostic protocols. Transfer microbenchmarks and profiled inference captures stay separate from the normal benchmark library. Study tools have their own platform and dependency requirements.

The hosted Results view also includes a shared catalog that you can browse without connecting a model provider. See [sharing results](docs/sharing-results.md) to contribute your benchmark or add missing tests later.

## Capability tests and live telemetry

The helper's **Capabilities** tab runs original Core tasks and pinned GSM8K, ARC-Challenge and MMLU-Pro test questions. MMLU-Pro offers its full 12,032-question split or a fixed 64-question sample balanced across 14 subjects. Choose a deterministic subset or the full suite and compare auditable rule-scored answers. These are zero-shot chat adaptations, separate from official leaderboard scores and intelligence rankings. Requested reasoning, reported MTP/quantization and unknown effective settings remain distinct in public model/endpoint configuration fingerprints. See [capability evaluation](docs/capabilities.md) for scoring, dataset licenses and uncertainty.

The [Flash-Next accuracy collection](docs/flash-next-quality.md) compares UD-IQ4_XS and IQ3_S on the same ARC64, GSM64 and MMLU-Pro64 samples, with inspectable answers and complete question coverage, separately from throughput measurements.

The [experiment checkpoint](docs/experiment-status.md) brings together the completed dual-5070 results and distinguishes them from GLM-5.3-Flash preparation, which has no inference measurements yet.

Its visual dashboard combines strict pass rate, correct/planned and coverage tiles with category bars, an outcome ring and repeat comparisons. Select a chart to filter the paginated question-by-repeat matrix, then open a cell to inspect the question, expected output, model response and rule explanation. Matching evaluation protocols support paired comparisons that exclude unscored requests. A format mismatch or request error is shown distinctly from a passed answer; inspect the evidence before drawing conclusions about reasoning.

Local runs can display CPU/GPU utilization, RAM/VRAM usage, available temperatures, GPU clocks and power. On supported NVIDIA systems, measurements cover all detected cards with individual readings and combined GPU board power. Concurrent requests share one group energy window, so overlapping request energy is not added together. CPU/system power estimates remain labeled separately from measured GPU power; they are not wall-meter readings.

Saved telemetry includes a bounded recent history and whole-run observed means/peaks/coverage; early/late changes are observations, not a throttling diagnosis. Results charts separate selected metrics into individual graphs. The hosted site can browse/export/compare shared capability results; launching tests and validating capability imports require the helper.

## Documentation

[Documentation index](docs/README.md) | [Architecture](docs/architecture.md) | [API](docs/api.md) | [FAQ](docs/faq.md) | [Troubleshooting](docs/troubleshooting.md) | [Changelog](CHANGELOG.md) | [Contributing](CONTRIBUTING.md) | [Security](SECURITY.md)

## For AI agents

Register and use the [Wattever agent skill](skills/wattever/SKILL.md) to operate the local API. Copy `skills/wattever/` from the version you use into your agent's skills directory.

Wattever is [MIT licensed](LICENSE).
