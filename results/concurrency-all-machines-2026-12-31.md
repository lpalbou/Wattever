# Concurrency on three machines: 2x RTX 5070 Ti, M5 Ultra and M5 Max

Everything measured up to 31 December 2026 with more than one simultaneous request on these machines:

- **PC:** 2x RTX 5070 Ti (16 GB each), i7-5960X, 64 GB RAM, PCIe 3.0.
- **M5 Ultra:** Mac Studio, 64-core GPU, 96 GB.
- **M5 Max:** 40-core GPU, 128 GB.

**Two throughput terms are used throughout:**

- **Aggregate tok/s:** all requests together, output tokens per second of wall time, prefill included.
- **Per-request decode tok/s:** one request's streaming rate once its answer starts.

**The M5 Max was never measured above 2 requests**, except one Qwen3.8-27B run at 3. There is no M5 Max figure at 4 or 8, so the three machines can only be compared at 1 and 2 requests.

## Summary at 8 requests

Best configuration per machine and prompt size, among those tabulated below.

| Model | PC: aggregate tok/s at 8 req, 5k / 10k | M5 Ultra: aggregate tok/s at 8 req, 5k / 10k | M5 Max: aggregate tok/s at 8 req, 5k / 10k | PC / M5 Ultra | PC / M5 Max | Best PC configuration (5k; then 10k if different) | Same protocol? |
|---|---:|---:|---:|---:|---:|---|---|
| Qwen4-35B-A3B | 289 / 232 | 153 / 105 | not run | 1.9× / 2.2× | — | vLLM 0.36 NVFP4, PP=2, no MTP (tuned) | Yes |
| Qwen3.8-27B | 124 / 83 | 44 / 24 | not run | 2.8× / 3.5× | — | vLLM 0.34 NVFP4 QAD, TP=2, MTP 3; then vLLM 0.34 NVFP4 QAD, PP=2, no MTP | Yes (PC: short protocol) |
| Qwen3.8-Flash-Next | 35 / 33 | 71 / 45 | not run | 0.5× / 0.7× | — | Basalt 0.11 IQ3_S, split, 4 slots | Yes (PC: short protocol) |
| Muse Glimmer 1.5 30B | 199 / 148 | 54 / 32 | not run | 3.7× / 4.6× | — | vLLM 0.36 NVFP4, PP=2, FP8 KV, no drafter, 8 slots | Yes (PC: short protocol) |
| Mistral 5 Nano | 44 / 40 | not run / not run | not run | — / — | — | Basalt 0.11 MXFP4, peer, 8 slots, FP8 KV | PC only, short protocol |
| Qwen3.6-35B-A3B | not run / not run | 180 / not run | not run | — / — | — | — | M5 Ultra only, 30 Nov sweep |
| LFM2.5-24B-A2B | not run / not run | 378 / not run | not run | — / — | — | — | M5 Ultra only, 30 Nov sweep |

A ratio above 1 means the PC is faster.

## Summary at 2 requests

This is the only level where all three machines have data. Each figure is the best tabulated configuration at 2 requests, whatever the engine or quant.

| Model | PC: aggregate tok/s at 2 req, 5k / 10k | M5 Ultra: aggregate tok/s at 2 req, 5k / 10k | M5 Max: aggregate tok/s at 2 req, 5k / 10k | PC / M5 Ultra | PC / M5 Max | M5 Ultra / M5 Max | Same protocol? |
|---|---:|---:|---:|---:|---:|---:|---|
| Qwen4-35B-A3B | 131 / 97 | 130 / 107 | not run / not run | 1.0× / 0.9× | — / — | — / — | No: answer cap or repeats differ |
| Qwen3.8-27B | 93 / 91 | 37 / 25 | 8.5 / 5.5 | 2.5× / 3.7× | 10.9× / 16.5× | 4.4× / 4.4× | No: answer cap or repeats differ |
| Qwen3.8-Flash-Next | 34 / 15 | 65 / 45 | 12 / 9.1 | 0.5× / 0.3× | 2.7× / 1.7× | 5.2× / 4.9× | No: answer cap or repeats differ |
| Muse Glimmer 1.5 30B | 89 / 62 | 39 / 27 | not run / not run | 2.3× / 2.3× | — / — | — / — | Yes |
| Mistral 5 Nano | 27 / 23 | 93 / 68 | not run / not run | 0.3× / 0.3× | — / — | — / — | Yes (all 256-token cap) |
| Qwen3.6-35B-A3B | 112 / 78 | 151 / 100 | 51 / 32 | 0.7× / 0.8× | 2.2× / 2.4× | 3.0× / 3.1× | No: answer cap or repeats differ |
| Qwen3.5-9B | 77 / 62 | 118 / 78 | 31 / 21 | 0.7× / 0.8× | 2.5× / 3.0× | 3.8× / 3.8× | Yes (all 256-token cap) |
| gpt-oss-20b | 127 / 98 | 159 / 114 | 55 / 35 | 0.8× / 0.9× | 2.3× / 2.8× | 2.9× / 3.3× | Yes (all 256-token cap) |
| Gemma 4 E2B | 54 / 35 | 197 / 141 | 68 / not run | 0.3× / 0.3× | 0.8× / — | 2.9× / — | Yes (all 256-token cap) |
| Gemma 4 E4B | 65 / 54 | 134 / 106 | 46 / 29 | 0.5× / 0.5× | 1.4× / 1.9× | 2.9× / 3.7× | Yes (all 256-token cap) |
| Gemma 4 12B QAT | 74 / 56 | 52 / 32 | not run / 11 | 1.4× / 1.7× | — / 5.2× | — / 3.0× | Yes (all 256-token cap) |
| Gemma 4 26B-A4B QAT | 96 / 73 | not run / not run | 22 / 14 | — / — | 4.4× / 5.2× | — / — | Yes (all 256-token cap) |
| Spark-X2.6-4B | 110 / 94 | 102 / 75 | 41 / 28 | 1.1× / 1.2× | 2.7× / 3.3× | 2.5× / 2.7× | Yes (all 256-token cap) |
| LFM2.5-24B-A2B | 151 / 112 | 210 / not run | not run / not run | 0.7× / — | — / — | — / — | No: answer cap or repeats differ |
| Bonsai 27B | 63 / 44 | 31 / 20 | not run / not run | 2.0× / 2.2× | — / — | — / — | Yes (all 256-token cap) |

A ratio above 1 means the first machine is faster. The 5k and 10k figures for one machine can come from different configurations.

## Findings

- **At 8 requests the PC leads for models that fit in its VRAM.** At 5k and 10k tokens it gives 1.9 to 2.2 times the M5 Ultra's aggregate throughput on Qwen4-35B-A3B, 2.8 to 3.5 times on Qwen3.8-27B, and 3.7 to 4.6 times on Muse Glimmer 1.5.
- **The M5 Ultra leads for models that do not.** On Flash-Next it gives 1.4 to 2.0 times the PC's aggregate at 8 requests. On Mistral 5 Nano it gives 3.0 to 3.5 times at 2 requests; it was not measured at 8. The PC keeps part of these models' experts outside its VRAM.
- **The M5 Max is the slowest at 2 requests** in every comparison except Gemma 4 E2B against the PC. Against the M5 Ultra it gives 2.5 to 5.2 times less aggregate throughput.
- **A second request often slows the M5 Max down.** Aggregate throughput rose in 13 of 43 cells at 5k to 20k tokens and fell or stayed level in the rest. For Qwen3.8-27B oQ4e at 5k it dropped from 23 to 8.3 tok/s. The runs do not show why.
- **Closest like-for-like comparison:** Qwen3.8-27B GGUF Q4_K_M in LM Studio, 256-token cap, no MTP. With 2 requests, aggregate tok/s is 38 (PC), 22 (M5 Ultra) and 6.4 (M5 Max) at 5k, and 30, 15 and 4.2 at 10k. The larger PC leads in the summary also reflect vLLM, MTP and a different quant.
- **Small models in LM Studio at 2 requests are mixed.** The M5 Ultra leads on Qwen3.5-9B, gpt-oss-20b, Gemma 4 E2B and E4B; for Qwen3.5-9B and E4B its best figure uses an MLX quant. The PC leads on Gemma 4 12B QAT and Bonsai 27B, and narrowly on Spark.
- **Treat single cells with care.** On the PC, Qwen3.8-27B with PP=2 gives 91 aggregate tok/s at 2 requests and 10k tokens, more than at 4 or 8 requests. Most older runs have one repeat.
- **Biggest gap in the data:** the M5 Max at 4 and 8 requests. Running the reference protocol on it would complete the comparison.

## How comparable the runs are

- **Reference protocol ("Yes"):** 512-token answer cap, 2 repeats, prompts of 512 to 20k tokens, prefix cache off. The M5 Ultra run of 24 December and the PC vLLM sweeps of 28 and 29 December follow it. "Yes, but 5k and 10k only" means the same settings on a shorter grid.
- **Older protocol ("No: 256-token cap"):** a 256-token cap and mostly 1 repeat. All M5 Max runs use it. Where answers end on their own at about 200 tokens the cap hardly matters. Where they reach it, the shorter answer lowers aggregate tok/s, because prefill weighs more. The "Tokens per answer" column shows which case applies.
- **Warm-up** was on in every run. Prompts were unique in every run, so a prefix cache had nothing to reuse even where its setting was not recorded.
- **M5 Max runs** date from 5 to 18 November and mostly have one repeat, so a single slow measurement is not averaged out. No M5 Max run matches the reference protocol.
- **Quants and engines differ** between machines. The ratios compare complete setups, not only hardware.
- ᵃ These M5 Max runs went through a local endpoint whose engine was not recorded. An earlier report listed oMLX for Qwen3.8-27B oQ4e, Flash-Next oQ3e and Qwen3.6.

## Tables per model

One row per configuration and prompt size, for models measured with 2 or more requests on at least two machines. "not run" means there is no successful measurement for that cell.

### Qwen4-35B-A3B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, no MTP (tuned) | 512 | 80 | 115 | 205 | 343 | not run | 95 | 70 | 0.3 s | 1.1 s | 216 | 210,100 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, no MTP (tuned) | 2,000 | 76 | 114 | 212 | 361 | not run | 91 | 66 | 0.4 s | 1.1 s | 203 | 210,100 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, no MTP (tuned) | 5,000 | 69 | 104 | 185 | 289 | not run | 104 | 59 | 1.0 s | 1.8 s | 205 | 210,100 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, no MTP (tuned) | 10,000 | 68 | 97 | 150 | 232 | not run | 97 | 53 | 0.9 s | 2.9 s | 211 | 210,100 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, no MTP (tuned) | 20,000 | 61 | 84 | 125 | 137 | not run | 103 | 44 | 1.4 s | 4.8 s | 211 | 210,100 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, MTP 2 | 512 | 138 | 181 | 254 | 324 | not run | 169 | 100 | 0.3 s | 1.1 s | 209 | 161,183 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, MTP 2 | 2,000 | 121 | 143 | 227 | 239 | not run | 203 | 83 | 0.6 s | 2.3 s | 205 | 161,183 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, MTP 2 | 5,000 | 86 | 131 | 150 | 160 | not run | 163 | 65 | 1.1 s | 3.9 s | 206 | 161,183 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, MTP 2 | 10,000 | 80 | 89 | 110 | 109 | not run | 171 | 52 | 1.5 s | 7.2 s | 218 | 161,183 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, MTP 2 | 20,000 | 47 | 61 | 62 | 63 | not run | 166 | 50 | 3.0 s | 14 s | 211 | 161,183 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no MTP | 512 | 72 | 103 | 203 | 322 | not run | 82 | 56 | 0.3 s | 1.3 s | 209 | 198,535 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no MTP | 2,000 | 66 | 106 | 156 | 227 | not run | 84 | 46 | 0.7 s | 2.3 s | 207 | 198,535 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no MTP | 5,000 | 55 | 82 | 128 | 156 | not run | 80 | 36 | 1.2 s | 4.2 s | 203 | 198,535 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no MTP | 10,000 | 44 | 71 | 88 | 110 | not run | 83 | 30 | 2.2 s | 7.2 s | 210 | 198,535 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no MTP | 20,000 | 37 | 45 | 54 | 59 | not run | 79 | 26 | 3.1 s | 13 s | 215 | 198,535 | Yes |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 512 | 93 | 126 | not run | not run | not run | 112 | not run | 0.4 s | not run | 200 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 5,000 | 70 | 76 | not run | not run | not run | 108 | not run | 1.1 s | not run | 214 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 10,000 | 55 | 54 | not run | not run | not run | 106 | not run | 2.0 s | not run | 219 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 20,000 | 36 | 32 | not run | not run | not run | 100 | not run | 3.8 s | not run | 210 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 40,000 | 20 | 17 | not run | not run | not run | 90 | not run | 7.7 s | not run | 203 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 80,000 | 12 | 9.4 | not run | not run | not run | 75 | not run | 16 s | not run | 225 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000, UD-Q4_K_XL, no speculation | 120,000 | 8.1 | 6.4 | not run | not run | not run | 65 | not run | 24 s | not run | 222 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 512 | 121 | 136 | not run | not run | not run | 160 | not run | 0.4 s | not run | 199 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 5,000 | 70 | 69 | not run | not run | not run | 129 | not run | 1.4 s | not run | 210 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 10,000 | 47 | 46 | not run | not run | not run | 123 | not run | 2.7 s | not run | 202 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 20,000 | 31 | 27 | not run | not run | not run | 123 | not run | 5.2 s | not run | 208 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 40,000 | 16 | 15 | not run | not run | not run | 106 | not run | 11 s | not run | 207 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 80,000 | 8.9 | 8.1 | not run | not run | not run | 96 | not run | 23 s | not run | 216 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13000 + PR, UD-Q4_K_XL, DFlash2 depth 5 | 120,000 | 6.1 | 5.9 | not run | not run | not run | 81 | not run | 35 s | not run | 227 | — | No: 256-token cap, 2 repeats |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 512 | 111 | 139 | 243 | 313 | not run | 138 | 51 | 0.9 s | 0.9 s | 202 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 2,000 | 110 | 143 | 196 | 250 | not run | 183 | 48 | 0.7 s | 1.9 s | 208 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 5,000 | 77 | 130 | 144 | 153 | not run | 127 | 36 | 1.3 s | 3.8 s | 208 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 10,000 | 78 | 99 | 111 | 105 | not run | 149 | 30 | 1.4 s | 6.9 s | 219 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 20,000 | 55 | 62 | 63 | 61 | not run | 141 | 25 | 2.1 s | 13 s | 207 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 512 | 148 | 118 | not run | not run | not run | 234 | not run | 0.5 s | not run | 197 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 5,000 | 88 | 128 | not run | not run | not run | 164 | not run | 1.1 s | not run | 209 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 10,000 | 94 | 107 | not run | not run | not run | 202 | not run | 1.3 s | not run | 222 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 20,000 | 65 | 62 | not run | not run | not run | 181 | not run | 2.0 s | not run | 202 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 40,000 | 41 | 36 | not run | not run | not run | 182 | not run | 4.2 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 80,000 | 20 | 19 | not run | not run | not run | 159 | not run | 8.9 s | not run | 204 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 100,000 | 20 | 16 | not run | not run | not run | 170 | not run | 11 s | not run | 237 | — | No: 256-token cap, 1 repeat |

