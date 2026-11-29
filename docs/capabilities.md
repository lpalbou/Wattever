# Capability evaluation

New question subsets use versioned SHA256 ranking of the selection seed and stable item IDs, independent of Python's sampling implementation. Historical Python-sampling records remain readable. Each run also records the exact selected IDs and their digest.

Use **Capabilities** to compare rule-scored task accuracy separately from throughput and power. Connect an endpoint in **Benchmarks**, then choose a model, suite, question count, seed, repeats and generation budget. Its display name and opaque route identity are supplied automatically. Launching tests and validating capability imports require the local Python helper. The hosted site can browse, export and compare shared capability results; it does not launch capability inference or import unvalidated capability files.

## Bundled suites

| Suite ID | Questions | Evaluation |
| --- | ---: | --- |
| `wattever-core-v1` | 24 | Original arithmetic, logic, typed JSON, instruction, retrieval and code-output tasks; four per category |
| `gsm8k-test-chat-v1` | 1,319 | GSM8K test split; zero-shot chat with final numeric-answer matching |
| `arc-challenge-test-chat-v1` | 1,172 | ARC-Challenge test split; zero-shot chat with generated answer-letter matching |
| `mmlu-pro-test-chat-v1` | 12,032 | MMLU-Pro test split, 14 subjects and up to ten choices; zero-shot generated letters |
| `mmlu-pro-balanced64-chat-v1` | 64 | Fixed category-balanced MMLU-Pro subset, four or five questions per subject; zero-shot generated letters |

### Versioned scoring

Suites marked v2 use `wattever-rule-scorers-v2`. Saved v1 results keep their original scores; v1 and v2 results are never paired.

| Suite ID | Items | What it measures | Recommended settings |
| --- | ---: | --- | --- |
| `mmlu-pro-direct-v2` | 12,032 | All MMLU-Pro test questions with a single-letter answer and no chain of thought. Its size makes small paired differences between quantizations or engines of one model detectable. | reasoning `none`, `max_tokens` 4096 |
| `mmlu-pro-direct-balanced1400-v2` | 1,400 | 100 questions per subject, for slower machines. Detects paired gaps of roughly 2–3 points. | reasoning `none`, `max_tokens` 4096 (models still work calculations out visibly; a 256-token budget cut off half the answers of Qwen3.8-Flash-Next) |
| `ifeval-v2` | 541 | IFEval verifiable instructions. The headline is prompt-level strict accuracy; the summary also reports prompt-level loose and instruction-level strict/loose scores. | reasoning `none`, `max_tokens` 4096 |
| `longctx-retrieval-v2` | 60 | Deterministic multi-needle retrieval at about 16k, 32k, 64k and 96k tokens (64k–380k characters). Each size has 5 single-code, 5 four-code and 5 three-vault prompts. | reasoning `none`, `max_tokens` 256; load at least 128k context |

