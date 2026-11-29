# Sharing and continuing benchmark results

The hosted Results view includes a shared catalog built from benchmark JSON files in this repository, alongside results stored in your browser. You can browse shared results without connecting a model provider or entering an API key. Shared entries are read-only; deleting one in the hosted view hides it in that browser and does not delete it from GitHub. Local browser results can be renamed and deleted locally.

Select benchmarks in Results or evaluations in Capabilities, then use **Share** to download individual `<id>.json` files or export a bundle. Split bundles into individual files before contributing. Share provides GitHub upload and pull-request links for both result types; submit reviewed files through GitHub. Benchmark JSON can also be downloaded from Results; browser benchmark JSON import is available in the Results library. Capability imports require the local helper.

## Contribute a benchmark

1. Run a benchmark using the [full helper](getting-started.md) or [browser mode](browser.md). Partial sessions and failures are useful contributions too.
2. In Results, download the benchmark's **JSON**. Review hardware information and all free text, including notes, model names, labels, reproduction fields and compute sources. Public outputs exclude endpoint URLs, credentials and credential environment-variable names; that filtering cannot decide whether your annotations are confidential. Browser results identify their separate client-timed protocol; helper results include sensor/session settings.
3. Sign in to GitHub and open [upload files to results/runs](https://github.com/lpalbou/Wattever/upload/main/results/runs). Upload the single JSON file, named after its `id` with a `.json` extension. If you do not have write access, follow GitHub's fork prompt and propose the change from your fork.
4. Open the proposed pull request. The repository's validation checks run on the contribution. Once merged and the site deployment completes, the shared catalog updates automatically.

For a command-line contribution, fork and clone the repository, create a branch, and copy the single result file to `results/runs/`. Run `python tools/validate_results.py results/runs/<id>.json`, then `git add results/runs/<id>.json`, commit, push your branch and open a pull request. Stage the specific result file so unrelated local files and deletions are excluded.

For a linked machine comparison, contribute every member listed in `comparison_group.run_ids`, including its root run. **Open machine benchmark** then selects the available members together in Results. The files retain separate engines, settings and sessions; a group does not turn externally queued requests into parallel backend execution. Use clear labels and optional public `tags` for the GPU, engine, model, quantization and technique; tags appear with the run's scientific metadata. Review notes and recorded runtime observations alongside requested/reported/effective settings. See [machine comparison linking](api.md).

To keep one entry per machine configuration, merge its benchmarks before contributing: tick them in Results and choose **Merge into one…**, or use the helper's [consolidation route](api.md). Publish the resulting single JSON file and remove the superseded source entries from the active catalog. Engine-specific results, settings and provenance remain inside the benchmark's sessions, `engine_groups` and source metadata. Consolidation preserves measurement rows and does not change the backend's concurrency behavior.

## Share an evaluation set (speed, capabilities or both)

An evaluation set keeps one setup's speed benchmark and capability suites together; see [quick and full evaluations](capabilities.md#quick-and-full-evaluations). In **Share → Evaluation sets**, open a set and choose **Download Speed**, **Download Capabilities** or **Download Both**. The bundle contains the set manifest, limited to the shared results, and the public export of each result. Endpoint URLs and credentials are excluded as for individual files; review labels and notes as usual.

To exchange results directly between helpers, use **Import set bundle**. Capability results are re-scored, speed results are validated, and a speed bundle and a capability bundle of the same set are merged into one set.

To contribute, split the bundle into files and open one pull request:

```sh
python tools/split_evaluation_bundle.py my-set-speed-capability.json
python tools/validate_results.py results/evaluations/<set-id>.json results/runs/<id>.json results/capabilities/<id>.json
git add results/evaluations/<set-id>.json results/runs/<id>.json results/capabilities/<id>.json
```

The split tool writes `results/evaluations/<set-id>.json`, `results/runs/<id>.json` and `results/capabilities/<id>.json`, and refuses to overwrite a different file with the same name. The validator checks that every result listed in a manifest is present and carries the set tag. To share only speed or only capabilities, export that part; the manifest then lists only those results. Each file also stands on its own: contributing a single benchmark or capability run follows the sections above.

## Open a model comparison

Use `?compare=<benchmark-id>,<benchmark-id>#results` on a source-checkout helper or the hosted site to open two to eight catalog entries together. The link selects their shared model IDs, one concurrent client, both speculative-decoding modes, and separate prefill/decode charts for each model. Choose other metrics or query counts in Results. All referenced benchmark IDs must exist in that catalog; a link containing unknown IDs is ignored without fetching arbitrary resources.

For example, [compare the single and dual RTX 5070 Ti configurations](https://lpalbou.github.io/Wattever/?compare=20261102-041639_rtx-5070-ti_6b6060174b,20261103-100532_rtx-5070-ti_0a91ddc850#results). Shared model IDs do not establish identical weights or settings: review quantization, engine, reasoning, MTP, token counts and timing definitions. The [dual-card report](two-5070-ti-comparison.md) covers 180 attempted normal cases, with 179 successes and one native Qwen35 timeout, and 13 shared model IDs against the single-PNY benchmark. Standalone diagnostics and profiled captures remain separate. Historical LM Studio localhost timings and explicit-IPv4 timings retain their observations, without a guessed latency correction.

Selected primary conditions remain selected when consolidation creates engine-specific views. Explicitly cleared selections and engine or storage subsets retain their choices. Partial experiment metadata identifies planned cases that have no observations.

## Add missing tests later

Same-file additions and repairs support managed LM Studio and generic helper endpoints. Reconnect the matching external endpoint in Benchmarks before using Results; connection details are not stored in public files, and model loading stays with the engine operator. Browser experiments require a new run. Separate-file resume is managed-only.

A benchmark does not need every planned case before you contribute it. To complete or extend a helper benchmark later, download its JSON and put it in the local helper's `results/runs/` directory using its `id` as the filename. Connect its engine in Benchmarks. In Results select it and choose **Add / rerun tests**. Existing models are preselected; select the models, sizes and query counts you want, review the preview, and choose **Add missing tests**. Existing terminal cases are preserved. Increase **Total repeats per test** to append repeats. To replace one specific measurement, choose its entry in **Tests to update**; previous attempts remain in history. Select **Retry failed tests** explicitly if you also want to retry failures and skipped cases.

The helper checks hardware, selected GPU/driver and corpus for compatibility. Managed additions also check LM Studio version; external repairs require the saved endpoint identity and a fresh connection. Start a separate benchmark when required conditions differ or cannot be verified. The same file records the added session and the helper saves a backup before modifying it. To update a contribution, submit the updated file with the same ID in a pull request; the saved cases travel with it. Do not manually edit measurements or replace failures with zeroes.

Browser mode can import and display JSON but cannot continue an existing benchmark. Its provider controls model execution and context. See [measurements and sessions](measurements.md) for retry, replacement and comparison rules.

## Reproducibility metadata

Hardware inventory describes the benchmark client. For remote inference, the result retains client inventory separately and does not claim it describes the server. Include public engine/version, model revision, quantization, actual context/KV settings, MTP draft count and runtime placement when known. Optional reproduction fields are marked `user_reported`; they do not configure the engine.

Only add compute claims with a source, arithmetic precision, execution path, dense/sparse distinction and peak/measured/estimate classification. INT precision uses TOPS; floating precision uses TFLOP/s. A claim is not a Wattever measurement. PCIe encoding ceilings are not measured DMA bandwidth, and idle link state can differ from loaded state. Compare client timings, provider timings and cache usage using their separate provenance; unknown cache usage is not zero. See [measurement definitions](measurements.md).

## Capability results

Use **Capabilities → Export JSON** for one or more capability runs. These use `benchmark_kind: capability`, their own schema 1 and `results/capabilities/<id>.json`; keep throughput files in `results/runs/`. A `capability_runs` bundle is convenient for helper import/export; contribute individual run files under their IDs. The hosted catalog supports browsing/export/comparison; tests and validated imports require the helper. The hosted site does not write to GitHub.

Review generated visible answers, prompts, expected answers and source citations, as well as labels/notes and reported settings. Public audit material preserves exact content for dataset/protocol fingerprints and independent rescoring. Privacy-redacted responses are marked and cannot be re-imported as full, independently scored audit answers. Keep a reviewed original if needed.

Import re-scores answers and checks configuration/suite/protocol/subset fingerprints. These establish consistency, not authentication or proof that a model ran. Compare matching evaluation keys with scored/error/truncation counts and requested/reported/unknown effective settings. Automatically resolved opaque IDs and display names identify routes without sharing or hashing connection URLs. Keep the private helper/browser URL-to-ID registry out of contributions. See [capability evaluation](capabilities.md).