### Qwen3.8-27B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2 (41/23 layers), MTP 3 (tuned) | 512 | 79 | 82 | 163 | 275 | not run | 97 | 44 | 0.6 s | 1.2 s | 235 | 96,503 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2 (41/23 layers), MTP 3 (tuned) | 2,000 | 78 | 72 | 118 | 183 | not run | 97 | 35 | 0.6 s | 2.6 s | 215 | 96,503 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2 (41/23 layers), MTP 3 (tuned) | 5,000 | 62 | 67 | 96 | 123 | not run | 89 | 35 | 1.0 s | 4.1 s | 218 | 96,503 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2 (41/23 layers), MTP 3 (tuned) | 10,000 | 54 | 91 | 81 | 76 | not run | 94 | 28 | 1.8 s | 8.0 s | 248 | 96,503 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2 (41/23 layers), MTP 3 (tuned) | 20,000 | 48 | 54 | 55 | 57 | not run | 91 | 43 | 2.6 s | 17 s | 248 | 96,503 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3 | 512 | 121 | 179 | 312 | 436 | not run | 147 | 87 | 0.4 s | 1.4 s | 239 | 186,573 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3 | 2,000 | 102 | 133 | 170 | 221 | not run | 140 | 59 | 0.6 s | 3.5 s | 216 | 186,573 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3 | 5,000 | 68 | 81 | 107 | 124 | not run | 133 | 41 | 1.5 s | 7.1 s | 224 | 186,573 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3 | 10,000 | 50 | 58 | 65 | 72 | not run | 135 | 31 | 2.8 s | 14 s | 232 | 186,573 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3 | 20,000 | 34 | 34 | 34 | 37 | not run | 136 | 26 | 5.9 s | 27 s | 241 | 186,573 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, no MTP | 512 | 63 | 108 | 193 | 322 | not run | 69 | 55 | 0.3 s | 1.4 s | 236 | 236,188 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, no MTP | 2,000 | 58 | 91 | 136 | 198 | not run | 69 | 44 | 0.6 s | 3.3 s | 214 | 236,188 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, no MTP | 5,000 | 47 | 65 | 94 | 113 | not run | 69 | 30 | 1.4 s | 6.7 s | 218 | 236,188 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, no MTP | 10,000 | 41 | 51 | 62 | 71 | not run | 69 | 24 | 2.7 s | 13 s | 245 | 236,188 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, no MTP | 20,000 | 27 | 32 | 33 | 37 | not run | 68 | 16 | 5.6 s | 26 s | 240 | 236,188 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, 16 slots | 5,000 | not run | not run | 103 | 122 | 126 | not run | 39 | not run | 7.0 s | 219 | 186,573 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, 16 slots | 10,000 | not run | not run | 69 | 70 | 68 | not run | 29 | not run | 13 s | 229 | 186,573 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2, no MTP | 5,000 | not run | not run | 70 | 110 | not run | not run | 18 | not run | 3.4 s | 217 | 207,257 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, PP=2, no MTP | 10,000 | not run | not run | 61 | 83 | not run | not run | 16 | not run | 5.7 s | 258 | 207,257 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, speed step | 512 | 123 | 186 | not run | not run | not run | 151 | not run | 0.3 s | not run | 238 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, speed step | 5,000 | 75 | 93 | not run | not run | not run | 138 | not run | 1.3 s | not run | 213 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, speed step | 20,000 | 29 | 35 | not run | not run | not run | 134 | not run | 5.4 s | not run | 222 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, speed step | 80,000 | 7.7 | 7.4 | not run | not run | not run | 128 | not run | 31 s | not run | 250 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 512 | 36 | 54 | 78 | 150 | not run | 41 | 25 | 0.7 s | 3.0 s | 239 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 5,000 | 29 | 38 | 46 | 64 | not run | 40 | 15 | 2.0 s | 11 s | 218 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 10,000 | 25 | 30 | 35 | 42 | not run | 39 | 11 | 3.5 s | 20 s | 251 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 20,000 | 18 | 19 | 20 | 23 | not run | 37 | 6.8 | 6.7 s | 37 s | 242 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 40,000 | 11 | 10 | 11 | not run | not run | 33 | not run | 16 s | not run | 256 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 80,000 | 4.8 | 4.1 | not run | not run | not run | 27 | not run | 42 s | not run | 250 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 100,000 | 3.4 | 2.0 | not run | not run | not run | 22 | not run | 56 s | not run | 228 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 512 | 45 | 92 | 139 | 174 | not run | 52 | 31 | 0.7 s | 3.0 s | 241 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 5,000 | 35 | 50 | 59 | 65 | not run | 54 | 17 | 2.4 s | 12 s | 226 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 10,000 | 27 | 37 | 42 | 43 | not run | 47 | 13 | 4.2 s | 22 s | 254 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 20,000 | 18 | 22 | 21 | not run | not run | 46 | not run | 8.4 s | not run | 245 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 40,000 | 10 | 11 | 3.8 | not run | not run | 46 | not run | 20 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 512 | 41 | 63 | 90 | 120 | not run | 46 | 19 | 0.6 s | 2.9 s | 227 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 5,000 | 31 | 41 | 49 | 56 | not run | 45 | 12 | 2.0 s | 11 s | 199 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 10,000 | 26 | 32 | 36 | 39 | not run | 44 | 9.8 | 3.5 s | 19 s | 221 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 20,000 | 18 | 19 | 21 | 22 | not run | 42 | 7.0 | 6.7 s | 37 s | 216 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 40,000 | 9.9 | 8.6 | 9.5 | not run | not run | 39 | not run | 15 s | not run | 196 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 80,000 | 4.1 | 3.3 | not run | not run | not run | 34 | not run | 42 s | not run | 193 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 100,000 | 3.2 | 3.2 | not run | not run | not run | 32 | not run | 57 s | not run | 205 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 512 | 39 | 66 | 111 | 150 | not run | 51 | 27 | 1.0 s | 2.9 s | 220 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 2,000 | 49 | 46 | 78 | 86 | not run | 70 | 23 | 1.2 s | 8.3 s | 217 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 5,000 | 32 | 31 | 25 | 44 | not run | 70 | 20 | 3.5 s | 19 s | 209 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 10,000 | 24 | 20 | 24 | 24 | not run | 63 | 20 | 6.1 s | 38 s | 215 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 20,000 | 14 | 13 | 14 | 14 | not run | 63 | 19 | 13 s | 71 s | 224 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 5,000 | 37 | 31 | 36 | not run | not run | 77 | not run | 3.2 s | not run | 211 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 10,000 | 26 | 22 | 24 | not run | not run | 93 | not run | 6.1 s | not run | 216 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 20,000 | 14 | 13 | 13 | not run | not run | 79 | not run | 12 s | not run | 216 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 40,000 | 7.0 | 6.4 | 6.3 | not run | not run | 78 | not run | 29 s | not run | 216 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 80,000 | 3.2 | 3.1 | 2.8 | not run | not run | 71 | not run | 70 s | not run | 226 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 100,000 | 2.6 | 2.5 | 2.5 | not run | not run | 65 | not run | 94 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 512 | 40 | 54 | not run | not run | not run | 46 | not run | 0.7 s | not run | 232 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 5,000 | 22 | 22 | 28 | not run | not run | 44 | not run | 4.9 s | not run | 213 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 10,000 | 15 | 15 | 17 | not run | not run | 43 | not run | 9.7 s | not run | 222 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 20,000 | 8.8 | 8.5 | 9.1 | not run | not run | 39 | not run | 21 s | not run | 227 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 40,000 | 4.6 | 4.6 | 4.9 | not run | not run | 33 | not run | 48 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 80,000 | 1.8 | 2.0 | not run | not run | not run | 25 | not run | 120 s | not run | 244 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 100,000 | 1.5 | 1.5 | not run | not run | not run | 22 | not run | 162 s | not run | 252 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 5,000 | 23 | 27 | 28 | not run | not run | 58 | not run | 5.5 s | not run | 208 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 10,000 | 15 | 16 | 16 | not run | not run | 56 | not run | 10 s | not run | 211 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 20,000 | 8.8 | 9.2 | 8.9 | not run | not run | 52 | not run | 22 s | not run | 227 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 40,000 | 4.7 | 4.7 | 4.7 | not run | not run | 48 | not run | 50 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 80,000 | 1.5 | 2.0 | not run | not run | not run | 29 | not run | 123 s | not run | 228 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 100,000 | 1.4 | 1.4 | not run | not run | not run | 31 | not run | 164 s | not run | 246 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 512 | 48 | 79 | not run | not run | not run | 54 | not run | 0.6 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 5,000 | 31 | 37 | 44 | not run | not run | 52 | not run | 3.3 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 10,000 | 23 | 25 | 27 | not run | not run | 52 | not run | 6.3 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 20,000 | 14 | 14 | 15 | not run | not run | 49 | not run | 13 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 40,000 | 7.2 | 7.1 | 7.2 | not run | not run | 46 | not run | 30 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 80,000 | 3.3 | 3.2 | 3.2 | not run | not run | 41 | not run | 72 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 100,000 | 2.5 | 2.4 | 2.4 | not run | not run | 39 | not run | 95 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 512 | 37 | 52 | not run | not run | not run | 46 | not run | 1.2 s | not run | 227 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 5,000 | 22 | 23 | not run | not run | not run | 45 | not run | 4.8 s | not run | 201 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 10,000 | 15 | 17 | not run | not run | not run | 44 | not run | 9.7 s | not run | 238 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 20,000 | 7.9 | 8.2 | not run | not run | not run | 40 | not run | 21 s | not run | 208 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 40,000 | 3.9 | 3.7 | not run | not run | not run | 34 | not run | 48 s | not run | 203 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 80,000 | 1.5 | 1.5 | not run | not run | not run | 25 | not run | 119 s | not run | 194 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 512 | 54 | 24 | not run | not run | not run | 67 | not run | 0.8 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 5,000 | 23 | 8.3 | not run | not run | not run | 59 | not run | 5.3 s | not run | 203 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 10,000 | 14 | 5.5 | not run | not run | not run | 48 | not run | 12 s | not run | 216 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 20,000 | 6.3 | 3.1 | not run | not run | not run | 45 | not run | 28 s | not run | 207 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 40,000 | 2.6 | 1.5 | not run | not run | not run | 29 | not run | 77 s | not run | 218 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 80,000 | 0.8 | 0.7 | not run | not run | not run | 14 | not run | 255 s | not run | 206 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 512 | 27 | 17 | not run | not run | not run | 29 | not run | 0.6 s | not run | 230 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 5,000 | 17 | 7.3 | not run | not run | not run | 28 | not run | 5.7 s | not run | 226 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 10,000 | 9.8 | 5.2 | not run | not run | not run | 23 | not run | 12 s | not run | 215 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 20,000 | 4.8 | 3.2 | not run | not run | not run | 18 | not run | 35 s | not run | 232 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 40,000 | 2.2 | 1.4 | not run | not run | not run | 14 | not run | 83 s | not run | 218 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 80,000 | 0.6 | 0.6 | not run | not run | not run | 9.3 | not run | 316 s | not run | 199 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 512 | 25 | 11 | not run | not run | not run | 28 | not run | 0.8 s | not run | 241 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 5,000 | 13 | 6.4 | not run | not run | not run | 22 | not run | 7.4 s | not run | 220 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 10,000 | 7.5 | 4.2 | not run | not run | not run | 18 | not run | 20 s | not run | 253 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 20,000 | 3.6 | 2.2 | not run | not run | not run | 12 | not run | 49 s | not run | 232 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 40,000 | 1.1 | 1.2 | not run | not run | not run | 7.0 | not run | 187 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 512 | 16 | 15 | not run | not run | not run | 20 | not run | 1.9 s | not run | 235 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 5,000 | 7.7 | 8.5 | not run | not run | not run | 17 | not run | 17 s | not run | 236 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 10,000 | 4.6 | 5.4 | not run | not run | not run | 15 | not run | 37 s | not run | 215 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 20,000 | 2.5 | 3.2 | not run | not run | not run | 11 | not run | 100 s | not run | 221 | — | No: 256-token cap, 1 to 2 repeats |
| M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 40,000 | 2.0 | 2.1 | not run | not run | not run | 10 | not run | 82 s | not run | 211 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 80,000 | 0.9 | 0.9 | not run | not run | not run | 8.6 | not run | 204 s | not run | 208 | — | No: 256-token cap, 1 repeat |

