# LLM benchmark table

Capability and speed of local and cloud language models, measured with Wattever's quick protocol. It has six suites (IFEval, MMLU-Pro, LongBench, AIME, BFCL and SuperGPQA), and Mean is their average. Speed is measured with one request at a time; prefill and decode are given at 5k and 80k prompt tokens.

Updated 2026-12-28 21:26 (Europe/Paris)

Legend: Reasoning = effort level; always = thinking cannot be turned off, run at the model default; default = speed-only run at the engine default. Rows with blank scores are speed-only measurements, placed under the measured row of the same model for comparison. Bold = best value in the column among the ranked rows (Output tokens are not ranked). Output tokens = completion tokens (reasoning + answer) reported by the engine or API, summed over the six suites, one pass over the questions the row is scored on: 960 for local rows at low to xhigh, 1,351 for all others; failed requests without usage count as 0. System: 2x5070ti = PC with 2 × RTX 5070 Ti; M5 Ultra 64GPU = Mac M5 Ultra 96 GB (64-core GPU); cloud = hosted API. No row comes from an M5 Max. Scores are % correct on Wattever's quick protocol; Mean = average of the 6 suites.

| # | Model | System | Engine | Quant | Reasoning | IFEval | MMLU-Pro | LongBench | AIME | BFCL | SuperGPQA | Mean | Eval time | Output tokens | Prefill tok/s (5k / 80k) | Decode tok/s (5k / 80k) | TTFT at 80k |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | claude-fable-5-2 ¹ | cloud | Anthropic API | — | low | 90.5 | **93.3** | **77.0** | **100** | 91.0 | **73.5** | **87.5** | 1 h 35 | 0.48 M | cloud ³ | — | — |
| 2 | claude-opus-5-5 ¹ | cloud | Anthropic API | — | low | 90.0 | 89.8 | 74.3 | 98.3 | **91.3** | 70.5 | 85.7 | 1 h 54 | 0.60 M | cloud ³ | — | — |
| 3 | claude-sonnet-5-5 ²⁶ | cloud | Anthropic API | — | low | 85.0 | 87.3 | 73.3 | 95.0 ²⁷ | 90.7 | 69.0 | 83.4 | \~1 h 32 | 0.53 M | cloud ³ | — | — |
| 4 | claude-sonnet-5-5 | cloud | Anthropic API | — | off | 86.0 | 89.0 | 70.7 | 98.3 | 90.0 | 66.0 | 83.3 | 1 h 28 | 0.54 M | cloud ³ | — | — |
| 5 | gpt-6.2-astra ¹ | cloud | OpenAI API | — | low | 92.5 | 86.8 | 71.2 | 98.3 | 73.0 | 65.5 | 81.2 | 1 h 46 | 0.14 M | cloud ³ | — | — |
| 6 | Muse Glimmer 1.5 30B ³⁸ ⁴¹ ⁴⁷ | 2x5070ti | vLLM | NVFP4 | high | 91.0 | 83.0 | 72.0 | 96.7 | 85.0 | 57.0 | 80.8 | 4 h 10 | 2.48 M | 2,147 / 2,796 | 151 / 75 | 27.3 s |
| 6 | Muse Glimmer 1.5 30B ³⁸ ⁴¹ ⁵⁴ | 2x5070ti | vLLM | NVFP4 | xhigh | **93.0** | 84.5 | 71.0 | 98.3 | 84.7 | 53.0 | 80.8 | 5 h 22 | 3.07 M | 2,893 / 2,810 | 156 / 87 | 27.2 s |
| 8 | gpt-6.1-terra ³⁰ | cloud | OpenAI API | — | low | 91.5 | 84.0 | 70.7 | 93.3 | 83.7 | 60.0 | 80.5 | 1 h 12 | 0.16 M | cloud ³ | — | — |
| 9 | gpt-6.2-sol ¹ | cloud | OpenAI API | — | low | 92.5 | 86.2 | 67.5 | **100** | 70.7 | 65.0 | 80.3 | 1 h 25 | 0.15 M | cloud ³ | 47 | 1.8 s |
| 10 | Mistral 5 Nano ³⁸ ⁴⁰ | 2x5070ti | Basalt | MXFP4 | low | 90.5 | 84.5 | 71.0 | 93.3 | 85.0 | 55.0 | 79.9 | 5 h 52 | 0.97 M | 574 / 2,138 | 76 / 68 ⁴⁰ | 36.9 s |
| 11 | Mistral 5 Nano ³⁸ ⁴⁰ ⁵¹ | 2x5070ti | Basalt | MXFP4 | high | 91.0 | 85.5 | 67.0 | 91.7 | 85.7 | 58.0 | 79.8 | 12 h 05 | 2.32 M | 663 / 2,261 | 79 / 83 ⁴⁰ | 34.9 s |
| — | Mistral 5 Nano ³⁶ | M5 Ultra 64GPU | oMLX | oQ4e-mtp | default |  |  |  |  |  |  |  | — |  | 4,507 / 4,514 | 117 / 109 | 18.0 s |
| 12 | Qwen3.8-Flash-Next | M5 Ultra 64GPU | oMLX | oQ3e | med | 86.0 | 84.0 | 71.0 | 85.8 ⁵ | 88.7 | 61.0 | 79.4 | 4 h 10 | 2.08 M | 1,716 / 4,051 | 98 / 87 | 19.6 s |
| 13 | Muse Glimmer 1.5 30B ³⁸ ⁴¹ | 2x5070ti | vLLM | NVFP4 | med | 91.5 | 82.5 | 67.0 | 88.3 | 84.3 | 61.0 | 79.1 | 1 h 45 | 0.96 M | 2,042 / 2,785 | 132 / 66 | 27.4 s |
| 14 | Qwen3.8-Flash-Next ⁴⁸ | M5 Ultra 64GPU | oMLX | oQ3e | xhigh | 91.0 | 85.0 | 76.0 | 88.3 ⁴⁸ | 79.0 | 54.0 ⁴⁸ | 78.9 | 8 h 45 | 3.88 M | 1,716 / 4,051 | 98 / 87 | 19.6 s |
| 15 | Qwen4-35B-A3B ⁴⁸ | M5 Ultra 64GPU | oMLX | MLX 4-bit | high | 82.0 | 84.5 | 75.0 | 90.0 ⁴⁸ | 85.3 | 54.0 ⁴⁸ | 78.5 | 3 h 35 | 2.23 M | 6,737 / 6,533 ²² | 174 / 133 ²² | 12 s |
| 16 | Qwen3.8-Flash-Next | M5 Ultra 64GPU | oMLX | oQ3e | low | 85.0 | 83.0 | 69.0 | 85.8 ⁵ | 89.7 | 55.0 | 77.9 | 3 h 50 | 1.87 M | 1,716 / 4,051 | 98 / 87 | 19.6 s |
| 17 | Qwen4-35B-A3B ³⁸ ⁴³ ⁴⁴ | 2x5070ti | vLLM | NVFP4 | high | 79.5 | 84.0 | 73.0 | 90.0 ⁴⁴ | 87.7 | 52.0 ⁴⁴ | 77.7 | 5 h 42 | 2.20 M | 8,060 / 8,432 ⁴³ | 112 / 115 | 9.4 s |
| 18 | Qwen4-35B-A3B ²¹ | M5 Ultra 64GPU | oMLX | MLX 4-bit | low | 78.5 | 82.5 | 70.0 | 90.0 ²⁴ | 87.7 | 55.0 ²³ | 77.3 | 3 h 39 | 1.61 M | 6,737 / 6,533 ²² | 174 / 133 ²² | 12 s |
| 19 | Qwen3.8-27B ²⁹ | M5 Ultra 64GPU | oMLX | oQ4e | low | 83.5 | 83.5 | 66.0 | 88.3 | 90.7 | 51.0 | 77.2 | 5 h 14 | 1.97 M | 1,560 / 1,156 | 92 / 68 | 68.5 s |
| 20 | Qwen4-35B-A3B ³⁸ ⁴³ ⁴⁴ | 2x5070ti | vLLM | NVFP4 | low | 76.5 | 83.5 | 72.0 | 90.0 ⁴⁴ | 85.3 | 54.0 ⁴⁴ | 76.9 | 4 h 19 | 1.64 M | 4,825 / 8,452 | 136 / 110 | 9.4 s |
| — | Qwen4-35B-A3B ³⁶ | M5 Ultra 64GPU | oMLX | oQ4e-mtp | default |  |  |  |  |  |  |  | — |  | 4,130 / 9,057 | 164 / 159 | 8.9 s |
| — | Qwen4-35B-A3B + DFlash2 ³⁸ | 2x5070ti | llama.cpp | UD-Q4_K_XL | low |  |  |  |  |  |  |  | — |  | 3,434 / 3,605 | 138 / 100 | 22.4 s |
| 21 | Muse Glimmer 1.5 30B ³⁸ ⁴¹ | 2x5070ti | vLLM | NVFP4 | low | 90.0 | 81.5 | 67.0 | 81.7 | 84.3 | 55.0 | 76.6 | 1 h 03 | 0.50 M | 3,062 / 2,798 | 140 / 60 | 27.3 s |
| — | Muse Glimmer 1.5 30B + DFlash2 ³⁸ ⁵² | 2x5070ti | capy-flash 0.21 | NVFP4 | low |  |  |  |  |  |  |  | — |  | 2,942 / 2,795 | 149 / 132 | 27.3 s |
| — | Muse Glimmer 1.5 30B, DFlash2 k=7 ³⁸ ⁵³ | 2x5070ti | vLLM | NVFP4 | low |  |  |  |  |  |  |  | — |  | 2,925 / 2,811 | 137 / 66 | 27.2 s |
| — | Muse Glimmer 1.5 30B ³⁷ | M5 Ultra 64GPU | oMLX | oQ4e | default |  |  |  |  |  |  |  | — |  | 1,390 / 1,512 | 50 / 44 | 53.2 s |
| — | Muse Glimmer 1.5 30B ³⁸ | 2x5070ti | llama.cpp | UD-Q4_K_XL | off |  |  |  |  |  |  |  | — |  | 2,066 / 2,910 | 46 / 44 | 27.8 s |
| 22 | Qwen3.6-35B-A3B ²⁵ | M5 Ultra 64GPU | oMLX | oQ4e | low | 88.0 | 82.0 | 63.0 | 81.7 ²⁸ | 90.3 | 49.0 ²⁸ | 75.7 | 5 h 37 | 6.31 M | 8,741 / 5,076 | 279 / 169 | 15.6 s |
| 23 | MiniCPM5-15B-A2.5B ⁴⁸ ⁴⁹ | M5 Ultra 64GPU | oMLX | MLX 4-bit | low | 88.0 | 85.0 | 55.0 | 85.0 ⁴⁸ | 90.7 | 50.0 ⁴⁸ | 75.6 | 6 h 24 | 3.46 M | 4,523 / 2,815 ⁴⁹ | 176 / 85 ⁴⁹ | 28.8 s |
| 24 | Qwen3.6-35B-A3B ³⁸ ⁴⁵ | 2x5070ti | llama.cpp | Q4_K_M | off | 85.0 | 84.3 | 61.3 | 76.7 | 85.7 | 60.0 | 75.5 | 3 h 35 | 1.88 M | — | — | — |
| 25 | Qwen3.8-Flash-Next | M5 Ultra 64GPU | oMLX | oQ4e | off | 83.0 | 85.8 | 66.0 | 73.3 | 78.7 | 64.5 | 75.2 | 3 h 58 | 1.54 M | 1,734 / 3,597 ³³ | 114 / 87 | 20.1 s |
| 26 | gpt-6.1-terra | cloud | OpenAI API | — | off | 90.5 | 81.8 | 68.1 | 71.7 | 82.0 | 56.0 | 75.0 | 1 h 13 | 0.15 M | cloud ³ | 57 | 1.4 s |
| 26 | Muse Glimmer 1.5 30B, FP8 KV ³⁸ ⁴² | 2x5070ti | vLLM | NVFP4 | low | 87.5 | 81.0 | 67.0 | 81.7 | 84.0 | 49.0 | 75.0 | 1 h 02 | 0.47 M | 2,763 / 2,788 | 158 / 121 | 27.4 s |
| 28 | Ling-3.0-flash (model deleted) | M5 Ultra 64GPU | oMLX | oQ4 | low | 92.0 | 77.0 | 60.0 | 86.7 | 87.0 | 46.0 | 74.8 | 14 h 53 | 3.61 M | 3,948 / 1,798 | 75 / 67 | 44.2 s |
| 29 | Qwen3.8-Flash-Next | M5 Ultra 64GPU | oMLX | oQ3e | off | 84.5 | 85.8 | 65.4 | 75.0 | 73.7 | 62.5 | 74.5 | 3 h 55 | 1.70 M | 1,716 / 4,051 | 98 / 87 | 19.6 s |
| 29 | Qwen3.8-27B (MTP on) | M5 Ultra 64GPU | oMLX | oQ4e | off | 83.0 | 79.0 | 62.8 | 76.7 | 86.0 | 59.5 | 74.5 | 5 h 13 | 1.63 M | 1,560 / 1,156 | 92 / 68 | 68.5 s |
| — | Qwen3.8-27B ³⁸ ⁵⁰ | 2x5070ti | vLLM | NVFP4 QAD | off |  |  |  |  |  |  |  | — |  | 2,344 / 2,606 | 81 / 64 | 30.4 s |
| — | Qwen3.8-27B, MTP 3 ³⁸ ⁵⁰ | 2x5070ti | vLLM | NVFP4 QAD | off |  |  |  |  |  |  |  | — |  | 3,541 / 2,529 | 138 / 128 | 31.3 s |
| 31 | claude-haiku-5-5 ²⁶ | cloud | Anthropic API | — | low | 77.5 | 84.3 | 56.0 | 83.3 ²⁷ | 89.0 | 54.5 | 74.1 | 1 h 20 | 0.86 M | cloud ³ | — | — |
| 32 | Qwen3.6-35B-A3B (MTP on) | M5 Ultra 64GPU | oMLX | oQ4e | off | 78.5 | 82.8 | 56.5 | 71.7 | 87.0 | 59.5 | 72.7 | 1 h 47 | 1.72 M | 8,741 / 5,076 | 279 / 169 | 15.6 s |
| 32 | KAT-Coder-V2.5-Dev (model deleted) | M5 Ultra 64GPU | oMLX | OptiQ 4-bit | off | 81.0 | 82.8 | 59.7 | 66.7 | 85.3 | 61.0 | 72.7 | 2 h 43 | 1.35 M | 8,791 / 5,345 | 159 / 120 | 14.8 s |
| 34 | Inkling 2 Mini (model deleted) | M5 Ultra 64GPU | oMLX | oQ4e | always | 82.5 | 78.5 | 59.7 | 75.0 | 87.0 | 51.0 | 72.3 | 12 h 44 | 3.70 M | 2,722 / 2,227 | 59 / 42 | 35.5 s |
| 35 | claude-haiku-5-5 | cloud | Anthropic API | — | off | 73.0 | 80.8 | 52.4 | 78.3 | 85.3 | 55.0 | 70.8 | **0 h 52** | 0.48 M | cloud ³ | — | — |
| 35 | Ling-3.0-flash (model deleted) | M5 Ultra 64GPU | oMLX | oQ4 | off | 85.5 | 67.0 ² | 53.9 | 81.7 | 90.7 | 46.0 | 70.8 | 6 h 06 | 1.35 M | 3,948 / 1,798 | 75 / 67 | 44.2 s |
| 37 | Qwen4-35B-A3B + DFlash2 ³⁸ ⁴⁵ | 2x5070ti | llama.cpp | UD-Q4_K_XL | off | 80.5 | 71.0 | 61.3 | 56.7 | 76.0 | 48.5 | 65.7 | 1 h 38 | 0.65 M | 3,301 / 3,593 ⁴⁵ | 129 / 96 ⁴⁵ | 22.5 s |
| 38 | Mistral 5 Nano ³⁸ ³⁹ ⁴⁰ | 2x5070ti | Basalt | MXFP4 | off | 72.5 | 63.0 | 53.9 ³⁹ | 75.0 | 85.3 | 44.0 | 65.6 | 4 h 54 | 0.63 M | 691 / 2,473 | 75 / 75 ⁴⁰ | 32.7 s |
| 39 | Qwen4-35B-A3B | M5 Ultra 64GPU | oMLX | MLX 4-bit | off | 77.0 | 73.5 ² | 65.4 | 48.3 | 78.3 | 49.0 | 65.3 | \~1 h 25 | 0.70 M | 6,737 / 6,533 ²² | 174 / 133 ²² | 12 s |
| 39 | Qwen4-35B-A3B ³⁸ ⁴³ ⁴⁴ | 2x5070ti | vLLM | NVFP4 | off | 78.0 | 69.0 | 67.0 | 48.3 ⁴⁴ | 83.0 ⁴³ | 46.5 ⁴⁴ | 65.3 | 2 h 16 | 0.76 M | 4,901 / 8,420 | 140 / 113 | 9.4 s |
| 41 | Qwen4-35B-A3B ³⁸ ⁴⁵ | 2x5070ti | llama.cpp | UD-Q4_K_XL | off | 80.5 | 70.3 | 61.8 | 51.7 | 75.7 | 48.0 | 64.6 | 2 h 11 | 0.68 M | 4,147 / 5,168 | 108 / 75 | 15.7 s |
| 42 | Qwen3.5-9B ⁸ | 2x5070ti | LM Studio | GGUF | off | 84.5 | 54.5 | 50.8 | 55.0 | 89.7 | 50.0 | 64.1 | — | 1.83 M | other machine | — | — |
| 43 | LFM3-1.7B | M5 Ultra 64GPU | oMLX | MLX 4-bit | low | 90.5 | 69.0 | 36.0 | 58.3 | 90.0 | 34.0 | 63.0 | 4 h 29 | 5.85 M | **21,476** / **14,744** | **417** / **285** | 5.3 s |
| 44 | MiniCPM5-15B-A2.5B ⁴⁸ ⁴⁹ | M5 Ultra 64GPU | oMLX | MLX 4-bit | off | 84.5 | 74.3 | 40.3 | 71.7 ⁴⁸ | 58.7 | 44.0 ⁴⁸ | 62.2 | 2 h 52 | 1.58 M | 4,523 / 2,815 ⁴⁹ | 176 / 85 ⁴⁹ | 28.8 s |
| 45 | LFM2.5-24B-A2B ⁷ | M5 Ultra 64GPU | oMLX | MLX 4-bit | always | 87.5 | 68.0 | 42.4 | 56.7 ⁴ | 76.3 | 35.0 | 61.0 | 12 h 25 | 6.34 M | 12,380 / 9,470 | 189 / 138 | 8.3 s |
| 46 | Spark-X2.6-4B ³¹ | M5 Ultra 64GPU | LM Studio | GGUF Q4_K_M | low | 62.5 | 62.5 | 53.0 | 73.3 | 85.0 | 29.0 | 60.9 | \~19 h | 7.34 M | 5,039 / 2,715 | 120 | 29 s |
| 47 | Gemma 4 E4B ⁸ | 2x5070ti | LM Studio | GGUF | off | 79.5 | 64.3 | 39.8 | 35.0 | 85.3 | 31.5 | 55.9 | — | 1.17 M | other machine | — | — |
| 48 | gpt-6-luna | cloud | OpenAI API | — | off | 81.0 | 61.8 | 52.9 | 25.0 | 79.3 | 32.0 | 55.3 | 0 h 59 | 0.13 M | cloud ³ | 60 | **1.2 s** |
| 49 | Spark-X2.6-4B | M5 Ultra 64GPU | LM Studio | GGUF Q4_K_M | off | 78.0 | 47.5 ² | 42.9 | 51.7 | 74.0 | 29.5 | 53.9 | 5 h 43 | 2.72 M | 5,039 / 2,715 | 120 | 29 s |
| 50 | Gemma 4 E4B ³⁴ | M5 Ultra 64GPU | oMLX | MLX 4-bit | off | 81.5 | 63.8 | 36.6 | 28.3 ³⁴ | 85.7 | 27.0 | 53.8 | 3 h 08 | 1.43 M | 5,054 / 8,840 | 147 / 56 | 9.2 s |
| 51 | LFM3-1.7B | M5 Ultra 64GPU | oMLX | MLX 4-bit | off | 70.5 | 53.3 | 40.3 | 38.3 ⁴ | 83.3 | 28.5 ⁴ | 52.4 | 4 h 01 | 5.47 M | **21,476** / **14,744** | **417** / **285** | 5.3 s |
| 52 | Spark-X2.6-4B ³⁵ | M5 Ultra 64GPU | oMLX | 4-bit (local conversion) | off | 73.0 | 48.0 | 37.2 | 40.0 ³⁵ | 73.0 | 16.5 ³⁵ | 47.9 | 4 h 15 | 3.08 M | 6,731 / 4,897 | 222 / 132 | 16.6 s |
| 53 | LFM2-24B-A2B (model deleted earlier) | M5 Ultra 64GPU | oMLX | MLX 4-bit | off | 87.0 | 49.0 ² | 27.7 ⁹ | 38.3 | 48.0 | 23.0 | 45.5 | 3 h 16 | 1.35 M | 9,630 / 9,240 ²⁰ | 165 ²⁰ | 8.5 s |
| — | GLM-5.3-Flash (stopped) ³² | M5 Ultra 64GPU | oMLX | oQ3.5e | off | 67.0 | 67.5 | not run | not run | 86.3 | 49.5 (186/200) | — | \~51 h, 4 suites |  | \~130–170 ³² | \~7 ³² | \~300 s at 40k |
| — | MiniMax-M3.1-Flash (paused) ³² | M5 Ultra 64GPU | oMLX | oQ3e | off | 66.5 | 59.5 ² | queued | queued | 75.7 | paused (52.0 at 25/200) | — | \~15 h so far |  | 203 at 4k / 556 at 109k ³² | 6.2 (4.9 at 109k) ³² | 109 s at 60k |
| — | Muse Glimmer 1.5 30B (off ignored) ³⁸ ⁴⁶ | 2x5070ti | LM Studio | UD-Q4_K_XL | xhigh | 94.5 | not run | not run | not run | not run | not run | — | 3 h 54 (IFEval only) |  | 2,541 / 2,925 | 41 / 38 | 27.7 s |
| — | Qwen3.8-27B (stopped) ³⁸ ⁵⁰ | 2x5070ti | vLLM | NVFP4 QAD | off | 85.0 | 78.3 | not run | not run | not run | not run | — | 1 h 26 (2 suites) |  | 2,344 / 2,606 | 81 / 64 | 30.4 s |

