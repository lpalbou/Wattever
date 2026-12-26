# M5 Ultra 96 GB and cloud models: quick evaluation sets (2026-11-30)

Twenty-four evaluation sets measured from this Mac Studio M5 Ultra (96 GB): local models on oMLX 0.8.2 (one on LM Studio's llama.cpp) and cloud models through their APIs. Each set holds the six capability suites and, where measured, the speed benchmarks of the same model. LongBench uses the reference extractor (`longbench-v2-le64k-v3`) and AIME the blind-reviewed answers, both produced by `tools/repair_legacy_capabilities.py` from the saved answers; IFEval, MMLU-Pro, BFCL and SuperGPQA are the original results.

The table was extended on 26 December 2026 with six sets from the 2 × RTX 5070 Ti machine (Basalt, vLLM, llama.cpp and LM Studio). All their scores are the original results; their AIME answers have not been blind-reviewed.

Scores below use the quick protocol. Runs made with the full question counts (Flash-Next, Qwen3.8-27B, Inkling, Ling off, LFM2, Spark, and on the 2 × RTX 5070 Ti machine Mistral 5 Nano off, Qwen4, Qwen3.6 and Muse Glimmer xhigh) are scored on the nested quick subset, so every row answers the same questions. Reasoning-on rows use the quick reasoning subsets (MMLU-Pro 200, LongBench 100, SuperGPQA 100).

| # | Model | Reasoning | IFEval | MMLU-Pro | LongBench | AIME | BFCL | SuperGPQA | Mean |
|---|---|---|---|---|---|---|---|---|---|
| 1 | claude-fable-5-2 | low (lowest accepted) | 90.5 | 93.3 | 77.0 | 100 | 91.0 | 73.5 | 87.5 |
| 2 | claude-opus-5-5 | low (lowest accepted) | 90.0 | 89.8 | 74.3 | 98.3 | 91.3 | 70.5 | 85.7 |
| 3 | claude-sonnet-5-5 | off | 86.0 | 89.0 | 70.7 | 98.3 | 90.0 | 66.0 | 83.3 |
| 4 | gpt-6.2-astra | low (lowest accepted) | 92.5 | 86.8 | 71.2 | 98.3 | 73.0 | 65.5 | 81.2 |
| 5 | gpt-6.2-sol | low (lowest accepted) | 92.5 | 86.2 | 67.5 | 100 | 70.7 | 65.0 | 80.3 |
| 6 | Mistral 5 Nano, low (2 × RTX 5070 Ti, Basalt) | on | 90.5 | 84.5 | 71.0 | 93.3 | 85.0 | 55.0 | 79.9 |
| 7 | Qwen3.8-Flash-Next oQ3e, medium | on | 86.0 | 84.0 | 71.0 | 85.8 | 88.7 | 61.0 | 79.4 |
| 8 | Qwen3.8-Flash-Next oQ3e, low | on | 85.0 | 83.0 | 69.0 | 85.8 | 89.7 | 55.0 | 77.9 |
| 9 | Muse Glimmer 1.5 30B NVFP4, low (lowest accepted) (2 × RTX 5070 Ti, vLLM) | on | 90.0 | 81.5 | 67.0 | 81.7 | 84.3 | 55.0 | 76.6 |
| 10 | Qwen3.6-35B-A3B Q4_K_M (2 × RTX 5070 Ti, llama.cpp) | off | 85.0 | 84.3 | 61.3 | 76.7 | 85.7 | 60.0 | 75.5 |
| 11 | Qwen3.8-Flash-Next oQ4e | off | 83.0 | 85.8 | 66.0 | 73.3 | 78.7 | 64.5 | 75.2 |
| 12 | gpt-6.1-terra | off | 90.5 | 81.8 | 68.1 | 71.7 | 82.0 | 56.0 | 75.0 |
| 13 | Ling-3.0-flash, low | on | 92.0 | 77.0 | 60.0 | 86.7 | 87.0 | 46.0 | 74.8 |
| 14 | Qwen3.8-Flash-Next oQ3e | off | 84.5 | 85.8 | 65.4 | 75.0 | 73.7 | 62.5 | 74.5 |
| 14 | Qwen3.8-27B | off | 83.0 | 79.0 | 62.8 | 76.7 | 86.0 | 59.5 | 74.5 |
| 16 | Qwen3.6-35B-A3B (MTP on) | off | 78.5 | 82.8 | 58.1 | 71.7 | 87.0 | 59.5 | 72.9 |
| 17 | KAT-Coder-V2.5-Dev (OptiQ 4-bit) | off | 81.0 | 82.8 | 59.7 | 66.7 | 85.3 | 61.0 | 72.7 |
| 18 | Inkling 2 Mini (always reasons) | minimum | 82.5 | 78.5 | 59.7 | 75.0 | 87.0 | 51.0 | 72.3 |
| 19 | claude-haiku-5-5 | off | 73.0 | 80.8 | 52.4 | 78.3 | 85.3 | 55.0 | 70.8 |
| 19 | Ling-3.0-flash | off | 85.5 | 67.0 | 53.9 | 81.7 | 90.7 | 46.0 | 70.8 |
| 21 | Qwen4-35B-A3B UD-Q4_K_XL (2 × RTX 5070 Ti, llama.cpp) | off | 80.5 | 71.0 | 61.3 | 56.7 | 76.0 | 48.5 | 65.7 |
| 22 | Mistral 5 Nano (2 × RTX 5070 Ti, Basalt) | off | 72.5 | 63.0 | 53.9 | 75.0 | 85.3 | 44.0 | 65.6 |
| 23 | Qwen3.5-9B (2 × RTX 5070 Ti, LM Studio) | off | 84.5 | 54.5 | 50.8 | 55.0 | 89.7 | 50.0 | 64.1 |
| 24 | LFM3-1.7B, low (MLX 4-bit) | on | 90.5 | 69.0 | 36.0 | 58.3 | 90.0 | 34.0 | 63.0 |
| 25 | LFM2.5-24B-A2B (MLX 4-bit) | off | 87.5 | 68.0 | 42.4 | 56.7 | 76.3 | 35.0 | 61.0 |
| 26 | Gemma 4 E4B (2 × RTX 5070 Ti, LM Studio) | off | 79.5 | 64.3 | 39.8 | 35.0 | 85.3 | 31.5 | 55.9 |
| 27 | gpt-6-luna | off | 81.0 | 61.8 | 52.9 | 25.0 | 79.3 | 32.0 | 55.3 |
| 28 | Spark-X2.6-4B (GGUF) | off | 78.0 | 47.5 | 42.9 | 51.7 | 74.0 | 29.5 | 53.9 |
| 29 | LFM3-1.7B (MLX 4-bit) | off | 70.5 | 53.3 | 40.3 | 38.3 | 83.3 | 28.5 | 52.4 |
| — | Spark-X2.6-4B, low (incomplete) | on | 62.5 | 60.0 (80/200) | — | 73.3 | 85.0 | 29.0 | — |
| — | Muse Glimmer 1.5 30B UD-Q4_K_XL (2 × RTX 5070 Ti, LM Studio) (incomplete) | xhigh (LM Studio ignored off) | 94.5 | — | — | — | — | — | — |
| 30 | LFM2-24B-A2B (MLX 4-bit) | off | 87.0 | 49.0 | 27.7 | 38.3 | 48.0 | 23.0 | 45.5 |

<!-- Pending: set-20261226-210829-fb4a59eb (Qwen4-35B-A3B NVFP4, vLLM, 2 × RTX 5070 Ti, reasoning off, quick) was still running on 26 December 2026; add its row when it completes. -->

Mistral 5 Nano moves from 65.6 with reasoning off to 79.9 at low on the same engine and machine. It has no trained non-thinking mode, so the off run only suppresses its thinking (1–3 tokens per answer); models should be compared at the same reasoning level. Muse Glimmer 1.5 at low, its lowest level, reaches 76.6 on the 2 × RTX 5070 Ti machine, within 1.5 points of Flash-Next oQ3e at low (77.9). That Flash-Next row was measured on the M5 Ultra; no low set exists yet for it on the 2 × RTX 5070 Ti machine.

Notes: the Qwen3.5-9B and Gemma 4 E4B rows are the published 2 × RTX 5070 Ti sets, included for comparison. LFM2.5 reasons even when asked not to. Sonnet 5.5 runs with thinking between tools and Haiku 5.5 with thinking disabled; Fable 5.2, Opus 5.5, gpt-6.2-astra and gpt-6.2-sol cannot switch reasoning off and run at low. The Mistral 5 Nano off run had 2 engine errors in LongBench, counted as incorrect. At 98–100 AIME no longer separates the top cloud models.

## Concurrency on the M5 Ultra

Five models were measured with 1, 2, 4 and 8 simultaneous requests at 512, 5k, 20k and 64k prompt tokens (oMLX, chunked prefill off, unique prompts). Throughput gain with two requests, relative to one (output tokens per second, normalised by tokens produced):

| Model | 512 | 5k | 20k | 64k |
|---|---|---|---|---|
| Qwen3.8-Flash-Next oQ3e | 1.51× | 1.52× | 1.00× | 0.80× |
| Qwen3.6-35B-A3B (MTP on) | 0.98× | 0.98× | 1.00× | 0.97× |
| KAT-Coder-V2.5-Dev OptiQ 4-bit | 1.66× | 1.30× | 1.01× | 0.99× |
| LFM2.5-24B-A2B MLX 4-bit | 1.40× | 1.30× | 1.11× | 1.01× |
| LFM3-1.7B MLX 4-bit | 1.62× | 1.01× | 1.04× | 0.92× |

Two requests pay off only for short prompts. From 20k tokens prompt reading saturates the GPU: two requests take as long as one after the other, and each waits longer for its first token. Flash-Next refused 8 × 64k on 96 GB.

## Evaluation sets

- `set-20261130-140746-e736c8e8`: M5 Ultra 96 GB · oMLX 0.8.2 · Qwen3.8-Flash-Next oQ3e · reasoning none (6 capability results, 1 speed)
- `set-20261130-140747-dd650652`: M5 Ultra 96 GB · oMLX 0.8.2 · Qwen3.8-Flash-Next oQ3e · reasoning low (6 capability results)
- `set-20261130-140748-6d9f25fc`: M5 Ultra 96 GB · oMLX 0.8.2 · Qwen3.8-Flash-Next oQ3e · reasoning medium (6 capability results)
- `set-20261130-140749-0d9db4a5`: M5 Ultra 96 GB · oMLX 0.8.2 · Qwen3.8-Flash-Next oQ4e · reasoning none (6 capability results)
- `set-20261130-140751-ad486fe3`: M5 Ultra 96 GB · oMLX 0.8.2 · Qwen3.8-27B oQ4e · reasoning none (6 capability results)
- `set-20261130-140752-c2b5171d`: M5 Ultra 96 GB · oMLX 0.8.2 · Qwen3.6-35B-A3B oQ4e · MTP on · reasoning none (6 capability results, 3 speed)
- `set-20261130-140753-0eb7fdf8`: M5 Ultra 96 GB · oMLX 0.8.2 · Inkling 2 Mini oQ4e · minimum reasoning (6 capability results, 1 speed)
- `set-20261130-140753-423c0c7c`: M5 Ultra 96 GB · oMLX 0.8.2 · KAT-Coder-V2.5-Dev OptiQ 4-bit · reasoning none (6 capability results, 2 speed)
- `set-20261130-140755-5342cb50`: M5 Ultra 96 GB · oMLX 0.8.2 · Ling-3.0-flash oQ4 · reasoning none (6 capability results, 1 speed)
- `set-20261130-140756-2a6ab07c`: M5 Ultra 96 GB · oMLX 0.8.2 · Ling-3.0-flash oQ4 · reasoning low (6 capability results)
- `set-20261130-140757-3d36df2d`: M5 Ultra 96 GB · oMLX 0.8.2 · LFM2.5-24B-A2B MLX 4-bit · reasoning none (6 capability results, 2 speed)
- `set-20261130-140758-67ee86e3`: M5 Ultra 96 GB · oMLX 0.8.2 · LFM3-1.7B MLX 4-bit · reasoning none (6 capability results, 2 speed)
- `set-20261130-140759-37c5e734`: M5 Ultra 96 GB · oMLX 0.8.2 · LFM3-1.7B MLX 4-bit · reasoning low (6 capability results)
- `set-20261130-140800-3a147482`: M5 Ultra 96 GB · oMLX 0.8.2 · LFM2-24B-A2B MLX 4-bit · reasoning none (6 capability results, 1 speed)
- `set-20261130-140801-6f822d16`: M5 Ultra 96 GB · LM Studio (llama.cpp) · Spark-X2.6-4B GGUF Q4_K_M · reasoning none (6 capability results)
- `set-20261130-140802-74353723`: M5 Ultra 96 GB · LM Studio (llama.cpp) · Spark-X2.6-4B GGUF Q4_K_M · reasoning low (incomplete) (4 capability results)
- `set-20261130-140802-89e4ebba`: Cloud API · claude-fable-5-2 · reasoning low (6 capability results)
- `set-20261130-140803-045a705a`: Cloud API · claude-opus-5-5 · reasoning low (6 capability results)
- `set-20261130-140803-b0dc6e5b`: Cloud API · claude-sonnet-5-5 · thinking between tools (6 capability results)
- `set-20261130-140804-8107050d`: Cloud API · gpt-6.2-astra · reasoning low (6 capability results)
- `set-20261130-140804-f8e71a88`: Cloud API · claude-haiku-5-5 · thinking disabled (6 capability results)
- `set-20261130-140805-c26228c4`: Cloud API · gpt-6.1-terra · reasoning none (6 capability results, 1 speed)
- `set-20261130-140805-ee01b9d5`: Cloud API · gpt-6.2-sol · reasoning low (6 capability results, 1 speed)
- `set-20261130-140806-731e5313`: Cloud API · gpt-6-luna · reasoning none (6 capability results)
- `set-20261224-172357-9052dc8c`: 2 × RTX 5070 Ti · Basalt 0.11.0 · Mistral 5 Nano Preview 95B-A7B MXFP4 · reasoning none (thinking suppressed) (6 capability results, 1 speed)
- `set-20261226-135258-4080beb8`: 2 × RTX 5070 Ti · Basalt 0.11.0 · Mistral 5 Nano Preview 95B-A7B MXFP4 · reasoning low (6 capability results, 1 speed)
- `set-20261226-122946-76d1d99b`: 2 × RTX 5070 Ti · vLLM 0.36 nightly · Muse Glimmer 1.5 30B NVFP4 (Meta QAT) · reasoning low (6 capability results, 1 speed)
- `set-20261205-180731-44624c6e`: 2 × RTX 5070 Ti · llama.cpp · Qwen4-35B-A3B UD-Q4_K_XL · DFlash2 · reasoning none (6 capability results)
- `set-20261205-203812-156bff74`: 2 × RTX 5070 Ti · llama.cpp · Qwen3.6-35B-A3B Q4_K_M · reasoning none (6 capability results)
- `set-20261225-001619-77936544`: 2 × RTX 5070 Ti · LM Studio · Muse Glimmer 1.5 30B UD-Q4_K_XL · reasoning xhigh (LM Studio ignored off) (incomplete) (1 capability result, 1 speed)

Two multi-model speed sessions are published alongside: `20261122-164333_apple-m5-ultra_a1c3f50d47` (LM Studio, 13 models, 1–5 queries) and `20261123-145001_apple-m5-ultra_b2bc705642` (oMLX, Flash-Next, Qwen3.8-27B and GLM-5.3-Flash, interrupted).