### Qwen3.8-Flash-Next

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 4 slots | 5,000 | 20 | not run | 34 | 35 | not run | 66 | 33 | 6.6 s | 24 s | 187 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 4 slots | 10,000 | 26 | not run | 30 | 33 | not run | 95 | 46 | 5.5 s | 30 s | 193 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 8 slots | 5,000 | 21 | not run | 33 | 34 | not run | 63 | 24 | 6.1 s | 37 s | 193 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 8 slots | 10,000 | 21 | not run | 29 | 31 | not run | 101 | 24 | 6.7 s | 42 s | 189 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, peer, 8 slots | 5,000 | 16 | not run | 26 | 28 | not run | 55 | 13 | 8.8 s | 38 s | 186 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, peer, 8 slots | 10,000 | 12 | not run | 17 | 18 | not run | 89 | 51 | 14 s | 49 s | 193 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning off | 512 | 25 | 51 | not run | not run | not run | 35 | not run | 2.6 s | not run | 209 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning off | 5,000 | 18 | 26 | not run | not run | not run | 58 | not run | 8.1 s | not run | 194 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning off | 20,000 | 15 | 18 | not run | not run | not run | 86 | not run | 11 s | not run | 199 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning off | 80,000 | 7.9 | 7.6 | not run | not run | not run | 98 | not run | 23 s | not run | 197 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning low | 512 | 29 | 61 | not run | not run | not run | 40 | not run | 2.4 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning low | 5,000 | 20 | 34 | not run | not run | not run | 58 | not run | 7.3 s | not run | 224 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning low | 20,000 | 18 | 20 | not run | not run | not run | 94 | not run | 11 s | not run | 234 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning low | 80,000 | 9.2 | 8.9 | not run | not run | not run | 85 | not run | 24 s | not run | 249 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, IQ3_S, ub 2048, experts partly on CPU | 5,000 | 6.4 | not run | 7.9 | 8.0 | not run | 13 | 2.2 | 15 s | 94 s | 188 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, IQ3_S, ub 2048, experts partly on CPU | 10,000 | 4.5 | not run | 5.0 | 5.2 | not run | 13 | 1.7 | 26 s | 162 s | 188 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 512 | 21 | 30 | not run | not run | not run | 36 | not run | 4.6 s | not run | 206 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 5,000 | 16 | 20 | not run | not run | not run | 47 | not run | 7.9 s | not run | 196 | — | No: 256-token cap, 2 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 10,000 | 13 | 15 | not run | not run | not run | 55 | not run | 12 s | not run | 202 | — | No: 256-token cap, 2 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 20,000 | 10 | 11 | not run | not run | not run | 59 | not run | 16 s | not run | 202 | — | No: 256-token cap, 2 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 40,000 | 7.9 | 8.2 | not run | not run | not run | 56 | not run | 23 s | not run | 201 | — | No: 256-token cap, 2 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 80,000 | 4.8 | 4.4 | not run | not run | not run | 62 | not run | 38 s | not run | 191 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Strata, IQ3_S | 100,000 | 3.6 | 3.2 | not run | not run | not run | 62 | not run | 51 s | not run | 184 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ3e-mtp, MTP | 512 | 77 | 101 | 156 | 198 | not run | 92 | 33 | 0.6 s | 1.6 s | 187 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ3e-mtp, MTP | 2,000 | 70 | 83 | 112 | 129 | not run | 112 | 27 | 1.2 s | 4.1 s | 202 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ3e-mtp, MTP | 5,000 | 56 | 65 | 72 | 71 | not run | 109 | 21 | 1.8 s | 9.0 s | 189 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ3e-mtp, MTP | 10,000 | 42 | 45 | 48 | 45 | not run | 109 | 23 | 2.9 s | 17 s | 199 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ3e-mtp, MTP | 20,000 | 31 | 27 | 27 | 26 | not run | 112 | 21 | 4.6 s | 33 s | 191 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 512 | 60 | 90 | 111 | 164 | not run | 114 | 32 | 1.5 s | 2.8 s | 186 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 5,000 | 36 | 54 | 41 | 57 | not run | 103 | 15 | 3.8 s | 10 s | 195 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 20,000 | 24 | 24 | 24 | 23 | not run | 97 | 18 | 5.7 s | 34 s | 186 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 64,000 | 11 | 8.8 | 8.5 | not run | not run | 94 | not run | 16 s | not run | 190 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 5,000 | 39 | 54 | 65 | not run | not run | 98 | not run | 3.0 s | not run | 191 | — | No: 256-token cap, 1 to 4 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 10,000 | 38 | 39 | 42 | not run | not run | 104 | not run | 3.3 s | not run | 192 | — | No: 256-token cap, 1 to 3 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 20,000 | 28 | 26 | 24 | not run | not run | 101 | not run | 4.9 s | not run | 192 | — | No: 256-token cap, 1 to 4 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 40,000 | 15 | 14 | 13 | not run | not run | 92 | not run | 9.8 s | not run | 186 | — | No: 256-token cap, 1 to 3 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 80,000 | 8.3 | 7.0 | 6.1 | not run | not run | 88 | not run | 20 s | not run | 182 | — | No: 256-token cap, 1 to 4 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 100,000 | 7.2 | 6.5 | not run | not run | not run | 86 | not run | 25 s | not run | 201 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 120,000 | 5.7 | 5.0 | not run | not run | not run | 81 | not run | 30 s | not run | 183 | — | No: 256-token cap, 1 to 3 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 150,000 | 4.1 | 3.3 | not run | not run | not run | 67 | not run | 41 s | not run | 173 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 512 | 80 | 100 | not run | not run | not run | 101 | not run | 0.5 s | not run | 205 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 5,000 | 46 | 52 | not run | not run | not run | 116 | not run | 2.4 s | not run | 194 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 10,000 | 35 | 36 | not run | not run | not run | 118 | not run | 4.1 s | not run | 195 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 20,000 | 27 | 26 | not run | not run | not run | 117 | not run | 6.1 s | not run | 200 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 40,000 | 16 | 17 | not run | not run | not run | 106 | not run | 10 s | not run | 199 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 80,000 | 8.8 | 8.9 | not run | not run | not run | 97 | not run | 19 s | not run | 187 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 100,000 | 7.5 | 7.3 | not run | not run | not run | 94 | not run | 23 s | not run | 190 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 512 | 23 | 28 | not run | not run | not run | 31 | not run | 2.0 s | not run | 193 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 5,000 | 17 | 12 | not run | not run | not run | 35 | not run | 5.7 s | not run | 182 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 10,000 | 13 | 9.1 | not run | not run | not run | 38 | not run | 10 s | not run | 204 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 20,000 | 8.2 | 5.4 | not run | not run | not run | 41 | not run | 19 s | not run | 184 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 40,000 | 4.3 | 3.4 | not run | not run | not run | 38 | not run | 40 s | not run | 193 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 80,000 | 1.8 | 1.7 | not run | not run | not run | 30 | not run | 89 s | not run | 176 | — | No: 256-token cap, 1 repeat |

### Muse Glimmer 1.5 30B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 16 slots (tuned) | 512 | 49 | 84 | 163 | 296 | not run | 50 | 48 | 0.3 s | 1.4 s | 355 | 879,465 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 16 slots (tuned) | 2,000 | 45 | 74 | 136 | 233 | not run | 50 | 47 | 0.7 s | 3.1 s | 294 | 879,465 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 16 slots (tuned) | 5,000 | 42 | 70 | 118 | 190 | not run | 50 | 42 | 1.0 s | 4.7 s | 276 | 879,465 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 16 slots (tuned) | 10,000 | 39 | 62 | 97 | 137 | not run | 51 | 36 | 1.8 s | 7.4 s | 282 | 879,465 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 16 slots (tuned) | 20,000 | 33 | 53 | 70 | 91 | not run | 51 | 27 | 3.0 s | 13 s | 297 | 879,465 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 8 slots | 5,000 | not run | not run | 125 | 199 | not run | not run | 44 | not run | 4.4 s | 270 | 883,208 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, FP8 KV, no drafter, 8 slots | 10,000 | not run | not run | 107 | 148 | not run | not run | 37 | not run | 6.4 s | 285 | 883,208 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, BF16 KV, no drafter, 16 slots | 5,000 | not run | not run | 111 | 171 | 238 | not run | 35 | not run | 4.6 s | 269 | 488,384 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, PP=2, BF16 KV, no drafter, 16 slots | 10,000 | not run | not run | 94 | 131 | 167 | not run | 30 | not run | 6.5 s | 277 | 488,384 | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, DFlash2 | 512 | 196 | 270 | 354 | 433 | not run | 227 | 86 | 0.3 s | 2.3 s | 351 | 262,801 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, DFlash2 | 2,000 | 105 | 141 | 173 | 196 | not run | 159 | 45 | 1.0 s | 5.1 s | 288 | 262,801 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, DFlash2 | 5,000 | 66 | 89 | 107 | 113 | not run | 131 | 30 | 1.8 s | 9.0 s | 278 | 262,801 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, DFlash2 | 10,000 | 47 | 58 | 63 | 67 | not run | 110 | 23 | 3.3 s | 16 s | 267 | 262,801 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, DFlash2 | 20,000 | 28 | 36 | 38 | 40 | not run | 94 | 20 | 6.7 s | 30 s | 281 | 262,801 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no drafter | 512 | 67 | 111 | 207 | 322 | not run | 71 | 61 | 0.4 s | 2.5 s | 347 | 569,821 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no drafter | 2,000 | 56 | 84 | 136 | 185 | not run | 66 | 48 | 0.8 s | 5.6 s | 283 | 569,821 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no drafter | 5,000 | 46 | 68 | 97 | 118 | not run | 67 | 35 | 1.9 s | 9.9 s | 280 | 569,821 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no drafter | 10,000 | 37 | 48 | 60 | 68 | not run | 65 | 25 | 3.3 s | 17 s | 267 | 569,821 | Yes |
| PC, 2x RTX 5070 Ti | vLLM 0.36 nightly, NVFP4, TP=2, no drafter | 20,000 | 28 | 34 | 38 | 43 | not run | 65 | 18 | 6.4 s | 30 s | 299 | 569,821 | Yes |
| PC, 2x RTX 5070 Ti | capy-flash 0.21, NVFP4, TP=2, DFlash2 | 512 | 154 | 197 | not run | not run | not run | 198 | not run | 0.4 s | not run | 256 | 262,144 | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | capy-flash 0.21, NVFP4, TP=2, DFlash2 | 5,000 | 79 | 85 | not run | not run | not run | 149 | not run | 1.4 s | not run | 244 | 262,144 | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | capy-flash 0.21, NVFP4, TP=2, DFlash2 | 20,000 | 35 | 34 | not run | not run | not run | 141 | not run | 5.5 s | not run | 254 | 262,144 | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | capy-flash 0.21, NVFP4, TP=2, DFlash2 | 80,000 | 8.7 | 8.6 | not run | not run | not run | 132 | not run | 27 s | not run | 256 | 262,144 | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, thinking suppressed | 512 | 43 | 75 | not run | not run | not run | 48 | not run | 0.6 s | not run | 250 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, thinking suppressed | 5,000 | 34 | 49 | not run | not run | not run | 46 | not run | 2.0 s | not run | 246 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, thinking suppressed | 10,000 | 28 | 36 | not run | not run | not run | 46 | not run | 3.5 s | not run | 242 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, thinking suppressed | 20,000 | 21 | 25 | not run | not run | not run | 49 | not run | 6.6 s | not run | 242 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, thinking suppressed | 40,000 | 14 | 15 | not run | not run | not run | 46 | not run | 13 s | not run | 250 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, thinking suppressed | 80,000 | 6.9 | 6.7 | not run | not run | not run | 44 | not run | 28 s | not run | 224 | — | No: 256-token cap, 2 repeats |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 512 | 48 | 74 | 118 | 185 | not run | 51 | 32 | 0.5 s | 2.6 s | 449 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 2,000 | 42 | 57 | 76 | 98 | not run | 49 | 27 | 1.1 s | 12 s | 286 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 5,000 | 33 | 39 | 46 | 54 | not run | 49 | 28 | 2.8 s | 32 s | 277 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 10,000 | 24 | 27 | 29 | 32 | not run | 48 | 24 | 5.5 s | 53 s | 262 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 20,000 | 16 | 17 | 18 | 21 | not run | 48 | 24 | 11 s | 99 s | 282 | — | Yes |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 512 | 47 | 71 | not run | not run | not run | 51 | not run | 0.5 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 5,000 | 31 | 38 | not run | not run | not run | 50 | not run | 3.0 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 10,000 | 25 | 25 | not run | not run | not run | 49 | not run | 5.2 s | not run | 251 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 20,000 | 16 | 16 | not run | not run | not run | 48 | not run | 11 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 40,000 | 8.3 | 8.6 | not run | not run | not run | 46 | not run | 24 s | not run | 247 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 80,000 | 3.9 | 4.2 | not run | not run | not run | 44 | not run | 53 s | not run | 238 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e, no drafter | 100,000 | 3.5 | 3.4 | not run | not run | not run | 42 | not run | 68 s | not run | 256 | — | No: 256-token cap, 1 repeat |