**LongBench v2 (`longbench-v2-le64k-v3`).** The 191-question subset uses the authors' zero-shot prompt and pinned answer extractor. It reads the first exact `The correct answer is (X)` declaration, or the first `The correct answer is X` declaration when no parenthesized form matches. This retains the reference extractor's behavior when a response changes its mind. Wattever applies its visible-answer and output-limit rules and uses its own subset, sampling and generation budget. [LongBench v2 reference implementation](https://github.com/THUDM/LongBench/blob/2e00731f8d0bff23dc4325161044d0ed8af94c1e/pred.py#L54)

**How v2 grades:**
- It scores only the visible final answer. Text up to the last `</think>`, an unterminated `<think>` block, and gpt-oss/harmony analysis channels are removed. A `reasoning_leak` flag records that this happened.
- **Multiple-choice answers** are taken from the **last** answer statement anywhere in the reply. Recognised forms:
  - an `Answer:` label, followed by the letter in any case, with optional Markdown, brackets or `<X>`;
  - "the (correct) answer/option/choice is X";
  - "Option X";
  - a reply that is only a letter, or a letter followed by its option text ("B. Paris");
  - `\boxed{X}`.

  Outside an explicit `Answer:` label, only a capital letter counts, so the article "a" is never read as option A. The letter must be followed by punctuation or the end of the line, so "Answer: I believe…" is not read as option I. Hedges such as `B, C`, `(B) or (C)`, `B/C` or "B, but it could be C" are format failures, and so is a letter outside the item's choices.
- **Numeric answers** use the last balanced `\boxed{}`, else the last `####` line, else the number right after the last "answer". Simple LaTeX wrappers (`\text`, `\textbf`), `$`, `**`, thousands separators, a leading `m+n=` and a trailing period are stripped. Nothing is evaluated symbolically.
- Long-context answers must list every requested seven-digit code and no other seven-digit number, so dumping every candidate code doesn't pass. The summary records recall.
- A `length` finish is always incorrect. Summaries add `reasoning_observed`, which counts answers that used reasoning tokens even when reasoning `none` was requested.

**BFCL v4 (`bfcl-v4-ast600-v2`).** 600 single-turn entries from the Berkeley Function Calling Leaderboard:

| Categories | Entries each |
| --- | ---: |
| simple, multiple, parallel, parallel-multiple | 100 |
| live simple, live multiple, irrelevance, live irrelevance | 50 |

- **Selection:** per-category SHA-256 rank, via `tools/build_bfcl_subset.py`.
- **Request:** entries are sent as BFCL's native function-calling (FC) mode does it: the original messages, no system prompt, and the functions converted to OpenAI `tools` (`.` becomes `_` in names, plus the Python 3 hint).
- **Grading:** the streamed `tool_calls` are graded with BFCL's own AST checker (`wattever/bfcl_ast.py`, vendored from gorilla commit `6ea57973`). Irrelevance passes only when no tool call is made. Public exports preserve exact tool-argument literals already present in the pinned public fixture so those calls can be verified.
- **What a failure means:** a tool call written as text inside the answer counts as a failure, as in official FC mode. The summary's `tool_calls_in_text` counts these, so an engine whose tool parser is off is visible.
- **Agreement with the official checker:** 4,800 generated outputs, zero disagreements.
- **Comparing with the leaderboard:** compare per category with its per-category numbers. The 600-item total is not the leaderboard's overall score.

**SuperGPQA hard (`supergpqa-hard600-v2`).**
- 600 of the 7,050 hard questions, a population-proportional SHA-256 sample (`tools/build_supergpqa_hard.py`), asked with the official zero-shot prompt.
- Published hard accuracy:

| Model | Hard accuracy |
| --- | ---: |
| gpt-oss-20b | 45.2% |
| Qwen3-235B-A22B | 40.3% |
| QwQ-32B-preview | 34.1% |
| Qwen2.5-32B-Instruct | 22.1% |

- Wattever's letter extraction differs from the official one in a few edge cases. It reads lowercase answers and the last answer statement, and it rejects hedges such as "B or C". The official extractor instead picks the first letter of a hedge and maps bare option text to a letter.

**IFEval port.** The IFEval checkers are a port of google-research `instruction_following_eval` at commit `e6890f85`. Wattever bundles no NLTK, which changes two things:
- Sentence counting uses the official module's own rule-based splitter instead of the Punkt model.
- Capital-word counting uses a regex tokenizer.

Language detection uses vendored langdetect 1.0.9 with a fixed seed. A differential test against the official code agreed on 8,113 of 8,115 synthetic checks. The two differences were letter-frequency prompts for `#` and `!`. The upstream checker substitutes a random letter for these characters. Wattever counts the character requested by each prompt. [IFEval letter-frequency checker](https://github.com/google-research/google-research/blob/e6890f85757dd84e27ca6df2dd30651dafad28e0/instruction_following_eval/instructions.py#L1337-L1346)

**Sampling.** Capability starts accept `top_k`, `min_p`, `presence_penalty` and `repetition_penalty`. They are sent and recorded in the evaluation fingerprint only when set. Otherwise each engine applies its own preset, so set them explicitly when comparing engines at temperatures above 0.

**Comparisons.**
- The paired test reports an exact two-sided McNemar p-value on first-repeat items that only one run answered correctly. A request that failed on one side counts as incorrect there.
- Comparisons warn when coverage differs by more than one point, or when only one run shows reasoning tokens (one engine reasoned despite `none`).
- The summary's `reasoning_observed` also counts answers whose billed completion tokens far exceed the visible text.
- A run stops when its first three requests all fail, so a rejected setting (for example HTTP 400 for `none`) doesn't produce a run of errors.
- Imported runs must reproduce every recorded score with identical types.

The external test splits are bundled for offline use. GSM8K is pinned to upstream revision `3101c7d5072418e28b9008a6636bde82a006892c` under MIT. ARC uses the `ARC-V1-Feb2018` archive's Challenge test member under CC BY-SA 4.0. The loader checks each extracted file's exact SHA-256 and item count before registering a suite. Source links, hashes, archive member, attribution and licenses are in [dataset provenance](../corpora/capabilities/README.md). The archive ETag records source provenance; it is not the extracted file's cryptographic checksum.

MMLU-Pro is pinned to dataset revision `b189ec765aa7ed75c8acfea42df31fdae71f97be`, whose dataset card declares MIT. Its bundled JSONL preserves question text, options, keys and subjects while excluding gold chain-of-thought explanations. The separate balanced 64 suite selects questions by stable ID and subject using seed `73129`; no answer or model result determines selection. It defaults to **Full suite**, which tests all 64 questions. Its subject weighting differs from the full 12,032-question test split. Subsampling that 64-question suite again does not preserve its guaranteed four-to-five questions per subject.

The Capabilities interface initially selects the balanced 64-question suite when it is available, and preserves an available selection on refresh. The API has separate defaults; see [API configuration](api.md).

Both MMLU-Pro suites use zero-shot chat and generated final answer letters. They are separate from the official five-shot chain-of-thought protocol and its leaderboard scores. Full suites can be expensive: imports and suite registration allow at most 20,000 questions, with existing limits of 200,000 characters per prompt and 20 million total prompt characters.

**AI2 ARC-Challenge** contains grade-school multiple-choice science questions. It is distinct from the [ARC-AGI grid-reasoning benchmark](https://arcprize.org/arc-agi/1). The dashboard identifies its task type explicitly. A high score on this science-question suite is not an ARC-AGI score or a general intelligence rating. See the [AI2 dataset description](https://huggingface.co/datasets/allenai/ai2_arc).

These are versioned Wattever chat adaptations. GSM8K uses a zero-shot final `#### <number>` answer rather than a published few-shot harness. ARC normalizes option labels to letters and grades generated `ANSWER: <letter>` output rather than option likelihoods. Different prompts, sampling, item selections, output budgets and graders can change results. Do not equate these scores with official leaderboard or other harness scores. Public tasks may have appeared in training; none of these suites measures IQ or establishes a general intelligence ranking. Core is a small functional probe with a possible ceiling effect. For a more demanding comparison, choose MMLU-Pro or another relevant published suite and inspect the exact questions and coverage; difficulty alone does not validate a score as a measure of general intelligence.

## Run and compare

1. Start the inference engine and load the intended model. Connect it in **Benchmarks**; no manual endpoint ID or label is needed. Use an optional canonical model ID if its served alias is ambiguous. An advanced **Display name** override can clarify an ambiguous detected name; keep it public and free of connection URLs or credentials.
2. Record quantization, model revision, engine/version, context/KV settings, reported reasoning and MTP where known. Configure actual settings in the engine. An omitted or unknown field does not mean disabled.
3. Open **Capabilities**, select the model and suite, and choose a subset or **Full suite**. The seed selects a deterministic subset; its exact IDs and digest are recorded. Use the same selection and evaluation settings across comparisons. Full suites can take substantial time and provider usage.
4. Review total generation tokens, optional deadline and repeats. Capability generation settings are independent of the speed benchmark. The default budget is 32,768 tokens for thinking plus final output, with no wall-clock deadline (`0`). This is a ceiling, not a request to generate that many tokens. The server's loaded context and provider limits can impose lower limits. Use Stop to cancel, or set an explicit item deadline when needed. The UI defaults requested reasoning to **None**; **Provider default** omits that API field. Unsupported reasoning requests fail visibly. A short total budget can truncate reasoning before a final answer appears. Inspect the observed reasoning, token usage, output-limit count and coverage; a requested reasoning setting does not prove the engine honored it. Keep budgets consistent across comparable configurations and report deliberate budget changes as separate evaluations.
5. Start the test. One request runs at a time, with a fresh chat per item/repeat. No model load/unload or MTP command is sent. Local CPU/RAM/GPU telemetry is available only after explicitly confirming inference runs on this computer, including when using an LM Studio endpoint.
6. Open a saved result to explore its dashboard. Select category bars, outcomes or repeats to filter the question matrix, then select a cell to inspect the prompt, expected output and visible response. Select multiple results for configuration comparisons. Different evaluation keys indicate different experiments.

Requested sampling is recorded, including temperature, optional top-p and reasoning effort. The seed always determines question selection. **Also send seed to the inference API** is off by default; with `send_seed: true`, it additionally requests `seed + repeat` for generation. Top-p defaults to omitted, and a blank temperature omits that parameter. The endpoint's determinism and effective settings are not independently verified. Repeats expose response variation on the same questions and do not create independent new questions. A provider can change its served weights or routing without changing its public alias; record any known changes as a new configuration.

## Quick and full evaluations

To evaluate a setup (one model on one engine and machine, with fixed settings), use **Benchmark this machine** on **System**, which also takes several models and can run speed only or capabilities only, or choose **Evaluation → Quick evaluation** or **Full evaluation** in **Capabilities** instead of a single suite. Wattever then runs, one after another:

1. an optional speed benchmark of the same model and connection, testing both one query and two simultaneous queries at every prompt length, saved in `results/runs/` like any benchmark;
2. six capability suites, each saved in `results/capabilities/`.

| Speed setting | Quick | Full |
| --- | --- | --- |
| Prompt lengths (tokens) | 512, 5k, 20k, 80k | 512, 5k, 10k, 20k, 40k, 80k, 120k |
| Simultaneous queries | 1 and 2 | 1 and 2 |
| Measured repeats per case | 1 | 2 |
| Measured tests per model | 8 | 28 |

Both profiles allow up to 256 output tokens per measured speed query. Profiles starting with version 3 send an untimed 512-token-target warm-up at each query count before the first measured 512-token case. Each warm-up query uses a fresh prompt nonce and an eight-token output cap. Other cases keep the short warm-up after a new load. Resumed sets keep the workload and version saved in their manifest. See [speed measurements](measurements.md) for TTFT and prefill definitions.

Profiles starting with version 4 allow at least 16,384 generation tokens per capability answer, including reasoning when requested. With reasoning off, every suite uses temperature 0. With reasoning on, it uses temperature 0.6, top_p 0.95, top_k 20 and a sent seed. Profile version 5 uses the pinned LongBench reference extractor. Resuming a set uses the suite IDs stored in that set.

| Suite | Quick, reasoning off | Quick, reasoning on | Full | Budget off / on |
| --- | ---: | ---: | ---: | ---: |
| IFEval | 200 | 200 | 541 | 16,384 / 16,384 |
| MMLU-Pro balanced | 400 | 200 | 1,400 | 16,384 / 32,768 |
| LongBench v2 (≤64k) | 191 (all) | 100 | 191 | 16,384 / 32,768 |
| AIME 2025–2026 | 60 (all) | 60 | 60 (×2 with reasoning) | 16,384 / 40,960 |
| BFCL v4 AST | 300 | 300 | 600 | 16,384 / 16,384 |
| SuperGPQA hard | 200 | 100 | 200 | 16,384 / 32,768 |

Subsets come from the seeded ranking, so every model answers the same questions, and a smaller subset is contained in a larger one: reasoning-on questions are a subset of reasoning-off questions, and quick questions are a subset of full ones. A full result can therefore be re-scored on the quick questions. Checked against seven full local runs, the quick subsets kept every model's rank on MMLU-Pro, AIME, BFCL and SuperGPQA. IFEval moved by 2 points on average (at most 5), so IFEval separates groups of models, not models within a few points. LongBench at 100 questions reordered models, so it runs in full when reasoning is off. A quick evaluation separates model tiers; use the full profile to rank models within about 3–5 points.

BFCL measures single-turn function calling. It does not measure multi-step agentic work.

The guided panel on **System** shows elapsed time and estimated time left for the current model and the whole batch. Estimates appear once the helper has enough observed pace for the remaining work. Later suites and models can take more or less time. **Pause** finishes the current speed test or capability answer and holds the queue. Elapsed time freezes when the pause takes effect. Select **Resume** in System to continue from that point while the same helper is running. During a pause, the batch keeps its place and reserves the bench.

Each result file carries an `evaluation_set` tag (set ID, profile and version, step, label). A manifest in `results/evaluations/<set-id>.json` lists the steps and their result IDs. The set and its scores appear under **Share → Evaluation sets**. A failed step does not stop the following suites. **Stop** cancels the current step and skips the remaining work. After stopping or restarting the helper, reopen each set in Share, reconnect the same endpoint, and resume its unfinished steps. A resumed capability suite carries forward saved answers when the model configuration and protocol match. Results run separately can be linked afterwards by selecting them in Results and Capabilities and choosing **Group selected results into a set**.

For guided runs with **LM Studio on this computer**, Wattever plans each capability suite's context from its longest selected prompt, the full output budget and template headroom. It verifies the loaded window before sending questions. If tokenization needs more room, it can grow the window and retry the current question within the model's reported limits. The saved result includes this context setup. When a model or server cannot fit the workload, the affected suite shows a context or load error and the remaining suites continue. For an OpenAI-compatible endpoint, set the context in the server. Wattever checks reported limits when available and displays context errors returned by the engine.

## Explore a result

The overview keeps score and coverage together. Its header shows selected questions versus total suite questions, repeat count, and the descriptive first-repeat 95% interval when recorded. Subset scores are labeled as subsets; a 50-question sample is not the full 1,172-question ARC-Challenge test split. Small samples and scores near the ceiling can limit the ability to distinguish configurations; inspect the questions, coverage and paired evidence rather than comparing headline percentages alone.

The dashboard includes:

| View | What it shows |
| --- | --- |
| **Strict rule pass rate** | Passed attempts divided by graded attempts; request errors are excluded |
| **Correct / planned** | Passed attempts divided by every planned attempt, including unfinished work |
| **Evaluation coverage** | Graded attempts divided by planned attempts |
| **Issues to review** | Rule mismatches, output limits and request errors, with distinct outcomes |
| **Capability profile** | Category pass rates with passed/graded and graded/planned counts |
| **Outcome breakdown** | A ring and legend separating passes, rule mismatches, output limits, request errors, cancellation, ungraded and unrecorded attempts |
| **Consistency across repeats** | Per-repeat pass rates and questions whose recorded pass/fail outcome changed |

Select a chart segment, category bar or repeat point to filter the **Question explorer**. Combine category, outcome, repeat and text filters; **Clear filters** restores the full selection. The matrix places questions in rows and repeats in columns, with 12 questions per page. Symbols and outcome labels accompany colors. Unrecorded cells are visible rather than counted as failures.

Select a cell to open its evidence inspector. The question appears above expected and actual output, followed by a human-readable explanation of the recorded rule. Copy controls and previous/next navigation help review matching attempts. **Grading evidence & request metadata** contains the raw grading, normalization, usage and timing fields in a collapsed panel. Model responses remain inert text; inspecting them executes no generated code.

An exact-rule mismatch can be a format failure. For example, if the task requires only `528`, the response `The answer is 528.` fails the exact-text rule despite containing the expected number. Inspect the required output and grading explanation before concluding that the model failed the arithmetic. The dashboard presents the recorded decision; it does not relax the rule or add a model judge.

Completed answers are saved atomically. Transient permission failures during file replacement use bounded retries without repeating model requests. A persistent save failure stops the run; completed, missing and failed observations remain distinct.

Live results update as attempts finish while preserving question filters and input focus. You can inspect another saved result without being redirected to the active run. Older files that contain only aggregate scores are labeled **Reported summary only**; question evidence is not reconstructed from their totals.

For API clients, fetch the full run and its suite manifest once through `/api/capabilities/runs/<id>`, then consume `/api/capabilities/events?cursor=<cursor>`. Apply result updates by item ID and repeat, retain the returned cursor, and refresh the final saved result after completion. This avoids repeatedly transferring the full question manifest. See the [API reference](api.md) for request and event routes.

## Compare configurations

Select results in the library and choose a baseline. Overall and category bars show recorded pass rates with their graded denominators. A paired change is available only when evaluation fingerprints and declared suite, scoring, selected questions, sampling and answer-budget settings match. Otherwise the bars remain descriptive and the dashboard marks the paired result **Not comparable**.

The paired percentage-point change is the compared result minus the baseline, using only matching item-ID/repeat pairs graded in both runs. Wins, losses and ties describe those same scored pairs. Errors, cancelled requests, ungraded records and missing observations do not become losses. Different repeat counts can leave unmatched observations outside the paired calculation. This paired change can differ from subtracting overall pass rates when the runs have different graded coverage.

Repeat variation means that scored pass/fail flags changed for the same question. A request error followed by a pass is an availability difference, not evidence of answer variation. The dashboard introduces no new scoring protocol or independence assumption; use the statistical context below when interpreting gaps.

## Grading and uncertainty

Scorers are deterministic and auditable. Exact text ignores surrounding whitespace. Typed JSON rejects duplicate keys, non-finite values, extra keys and value/type mismatches. Numeric final answers use decimal comparison with validated number formatting. Multiple-choice scoring checks the final answer label. No model judge or generated-code execution is used.

Only visible final-answer content is scored; streamed reasoning is not treated as the final answer. A successfully completed stream retains its finish reason, usage and observation metadata even when no final answer appears. Empty final output at `finish_reason: "length"` is an output-limit failure; empty final output at normal completion is a failed task answer. Neither is a transport error. `finish_reason: "length"` is scored incorrect even when a partial answer resembles the expected result. Transport errors and cancellation are unscored and counted separately. A configured positive request deadline stops the evaluation; the helper cannot verify provider-side cancellation. It blocks another benchmark while its request worker remains active. Inspect the engine before restarting.

`accuracy` and `percent` divide correct answers by scored observations, excluding unscored errors. Always inspect `planned`, `attempts`, `scored`, `errors`, `cancelled` and `truncated`. `penalized_accuracy` divides correct answers by all planned observations; unfinished work reduces it. Category and per-repeat statistics accompany the total.

The 95% Wilson interval uses distinct scored items from the first repeat only. It is a descriptive binomial approximation: questions may be correlated and are not a representative sample of intelligence. Repeated responses are dependent observations. An interval is not a significance test between models, and overlapping or non-overlapping intervals alone do not establish a ranking. Compare matching suite/subset, scoring version, token budget and sampling settings, with coverage and failure rates visible.

### Audit saved answers offline

Run the audit on the original finished capability JSON from each machine, using the same Wattever revision. It accepts legacy LongBench (`longbench-v2-le64k-v2`), direct MMLU-Pro v2 and AIME 2025–2026 v2 captures. The report gives item/repeat outcomes, paired scores, both directions of score change, and coverage. Use the local capture from `results/capabilities/` if a shared export has redacted an answer.

```sh
python tools/regrade_capabilities.py path/to/longbench-capability.json
python tools/regrade_capabilities.py path/to/longbench-capability.json --write-run path/to/existing-output-directory
python tools/regrade_capabilities.py path/to/mmlu-pro-capability.json
```

LongBench replay uses the same scoring rules as `longbench-v2-le64k-v3`. The optional standalone result preserves the original observations and generation settings, carries a new identity and records the source digest for traceability. Write it outside `results/` and treat it as private because it contains raw responses. For publication, use the regular Wattever export and review the exported answers. Compare results with matching evaluation keys. The MMLU-Pro report applies a pinned authors' API extractor to direct-answer captures. The authors' five-shot generation protocol requires new inference. [MMLU-Pro API evaluation](https://github.com/TIGER-AI-Lab/MMLU-Pro/blob/f418b116db00b065c2aea046518d8fcf74d39872/evaluate_from_apiX.py)

Use **Capabilities → Import** to inspect a standalone regraded result within the helper's upload limit. Keep the private file for further audits because an imported copy can contain redacted responses.

For AIME, use `--blind-output` to export response text and opaque IDs for private review. Have the reviewer record the model's submitted integer from 0 to 999, or `null` if the response commits to no clear answer. Use the packet's `format` and `source_digest` in the review JSON, with an `answers` array of objects containing only `response_id` and `answer`. Leave unreviewed IDs out. The audit joins the decisions to the original answer key and reports outstanding responses. Token-limit completions keep their recorded failure outcome. This is an extraction audit of the responses already collected. MathArena additionally judges and reviews under its own evaluation protocol. [MathArena evaluation](https://arxiv.org/html/2605.00674v1#A2)

```sh
python tools/regrade_capabilities.py path/to/aime-capability.json --blind-output path/to/private-review-packet.json
python tools/regrade_capabilities.py path/to/aime-capability.json --review path/to/review-decisions.json
```

### One-time repair of pre-v5 captures

On each machine with older results, pull the same Wattever revision and run the repair from its checkout. Preview the proposed changes, then add `--apply` to install the repaired copies and write the audit files. Both use saved responses and require no inference server.

```sh
git pull --ff-only
python tools/repair_legacy_capabilities.py
python tools/repair_legacy_capabilities.py --apply
```

- **LongBench** produces a standalone `regrade-*.json` beside the original capability run. Open Capabilities with the updated helper and select the result labeled **reference grading**. Its evaluation key reflects the pinned grader and the original generation settings. Compare matching keys across machines.
- **AIME** produces a private `.blind.json` packet. Use the `review_file` name from the command output to save the review JSON described above in the same directory. Run the repair again with `--apply` to produce the reviewed score and coverage report. A complete ledger also installs a standalone result labeled **Blind answer review**. It has its own evaluation key and stores each extracted integer or abstention with a fingerprint of the exact response. Validation recomputes correctness from the recorded decision and the pinned key. Output-limit failures keep their recorded outcome.
- The repair uses completed original captures. Its summary lists skipped active or partial captures and rejected files that lack usable grading evidence. Other suite scores follow their existing protocols.

Audit files go in `untracked/legacy-capability-repair/` by default. The command reports the source run and guided set IDs, the repaired result, paired coverage, and both directions of score change. The historical guided set keeps its original result links. Keep the repair output local because both the reference-graded copies and the blind packets contain saved replies.

Use `--results-dir` for a different results directory and `--audit-dir` for a private audit directory outside it. Apply requires a filesystem that supports hard links for atomic creation, such as NTFS, APFS or ext4. Reruns reuse identical files and report conflicting output names. A rejected capture or output conflict gives a nonzero exit status, and eligible files are still processed.

## Configuration identity and result files

New evaluations record completion policy `finished-stream-visible-answer-v2` in their evaluation fingerprint. Historical no-final-answer error records can lack finish reasons and usage; their cause cannot be reconstructed from the stored record. They remain unchanged and carry an interpretation notice in the dashboard. Rerun with adequate generation settings for a complete evaluation.

Each result contains `model_configuration` and its SHA-256 `configuration_id`. The public configuration records requested/canonical model identifiers, public endpoint ID/label/provider, quantization, engine/version, model revision/source, context/KV settings, and requested/reported/effective reasoning and MTP. Unknown values stay explicit. Effective settings require control-plane evidence; accepting a request is not that evidence. Endpoint URLs and credentials do not enter this public fingerprint.

Connect or a direct start supplies endpoint identity automatically. Naming provenance distinguishes detected service metadata, inference from an official cloud host/declared managed provider, an optional operator display-name override and unknown software. Ports and model aliases are not software evidence. An unknown provider keeps a generic location-based name rather than a guessed engine. Canonical known public API routes use stable public provider IDs; other routes use privately generated opaque IDs with URL mappings kept in the ignored helper registry or browser local storage. Route origin and provider branding do not verify inference location or backend weights, and historical user-reported identities remain readable. See [automatic endpoint identity](api.md#automatic-endpoint-identity).

The suite has a version and content digest. `evaluation_key` fingerprints the evaluation protocol and selected items; repeat count is recorded separately. Fingerprints establish content consistency, not authentication, proof that inference happened, or proof of which weights an endpoint served.

Capability files use `benchmark_kind: "capability"`, `schema_version: 1`, and a separate `results/capabilities/<id>.json` directory. They include the public suite, item answers, scorer decisions, usage/timing provenance and summary. Throughput files remain in `results/runs/` with their existing schema. See [API](api.md) for read/start/cancel/import/export routes.

Import accepts one capability run or an object containing `capability_runs`. It validates public configuration/suite/protocol fingerprints, deterministic item selection and observation uniqueness, then independently re-scores visible audit answers and recomputes statistics. A completed result requires all planned observations. A response redacted for privacy cannot be independently re-scored and is rejected as a full audit import. Preserve the reviewed original locally if you need that audit.

HTTP import bodies are limited to 32 MiB, independently of the question-count limit. Large full-suite results can exceed that size. You can validate an individual result file with `python tools/validate_results.py <file.json>` and contribute it as a file using the [sharing workflow](sharing-results.md); running or exporting a local suite does not require re-importing it.

Public suite prompts, expected answers and source citations must remain exact for their digest and audit. Review them, generated answers and all annotations before sharing. Connection credentials and URLs are excluded as connection metadata; arbitrary task text can still contain information you do not want to publish. See [sharing results](sharing-results.md) and [security](../SECURITY.md).