## Footnotes

The raised numbers in the notes match the markers in the table.

1. ¹ Cloud models that cannot switch reasoning off, run at their lowest setting (low) through their APIs, 23–30 Nov 2026.
2. ² The model answers MMLU-Pro with a single letter, without working the problem first, so the score measures raw knowledge.
3. ³ Cloud time to first token stays at about 1–2 s at any prompt length, so a prefill figure would mostly measure the network. Claude speed was not measured.
4. ⁴ Many answers reached the 16k output limit while still working and count as wrong.
5. ⁵ AIME ran twice; the score is the mean of the two repeats.
6. ⁷ LFM2.5-24B-A2B reasons even with reasoning off, so it is not strictly comparable with the reasoning-off rows; measured on the M5 Ultra, 23–30 Nov 2026.
7. ⁸ Qwen3.5-9B and Gemma 4 E4B, measured on the 2 × RTX 5070 Ti PC with LM Studio and published on 29 Nov 2026; their speed is not listed here, and some suites used other request settings, so allow a few points.
8. ⁹ 28 LongBench requests failed in the LFM2-24B-A2B run and count as wrong (53 of 191 correct).
9. Speed columns: cache-off reruns of 6 Dec on oMLX 0.8.2 at 512 / 5k / 20k / 80k tokens, except LFM2-24B and Spark GGUF (older cache-on figures, ²⁰), Qwen4 MLX (²²) and MiniCPM5 (⁴⁹); rows ³⁶ and ³⁷ measured 22 and 24 Dec on oMLX 0.8.8.
10. ²¹ ²⁵ ²⁹ Reasoning-low rows (Qwen4, Qwen3.6, Qwen3.8-27B): same subsets and sampling (temperature 0.6, top_p 0.95, top_k 20, seeded). ²³ ²⁴ ²⁸: some answers truncated at the 32k / 40k output limit.
11. ²² Qwen4 MLX 4-bit speed was measured on 5 Dec 2026 on a patched oMLX 0.8.5: the 5k figures with the SSD cache off, the 80k figures in an earlier run that day.
12. ²⁶ ²⁷ Haiku and Sonnet low: adaptive thinking at low effort, 16k output budget; AIME provisionally re-scored from the final bold/boxed answer (method reproduces the reviewed reasoning-off scores exactly).
13. ³⁰ gpt-6.1-terra low via the AIRelays relay, 16k output budget, no errors or truncations. ³¹ Spark GGUF low on LM Studio: MMLU-Pro 200 and LongBench 100 run 6 Dec (128k context); IFEval, AIME, BFCL, SuperGPQA earlier.
14. ³² Measured under the macOS default GPU cap of 77.8 GB (reboot 28 Nov → 6 Dec 12:38); not representative. The GPU wired limit is now permanently 92 GB. GLM cannot be re-run (model deleted); MiniMax will be re-tuned.
15. ³³ Flash-Next oQ4e 80k point re-run with the 92 GB GPU limit (prompt 72k tokens); it had failed earlier on 6 Dec under the 77.8 GB cap.
16. ³⁴ Gemma 4 E4B MLX 4-bit (mlx-community/gemma-4-e4b-it-4bit), reasoning off, same protocol as the PC run. AIME 20.0 raw, 28.3 re-scored from the final answer; LongBench 36.6 raw (PC 39.8 after its re-grade).
17. ³⁵ Spark-X2.6-4B MLX 4-bit converted locally (mlx_lm.convert, 4-bit g64) from XHToken's original weights; reasoning off. 9 IFEval and 27 MMLU-Pro answers truncated. Completed on 6 Dec (LongBench 37.2, AIME 40.0, SuperGPQA 16.5); also truncated: AIME 29/60, SuperGPQA 97/200, LongBench 2/191.
18. ³⁶ Added 22 Dec 2026. Qwen4-35B-A3B oQ4e-mtp (mlx-community, built by Jundot) and NemoChonk-Nano-95B-A7B-Preview oQ4e-mtp (Mistral 5 Nano Preview, 95B total / 6.7B active): speed from Wattever run 20261222-145823 on oMLX 0.8.8, cache off, one request at a time, 256-token answers, reasoning left at the engine default: Mistral reasoned (255 of 256 tokens), Qwen4 recorded 0 reasoning tokens. Prompt sizes 512 / 5k / 10k / 20k / 40k / 80k / 100k; the table shows 5k and 80k. Capability suites not run yet. The same run re-measured Flash-Next on 0.8.8: oQ3e 1,107 / 4,297 prefill and 103 / 87 decode (TTFT 18.8 s at 80k); oQ4e 1,919 / 4,276 and 116 / 97 (18.9 s). Their rows keep the 6 Dec figures.
19. ³⁷ Added 24 Dec 2026. Muse-Glimmer-1.5-30B oQ4e (mlx-community, community quant made with oQ on oMLX 0.8.7 by ngutech21, run without a drafter; no Jundot or official oQ build exists for 1.5): speed from the same Wattever benchmark 20261222-145823 on oMLX 0.8.8, cache off, one request, 256-token answers, 17 reasoning tokens in the 5k answer. Capability suites not run yet.
20. ³⁸ Rows from the 2 × RTX 5070 Ti PC, added 27–28 Dec 2026. Engines: Basalt 0.11 (MXFP4 pack, peer mode), vLLM 0.36 nightly (NVFP4; 0.34 nightly for Qwen3.8-27B), llama.cpp b13000 (b13604 for Muse Glimmer UD-Q4_K_XL), LM Studio, capy-flash 0.21 (⁵²). Reasoning-on sampling is identical to the Mac rows (temperature 0.6, top_p 0.95, top_k 20, seeded). The vendor-recommended sampling for Mistral and Muse differs (temperature 1.0); those rows will be re-run. The Qwen4 NVFP4 checkpoint also defaults to temperature 1.0. Runs made with the full question counts are scored on the nested quick subset. AIME scores are the original results, not blind-reviewed. Eval time = summed answer time of the quick-protocol questions. Speed: one request at a time; one sample per size, except two (median) for Mistral off and the LM Studio and llama.cpp rows.
21. ³⁹ Mistral 5 Nano without reasoning: thinking suppressed to 1–3 tokens (the template has no off). LongBench: 2 engine errors counted as incorrect. Truncated at the 16k output limit: AIME 8/60, SuperGPQA 7/200.
22. ⁴⁰ Basalt streams reasoning first, so Wattever records no decode speed; derived here as (completion tokens − 1) / decode time per case. The low set ran with Basalt's default cap, which ends thinking at 75 % of the token limit and forces an answer; it closed 7 answers (4 AIME, 2 of them correct; 3 SuperGPQA, all wrong), so its 0 truncations are not comparable with other engines.
23. ⁴¹ Muse Glimmer 1.5 NVFP4 (Meta QAT): low is the lowest effort the template accepts; DFlash-2 drafter on; BF16 KV cache.
24. ⁴² As ⁴¹ but with an FP8 KV cache at the default scale (no calibrated scales in the checkpoint). Mean 1.6 below the BF16 run; the tilt is not significant (40 answers right only with BF16, 27 only with FP8, p = 0.14).
25. ⁴³ Qwen4 NVFP4 (NVIDIA ModelOpt) with an FP8 KV cache. The reasoning-off run used vLLM's qwen3_coder tool parser, the low and high runs the qwen4 parser, so BFCL is not strictly comparable between them. The 8,060 tok/s prefill at 5k is a single sample; the off and low runs gave 4,901 and 4,825.
26. ⁴⁴ Answers truncated at the output limit: high 19 (AIME 6/60, SuperGPQA 9/100, MMLU-Pro 3/200, IFEval 1/200); low 9 (AIME 4/60, SuperGPQA 5/100); off 11 (AIME 3/60, SuperGPQA 8/200).
27. ⁴⁵ Measured 5–6 Dec 2026, reasoning off. Qwen4 UD-Q4_K_XL without DFlash2 ran with no speculative decoding and has its own speed run. The other two sets have none: the Qwen4 + DFlash2 speed figures come from the speed-only set of the same day with the same configuration (set-20261205-131957-960fe0f1, DFlash2 depth 5, reasoning off); no matching speed run exists for Qwen3.6.
28. ⁴⁶ LM Studio ignored the reasoning-off request and the model ran at its default xhigh effort. Stopped after IFEval; MMLU-Pro was cancelled at 152 of 1,400 answers and is not scored.
29. ⁴⁷ Reasoning high: 12 answers truncated at the output limit (IFEval 5/200, SuperGPQA 3/100, MMLU-Pro 2/200, AIME 2/60).
30. ⁴⁸ Measured 7–10 Dec 2026 on the M5 Ultra, added to this table on 27 Dec. AIME scores are the original results, not blind-reviewed. Eval time = summed answer time. Flash-Next xhigh and Qwen4 high reuse the speed figures of the same model's other rows. Truncated answers: Flash-Next xhigh 32 (SuperGPQA 17/100, MMLU-Pro 7/200, AIME 6/60, IFEval 1/200, BFCL 1/300); Qwen4 high 19 (SuperGPQA 11/100, AIME 5/60, MMLU-Pro 3/200); MiniCPM5 low 30 (SuperGPQA 12/100, AIME 8/60, IFEval 4/200, MMLU-Pro 3/200, LongBench 3/100); MiniCPM5 off 39 (SuperGPQA 16/200, AIME 14/60, IFEval 5/200, MMLU-Pro 3/400, BFCL 1/300).
31. ⁴⁹ MiniCPM5-15B-A2.5B MLX 4-bit (official openbmb build): speed from the run of 7 Dec 2026 on a development build of oMLX (main + #6075), one request at a time.
32. ⁵⁰ Qwen3.8-27B NVFP4 QAD (NVIDIA), measured on 27 Dec 2026. Context 163,840 tokens with MTP against 227,136 without; MTP 3 = 3 draft tokens, about 85 % accepted. The capability set was stopped after IFEval and MMLU-Pro.
33. ⁵¹ Mistral 5 Nano at high, measured on 27–28 Dec 2026 on Basalt 0.11.0 in peer mode without Basalt's automatic reasoning cap (--answer-room 0). 19 answers hit the output limit and were scored wrong (SuperGPQA 10/100, AIME 5/60, MMLU-Pro 2/200, IFEval 1/200, LongBench 1/100). 2.32 M output tokens against 0.97 M at low; median reasoning 424 tokens per answer against 169. No suite differs significantly from low (all suites pooled: p = 0.80).
34. ⁵² Speed only, 28 Dec 2026. capy-flash v0.21.0 (ValerioDolci/capy-flash, Apache-2.0, forked from ninfer), the author's prebuilt Linux binary run in Docker on WSL2. Weights converted from the same Meta NVFP4 checkpoint and DFlash2 drafter. Started with the fallback flags (embedding table kept on the GPUs, 2,048-token prefill chunks) after WSL2 refused to pin host memory; inter-card transport 'mailbox'; up to 4 concurrent requests. The two GPUs together drew 295 W during the 80k request; peak 67 °C. Decode at 20k: 141 tok/s. The author's own figures on native Linux: decode 175 tok/s at short context and 184 to 206 at 65k to 90k, prefill 6,255 to 8,116; that prefill was not reproduced here.
35. ⁵³ Speed only, 28 Dec 2026. 7 draft tokens instead of 15, otherwise the standard Muse vLLM setup (⁴¹); KV pool 322,369 tokens; no speed gain.
36. ⁵⁴ Muse Glimmer 1.5 NVFP4 at xhigh, measured on 28 Dec 2026 with a BF16 KV cache like the other Muse levels. 18 answers hit the output limit and were scored wrong (SuperGPQA 11/100, IFEval 3/200, MMLU-Pro 2/200, AIME 1/60, BFCL 1/300). 3.07 M output tokens against 2.48 M at high. No suite differs significantly from high (all suites pooled: 23 answers right only at high, 25 only at xhigh, p = 0.89). The set was interrupted once for the capy-flash test and resumed from its saved answers (LongBench 31/100).