### Mistral 5 Nano

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 8 slots | 5,000 | 36 | not run | 43 | 44 | not run | 89 | 21 | 7.1 s | 61 s | 447 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 8 slots | 10,000 | 36 | not run | 39 | 40 | not run | 90 | 19 | 7.6 s | 67 s | 449 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 4 slots | 5,000 | 38 | not run | 45 | 25 | not run | 91 | 4.9 | 6.9 s | 35 s | 456 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 4 slots | 10,000 | 35 | not run | 42 | 23 | not run | 90 | 4.6 | 7.7 s | 45 s | 445 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 8 slots, FP8 KV | 5,000 | 38 | not run | 44 | 44 | not run | 92 | 20 | 7.1 s | 62 s | 461 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 8 slots, FP8 KV | 10,000 | 35 | not run | 39 | 40 | not run | 92 | 19 | 8.1 s | 66 s | 446 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, ub 2048, experts partly on CPU | 5,000 | 18 | not run | 25 | 27 | not run | 24 | 5.1 | 6.4 s | 53 s | 512 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | llama.cpp b13604, UD-Q4_K_XL, ub 2048, experts partly on CPU | 10,000 | 15 | not run | 19 | 20 | not run | 24 | 4.3 | 12 s | 79 s | 511 | — | Yes, but 5k and 10k only |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 512 | 24 | 27 | not run | not run | not run | 87 | not run | 6.4 s | not run | 227 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 5,000 | 22 | 21 | not run | not run | not run | 75 | not run | 7.0 s | not run | 200 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 10,000 | 20 | 23 | not run | not run | not run | 76 | not run | 7.0 s | not run | 201 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 20,000 | 10 | 15 | not run | not run | not run | 74 | not run | 14 s | not run | 201 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 40,000 | 7.6 | 11 | not run | not run | not run | 70 | not run | 20 s | not run | 212 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 80,000 | 6.1 | 6.5 | not run | not run | not run | 75 | not run | 33 s | not run | 225 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning off | 120,000 | 3.5 | 4.3 | not run | not run | not run | 71 | not run | 51 s | not run | 208 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning high | 512 | 27 | 27 | not run | not run | not run | 88 | not run | 6.6 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning high | 5,000 | 25 | 27 | not run | not run | not run | 79 | not run | 7.1 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning high | 20,000 | 15 | 14 | not run | not run | not run | 84 | not run | 15 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Basalt 0.11, MXFP4, peer, 2 slots, reasoning high | 80,000 | 6.7 | 6.9 | not run | not run | not run | 83 | not run | 35 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 512 | 122 | 175 | not run | not run | not run | 132 | not run | 0.2 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 5,000 | 79 | 93 | not run | not run | not run | 117 | not run | 1.0 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 10,000 | 61 | 68 | not run | not run | not run | 116 | not run | 2.0 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 20,000 | 42 | 43 | not run | not run | not run | 121 | not run | 4.0 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 40,000 | 24 | 25 | not run | not run | not run | 124 | not run | 8.5 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 80,000 | 13 | 13 | not run | not run | not run | 109 | not run | 18 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP, default reasoning | 100,000 | 10 | 11 | not run | not run | not run | 108 | not run | 22 s | not run | 256 | — | No: 256-token cap, 1 repeat |

### Qwen3.6-35B-A3B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 512 | 112 | 174 | not run | not run | not run | 142 | not run | 0.4 s | not run | 227 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 88 | 112 | not run | not run | not run | 148 | not run | 1.0 s | not run | 220 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 69 | 78 | not run | not run | not run | 142 | not run | 1.7 s | not run | 227 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 46 | 47 | not run | not run | not run | 131 | not run | 3.0 s | not run | 216 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 40,000 | 26 | 23 | not run | not run | not run | 117 | not run | 6.6 s | not run | 214 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 80,000 | 12 | 10 | not run | not run | not run | 94 | not run | 16 s | not run | 217 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 100,000 | 9.8 | 9.7 | not run | not run | not run | 74 | not run | 20 s | not run | 229 | — | No: 256-token cap, 1 repeat |
| PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 512 | 22 | 23 | not run | not run | not run | 35 | not run | 4.0 s | not run | 220 | — | No: 256-token cap, 1 to 2 repeats |
| PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 5,000 | 12 | 13 | not run | not run | not run | 38 | not run | 11 s | not run | 203 | — | No: 256-token cap, 1 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 10,000 | 8.5 | 8.8 | not run | not run | not run | 37 | not run | 19 s | not run | 206 | — | No: 256-token cap, 1 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 20,000 | 4.6 | 4.7 | not run | not run | not run | 33 | not run | 38 s | not run | 204 | — | No: 256-token cap, 1 to 3 repeats |
| PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 40,000 | 2.4 | 2.3 | not run | not run | not run | 21 | not run | 79 s | not run | 211 | — | No: 256-token cap, 1 to 3 repeats |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 512 | 224 | 220 | 239 | 341 | not run | 266 | 52 | 0.2 s | 0.8 s | 219 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 5,000 | 154 | 151 | 174 | 180 | not run | 255 | 42 | 0.6 s | 3.6 s | 219 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 20,000 | 64 | 64 | 64 | 62 | not run | 235 | 28 | 2.3 s | 14 s | 219 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 64,000 | 17 | 16 | 16 | 16 | not run | 186 | 23 | 12 s | 62 s | 221 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 512 | 110 | 165 | not run | not run | not run | 133 | not run | 0.3 s | not run | 216 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 74 | 88 | not run | not run | not run | 127 | not run | 1.3 s | not run | 222 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 54 | 60 | not run | not run | not run | 126 | not run | 2.4 s | not run | 230 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 33 | 36 | not run | not run | not run | 115 | not run | 5.2 s | not run | 245 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 40,000 | 14 | 14 | not run | not run | not run | 97 | not run | 13 s | not run | 212 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 80,000 | 5.9 | 5.2 | not run | not run | not run | 75 | not run | 35 s | not run | 206 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 512 | 131 | 213 | not run | not run | not run | 147 | not run | 0.2 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 5,000 | 107 | 135 | not run | not run | not run | 145 | not run | 0.6 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 10,000 | 83 | 100 | not run | not run | not run | 139 | not run | 1.2 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 20,000 | 57 | 59 | not run | not run | not run | 135 | not run | 2.6 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 40,000 | 31 | 31 | not run | not run | not run | 126 | not run | 6.3 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 80,000 | 13 | 13 | not run | not run | not run | 113 | not run | 17 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 512 | 74 | 87 | not run | not run | not run | 81 | not run | 0.3 s | not run | 244 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 5,000 | 53 | 51 | not run | not run | not run | 94 | not run | 2.1 s | not run | 234 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 10,000 | 28 | 32 | not run | not run | not run | 65 | not run | 4.4 s | not run | 216 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 20,000 | 19 | 18 | not run | not run | not run | 87 | not run | 9.1 s | not run | 220 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 40,000 | 7.1 | 8.2 | not run | not run | not run | 69 | not run | 25 s | not run | 208 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 80,000 | 3.4 | 3.3 | not run | not run | not run | 40 | not run | 61 s | not run | 223 | — | No: 256-token cap, 1 repeat |

### Qwen3.5-9B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 512 | 79 | 108 | not run | not run | not run | 86 | not run | 0.2 s | not run | 204 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 66 | 77 | not run | not run | not run | 87 | not run | 0.7 s | not run | 195 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 53 | 62 | not run | not run | not run | 86 | not run | 1.3 s | not run | 177 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 38 | 39 | not run | not run | not run | 79 | not run | 2.5 s | not run | 185 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 40,000 | 23 | 20 | not run | not run | not run | 77 | not run | 5.7 s | not run | 182 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 80,000 | 10 | 9.1 | not run | not run | not run | 56 | not run | 14 s | not run | 178 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 100,000 | 8.4 | 7.4 | not run | not run | not run | 64 | not run | 19 s | not run | 175 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 512 | 93 | 136 | not run | not run | not run | 121 | not run | 0.5 s | not run | 205 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 60 | 70 | not run | not run | not run | 115 | not run | 1.5 s | not run | 190 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 43 | 43 | not run | not run | not run | 114 | not run | 2.8 s | not run | 189 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 25 | 25 | not run | not run | not run | 105 | not run | 5.8 s | not run | 190 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 40,000 | 11 | 12 | not run | not run | not run | 92 | not run | 14 s | not run | 182 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 80,000 | 5.5 | 4.1 | not run | not run | not run | 73 | not run | 36 s | not run | 184 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 512 | 136 | 222 | not run | not run | not run | 164 | not run | 0.3 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 5,000 | 96 | 118 | not run | not run | not run | 161 | not run | 1.1 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 10,000 | 73 | 78 | not run | not run | not run | 157 | not run | 1.9 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 20,000 | 46 | 45 | not run | not run | not run | 150 | not run | 3.9 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 40,000 | 24 | 23 | not run | not run | not run | 134 | not run | 8.8 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 80,000 | 11 | 10 | not run | not run | not run | 112 | not run | 21 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 512 | 84 | 56 | not run | not run | not run | 93 | not run | 0.3 s | not run | 230 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 30 | 31 | not run | not run | not run | 39 | not run | 1.6 s | not run | 209 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 22 | 21 | not run | not run | not run | 44 | not run | 4.9 s | not run | 201 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 15 | 14 | not run | not run | not run | 43 | not run | 9.1 s | not run | 209 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 40,000 | 7.8 | 8.3 | not run | not run | not run | 39 | not run | 20 s | not run | 213 | — | No: 256-token cap, 1 repeat |

### gpt-oss-20b

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 512 | 115 | 153 | not run | not run | not run | 133 | not run | 0.3 s | not run | 244 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 5,000 | 98 | 127 | not run | not run | not run | 131 | not run | 0.7 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 10,000 | 81 | 98 | not run | not run | not run | 128 | not run | 1.2 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 20,000 | 58 | 64 | not run | not run | not run | 124 | not run | 2.3 s | not run | 252 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 40,000 | 33 | 33 | not run | not run | not run | 114 | not run | 5.1 s | not run | 247 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 80,000 | 15 | 12 | not run | not run | not run | 98 | not run | 14 s | not run | 241 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 100,000 | 11 | 10 | not run | not run | not run | 90 | not run | 18 s | not run | 239 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MXFP4 | 512 | not run | 257 | not run | not run | not run | not run | not run | not run | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MXFP4 | 5,000 | 101 | 159 | not run | not run | not run | 191 | not run | 1.9 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MXFP4 | 10,000 | 90 | 114 | not run | not run | not run | 188 | not run | 2.3 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 512 | 96 | 92 | not run | not run | not run | 144 | not run | 0.8 s | not run | 244 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 76 | 55 | not run | not run | not run | 135 | not run | 1.4 s | not run | 252 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 63 | 35 | not run | not run | not run | 129 | not run | 2.1 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 36 | 19 | not run | not run | not run | 119 | not run | 5.0 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 40,000 | 17 | 6.1 | not run | not run | not run | 96 | not run | 12 s | not run | 255 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 80,000 | 4.4 | 1.6 | not run | not run | not run | 55 | not run | 46 s | not run | 218 | — | No: 256-token cap, 1 repeat |

