# Capability datasets

Wattever Core v1 is original task material under the repository's MIT license.
External test splits are bundled for offline use. GSM8K and ARC retain their
upstream JSONL bytes; MMLU-Pro retains selected columns in normalized JSONL.
No training data or external inference service is downloaded at runtime.

| File | Upstream | License | Items |
| --- | --- | --- | --- |
| `gsm8k-test.jsonl` | [OpenAI GSM8K](https://github.com/openai/grade-school-math/tree/3101c7d5072418e28b9008a6636bde82a006892c) | [MIT](GSM8K-LICENSE) | 1,319 |
| `arc-challenge-test.jsonl` | [Ai2 ARC](https://huggingface.co/datasets/allenai/ai2_arc), ARC-V1-Feb2018 archive | [CC BY-SA 4.0](ARC-CC-BY-SA-4.0.txt) | 1,172 |
| `mmlu-pro-test.jsonl` | [TIGER-Lab MMLU-Pro](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/tree/b189ec765aa7ed75c8acfea42df31fdae71f97be) | [MIT](MMLU-Pro-LICENSE) | 12,032 |
| `ifeval-input-data.jsonl` | [google-research IFEval](https://github.com/google-research/google-research/tree/e6890f85757dd84e27ca6df2dd30651dafad28e0/instruction_following_eval) | [Apache-2.0](IFEval-Apache-2.0.txt) | 541 |
| `aime-2025-2026.jsonl` | [MathArena AIME 2025](https://huggingface.co/datasets/MathArena/aime_2025/tree/c94da77eb22bbd6439e62a323bec18493a421302) and [AIME 2026](https://huggingface.co/datasets/MathArena/aime_2026/tree/d61f486805306e6e6b5913504c07763a99e1b112) | [CC BY-NC-SA 4.0](CC-BY-NC-SA-4.0.txt) | 60 |
| `longbench-v2-le64k.jsonl` | [zai-org LongBench v2](https://huggingface.co/datasets/zai-org/LongBench-v2/tree/2b48e494f2c7a2f0af81aae178e05c7e1dde0fe9), items of at most 64k tokens | [Apache-2.0](LongBench-v2-Apache-2.0.txt) | 191 |
| `bfcl-v4-subset600.jsonl` | [Berkeley Function Calling Leaderboard v4](https://github.com/ShishirPatil/gorilla/tree/6ea57973c7a6097fd7c5915698c54c17c5b1b6c8/berkeley-function-call-leaderboard), seeded per-category subset | [Apache-2.0](BFCL-Apache-2.0.txt) | 600 |
| `supergpqa-hard600.jsonl` | [m-a-p SuperGPQA](https://huggingface.co/datasets/m-a-p/SuperGPQA/tree/4430d4458112c7d4497fdcf94d7cc223313d6acf), seeded subset of hard questions | [ODC-BY 1.0](SuperGPQA-ODC-BY.txt) | 600 |

ARC credits: Peter Clark, Isaac Cowhey, Oren Etzioni, Tushar Khot, Ashish Sabharwal,
Carissa Schoenick, and Oyvind Tafjord, *Think you have Solved Question Answering?
Try ARC, the AI2 Reasoning Challenge* (2018). The questions remain under CC BY-SA
4.0; the application's MIT license does not replace their license. The ARC chat
prompt adaptations retain that license and normalize choice labels to letters.

MMLU-Pro credits: Yubo Wang and colleagues, [*MMLU-Pro: A More Robust and
Challenging Multi-Task Language Understanding Benchmark*](https://arxiv.org/abs/2406.01574)
(2024), TIGER-Lab. Its pinned dataset card declares MIT; the upstream evaluation
code has its own license. The JSONL normalization preserves question IDs,
question text, options, answer keys, categories and source labels, sorted by
question ID. Gold chain-of-thought explanations are excluded. Reproduction uses
`tools/build_mmlu_pro.py` with the pinned Parquet source and a preparation-only
DuckDB installation; running Wattever requires neither Parquet nor DuckDB.

The full MMLU-Pro suite contains all 12,032 test questions. Its separate balanced
64 suite selects four or five questions from each of 14 subjects using
`category-round-robin-sha256-v1`, seed `73129`, independently of answers. Choose
**Full suite** to evaluate all 64 selected questions. This category-balanced
sample has a different subject weighting from the full test split.

Source revisions, exact file SHA256 digests, archive member and observed archive
ETag are recorded in [provenance.json](provenance.json). The loader checks file
checksums and item counts before registering a suite. The archive's ETag is
provenance, not a cryptographic hash of the extracted file.

GSM8K is evaluated with zero-shot chat and final numeric-answer matching. ARC is
evaluated with generated answer letters, not choice likelihoods. MMLU-Pro uses
zero-shot generated letters, rather than the official five-shot CoT protocol. These are
versioned Wattever chat adaptations; scores are not interchangeable with a
published leaderboard or oMLX result that uses different prompts, samples,
token budgets or grading rules. See [capability evaluation](../../docs/capabilities.md).

IFEval credits: Jeffrey Zhou and colleagues, [*Instruction-Following Evaluation for Large Language
Models*](https://arxiv.org/abs/2311.07911) (2023), Google. `ifeval-input-data.jsonl` is the upstream
`data/input_data.jsonl` byte for byte at the pinned commit. The long-context retrieval suite is generated
deterministically at startup from `corpora/agentic-ai-oct2026.full.md` (seed 20261123) and needs no data file.

AIME credits: problems of the 2025 and 2026 American Invitational Mathematics Examination (Mathematical
Association of America), as compiled by MathArena (ETH Zürich SRI Lab). The compilation is under CC BY-NC-SA
4.0: it may be shared and adapted with attribution, for non-commercial use, under the same license; the
application's MIT license does not replace it. LongBench v2 credits: Yushi Bai and colleagues, [*LongBench v2*](https://arxiv.org/abs/2412.15204)
(2024), Tsinghua University and Zhipu AI. BFCL credits: Shishir G. Patil and colleagues, Berkeley Function
Calling Leaderboard, UC Berkeley Gorilla project. SuperGPQA credits: M-A-P Team, [*SuperGPQA*](https://arxiv.org/abs/2502.14739) (2025).
Selections are reproducible with `tools/build_bfcl_subset.py` and `tools/build_supergpqa_hard.py`; the loader
checks each file's SHA-256 (in `wattever/datasets.py`) and item count before registering a suite.
