# Gemma 4 E4B and Qwen3.5 9B on dual RTX 5070 Ti

The 29–30 November 2026 guided runs used LM Studio on a machine with two RTX 5070 Ti GPUs, an Intel Core i7-5960X and 64 GiB of RAM. Both requested reasoning off. The result files record the generation settings and context for each suite.

| Model | Evaluation set | Speed sweep |
| --- | --- | --- |
| Gemma 4 E4B | [Set](evaluations/set-20261129-113839-72f8f022.json) | [4 recorded cases](runs/public-20261129-113840_rtx-5070-ti_2635b0854e.json) |
| Qwen3.5 9B | [Set](evaluations/set-20261129-113839-5927dd13.json) | [8 recorded cases](runs/public-20261129-165806_rtx-5070-ti_a54d3acae1.json) |

| Capability | Gemma 4 E4B | Qwen3.5 9B | Matching evaluation key |
| --- | ---: | ---: | --- |
| IFEval, strict | [159/200](capabilities/public-cap-20261129-114121-a60b16b79a.json) | [169/200](capabilities/public-cap-20261129-170215-4f427153b8.json) | No |
| MMLU-Pro, direct | [257/400](capabilities/public-cap-20261129-120019-28808e8ad5.json) | [218/400](capabilities/public-cap-20261129-171705-38071faec1.json) | No |
| LongBench v2, reference grader | 68/191 → [76/191](capabilities/regrade-93ca8493d37a983f89244f7a8efd6e6e.json) | 98/191 → [97/191](capabilities/regrade-bc450919d58f3ec92338dca4ed4266d5.json) | Yes |
| AIME 2025–2026, blind answer review | 11/60 → [21/60](capabilities/regrade-b6d0beb0002cb6fd398fa05922698242.json) | [33/60](capabilities/regrade-70b7d135c6f4e63e9b1ce37d2afae0c8.json) | No |
| BFCL v4, native AST | [256/300](capabilities/public-cap-20261129-134546-68921b8ebd.json) | [269/300](capabilities/public-cap-20261129-201547-78fc1d5635.json) | No |
| SuperGPQA, hard subset | [63/200](capabilities/public-cap-20261129-152406-fedc9ea2ea.json) | [100/200](capabilities/public-cap-20261129-232836-a887471859.json) | Yes |

Scores are correct answers over graded attempts. An arrow shows the recorded score followed by the repaired score. LongBench and SuperGPQA share evaluation keys across models. The other suites used different request management, and IFEval and BFCL also used different output caps. The speed sweeps record their own prompt targets, concurrency and repeats.

LongBench uses the pinned authors’ answer extractor and the original 191-question prompt subset for each model. In one Gemma reply, this rule credits an earlier choice that the model later revised. The published score follows the pinned rule. AIME uses one blind extraction of each normally finished answer, followed by exact integer comparison to the pinned key. Each AIME run includes one output-limit failure, which remains incorrect. Qwen submitted one integer outside the allowed range, which the review records as no valid answer. The two AIME files record their review decisions and the digest of each reviewed response. [Grading and audit method](../docs/capabilities.md#audit-saved-answers-offline)

The public copies preserve request observations and identify their source runs. Privacy screening omitted fragments in 13 visible replies and 2 tool-call observations. Every affected grade was replayed on the public evidence and matched the grade before those edits. The BFCL calls retain exact literals from the pinned public fixtures when those literals are needed to check the arguments.

AIME problems are from the Mathematical Association of America’s 2025 and 2026 exams as compiled by MathArena. The AIME compilation retains its CC BY-NC-SA 4.0 terms. [Dataset attribution and revisions](../corpora/capabilities/README.md)