### Gemma 4 E2B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 512 | 55 | 90 | not run | not run | not run | 67 | not run | 0.7 s | not run | 184 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 44 | 54 | not run | not run | not run | 54 | not run | 0.9 s | not run | 207 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 33 | 35 | not run | not run | not run | 43 | not run | 1.5 s | not run | 213 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 21 | 22 | not run | not run | not run | 30 | not run | 3.0 s | not run | 216 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 40,000 | 12 | 10 | not run | not run | not run | 18 | not run | 6.5 s | not run | 208 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 80,000 | 5.7 | 4.2 | not run | not run | not run | 10 | not run | 18 s | not run | 214 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 100,000 | 4.1 | 3.5 | not run | not run | not run | 8.6 | not run | 28 s | not run | 229 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 512 | 130 | 226 | not run | not run | not run | 156 | not run | 0.2 s | not run | 164 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 112 | 197 | not run | not run | not run | 160 | not run | 0.6 s | not run | 227 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 113 | 141 | not run | not run | not run | 155 | not run | 0.5 s | not run | 201 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 81 | 95 | not run | not run | not run | 142 | not run | 1.3 s | not run | 222 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 40,000 | 42 | 42 | not run | not run | not run | 121 | not run | 2.8 s | not run | 177 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 80,000 | 23 | 18 | not run | not run | not run | 94 | not run | 8.4 s | not run | 226 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 39 | 68 | not run | not run | not run | 73 | not run | 2.6 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 20 | 24 | not run | not run | not run | 61 | not run | 6.8 s | not run | 200 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 40,000 | 8.7 | 8.7 | not run | not run | not run | 48 | not run | 18 s | not run | 184 | — | No: 256-token cap, 1 repeat |

### Gemma 4 E4B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 512 | 58 | 106 | not run | not run | not run | 86 | not run | 1.5 s | not run | 190 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 44 | 65 | not run | not run | not run | 86 | not run | 3.1 s | not run | 184 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 45 | 54 | not run | not run | not run | 84 | not run | 1.7 s | not run | 172 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 34 | 34 | not run | not run | not run | 81 | not run | 3.3 s | not run | 188 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 40,000 | 21 | 19 | not run | not run | not run | 78 | not run | 7.0 s | not run | 189 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 80,000 | 9.9 | 8.5 | not run | not run | not run | 64 | not run | 16 s | not run | 190 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 100,000 | 6.1 | 6.3 | not run | not run | not run | 61 | not run | 24 s | not run | 178 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 512 | 101 | 218 | not run | not run | not run | 131 | not run | 0.4 s | not run | 184 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 5,000 | 74 | 134 | not run | not run | not run | 121 | not run | 1.0 s | not run | 187 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 10,000 | 69 | 106 | not run | not run | not run | 113 | not run | 1.0 s | not run | 187 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 20,000 | 52 | 68 | not run | not run | not run | 98 | not run | 1.7 s | not run | 192 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 40,000 | 32 | 41 | not run | not run | not run | 76 | not run | 4.0 s | not run | 226 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, MLX 4-bit | 80,000 | 15 | 19 | not run | not run | not run | 52 | not run | 10 s | not run | 228 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 512 | 92 | 61 | not run | not run | not run | 97 | not run | 0.1 s | not run | 186 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 5,000 | 29 | 32 | not run | not run | not run | 38 | not run | 1.6 s | not run | 179 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 10,000 | 24 | 20 | not run | not run | not run | 43 | not run | 3.1 s | not run | 172 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 20,000 | 17 | 11 | not run | not run | not run | 41 | not run | 6.5 s | not run | 190 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 40,000 | 8.4 | 5.2 | not run | not run | not run | 32 | not run | 16 s | not run | 185 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 80,000 | 3.6 | 2.1 | not run | not run | not run | 28 | not run | 45 s | not run | 190 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 512 | 17 | 86 | not run | not run | not run | 55 | not run | 8.7 s | not run | 196 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 24 | 46 | not run | not run | not run | 43 | not run | 3.2 s | not run | 183 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 20 | 29 | not run | not run | not run | 48 | not run | 5.8 s | not run | 192 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 14 | 19 | not run | not run | not run | 46 | not run | 11 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 40,000 | 12 | 12 | not run | not run | not run | 39 | not run | 13 s | not run | 226 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 80,000 | 4.8 | 5.3 | not run | not run | not run | 29 | not run | 33 s | not run | 206 | — | No: 256-token cap, 1 repeat |

### Gemma 4 12B QAT

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 512 | 69 | 117 | not run | not run | not run | 76 | not run | 0.3 s | not run | 187 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 5,000 | 55 | 74 | not run | not run | not run | 75 | not run | 1.1 s | not run | 219 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 10,000 | 44 | 56 | not run | not run | not run | 74 | not run | 1.9 s | not run | 214 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 20,000 | 32 | 36 | not run | not run | not run | 73 | not run | 3.7 s | not run | 221 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 40,000 | 20 | 18 | not run | not run | not run | 70 | not run | 8.3 s | not run | 226 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 80,000 | 8.8 | 6.5 | not run | not run | not run | 64 | not run | 21 s | not run | 207 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 100,000 | 7.0 | 5.6 | not run | not run | not run | 60 | not run | 29 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 512 | 71 | 105 | not run | not run | not run | 82 | not run | 0.3 s | not run | 170 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 5,000 | 46 | 52 | not run | not run | not run | 81 | not run | 2.1 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 10,000 | 31 | 32 | not run | not run | not run | 80 | not run | 4.2 s | not run | 212 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 20,000 | 17 | 19 | not run | not run | not run | 71 | not run | 9.2 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 40,000 | 8.2 | 8.6 | not run | not run | not run | 61 | not run | 22 s | not run | 215 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 80,000 | 3.3 | 3.2 | not run | not run | not run | 47 | not run | 61 s | not run | 213 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 10 | 11 | not run | not run | not run | 29 | not run | 13 s | not run | 212 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 6.6 | 6.0 | not run | not run | not run | 27 | not run | 26 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 40,000 | 3.3 | 3.1 | not run | not run | not run | 23 | not run | 62 s | not run | 232 | — | No: 256-token cap, 1 repeat |

### Gemma 4 26B-A4B QAT

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 512 | 78 | 164 | not run | not run | not run | 128 | not run | 1.0 s | not run | 186 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 5,000 | 74 | 96 | not run | not run | not run | 125 | not run | 1.2 s | not run | 225 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 10,000 | 60 | 73 | not run | not run | not run | 122 | not run | 1.8 s | not run | 218 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 20,000 | 41 | 47 | not run | not run | not run | 118 | not run | 3.2 s | not run | 211 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 40,000 | 26 | 23 | not run | not run | not run | 110 | not run | 6.8 s | not run | 222 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 80,000 | 12 | 8.9 | not run | not run | not run | 98 | not run | 16 s | not run | 217 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 100,000 | 9.1 | 7.8 | not run | not run | not run | 91 | not run | 21 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 512 | 43 | 38 | not run | not run | not run | 45 | not run | 0.2 s | not run | 189 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 23 | 22 | not run | not run | not run | 38 | not run | 3.5 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 17 | 14 | not run | not run | not run | 37 | not run | 7.3 s | not run | 219 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 8.4 | 8.5 | not run | not run | not run | 28 | not run | 18 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 40,000 | 4.2 | 4.1 | not run | not run | not run | 22 | not run | 43 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 80,000 | 1.6 | 1.7 | not run | not run | not run | 13 | not run | 122 s | not run | 230 | — | No: 256-token cap, 1 repeat |

### Spark-X2.6-4B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 512 | 77 | 167 | not run | not run | not run | 125 | not run | 1.7 s | not run | 206 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 93 | 110 | not run | not run | not run | 125 | not run | 0.6 s | not run | 223 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 75 | 94 | not run | not run | not run | 123 | not run | 1.1 s | not run | 220 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 52 | 63 | not run | not run | not run | 115 | not run | 2.1 s | not run | 222 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 40,000 | 34 | 33 | not run | not run | not run | 101 | not run | 5.0 s | not run | 255 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 80,000 | 13 | 9.7 | not run | not run | not run | 83 | not run | 13 s | not run | 191 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 100,000 | 10 | 8.6 | not run | not run | not run | 76 | not run | 17 s | not run | 192 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 512 | 138 | 212 | not run | not run | not run | 157 | not run | 0.2 s | not run | 198 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 95 | 102 | not run | not run | not run | 158 | not run | 0.9 s | not run | 204 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 62 | 75 | not run | not run | not run | 149 | not run | 1.9 s | not run | 221 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 36 | 41 | not run | not run | not run | 131 | not run | 4.2 s | not run | 225 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 40,000 | 20 | 20 | not run | not run | not run | 103 | not run | 10 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 80,000 | 5.4 | 5.5 | not run | not run | not run | 71 | not run | 30 s | not run | 181 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 512 | 110 | 165 | not run | not run | not run | 123 | not run | 0.2 s | not run | 195 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 5,000 | 71 | 40 | not run | not run | not run | 119 | not run | 1.2 s | not run | 214 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 10,000 | 45 | 25 | not run | not run | not run | 109 | not run | 2.7 s | not run | 223 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 20,000 | 23 | 9.0 | not run | not run | not run | 94 | not run | 6.8 s | not run | 225 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 40,000 | 9.0 | 4.0 | not run | not run | not run | 69 | not run | 20 s | not run | 229 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 80,000 | 2.3 | 1.7 | not run | not run | not run | 32 | not run | 72 s | not run | 186 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 512 | 97 | 70 | not run | not run | not run | 120 | not run | 0.4 s | not run | 198 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 51 | 41 | not run | not run | not run | 102 | not run | 2.1 s | not run | 212 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 34 | 28 | not run | not run | not run | 87 | not run | 3.9 s | not run | 226 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 17 | 15 | not run | not run | not run | 74 | not run | 8.8 s | not run | 222 | — | No: 256-token cap, 1 repeat |
| M5 Max 128 GB | engine not recorded, quant not recorded | 80,000 | 2.4 | 2.0 | not run | not run | not run | 30 | not run | 72 s | not run | 194 | — | No: 256-token cap, 1 repeat |

### LFM2.5-24B-A2B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 512 | 78 | 191 | not run | not run | not run | 190 | not run | 6.9 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 5,000 | 116 | 151 | not run | not run | not run | 191 | not run | 0.9 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 10,000 | 95 | 112 | not run | not run | not run | 181 | not run | 1.3 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 20,000 | 71 | 75 | not run | not run | not run | 179 | not run | 2.2 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 40,000 | 42 | 41 | not run | not run | not run | 156 | not run | 4.5 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 80,000 | 20 | 17 | not run | not run | not run | 129 | not run | 11 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 100,000 | 16 | 15 | not run | not run | not run | 118 | not run | 14 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, MLX 4-bit | 512 | 181 | 252 | 406 | 542 | not run | 188 | 75 | 0.1 s | 0.6 s | 512 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, MLX 4-bit | 5,000 | 162 | 210 | 296 | 378 | not run | 185 | 66 | 0.4 s | 3.2 s | 512 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, MLX 4-bit | 20,000 | 116 | 129 | 160 | 177 | not run | 174 | 48 | 1.5 s | 13 s | 512 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |
| M5 Ultra 96 GB | oMLX 0.8.2, MLX 4-bit | 64,000 | 52 | 52 | 56 | 58 | not run | 142 | 30 | 6.3 s | 54 s | 512 | — | No: 30 Nov sweep, 512-token cap, 1 repeat |

### Bonsai 27B

| Machine | Engine and configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Aggregate tok/s, 16 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 8 req | Tokens per answer | KV pool (tokens) | Same protocol? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 512 | 66 | 97 | not run | not run | not run | 81 | not run | 0.5 s | not run | 198 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 5,000 | 50 | 63 | not run | not run | not run | 78 | not run | 1.7 s | not run | 245 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 10,000 | 40 | 44 | not run | not run | not run | 76 | not run | 3.0 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 20,000 | 27 | 26 | not run | not run | not run | 72 | not run | 5.9 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 40,000 | 14 | 12 | not run | not run | not run | 63 | not run | 14 s | not run | 254 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 80,000 | 6.0 | 4.8 | not run | not run | not run | 51 | not run | 38 s | not run | 256 | — | No: 256-token cap, 2 repeats |
| PC, 2x RTX 5070 Ti | LM Studio, 1-bit (Q1_0) | 100,000 | 3.7 | 4.0 | not run | not run | not run | 47 | not run | 53 s | not run | 230 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, 1-bit (Q1_0) | 512 | 63 | 63 | not run | not run | not run | 79 | not run | 0.6 s | not run | 201 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, 1-bit (Q1_0) | 5,000 | 33 | 31 | not run | not run | not run | 75 | not run | 4.2 s | not run | 254 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, 1-bit (Q1_0) | 10,000 | 21 | 20 | not run | not run | not run | 71 | not run | 8.4 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, 1-bit (Q1_0) | 20,000 | 12 | 11 | not run | not run | not run | 61 | not run | 18 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, 1-bit (Q1_0) | 40,000 | 5.3 | 5.3 | not run | not run | not run | 47 | not run | 43 s | not run | 256 | — | No: 256-token cap, 1 repeat |
| M5 Ultra 96 GB | LM Studio, 1-bit (Q1_0) | 80,000 | 2.2 | 2.2 | not run | not run | not run | 33 | not run | 107 s | not run | 256 | — | No: 256-token cap, 1 repeat |

