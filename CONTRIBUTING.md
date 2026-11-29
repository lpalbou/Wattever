# Contributing

Share benchmark results by opening a pull request with one JSON file in `results/runs/`. The [sharing guide](docs/sharing-results.md) explains the GitHub upload workflow and how to add missing tests later. Review the file for information you do not want to publish and follow [results guidance](results/README.md). Record model builds, placement and relevant settings so readers can interpret results.

Capability contributions use individual `results/capabilities/<id>.json` files. Preserve full public audit answers, scorer decisions, suite/protocol/subset fingerprints and public configuration identities. Review prompts/expected answers and generated text before sharing. The helper's import independently re-scores and checks consistency; fingerprints do not authenticate execution. Keep dataset licenses/attribution and distinguish Wattever chat adaptations from official benchmark harnesses. See [capability evaluation](docs/capabilities.md).

## Changes to benchmark protocols

Use the benchmark authors’ dataset, prompts, evaluation process and grader wherever possible, and pin their revisions. Document adaptations such as smaller question sets or different generation settings so readers can reproduce the experiment.

For a proposed grading change, run both graders on the same saved responses. Compare item-level decisions against independently adjudicated answers, with the answer key hidden during extraction review. Report corrected grades, newly introduced errors and coverage. Include representative outputs beyond the examples that motivated the change. For a generation change, use matched questions and settings to isolate the change and report its effect separately.

Adopt a departure from the reference when the evidence demonstrates an improvement in the declared metric. Version adopted changes, retain original grades and record the evidence for the decision. Apply the same scoring revision when regrading results from different machines. A new generation protocol requires new inference.

Use the [offline answer audit](docs/capabilities.md#audit-saved-answers-offline) to replay LongBench and MMLU-Pro extraction or compare independently reviewed AIME answers. For rule checkers with multiple metrics, compare each metric and its component verdicts. IFEval, for example, needs prompt-level and instruction-level comparisons for both strict and loose grading.

## Software checks

For code changes, preserve old result readability, distinguish measured values from estimates, and document changes in measurement semantics. Wattever uses the Python standard library and local browser assets. See [architecture](docs/architecture.md), [API](docs/api.md), [changelog](CHANGELOG.md), and [security](SECURITY.md).

Run the software checks applicable to your change:

```sh
python -m unittest discover -s tests
node --check web/app.js
node tests/test_ui.js
node tests/test_endpoint_ui.js
node tests/test_browser_backend.js
node tests/test_capabilities_ui.js
node tests/test_tables.js
python tools/validate_results.py
python tools/update_docs.py --check
```

The optional browser test is `node tests/test_ui_browser.cjs`. State which platforms and real hardware you exercised; software tests cannot establish GPU performance. Follow the [code of conduct](CODE_OF_CONDUCT.md).