## M5 Max against the others at 1 and 2 requests

The tables above show the per-request rate at 1 and 8 requests only. This one adds 2 requests, for models the M5 Max shares. It uses the 256-token runs only, so every row follows the older protocol.

| Model | Machine | Configuration | Prompt tokens | Aggregate tok/s, 1 req | Aggregate tok/s, 2 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 2 req | TTFT, 1 req | TTFT, 2 req |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, speed step | 5,000 | 75 | 93 | 138 | 104 | 1.3 s | 2.2 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | vLLM 0.34 nightly, NVFP4 QAD, TP=2, MTP 3, speed step | 20,000 | 29 | 35 | 134 | 82 | 5.4 s | 9.0 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 5,000 | 29 | 38 | 40 | 29 | 2.0 s | 4.0 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 10,000 | 25 | 30 | 39 | 25 | 3.5 s | 6.5 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, no MTP | 20,000 | 18 | 19 | 37 | 21 | 6.7 s | 12 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 5,000 | 35 | 50 | 54 | 52 | 2.4 s | 4.4 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 10,000 | 27 | 37 | 47 | 40 | 4.2 s | 7.2 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M, MTP | 20,000 | 18 | 22 | 46 | 32 | 8.4 s | 14 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 5,000 | 31 | 41 | 45 | 35 | 2.0 s | 4.0 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 10,000 | 26 | 32 | 44 | 30 | 3.5 s | 6.5 s |
| Qwen3.8-27B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q3_K_XL, no MTP | 20,000 | 18 | 19 | 42 | 25 | 6.7 s | 12 s |
| Qwen3.8-27B | M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 5,000 | 37 | 31 | 77 | 34 | 3.2 s | 6.0 s |
| Qwen3.8-27B | M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 10,000 | 26 | 22 | 93 | 43 | 6.1 s | 11 s |
| Qwen3.8-27B | M5 Ultra 96 GB | oMLX 0.8.2, oQ4e-mtp, MTP | 20,000 | 14 | 13 | 79 | 35 | 12 s | 22 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 5,000 | 22 | 22 | 44 | 28 | 4.9 s | 11 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 10,000 | 15 | 15 | 43 | 21 | 9.7 s | 18 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, no MTP | 20,000 | 8.8 | 8.5 | 39 | 17 | 21 s | 36 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 5,000 | 23 | 27 | 58 | 48 | 5.5 s | 11 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 10,000 | 15 | 16 | 56 | 33 | 10 s | 19 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M, MTP | 20,000 | 8.8 | 9.2 | 52 | 27 | 22 s | 36 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 5,000 | 31 | 37 | 52 | 39 | 3.3 s | 7.0 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 10,000 | 23 | 25 | 52 | 30 | 6.3 s | 12 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, MLX 4-bit, no MTP | 20,000 | 14 | 14 | 49 | 22 | 13 s | 23 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 5,000 | 22 | 23 | 45 | 28 | 4.8 s | 11 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 10,000 | 15 | 17 | 44 | 22 | 9.7 s | 18 s |
| Qwen3.8-27B | M5 Ultra 96 GB | LM Studio, GGUF Q3_K_XL, no MTP | 20,000 | 7.9 | 8.2 | 40 | 17 | 21 s | 35 s |
| Qwen3.8-27B | M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 5,000 | 23 | 8.3 | 59 | 15 | 5.3 s | 27 s |
| Qwen3.8-27B | M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 10,000 | 14 | 5.5 | 48 | 15 | 12 s | 46 s |
| Qwen3.8-27B | M5 Max 128 GB | engine not recorded ᵃ, oQ4e-mtp, MTP state not recorded | 20,000 | 6.3 | 3.1 | 45 | 14 | 28 s | 88 s |
| Qwen3.8-27B | M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 5,000 | 17 | 7.3 | 28 | 9.0 | 5.7 s | 27 s |
| Qwen3.8-27B | M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 10,000 | 9.8 | 5.2 | 23 | 9.5 | 12 s | 48 s |
| Qwen3.8-27B | M5 Max 128 GB | engine not recorded, MLX 4-bit, MTP state not recorded | 20,000 | 4.8 | 3.2 | 18 | 8.9 | 35 s | 91 s |
| Qwen3.8-27B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 5,000 | 13 | 6.4 | 22 | 6.8 | 7.4 s | 38 s |
| Qwen3.8-27B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 10,000 | 7.5 | 4.2 | 18 | 5.6 | 20 s | 71 s |
| Qwen3.8-27B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M, no MTP | 20,000 | 3.6 | 2.2 | 12 | 4.5 | 49 s | 131 s |
| Qwen3.8-27B | M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 5,000 | 7.7 | 8.5 | 17 | 7.8 | 17 s | 21 s |
| Qwen3.8-27B | M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 10,000 | 4.6 | 5.4 | 15 | 8.4 | 37 s | 40 s |
| Qwen3.8-27B | M5 Max 128 GB | LM Studio, MLX 4-bit, no MTP | 20,000 | 2.5 | 3.2 | 11 | 5.7 | 100 s | 71 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning off | 5,000 | 18 | 26 | 58 | 43 | 8.1 s | 8.4 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning off | 20,000 | 15 | 18 | 86 | 76 | 11 s | 14 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning low | 5,000 | 20 | 34 | 58 | 49 | 7.3 s | 7.9 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Basalt 0.11, IQ3_S, split, 2 slots, reasoning low | 20,000 | 18 | 20 | 94 | 54 | 11 s | 16 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Strata, IQ3_S | 5,000 | 16 | 20 | 47 | 57 | 7.9 s | 12 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Strata, IQ3_S | 10,000 | 13 | 15 | 55 | 65 | 12 s | 18 s |
| Qwen3.8-Flash-Next | PC, 2x RTX 5070 Ti | Strata, IQ3_S | 20,000 | 10 | 11 | 59 | 64 | 16 s | 26 s |
| Qwen3.8-Flash-Next | M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 5,000 | 39 | 54 | 98 | 49 | 3.0 s | 2.8 s |
| Qwen3.8-Flash-Next | M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 10,000 | 38 | 39 | 104 | 46 | 3.3 s | 4.9 s |
| Qwen3.8-Flash-Next | M5 Ultra 96 GB | oMLX 0.8.2, oQ3e-mtp, MTP | 20,000 | 28 | 26 | 101 | 44 | 4.9 s | 8.5 s |
| Qwen3.8-Flash-Next | M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 5,000 | 46 | 52 | 116 | 59 | 2.4 s | 3.8 s |
| Qwen3.8-Flash-Next | M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 10,000 | 35 | 36 | 118 | 56 | 4.1 s | 6.0 s |
| Qwen3.8-Flash-Next | M5 Ultra 96 GB | oMLX 0.8.8, oQ4e-mtp, MTP | 20,000 | 27 | 26 | 117 | 58 | 6.1 s | 8.8 s |
| Qwen3.8-Flash-Next | M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 5,000 | 17 | 12 | 35 | 19 | 5.7 s | 14 s |
| Qwen3.8-Flash-Next | M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 10,000 | 13 | 9.1 | 38 | 21 | 10 s | 25 s |
| Qwen3.8-Flash-Next | M5 Max 128 GB | engine not recorded ᵃ, oQ3e-mtp, MTP state not recorded | 20,000 | 8.2 | 5.4 | 41 | 21 | 19 s | 43 s |
| Qwen3.6-35B-A3B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 88 | 112 | 148 | 101 | 1.0 s | 1.8 s |
| Qwen3.6-35B-A3B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 69 | 78 | 142 | 83 | 1.7 s | 3.0 s |
| Qwen3.6-35B-A3B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 46 | 47 | 131 | 66 | 3.0 s | 5.4 s |
| Qwen3.6-35B-A3B | PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 5,000 | 12 | 13 | 38 | 40 | 11 s | 19 s |
| Qwen3.6-35B-A3B | PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 10,000 | 8.5 | 8.8 | 37 | 37 | 19 s | 30 s |
| Qwen3.6-35B-A3B | PC, 2x RTX 5070 Ti | Strata, UD-Q4_K_XL | 20,000 | 4.6 | 4.7 | 33 | 33 | 38 s | 60 s |
| Qwen3.6-35B-A3B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 74 | 88 | 127 | 94 | 1.3 s | 2.5 s |
| Qwen3.6-35B-A3B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 54 | 60 | 126 | 75 | 2.4 s | 4.4 s |
| Qwen3.6-35B-A3B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 33 | 36 | 115 | 58 | 5.2 s | 8.8 s |
| Qwen3.6-35B-A3B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 5,000 | 107 | 135 | 145 | 107 | 0.6 s | 1.4 s |
| Qwen3.6-35B-A3B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 10,000 | 83 | 100 | 139 | 95 | 1.2 s | 2.4 s |
| Qwen3.6-35B-A3B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 20,000 | 57 | 59 | 135 | 67 | 2.6 s | 4.6 s |
| Qwen3.6-35B-A3B | M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 5,000 | 53 | 51 | 94 | 48 | 2.1 s | 3.6 s |
| Qwen3.6-35B-A3B | M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 10,000 | 28 | 32 | 65 | 41 | 4.4 s | 7.1 s |
| Qwen3.6-35B-A3B | M5 Max 128 GB | engine not recorded ᵃ, MLX 4-bit | 20,000 | 19 | 18 | 87 | 37 | 9.1 s | 15 s |
| Qwen3.5-9B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 66 | 77 | 87 | 58 | 0.7 s | 1.5 s |
| Qwen3.5-9B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 53 | 62 | 86 | 53 | 1.3 s | 2.4 s |
| Qwen3.5-9B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 38 | 39 | 79 | 43 | 2.5 s | 4.6 s |
| Qwen3.5-9B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 60 | 70 | 115 | 78 | 1.5 s | 3.0 s |
| Qwen3.5-9B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 43 | 43 | 114 | 60 | 2.8 s | 5.2 s |
| Qwen3.5-9B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 25 | 25 | 105 | 48 | 5.8 s | 10 s |
| Qwen3.5-9B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 5,000 | 96 | 118 | 161 | 112 | 1.1 s | 2.1 s |
| Qwen3.5-9B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 10,000 | 73 | 78 | 157 | 96 | 1.9 s | 3.9 s |
| Qwen3.5-9B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 20,000 | 46 | 45 | 150 | 61 | 3.9 s | 6.9 s |
| Qwen3.5-9B | M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 30 | 31 | 39 | 30 | 1.6 s | 5.2 s |
| Qwen3.5-9B | M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 22 | 21 | 44 | 30 | 4.9 s | 9.6 s |
| Qwen3.5-9B | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 15 | 14 | 43 | 32 | 9.1 s | 17 s |
| gpt-oss-20b | PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 5,000 | 98 | 127 | 131 | 95 | 0.7 s | 1.4 s |
| gpt-oss-20b | PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 10,000 | 81 | 98 | 128 | 92 | 1.2 s | 2.5 s |
| gpt-oss-20b | PC, 2x RTX 5070 Ti | LM Studio, MXFP4 | 20,000 | 58 | 64 | 124 | 85 | 2.3 s | 5.0 s |
| gpt-oss-20b | M5 Ultra 96 GB | LM Studio, MXFP4 | 5,000 | 101 | 159 | 191 | 157 | 1.9 s | 2.3 s |
| gpt-oss-20b | M5 Ultra 96 GB | LM Studio, MXFP4 | 10,000 | 90 | 114 | 188 | 177 | 2.3 s | 4.0 s |
| gpt-oss-20b | M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 76 | 55 | 135 | 55 | 1.4 s | 3.9 s |
| gpt-oss-20b | M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 63 | 35 | 129 | 49 | 2.1 s | 8.2 s |
| gpt-oss-20b | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 36 | 19 | 119 | 43 | 5.0 s | 16 s |
| Gemma 4 E2B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 44 | 54 | 54 | 36 | 0.9 s | 1.6 s |
| Gemma 4 E2B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 33 | 35 | 43 | 25 | 1.5 s | 3.0 s |
| Gemma 4 E2B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 21 | 22 | 30 | 16 | 3.0 s | 5.4 s |
| Gemma 4 E2B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 112 | 197 | 160 | 129 | 0.6 s | 0.5 s |
| Gemma 4 E2B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 113 | 141 | 155 | 111 | 0.5 s | 0.9 s |
| Gemma 4 E2B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 81 | 95 | 142 | 91 | 1.3 s | 1.9 s |
| Gemma 4 E2B | M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 39 | 68 | 73 | 47 | 2.6 s | 1.8 s |
| Gemma 4 E2B | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 20 | 24 | 61 | 32 | 6.8 s | 9.6 s |
| Gemma 4 E4B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 44 | 65 | 86 | 56 | 3.1 s | 2.4 s |
| Gemma 4 E4B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 45 | 54 | 84 | 54 | 1.7 s | 3.3 s |
| Gemma 4 E4B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 34 | 34 | 81 | 44 | 3.3 s | 6.6 s |
| Gemma 4 E4B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 5,000 | 74 | 134 | 121 | 111 | 1.0 s | 1.1 s |
| Gemma 4 E4B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 10,000 | 69 | 106 | 113 | 95 | 1.0 s | 1.6 s |
| Gemma 4 E4B | M5 Ultra 96 GB | LM Studio, MLX 4-bit | 20,000 | 52 | 68 | 98 | 77 | 1.7 s | 3.1 s |
| Gemma 4 E4B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 5,000 | 29 | 32 | 38 | 31 | 1.6 s | 5.4 s |
| Gemma 4 E4B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 10,000 | 24 | 20 | 43 | 26 | 3.1 s | 9.8 s |
| Gemma 4 E4B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 20,000 | 17 | 11 | 41 | 19 | 6.5 s | 21 s |
| Gemma 4 E4B | M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 24 | 46 | 43 | 40 | 3.2 s | 3.2 s |
| Gemma 4 E4B | M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 20 | 29 | 48 | 36 | 5.8 s | 6.5 s |
| Gemma 4 E4B | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 14 | 19 | 46 | 31 | 11 s | 11 s |
| Gemma 4 12B QAT | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 5,000 | 55 | 74 | 75 | 65 | 1.1 s | 2.4 s |
| Gemma 4 12B QAT | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 10,000 | 44 | 56 | 74 | 56 | 1.9 s | 3.7 s |
| Gemma 4 12B QAT | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 20,000 | 32 | 36 | 73 | 47 | 3.7 s | 7.0 s |
| Gemma 4 12B QAT | M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 5,000 | 46 | 52 | 81 | 53 | 2.1 s | 4.1 s |
| Gemma 4 12B QAT | M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 10,000 | 31 | 32 | 80 | 48 | 4.2 s | 8.2 s |
| Gemma 4 12B QAT | M5 Ultra 96 GB | LM Studio, GGUF Q4_0 | 20,000 | 17 | 19 | 71 | 36 | 9.2 s | 16 s |
| Gemma 4 12B QAT | M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 10 | 11 | 29 | 14 | 13 s | 23 s |
| Gemma 4 12B QAT | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 6.6 | 6.0 | 27 | 11 | 26 s | 47 s |
| Gemma 4 26B-A4B QAT | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 5,000 | 74 | 96 | 125 | 95 | 1.2 s | 2.2 s |
| Gemma 4 26B-A4B QAT | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 10,000 | 60 | 73 | 122 | 85 | 1.8 s | 3.3 s |
| Gemma 4 26B-A4B QAT | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_0 | 20,000 | 41 | 47 | 118 | 69 | 3.2 s | 5.6 s |
| Gemma 4 26B-A4B QAT | M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 23 | 22 | 38 | 21 | 3.5 s | 8.4 s |
| Gemma 4 26B-A4B QAT | M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 17 | 14 | 37 | 22 | 7.3 s | 16 s |
| Gemma 4 26B-A4B QAT | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 8.4 | 8.5 | 28 | 20 | 18 s | 32 s |
| Spark-X2.6-4B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 5,000 | 93 | 110 | 125 | 87 | 0.6 s | 1.3 s |
| Spark-X2.6-4B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 10,000 | 75 | 94 | 123 | 80 | 1.1 s | 2.0 s |
| Spark-X2.6-4B | PC, 2x RTX 5070 Ti | LM Studio, GGUF Q4_K_M | 20,000 | 52 | 63 | 115 | 69 | 2.1 s | 4.0 s |
| Spark-X2.6-4B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 5,000 | 95 | 102 | 158 | 114 | 0.9 s | 2.0 s |
| Spark-X2.6-4B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 10,000 | 62 | 75 | 149 | 89 | 1.9 s | 3.5 s |
| Spark-X2.6-4B | M5 Ultra 96 GB | LM Studio, GGUF Q4_K_M | 20,000 | 36 | 41 | 131 | 70 | 4.2 s | 7.6 s |
| Spark-X2.6-4B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 5,000 | 71 | 40 | 119 | 38 | 1.2 s | 4.9 s |
| Spark-X2.6-4B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 10,000 | 45 | 25 | 109 | 25 | 2.7 s | 9.7 s |
| Spark-X2.6-4B | M5 Max 128 GB | LM Studio, GGUF Q4_K_M | 20,000 | 23 | 9.0 | 94 | 12 | 6.8 s | 29 s |
| Spark-X2.6-4B | M5 Max 128 GB | engine not recorded, quant not recorded | 5,000 | 51 | 41 | 102 | 41 | 2.1 s | 5.0 s |
| Spark-X2.6-4B | M5 Max 128 GB | engine not recorded, quant not recorded | 10,000 | 34 | 28 | 87 | 31 | 3.9 s | 8.9 s |
| Spark-X2.6-4B | M5 Max 128 GB | engine not recorded, quant not recorded | 20,000 | 17 | 15 | 74 | 22 | 8.8 s | 19 s |

## Inventory

| Machine | Dates (2026) | Engine | Models | Prompt tokens | Simultaneous requests | Answer cap | Repeats | Prefix cache | Reasoning | Run files |
|---|---|---|---|---|---|---:|---:|---|---|---:|
| PC, 2x RTX 5070 Ti | 3–29 Nov | LM Studio; Strata and Maya (experimental) | 13 LM Studio models (Qwen3.8-27B in 3 quants, Qwen3.6, Qwen3.5-9B, Gemma 4, gpt-oss-20b, LFM2.5, Spark, Bonsai); Strata: Flash-Next, Qwen3.6; Maya: GLM-5.3-Flash | 512–100k | 1–2; 1–8 for Qwen3.8-27B | 256 | 1–2 | unique prompts; cache setting not recorded | off | 5 |
| PC, 2x RTX 5070 Ti | 20 Nov–20 Dec | vLLM | Qwen3.8-27B NVFP4, Inkling 2 Mini | 512–260k | 1–5 | 256 | 2 | unique prompts; cache setting not recorded | off | 4 |
| PC, 2x RTX 5070 Ti | 5 Dec | llama.cpp b13000 | Qwen4-35B-A3B UD-Q4_K_XL (no speculation, MTP 1–3, DFlash2) | 512–120k | 1–2 | 256 | 2 | unique prompts; cache setting not recorded | off; low | 10 |
| PC, 2x RTX 5070 Ti | 22–25 Dec | llama.cpp b13604, Basalt 0.11, LM Studio | Mistral 5 Nano UD-Q4_K_XL and MXFP4, Muse Glimmer UD-Q4_K_XL | 512–120k | 1–2 | 256 | 2 | unique prompts; cache setting not recorded | off (requested) | 4 |
| PC, 2x RTX 5070 Ti | 26–31 Dec | vLLM 0.34/0.36 nightly, Basalt 0.11, capy-flash 0.21 | Muse, Qwen4, Qwen3.8-27B, Mistral, Flash-Next (speed step of the evaluation sets) | 512–80k | 1–2 | 256 | 1 | unique prompts; cache setting not recorded | off to xhigh | 16 |
| PC, 2x RTX 5070 Ti | 28 Dec | vLLM 0.34/0.36 nightly, TP=2 | Qwen4, Qwen3.8-27B, Muse, with and without MTP or drafter | 512–20k | 1, 2, 4, 8 | 512 | 2 | off | off; Muse low | 7 |
| PC, 2x RTX 5070 Ti | 29 Dec | vLLM, PP=2 (tuned) | Qwen4, Qwen3.8-27B, Muse | 512–20k | 1, 2, 4, 8 | 512 | 2 | off | off; Muse low | 3 |
| PC, 2x RTX 5070 Ti | 29 Dec | vLLM, tuning experiments | Muse, Qwen3.8-27B, Qwen4 | 5k, 10k | 4, 8 (16 in 3 runs) | 512 | 2 | off | off; Muse low | 15 |
| PC, 2x RTX 5070 Ti | 30–31 Dec | Basalt 0.11, llama.cpp b13604 | Flash-Next IQ3_S, Mistral MXFP4 and UD-Q4_K_XL | 5k, 10k | 1, 4, 8 | 512 | 2 | unique prompts; cache setting not recorded | off; Mistral low | 14 |
| M5 Ultra 96 GB | 22–26 Nov | LM Studio | Qwen3.8-27B, Qwen3.6, Qwen3.5-9B, Gemma 4, gpt-oss-20b, Bonsai, Spark (GGUF and MLX) | 512–100k | 1–2; 1–5 for Qwen3.8-27B | 256 | 1 | unique prompts; cache setting not recorded | off | 1 |
| M5 Ultra 96 GB | 22–30 Nov | oMLX 0.8.2 | Flash-Next oQ3e, Qwen3.8-27B oQ4e; 30 Nov sweep: Flash-Next, Qwen3.6, LFM2.5, LFM3, KAT-Coder | 512–150k | 1–5; 1, 2, 4, 8 on 30 Nov | 256; 512 on 30 Nov | 1 | unique prompts; cache setting not recorded | off | 1 |
| M5 Ultra 96 GB | 22–24 Dec | oMLX 0.8.8 | Mistral 5 Nano (NemoChonk), Flash-Next oQ3e and oQ4e, Qwen4 oQ4e, Muse oQ4e | 512–100k | 1–2 | 256 | 1 | off | model default | 2 |
| M5 Ultra 96 GB | 24 Dec | oMLX 0.8.8 | Qwen4 oQ4e, Flash-Next oQ3e, Qwen3.8-27B oQ4e, Muse oQ4e (reference sweep) | 512–20k | 1, 2, 4, 8 | 512 | 2 | off | off; Muse default | 1 |
| M5 Max 128 GB | 12–17 Nov | LM Studio | Qwen3.8-27B (GGUF, MLX), Gemma 4 E4B, Spark, LFM3-Omni-2B | 512–80k | 1–2; 3 for Qwen3.8-27B MLX | 256 | 1 | unique prompts; cache setting not recorded | off | 1 |
| M5 Max 128 GB | 5–18 Nov | not recorded ᵃ | Qwen3.8-27B, Flash-Next oQ3e, Qwen3.6, Qwen3.5-9B, Gemma 4 (4 models), gpt-oss-20b, LFM2, LFM3-Omni, Spark, "iq3_s" | 512–80k | 1–2 | 256 | 1 | unique prompts; cache setting not recorded | off (requested) | 1 |

- **85 run files** in `results/runs/`: 78 on the PC, 5 on the M5 Ultra and 2 on the M5 Max. Several older files merge runs from different days.
- **Not tabulated:** settings that were tried and dropped (see [Concurrency tuning](concurrency-sweeps-2026-12-28.md#concurrency-tuning-29-dec-2026)), the superseded vLLM runs of November and December, and levels 3, 5, 6 and 7.
- **Measured with 2 or more requests on one machine only:** Inkling 2 Mini and GLM-5.3-Flash (PC); LFM3-1.7B and KAT-Coder (M5 Ultra); LFM2-24B and LFM3-Omni-2B (M5 Max).
- **Model "iq3_s" on the M5 Max** (5 November) is left out: the file records neither the engine nor which model it was.
- **M5 Max runs of 12 October** used one request only.
- **Left out as other hardware:** runs on a single RTX 5070 Ti, on the RTX 5060 Ti, and on both types together.

### Every run file

| Run file | Dates measured (2026) | Models | Prompt tokens | Simultaneous requests | Answer cap | Repeats | Reasoning requested | Status |
|---|---|---|---|---|---:|---:|---|---|
| `20261103-100532_rtx-5070-ti_0a91ddc850-project-maya-experimenta` | 11-06 | glm-5.3-flash-maya-xs-iq1_s | 512, 5,000, 10,000, 20,000, 40,000 | 1, 2 | 256 | 1 | none | completed |
| `20261103-100532_rtx-5070-ti_0a91ddc850-strata` | 11-03, 11-18 | qwen3.6-35b-a3b-ud-q4_k_xl, qwen3.8-flash-next-iq3_s, qwen3.8-flash-next-unsloth-ud-iq4_xs | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000 | 1, 2 | 256 | 2 | none | interrupted |
| `20261117-033404_apple-m5-max_a7f602298a-local-endpoint` | 11-05, 11-17, 11-18 | Jundot--Qwen3.8-27B-oQ4e-mtp, Qwen3.8-Flash-Next-oQ3e-mtp, google/gemma-4-12b-qat, google/gemma-4-26b-a4b-qat, google/gemma-4-e2b, google/gemma-4-e4b, iq3_s, lfm3-omni-2b, liquid/lfm2-24b-a2b, mlx-community--Qwen3.6-35B-A3B-4bit, mlx-community--Qwen3.8-27B-4bit, openai/gpt-oss-20b, qwen/qwen3.5-9b, spark-x2.6-4b | 512, 5,000, 10,000, 20,000, 40,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
| `20261117-033404_apple-m5-max_a7f602298a` | 11-12, 11-17 | google/gemma-4-e4b, lfm3-omni-2b, qwen/qwen3.8-27b, spark-x2.6-4b | 512, 5,000, 10,000, 20,000, 40,000, 80,000 | 1, 2, 3 | 256 | 1 | none | interrupted |
| `20261118-022333_rtx-5070-ti_45ef464dd3` | 11-03, 11-18, 11-19, 11-20, 11-29 | google/gemma-4-12b-qat, google/gemma-4-26b-a4b-qat, google/gemma-4-e2b, google/gemma-4-e4b, lfm2.5-24b-a2b, openai/gpt-oss-20b, prism-ml/bonsai-27b, qwen/qwen3.5-9b, qwen/qwen3.6-35b-a3b, qwen/qwen3.8-27b, qwen3.8-27b@iq4_xs, qwen3.8-27b@q3_k_xl, spark-x2.6-4b | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000 | 1, 2, 3, 4, 5, 6, 7, 8 | 256 | 1 | none | interrupted |
| `20261122-164333_apple-m5-ultra_a1c3f50d47` | 11-22, 11-23, 11-26 | bonsai-27b, gemma-4-12b-it-qat, gemma-4-e2b-it, gemma-4-e4b-it-mlx, gpt-oss-20b, lmstudio-community/qwen3.8-27b, qwen3.5-9b, qwen3.5-9b-mlx, qwen3.6-35b-a3b, qwen3.6-35b-a3b-mlx, qwen3.8-27b-mlx, spark-x2.6-4b, unsloth/qwen3.8-27b | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000 | 1, 2, 3, 4, 5 | 256 | 1 | none | completed |
| `20261122-211745_rtx-5070-ti_b566860fee` | 11-22 | inkling-2-mini | 5,000, 20,000, 80,000, 150,000 | 1, 2, 4 | 256 | 2 | none | completed |
| `20261123-140703_rtx-5070-ti_c7f2953a3f` | 11-20, 11-23 | inkling-2-mini, qwen3.8-27b, qwen38-27b | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000, 200,000, 260,000 | 1, 2, 3, 4, 5 | 256 | 2 | none | completed |
| `20261123-145001_apple-m5-ultra_b2bc705642` | 11-22, 11-23, 11-30 | Jundot--Qwen3.6-35B-A3B-oQ4e-mtp, Jundot--Qwen3.8-27B-oQ4e-mtp, Jundot--Qwen3.8-Flash-Next-oQ3e-mtp, KAT-Coder-V2.5-Dev-OptiQ-4bit, LFM2.5-24B-A2B-MLX-4bit, LFM3-1.7B-MLX-4bit | 512, 5,000, 10,000, 20,000, 40,000, 64,000, 80,000, 100,000, 120,000, 150,000 | 1, 2, 3, 4, 5, 8 | 256, 512 | 1 | none | interrupted |
| `20261123-232709_rtx-5070-ti_84f190c95b` | 11-23 | qwen3.8-27b | 512, 10,000, 40,000, 100,000, 200,000 | 1, 2 | 256 | 2 | none | completed |
| `20261129-165806_rtx-5070-ti_a54d3acae1` | 11-29 | qwen/qwen3.5-9b | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
| `20261129-234209_rtx-5070-ti_559d600a91` | 11-29 | lfm2.5-24b-a2b | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
| `20261205-013145_rtx-5070-ti_5d2c69d82c` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261205-104016_rtx-5070-ti_42a9c59c51` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261205-131957_rtx-5070-ti_d4cc7eb4c3` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261205-133111_rtx-5070-ti_24bb7b6a63` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | low | completed |
| `20261205-134206_rtx-5070-ti_4fcaf1f853` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | low | completed |
| `20261205-140241_rtx-5070-ti_0d42da0fe3` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | low | completed |
| `20261205-154029_rtx-5070-ti_c66ce53e40` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | low | completed |
| `20261205-155606_rtx-5070-ti_b9a19807e7` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261205-161137_rtx-5070-ti_43878e6fc6` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261205-162731_rtx-5070-ti_222d0a379c` | 12-05 | qwen4-35b-a3b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | low | completed |
| `20261220-170307_rtx-5070-ti_c9b4bee067` | 12-20 | qwen3.8-27b | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000 | 1, 2, 3, 4 | 256 | 2 | none | completed |
| `20261222-145346_apple-m5-ultra_4e51f3d5dc` | 12-22 | NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000 | 1, 2 | 256 | 1 | none | completed |
| `20261222-145823_apple-m5-ultra_884d57b959` | 12-22, 12-24 | Jundot--Qwen3.8-Flash-Next-oQ3e-mtp, Jundot--Qwen3.8-Flash-Next-oQ4e-mtp, Muse-Glimmer-1.5-30B-oQ4e, NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp, Qwen4-35B-A3B-oQ4e-mtp | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 100,000 | 1, 2 | 256 | 1 | none | completed |
| `20261222-185312_rtx-5070-ti_a9a67f3b55` | 12-22 | mistral-5-nano-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261224-135450_apple-m5-ultra_d603bbc2d6` | 12-24 | Jundot--Qwen3.8-27B-oQ4e-mtp, Jundot--Qwen3.8-Flash-Next-oQ3e-mtp, Muse-Glimmer-1.5-30B-oQ4e, Qwen4-35B-A3B-oQ4e-mtp | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261224-172358_rtx-5070-ti_043d176d5b` | 12-24 | mistral-5-nano-basalt-mxfp4 | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261225-001619_rtx-5070-ti_901d90bb39` | 12-25 | muse-glimmer-1.5-30b@q4_k_xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000, 120,000 | 1, 2 | 256 | 2 | none | completed |
| `20261225-144731_rtx-5070-ti_e504dd1825` | 12-25 | muse-glimmer-1.5-30b-ud-q4-k-xl | 512, 5,000, 10,000, 20,000, 40,000, 80,000 | 1, 2 | 256 | 2 | none | error |
| `20261226-122947_rtx-5070-ti_4479201f0f` | 12-26 | muse-glimmer-1.5-30b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261226-135259_rtx-5070-ti_ed4485d3a0` | 12-26 | mistral-5-nano-basalt-mxfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261226-210829_rtx-5070-ti_a509b5a829` | 12-26 | qwen4-35b-a3b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
| `20261226-234320_rtx-5070-ti_128c75b549` | 12-26 | muse-glimmer-1.5-30b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261227-012155_rtx-5070-ti_466da27a3a` | 12-27 | qwen4-35b-a3b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261227-060254_rtx-5070-ti_68610e2896` | 12-27 | qwen4-35b-a3b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | high | completed |
| `20261227-115642_rtx-5070-ti_97cfe720f8` | 12-27 | muse-glimmer-1.5-30b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | medium | completed |
| `20261227-135342_rtx-5070-ti_b951677708` | 12-27 | muse-glimmer-1.5-30b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | high | completed |
| `20261227-182139_rtx-5070-ti_f8782222dc` | 12-27 | qwen3.8-27b | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
| `20261227-205113_rtx-5070-ti_b13ac1df8c` | 12-27 | qwen3.8-27b | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
| `20261227-210751_rtx-5070-ti_659a85b0af` | 12-27 | mistral-5-nano-basalt-mxfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | high | completed |
| `20261228-093056_rtx-5070-ti_9bf4cf9634` | 12-28 | muse-glimmer-1.5-30b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | xhigh | completed |
| `20261228-120237_rtx-5070-ti_96a956f41f` | 12-28 | muse-glimmer-1.5 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261228-121208_rtx-5070-ti_39df905a89` | 12-28 | muse-glimmer-1.5-30b-nvfp4 | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261228-204233_rtx-5070-ti_1d753fc0a3` | 12-28 | qwen4-35b-a3b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261228-212517_rtx-5070-ti_16ce8222a6` | 12-28 | qwen3.8-27b | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261228-214436_rtx-5070-ti_d13bed11e2` | 12-28 | qwen4-35b-a3b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261228-215702_rtx-5070-ti_a7f1930035` | 12-28 | qwen3.8-27b | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261228-221037_rtx-5070-ti_c11d3128c3` | 12-28 | muse-glimmer-1.5-30b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | server default (low) | completed |
| `20261228-222507_rtx-5070-ti_6e038dbd14` | 12-28 | muse-glimmer-1.5-30b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | server default (low) | completed |
| `20261228-230753_rtx-5070-ti_06256911e0` | 12-28 | qwen4-35b-a3b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261229-040424_rtx-5070-ti_3acbc7d767` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-041239_rtx-5070-ti_c854e2094d` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-042530_rtx-5070-ti_5a46178ea6` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-043220_rtx-5070-ti_41231ac0f5` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8, 16 | 512 | 2 | server default (low) | completed |
| `20261229-044325_rtx-5070-ti_1800855b7b` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | error |
| `20261229-065729_rtx-5070-ti_7b098aec21` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-070509_rtx-5070-ti_2757e5b2aa` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-071355_rtx-5070-ti_3157ebb989` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-072216_rtx-5070-ti_806ed941eb` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-072931_rtx-5070-ti_b1184a7cd7` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 5,000, 10,000 | 4, 8, 16 | 512 | 2 | server default (low) | completed |
| `20261229-073935_rtx-5070-ti_2b3c9fae8e` | 12-29 | qwen3.8-27b | 5,000, 10,000 | 4, 8 | 512 | 2 | none | completed |
| `20261229-075333_rtx-5070-ti_ce3640f5d7` | 12-29 | qwen3.8-27b | 5,000, 10,000 | 4, 8 | 512 | 2 | none | completed |
| `20261229-080340_rtx-5070-ti_02aafb6dc6` | 12-29 | qwen3.8-27b | 5,000, 10,000 | 4, 8, 16 | 512 | 2 | none | completed |
| `20261229-084035_rtx-5070-ti_1bf82fe26a` | 12-29 | qwen4-35b-a3b-nvfp4 | 5,000, 10,000 | 4, 8 | 512 | 2 | none | completed |
| `20261229-085555_rtx-5070-ti_921d2832e4` | 12-29 | qwen3.8-27b | 5,000, 10,000 | 4, 8 | 512 | 2 | none | completed |
| `20261229-090404_rtx-5070-ti_39aad91d8e` | 12-29 | muse-glimmer-1.5-30b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | server default (low) | completed |
| `20261229-091632_rtx-5070-ti_52e9d02d4c` | 12-29 | qwen3.8-27b | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261229-094132_rtx-5070-ti_5d824d4af2` | 12-29 | qwen4-35b-a3b-nvfp4 | 512, 2,000, 5,000, 10,000, 20,000 | 1, 2, 4, 8 | 512 | 2 | none | completed |
| `20261229-102045_rtx-5070-ti_718b540cfe` | 12-29 | qwen3.8-flash-next-basalt-iq3_s | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | low | completed |
| `20261230-045455_rtx-5070-ti_529cdaab8c` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261230-050434_rtx-5070-ti_95ff60671d` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261230-051630_rtx-5070-ti_3637ecce84` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261230-052558_rtx-5070-ti_32f2167bcb` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261230-053522_rtx-5070-ti_44d4f23790` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261230-054418_rtx-5070-ti_97fde7ed13` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261230-055329_rtx-5070-ti_d9f80f9881` | 12-30 | qwen3.8-flash-next-basalt-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261231-043126_rtx-5070-ti_d1efb61139` | 12-31 | flash-next-gguf-iq3_s | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | none | completed |
| `20261231-050455_rtx-5070-ti_e5c56d6503` | 12-31 | flash-next-gguf-iq3_s | 5,000 | 1, 4 | 512 | 2 | none | cancelled |
| `20261231-052154_rtx-5070-ti_f14d7066af` | 12-31 | mistral-5-nano-basalt-mxfp4 | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | low | completed |
| `20261231-053517_rtx-5070-ti_51d0193241` | 12-31 | mistral-5-nano-basalt-mxfp4 | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | low | completed |
| `20261231-055300_rtx-5070-ti_7b912509b3` | 12-31 | mistral-5-nano-basalt-mxfp4 | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | low | completed |
| `20261231-061004_rtx-5070-ti_3e1cd54397` | 12-31 | mistral-5-nano-ud-q4-k-xl | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | low | completed |
| `20261231-063631_rtx-5070-ti_613f871aba` | 12-31 | mistral-5-nano-ud-q4-k-xl | 5,000, 10,000 | 1, 4, 8 | 512 | 2 | low | completed |
| `20261231-071146_rtx-5070-ti_ef0a69cd84` | 12-31 | qwen3.8-flash-next-basalt-iq3_s | 512, 5,000, 20,000, 80,000 | 1, 2 | 256 | 1 | none | completed |
