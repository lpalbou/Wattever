# Concurrency sweeps: 2x RTX 5070 Ti (vLLM) against Mac Studio M5 Ultra 96 GB (oMLX)

For every concurrency run on the PC, the M5 Ultra and the M5 Max, see [Concurrency on three machines](concurrency-all-machines-2026-12-31.md).

**Two throughput terms are used throughout:**

- **Aggregate tok/s:** all requests together, output tokens per second of wall time, prefill included.
- **Per-request decode tok/s:** one request's streaming rate once its answer starts.

## Protocol

Prompts of 512, 2,000, 5,000, 10,000 and 20,000 tokens were sent as 1, 2, 4 and 8 simultaneous requests, each with a unique prompt. The prefix cache was off, answers were capped at 512 tokens, temperature was 0, warm-up was on, and every cell ran twice. No cell failed or was refused.

- **Aggregate tok/s** is averaged over the 2 repeats. **Aggregate gain** is that figure divided by the 1-request figure.
- **TTFT** is the time to first token, averaged over the 2 repeats.
- Most answers ended before the cap: about 200 to 245 tokens for the Qwen models, about 260 to 300 for Muse (350 to 450 at 512-token prompts).

| Run file (`results/runs/`) | System | Model and quant | Speculative decoding | Engine | KV pool |
|---|---|---|---|---|---:|
| `20261224-135450_apple-m5-ultra_d603bbc2d6` | M5 Ultra | Qwen4-35B-A3B oQ4e-mtp, Qwen3.8-27B oQ4e-mtp, Muse Glimmer 1.5 30B oQ4e | Native MTP in the Qwen builds, none for Muse | oMLX 0.8.8 | — |
| `20261228-204233_rtx-5070-ti_1d753fc0a3` | PC | Qwen4-35B-A3B NVFP4 | none | vLLM 0.36 nightly | 198,535 |
| `20261228-230753_rtx-5070-ti_06256911e0` | PC | Qwen4-35B-A3B NVFP4 | MTP, 2 draft tokens | vLLM 0.36 nightly | 161,183 |
| `20261228-212517_rtx-5070-ti_16ce8222a6` | PC | Qwen3.8-27B NVFP4 QAD | none | vLLM 0.34 nightly | 236,188 |
| `20261228-215702_rtx-5070-ti_a7f1930035` | PC | Qwen3.8-27B NVFP4 QAD | MTP, 3 draft tokens | vLLM 0.34 nightly | 186,573 |
| `20261228-221037_rtx-5070-ti_c11d3128c3` | PC | Muse Glimmer 1.5 30B NVFP4 | DFlash2, 15 draft tokens | vLLM 0.36 nightly | 262,801 |
| `20261228-222507_rtx-5070-ti_6e038dbd14` | PC | Muse Glimmer 1.5 30B NVFP4 | none | vLLM 0.36 nightly | 569,821 |

The Mac run is from 24 December 2026, the PC runs from 28 December 2026. The PC splits each model across both cards (tensor parallel 2, PCIe 3.0) with 8 request slots. Reasoning was off for the Qwen models on both systems. Muse ran at its default on the Mac and at low on the PC.

The Qwen4 MTP run needed 2,048 batch tokens and fewer CUDA graphs to fit. It replaces an earlier run with a 67,795-token pool, `20261228-214436_rtx-5070-ti_d13bed11e2`, which is not used here.

The two systems use different quants of each model, so the ratios compare complete setups, not only hardware.

## Summary

| Model | PC variant | PC / Mac at 1 req, range | PC / Mac at 8 req, range | Tuned PC / Mac, 1 req; 8 req | Where the Mac leads |
| --- | --- | ---: | ---: | ---: | --- |
| Qwen4-35B-A3B | no MTP | 0.57–0.71× | 0.91–1.05× | 0.69–1.10×; 1.10–2.24× | Every size at 1, 2 and 4 requests; within about 10 % either way at 8 |
| Qwen4-35B-A3B | MTP 2 | 0.85–1.25× | 0.96–1.04× | — | 20k at 1 request (by 15 %), 10k at 2 requests (by 11 %); otherwise level or behind |
| Qwen3.8-27B | no MTP | 1.18–1.96× | 2.15–2.97× | — | Nowhere |
| Qwen3.8-27B | MTP 3 | 2.07–3.07× | 2.59–3.02× | 1.57–3.46×; 1.84–4.20× | Nowhere |
| Muse Glimmer 1.5 30B | no drafter | 1.33–1.71× | 1.74–2.18× | 1.00–2.05×; 1.60–4.40× | Nowhere |
| Muse Glimmer 1.5 30B | DFlash2 | 1.71–4.06× | 1.92–2.34× | — | Nowhere |

All ratios compare aggregate tok/s. A ratio above 1 means the PC is faster. Each range covers the five prompt sizes. "Tuned" is the pipeline-parallel setup of 29 December, listed on the row of the variant it started from; see [Concurrency tuning](#concurrency-tuning-29-dec-2026). The last column describes the 28 December runs.

## Qwen4-35B-A3B

**PC, no MTP**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 72 (0.3 s) | 1.44× | 2.82× | 4.48× | 322 (1.3 s) |
| 2,000 | 66 (0.7 s) | 1.61× | 2.38× | 3.46× | 227 (2.3 s) |
| 5,000 | 55 (1.2 s) | 1.50× | 2.34× | 2.86× | 156 (4.2 s) |
| 10,000 | 44 (2.2 s) | 1.60× | 1.99× | 2.50× | 110 (7.2 s) |
| 20,000 | 37 (3.1 s) | 1.21× | 1.43× | 1.57× | 59 (13.0 s) |

**PC, MTP 2**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 138 (0.3 s) | 1.31× | 1.84× | 2.35× | 324 (1.1 s) |
| 2,000 | 121 (0.6 s) | 1.18× | 1.88× | 1.98× | 239 (2.3 s) |
| 5,000 | 86 (1.1 s) | 1.52× | 1.75× | 1.86× | 160 (3.9 s) |
| 10,000 | 80 (1.5 s) | 1.11× | 1.38× | 1.37× | 109 (7.2 s) |
| 20,000 | 47 (3.0 s) | 1.30× | 1.31× | 1.35× | 63 (14.2 s) |

**Mac, native MTP**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 111 (0.9 s) | 1.26× | 2.19× | 2.83× | 313 (0.9 s) |
| 2,000 | 110 (0.7 s) | 1.30× | 1.78× | 2.28× | 250 (1.9 s) |
| 5,000 | 77 (1.3 s) | 1.68× | 1.87× | 1.99× | 153 (3.8 s) |
| 10,000 | 78 (1.4 s) | 1.28× | 1.43× | 1.35× | 105 (6.9 s) |
| 20,000 | 55 (2.1 s) | 1.13× | 1.15× | 1.10× | 61 (12.9 s) |

**PC / Mac, aggregate tok/s**

| Prompt | no MTP, 1 req | no MTP, 8 req | MTP 2, 1 req | MTP 2, 8 req |
|---|---:|---:|---:|---:|
| 512 | 0.65× | 1.03× | 1.25× | 1.03× |
| 2,000 | 0.60× | 0.91× | 1.10× | 0.96× |
| 5,000 | 0.71× | 1.02× | 1.12× | 1.04× |
| 10,000 | 0.57× | 1.05× | 1.03× | 1.04× |
| 20,000 | 0.68× | 0.96× | 0.85× | 1.04× |

- With MTP on both systems, this is close to a tie. The PC averages 3 to 25 % more with one request up to 10k tokens and 15 % less at 20k. At 8 requests the two are within 5 %.
- The PC's single-request lead is not solid. The Mac's two repeats were 42 and 180 aggregate tok/s at 512 tokens, and 55 and 99 at 5k. Comparing the better repeat of each system, the PC leads only at 2k.
- Without MTP the PC reaches only 57 to 71 % of the Mac with one request, but draws level at 8.
- On the PC, MTP adds 26 to 92 % with one request and at most 8 % with 8.

## Qwen3.8-27B

**PC, no MTP**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 63 (0.3 s) | 1.72× | 3.09× | 5.15× | 322 (1.4 s) |
| 2,000 | 58 (0.6 s) | 1.57× | 2.34× | 3.41× | 198 (3.3 s) |
| 5,000 | 47 (1.4 s) | 1.38× | 1.98× | 2.40× | 113 (6.7 s) |
| 10,000 | 41 (2.7 s) | 1.25× | 1.53× | 1.75× | 71 (13.2 s) |
| 20,000 | 27 (5.6 s) | 1.19× | 1.23× | 1.39× | 37 (25.7 s) |

**PC, MTP 3**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 121 (0.4 s) | 1.49× | 2.58× | 3.61× | 436 (1.4 s) |
| 2,000 | 102 (0.6 s) | 1.30× | 1.66× | 2.17× | 221 (3.5 s) |
| 5,000 | 68 (1.5 s) | 1.19× | 1.57× | 1.82× | 124 (7.1 s) |
| 10,000 | 50 (2.8 s) | 1.16× | 1.29× | 1.43× | 72 (13.9 s) |
| 20,000 | 34 (5.9 s) | 1.01× | 1.01× | 1.10× | 37 (27.2 s) |

**Mac, native MTP**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 39 (1.0 s) | 1.67× | 2.82× | 3.82× | 150 (2.9 s) |
| 2,000 | 49 (1.2 s) | 0.92× | 1.57× | 1.73× | 86 (8.3 s) |
| 5,000 | 32 (3.5 s) | 0.98× | 0.78× | 1.37× | 44 (18.9 s) |
| 10,000 | 24 (6.1 s) | 0.85× | 1.00× | 1.02× | 24 (38.1 s) |
| 20,000 | 14 (12.9 s) | 0.95× | 0.99× | 0.98× | 14 (71.4 s) |

**PC / Mac, aggregate tok/s**

| Prompt | no MTP, 1 req | no MTP, 8 req | MTP 3, 1 req | MTP 3, 8 req |
|---|---:|---:|---:|---:|
| 512 | 1.59× | 2.15× | 3.07× | 2.91× |
| 2,000 | 1.18× | 2.32× | 2.07× | 2.59× |
| 5,000 | 1.48× | 2.59× | 2.13× | 2.83× |
| 10,000 | 1.73× | 2.97× | 2.14× | 3.02× |
| 20,000 | 1.96× | 2.76× | 2.44× | 2.74× |

- With MTP on both systems, the PC is 2.1 to 3.1 times faster with one request and 2.6 to 3.0 times faster with 8.
- Even without MTP the PC leads in every cell, by 1.2 to 2.0 times with one request and 2.1 to 3.0 times with 8.
- From 10k tokens the Mac gains nothing from extra requests (0.85 to 1.02 times). The PC without MTP still gains 1.4 to 1.8 times at 8.
- At 8 requests of 20k tokens, the first token takes 27 s on the PC with MTP and 71 s on the Mac.
- On the PC, MTP adds 24 to 93 % with one request. With 8 it adds 35 % at 512 tokens, 10 to 12 % at 2k and 5k, and nothing beyond that.

## Muse Glimmer 1.5 30B

**PC, no drafter**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 67 (0.4 s) | 1.65× | 3.09× | 4.81× | 322 (2.5 s) |
| 2,000 | 56 (0.8 s) | 1.50× | 2.42× | 3.30× | 185 (5.6 s) |
| 5,000 | 46 (1.9 s) | 1.49× | 2.13× | 2.59× | 118 (9.9 s) |
| 10,000 | 37 (3.3 s) | 1.30× | 1.64× | 1.85× | 68 (16.7 s) |
| 20,000 | 28 (6.4 s) | 1.22× | 1.38× | 1.57× | 43 (30.2 s) |

**PC, DFlash2**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 196 (0.3 s) | 1.38× | 1.80× | 2.21× | 433 (2.3 s) |
| 2,000 | 105 (1.0 s) | 1.34× | 1.64× | 1.86× | 196 (5.1 s) |
| 5,000 | 66 (1.8 s) | 1.34× | 1.62× | 1.70× | 113 (9.0 s) |
| 10,000 | 47 (3.3 s) | 1.24× | 1.35× | 1.44× | 67 (15.9 s) |
| 20,000 | 28 (6.7 s) | 1.30× | 1.38× | 1.44× | 40 (30.4 s) |

**Mac, no drafter**

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 48 (0.5 s) | 1.53× | 2.43× | 3.83× | 185 (2.6 s) |
| 2,000 | 42 (1.1 s) | 1.33× | 1.79× | 2.31× | 98 (11.7 s) |
| 5,000 | 33 (2.8 s) | 1.16× | 1.39× | 1.62× | 54 (31.7 s) |
| 10,000 | 24 (5.5 s) | 1.13× | 1.22× | 1.35× | 32 (53.4 s) |
| 20,000 | 16 (11.4 s) | 1.06× | 1.12× | 1.28× | 21 (99.4 s) |

**PC / Mac, aggregate tok/s**

| Prompt | no drafter, 1 req | no drafter, 8 req | DFlash2, 1 req | DFlash2, 8 req |
|---|---:|---:|---:|---:|
| 512 | 1.39× | 1.74× | 4.06× | 2.34× |
| 2,000 | 1.33× | 1.89× | 2.48× | 2.00× |
| 5,000 | 1.37× | 2.18× | 1.99× | 2.08× |
| 10,000 | 1.55× | 2.13× | 1.96× | 2.09× |
| 20,000 | 1.71× | 2.10× | 1.71× | 1.92× |

- Without drafters, the PC is 1.3 to 1.7 times faster with one request and 1.7 to 2.2 times faster with 8.
- With DFlash2 the PC is 1.7 to 4.1 times faster with one request and 1.9 to 2.3 times faster with 8. The Mac has no drafter for this model.
- DFlash2 helps short prompts with one request: 2.9 times at 512 tokens, 1.9 at 2k, and nothing at 20k. With 8 requests it adds 35 % at 512 tokens and costs up to 8 % from 5k up.
- DFlash2 also cuts the KV pool by more than half, from 569,821 to 262,801 tokens.
- At 8 requests of 20k tokens, the first token takes 30 s on the PC and 99 s on the Mac.

## Across the models

- **Scaling on long prompts:** from 5k tokens, 8 requests give the dense models 1.4 to 2.6 times the single-request throughput on the PC without speculative decoding. On the Mac, Muse gains 1.3 to 1.6 times; Qwen3.8-27B gains 1.4 times at 5k and nothing from 10k.
- **Speculative decoding:** on the PC it multiplies single-request throughput by 1.0 to 2.9. With 8 requests the effect is between −8 % and +12 %, except at 512 tokens, where Qwen3.8-27B and Muse gain 35 %.
- **Repeat spread:** each figure averages only two repeats. With one request, the faster PC repeat was up to 35 % above the slower one. On the Mac the gap was 4.3 times for Qwen4 at 512 tokens, 79 % at 5k and 45 % at 10k, and up to 54 % for the other two models. Treat small single-request differences as noise.

## PC cooling during the 28 Dec sweeps

| Sweep | Peak °C (GPU0 / GPU1) | GPU0 fan mean / max | GPU1 fan mean / max | GPU0 power mean / max | GPU1 power mean / max |
|---|---:|---:|---:|---:|---:|
| Qwen4, no MTP | 58 / 52 | 22 / 32 % | 14 / 33 % | 104 / 149 W | 81 / 133 W |
| Qwen4, MTP 2 (small pool, superseded) | 63 / 53 | 26 / 32 % | 0 / 0 % | 117 / 153 W | 84 / 112 W |
| Qwen4, MTP 2 | 61 / 52 | 24 / 32 % | 0 / 0 % | 109 / 142 W | 78 / 100 W |
| Qwen3.8-27B, no MTP | 62 / 54 | 28 / 32 % | 28 / 32 % | 129 / 173 W | 125 / 172 W |
| Qwen3.8-27B, MTP 3 | 63 / 54 | 28 / 32 % | 27 / 31 % | 122 / 165 W | 117 / 166 W |
| Muse, DFlash2 | 64 / 56 | 28 / 32 % | 28 / 31 % | 128 / 171 W | 125 / 170 W |
| Muse, no drafter | 63 / 55 | 30 / 33 % | 29 / 33 % | 133 / 183 W | 130 / 182 W |

Neither card passed 64 °C in these sweeps. GPU1 reported 0 % fan speed throughout both Qwen4 MTP sweeps.

## Concurrency tuning, 29 Dec 2026

### Method

This study looked for vLLM settings that serve 4 to 8 simultaneous requests faster on the PC. It used a short protocol: prompts of 5,000 and 10,000 tokens at 4 and 8 requests (also 16 in the 16-slot tests), 512-token answers, 2 repeats, unique prompts and no prefix cache. Each experiment changed one thing at a time, except where the name shows two. The best setup per model was then run through the full sweep.

Repeating the unchanged Muse baseline gave results 5 to 17 % higher than in the 28 December sweep. Gains under 10 % are therefore not called improvements.

- **TP=2** (tensor parallel) splits every layer across both cards. All 28 December runs used it.
- **PP=2** (pipeline parallel) puts the first part of the layers on one card and the rest on the other.

### Experiments: Muse Glimmer 1.5 30B

No drafter, reasoning low, BF16 KV and 8 slots unless noted. The reference is the baseline repeat.

| Configuration | Run file | KV pool | Peak °C (GPU0 / GPU1) | Max power |
|---|---|---:|---:|---:|
| Baseline repeat | `20261229-040424_rtx-5070-ti_3acbc7d767` | 569,821 | 58 / 51 | 178 / 177 W |
| Baseline, 28 Dec sweep | `20261228-222507_rtx-5070-ti_6e038dbd14` | 569,821 | 63 / 55 | 183 / 182 W |
| FP8 KV | `20261229-065729_rtx-5070-ti_7b098aec21` | 1,032,561 | 56 / 51 | 169 / 168 W |
| CUDA graph mode FULL | `20261229-070509_rtx-5070-ti_2757e5b2aa` | 577,469 | 59 / 53 | 178 / 178 W |
| Batch 8,192 | `20261229-041239_rtx-5070-ti_c854e2094d` | 375,230 | 61 / 54 | 178 / 177 W |
| Batch 16,384, context 131,072 | `20261229-071355_rtx-5070-ti_3157ebb989` | 138,937 | 63 / 56 | 179 / 179 W |
| 16 slots | `20261229-043220_rtx-5070-ti_41231ac0f5` | 554,523 | 62 / 54 | 180 / 179 W |
| PP=2 | `20261229-042530_rtx-5070-ti_5a46178ea6` | 488,384 | 72 / 66 | 258 / 261 W |
| PP=2 + FP8 KV | `20261229-072216_rtx-5070-ti_806ed941eb` | 883,208 | 72 / 66 | 242 / 252 W |
| PP=2, 16 slots | `20261229-072931_rtx-5070-ti_b1184a7cd7` | 488,384 | 74 / 67 | 247 / 257 W |

| Configuration | Prompt × requests | Aggregate tok/s (repeats) | Aggregate vs reference | Per-request decode tok/s | TTFT | Tokens per answer |
|---|---|---:|---:|---:|---:|---:|
| Baseline repeat | 5k × 4 | 103 (102 / 104) | reference | 55.2 | 5.4 s | 271 |
| Baseline repeat | 5k × 8 | 127 (127 / 126) | reference | 36.4 | 8.8 s | 272 |
| Baseline repeat | 10k × 4 | 70 (68 / 72) | reference | 45.6 | 9.1 s | 284 |
| Baseline repeat | 10k × 8 | 78 (78 / 79) | reference | 27.6 | 14.4 s | 274 |
| Baseline, 28 Dec sweep | 5k × 4 | 97 (98 / 97) | −5 % | 54.6 | 6.5 s | 287 |
| Baseline, 28 Dec sweep | 5k × 8 | 118 (117 / 119) | −7 % | 34.7 | 9.9 s | 284 |
| Baseline, 28 Dec sweep | 10k × 4 | 60 (59 / 61) | −14 % | 42.4 | 10.4 s | 261 |
| Baseline, 28 Dec sweep | 10k × 8 | 68 (67 / 69) | −13 % | 25.1 | 16.7 s | 261 |
| FP8 KV | 5k × 4 | 106 (108 / 104) | +3 % | 62.8 | 5.8 s | 274 |
| FP8 KV | 5k × 8 | 133 (132 / 135) | +5 % | 44.4 | 9.4 s | 277 |
| FP8 KV | 10k × 4 | 71 (71 / 71) | +1 % | 52.2 | 9.6 s | 281 |
| FP8 KV | 10k × 8 | 85 (82 / 88) | +8 % | 33.1 | 15.2 s | 297 |
| CUDA graph mode FULL | 5k × 4 | 102 (101 / 102) | −1 % | 55.1 | 5.8 s | 271 |
| CUDA graph mode FULL | 5k × 8 | 120 (120 / 120) | −5 % | 35.9 | 9.6 s | 270 |
| CUDA graph mode FULL | 10k × 4 | 67 (66 / 67) | −5 % | 45.0 | 9.7 s | 264 |
| CUDA graph mode FULL | 10k × 8 | 74 (73 / 74) | −6 % | 26.5 | 15.4 s | 262 |
| Batch 8,192 | 5k × 4 | 94 (90 / 99) | −8 % | 62.3 | 6.0 s | 292 |
| Batch 8,192 | 5k × 8 | 123 (120 / 126) | −3 % | 48.4 | 11.8 s | 270 |
| Batch 8,192 | 10k × 4 | 67 (68 / 66) | −4 % | 61.6 | 11.3 s | 273 |
| Batch 8,192 | 10k × 8 | 76 (74 / 77) | −3 % | 38.5 | 21.6 s | 269 |
| Batch 16,384, context 131,072 | 5k × 4 | 103 (104 / 102) | +0 % | 62.0 | 6.0 s | 277 |
| Batch 16,384, context 131,072 | 5k × 8 | 118 (121 / 116) | −6 % | 51.6 | 11.9 s | 265 |
| Batch 16,384, context 131,072 | 10k × 4 | 68 (69 / 66) | −4 % | 62.0 | 11.4 s | 275 |
| Batch 16,384, context 131,072 | 10k × 8 | 78 (76 / 80) | −1 % | 47.0 | 22.7 s | 284 |
| 16 slots | 5k × 4 | 99 (98 / 101) | −3 % | 55.1 | 5.7 s | 266 |
| 16 slots | 5k × 8 | 124 (123 / 124) | −2 % | 36.0 | 9.3 s | 275 |
| 16 slots | 5k × 16 | 134 (131 / 136) | — | 20.6 | 15.3 s | 264 |
| 16 slots | 10k × 4 | 70 (67 / 72) | −1 % | 45.6 | 9.6 s | 296 |
| 16 slots | 10k × 8 | 76 (77 / 76) | −3 % | 26.9 | 15.2 s | 272 |
| 16 slots | 10k × 16 | 82 (80 / 83) | — | 14.9 | 26.9 s | 275 |
| PP=2 | 5k × 4 | 111 (109 / 114) | +9 % | 40.9 | 2.4 s | 274 |
| PP=2 | 5k × 8 | 178 (176 / 179) | +40 % | 34.8 | 4.1 s | 270 |
| PP=2 | 10k × 4 | 101 (99 / 103) | +44 % | 40.4 | 3.8 s | 266 |
| PP=2 | 10k × 8 | 130 (129 / 130) | +66 % | 30.3 | 5.9 s | 274 |
| PP=2 + FP8 KV | 5k × 4 | 125 (127 / 124) | +22 % | 48.7 | 2.7 s | 259 |
| PP=2 + FP8 KV | 5k × 8 | 199 (195 / 202) | +57 % | 44.3 | 4.4 s | 280 |
| PP=2 + FP8 KV | 10k × 4 | 107 (106 / 109) | +53 % | 46.0 | 4.2 s | 292 |
| PP=2 + FP8 KV | 10k × 8 | 148 (143 / 152) | +88 % | 37.3 | 6.4 s | 278 |
| PP=2, 16 slots | 5k × 4 | 111 (108 / 114) | +8 % | 41.0 | 2.6 s | 269 |
| PP=2, 16 slots | 5k × 8 | 171 (165 / 177) | +35 % | 35.2 | 4.6 s | 272 |
| PP=2, 16 slots | 5k × 16 | 238 (239 / 237) | — | 26.1 | 6.6 s | 266 |
| PP=2, 16 slots | 10k × 4 | 94 (98 / 91) | +34 % | 41.0 | 4.3 s | 280 |
| PP=2, 16 slots | 10k × 8 | 131 (132 / 130) | +67 % | 30.1 | 6.5 s | 278 |
| PP=2, 16 slots | 10k × 16 | 167 (167 / 167) | — | 21.2 | 10.7 s | 272 |

Batch 16,384 did not start at the full 262,144-token context, so it ran at 131,072.

### Experiments: Qwen3.8-27B

Reasoning off, FP8 KV, 8 slots and MTP 3 unless noted. The reference is the 28 December sweep.

| Configuration | Run file | KV pool | Peak °C (GPU0 / GPU1) | Max power |
|---|---|---:|---:|---:|
| Baseline, 28 Dec sweep (TP=2, MTP 3) | `20261228-215702_rtx-5070-ti_a7f1930035` | 186,573 | 63 / 54 | 165 / 166 W |
| Baseline repeat | `20261229-073935_rtx-5070-ti_2b3c9fae8e` | 186,573 | 54 / 50 | 146 / 150 W |
| 16 slots | `20261229-080340_rtx-5070-ti_02aafb6dc6` | 186,573 | 58 / 52 | 155 / 156 W |
| PP=2, no MTP | `20261229-075333_rtx-5070-ti_ce3640f5d7` | 207,257 | 66 / 61 | 208 / 219 W |
| PP=2, MTP 3, 41/23 layers, text only | `20261229-085555_rtx-5070-ti_921d2832e4` | 84,260 | 69 / 49 | 249 / 152 W |

| Configuration | Prompt × requests | Aggregate tok/s (repeats) | Aggregate vs reference | Per-request decode tok/s | TTFT | Tokens per answer |
|---|---|---:|---:|---:|---:|---:|
| Baseline, 28 Dec sweep (TP=2, MTP 3) | 5k × 4 | 107 (110 / 105) | reference | 66.7 | 4.1 s | 225 |
| Baseline, 28 Dec sweep (TP=2, MTP 3) | 5k × 8 | 124 (126 / 122) | reference | 41.0 | 7.1 s | 226 |
| Baseline, 28 Dec sweep (TP=2, MTP 3) | 10k × 4 | 65 (69 / 61) | reference | 54.0 | 8.0 s | 232 |
| Baseline, 28 Dec sweep (TP=2, MTP 3) | 10k × 8 | 72 (76 / 69) | reference | 31.3 | 13.9 s | 239 |
| Baseline repeat | 5k × 4 | 100 (91 / 108) | −7 % | 57.1 | 4.0 s | 221 |
| Baseline repeat | 5k × 8 | 122 (124 / 120) | −2 % | 38.3 | 7.1 s | 225 |
| Baseline repeat | 10k × 4 | 69 (71 / 66) | +6 % | 50.8 | 7.3 s | 236 |
| Baseline repeat | 10k × 8 | 73 (72 / 75) | +1 % | 28.3 | 13.1 s | 236 |
| 16 slots | 5k × 4 | 103 (100 / 107) | −4 % | 60.7 | 3.8 s | 220 |
| 16 slots | 5k × 8 | 122 (121 / 123) | −2 % | 38.7 | 7.0 s | 216 |
| 16 slots | 5k × 16 | 126 (125 / 127) | — | 26.4 | 12.5 s | 222 |
| 16 slots | 10k × 4 | 69 (66 / 72) | +6 % | 52.2 | 7.4 s | 236 |
| 16 slots | 10k × 8 | 70 (68 / 71) | −3 % | 29.3 | 12.9 s | 221 |
| 16 slots | 10k × 16 | 68 (68 / 69) | — | 19.0 | 24.3 s | 230 |
| PP=2, no MTP | 5k × 4 | 70 (70 / 71) | −35 % | 21.2 | 1.8 s | 218 |
| PP=2, no MTP | 5k × 8 | 110 (109 / 110) | −11 % | 18.5 | 3.4 s | 216 |
| PP=2, no MTP | 10k × 4 | 61 (61 / 60) | −6 % | 19.8 | 3.1 s | 269 |
| PP=2, no MTP | 10k × 8 | 83 (82 / 84) | +15 % | 15.9 | 5.7 s | 247 |
| PP=2, MTP 3, 41/23 layers, text only | 5k × 4 | 109 (105 / 113) | +1 % | 38.1 | 2.1 s | 218 |
| PP=2, MTP 3, 41/23 layers, text only | 5k × 8 | 116 (107 / 124) | −7 % | 35.2 | 3.9 s | 216 |
| PP=2, MTP 3, 41/23 layers, text only | 10k × 4 | 84 (77 / 90) | +29 % | 34.0 | 3.3 s | 225 |
| PP=2, MTP 3, 41/23 layers, text only | 10k × 8 | 77 (79 / 74) | +6 % | 26.9 | 6.6 s | 232 |

These did not run, each tried twice:

- **PP=2 with MTP 3, default layer split and image input:** out of memory on GPU1. It started once image input was off, the layers were split 41/23 and the KV cache was smaller.
- **Batch 8,192:** the server started but failed its smoke test.
- **Batch 16,384:** out of memory on both cards.

### Experiments: Qwen4-35B-A3B

Reasoning off, FP8 KV, 8 slots. The reference is the 28 December sweep without MTP.

| Configuration | Run file | KV pool | Peak °C (GPU0 / GPU1) | Max power |
|---|---|---:|---:|---:|
| TP=2, no MTP, 28 Dec sweep | `20261228-204233_rtx-5070-ti_1d753fc0a3` | 198,535 | 58 / 52 | 149 / 133 W |
| TP=2, MTP 2, 28 Dec sweep | `20261228-230753_rtx-5070-ti_06256911e0` | 161,183 | 61 / 52 | 142 / 100 W |
| PP=2, no MTP | `20261229-084035_rtx-5070-ti_1bf82fe26a` | 210,100 | 57 / 53 | 214 / 223 W |

| Configuration | Prompt × requests | Aggregate tok/s (repeats) | Aggregate vs reference | Per-request decode tok/s | TTFT | Tokens per answer |
|---|---|---:|---:|---:|---:|---:|
| TP=2, no MTP, 28 Dec sweep | 5k × 4 | 128 (124 / 131) | reference | 58.2 | 2.7 s | 199 |
| TP=2, no MTP, 28 Dec sweep | 5k × 8 | 156 (163 / 149) | reference | 36.3 | 4.2 s | 206 |
| TP=2, no MTP, 28 Dec sweep | 10k × 4 | 88 (87 / 89) | reference | 46.4 | 4.4 s | 212 |
| TP=2, no MTP, 28 Dec sweep | 10k × 8 | 110 (109 / 111) | reference | 30.1 | 7.2 s | 214 |
| TP=2, MTP 2, 28 Dec sweep | 5k × 4 | 150 (147 / 154) | +18 % | 84.6 | 2.5 s | 208 |
| TP=2, MTP 2, 28 Dec sweep | 5k × 8 | 160 (160 / 159) | +2 % | 65.0 | 3.9 s | 204 |
| TP=2, MTP 2, 28 Dec sweep | 10k × 4 | 110 (107 / 112) | +25 % | 74.2 | 4.1 s | 217 |
| TP=2, MTP 2, 28 Dec sweep | 10k × 8 | 109 (108 / 110) | −1 % | 51.7 | 7.2 s | 213 |
| PP=2, no MTP | 5k × 4 | 169 (155 / 184) | +33 % | 67.5 | 1.6 s | 212 |
| PP=2, no MTP | 5k × 8 | 286 (289 / 282) | +83 % | 59.4 | 1.9 s | 209 |
| PP=2, no MTP | 10k × 4 | 162 (153 / 171) | +85 % | 64.9 | 1.9 s | 216 |
| PP=2, no MTP | 10k × 8 | 226 (227 / 225) | +105 % | 51.4 | 2.9 s | 216 |

PP=2 with MTP 2 failed to start twice with "CUDA driver error: device not ready".

### Tuned full sweeps

These use the full protocol of the 28 December sweeps.

| Model | Run file | Setup | KV pool |
|---|---|---|---:|
| Qwen4-35B-A3B | `20261229-094132_rtx-5070-ti_5d824d4af2` | PP=2, no MTP, 8 slots | 210,100 |
| Muse Glimmer 1.5 30B | `20261229-090404_rtx-5070-ti_39aad91d8e` | PP=2, FP8 KV, no drafter, reasoning low, 16 slots | 879,465 |
| Qwen3.8-27B | `20261229-091632_rtx-5070-ti_52e9d02d4c` | PP=2, 41/23 layers, MTP 3, text only, 8 slots | 96,503 |

#### Qwen4-35B-A3B, tuned

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 80 (0.3 s) | 1.43× | 2.56× | 4.29× | 343 (1.1 s) |
| 2,000 | 76 (0.4 s) | 1.50× | 2.78× | 4.73× | 361 (1.1 s) |
| 5,000 | 69 (1.0 s) | 1.50× | 2.66× | 4.15× | 289 (1.8 s) |
| 10,000 | 68 (0.9 s) | 1.43× | 2.21× | 3.42× | 232 (2.9 s) |
| 20,000 | 61 (1.4 s) | 1.38× | 2.07× | 2.26× | 137 (4.8 s) |

Aggregate tok/s (TTFT) at 1 request:

| Prompt | Tuned | TP=2 no MTP | TP=2 MTP 2 | Mac | Tuned / TP=2 no MTP | Tuned / TP=2 MTP 2 | Tuned / Mac |
|---|---:|---:|---:|---:|---:|---:|---:|
| 512 | 80 (0.3 s) | 72 (0.3 s) | 138 (0.3 s) | 111 (0.9 s) | 1.11× | 0.58× | 0.72× |
| 2,000 | 76 (0.4 s) | 66 (0.7 s) | 121 (0.6 s) | 110 (0.7 s) | 1.16× | 0.63× | 0.69× |
| 5,000 | 69 (1.0 s) | 55 (1.2 s) | 86 (1.1 s) | 77 (1.3 s) | 1.27× | 0.81× | 0.90× |
| 10,000 | 68 (0.9 s) | 44 (2.2 s) | 80 (1.5 s) | 78 (1.4 s) | 1.54× | 0.85× | 0.88× |
| 20,000 | 61 (1.4 s) | 37 (3.1 s) | 47 (3.0 s) | 55 (2.1 s) | 1.62× | 1.29× | 1.10× |

Aggregate tok/s (TTFT) at 8 requests:

| Prompt | Tuned | TP=2 no MTP | TP=2 MTP 2 | Mac | Tuned / TP=2 no MTP | Tuned / TP=2 MTP 2 | Tuned / Mac |
|---|---:|---:|---:|---:|---:|---:|---:|
| 512 | 343 (1.1 s) | 322 (1.3 s) | 324 (1.1 s) | 313 (0.9 s) | 1.07× | 1.06× | 1.10× |
| 2,000 | 361 (1.1 s) | 227 (2.3 s) | 239 (2.3 s) | 250 (1.9 s) | 1.59× | 1.51× | 1.44× |
| 5,000 | 289 (1.8 s) | 156 (4.2 s) | 160 (3.9 s) | 153 (3.8 s) | 1.85× | 1.81× | 1.88× |
| 10,000 | 232 (2.9 s) | 110 (7.2 s) | 109 (7.2 s) | 105 (6.9 s) | 2.11× | 2.14× | 2.22× |
| 20,000 | 137 (4.8 s) | 59 (13.0 s) | 63 (14.2 s) | 61 (12.9 s) | 2.33× | 2.16× | 2.24× |

#### Muse Glimmer 1.5 30B, tuned

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 49 (0.3 s) | 1.74× | 3.36× | 6.11× | 296 (1.4 s) |
| 2,000 | 45 (0.7 s) | 1.63× | 2.99× | 5.14× | 233 (3.1 s) |
| 5,000 | 42 (1.0 s) | 1.67× | 2.82× | 4.55× | 190 (4.7 s) |
| 10,000 | 39 (1.8 s) | 1.58× | 2.48× | 3.51× | 137 (7.4 s) |
| 20,000 | 33 (3.0 s) | 1.61× | 2.11× | 2.74× | 91 (12.5 s) |

Aggregate tok/s (TTFT) at 1 request:

| Prompt | Tuned | TP=2 no drafter | TP=2 DFlash2 | Mac | Tuned / TP=2 no drafter | Tuned / TP=2 DFlash2 | Tuned / Mac |
|---|---:|---:|---:|---:|---:|---:|---:|
| 512 | 49 (0.3 s) | 67 (0.4 s) | 196 (0.3 s) | 48 (0.5 s) | 0.72× | 0.25× | 1.00× |
| 2,000 | 45 (0.7 s) | 56 (0.8 s) | 105 (1.0 s) | 42 (1.1 s) | 0.81× | 0.43× | 1.07× |
| 5,000 | 42 (1.0 s) | 46 (1.9 s) | 66 (1.8 s) | 33 (2.8 s) | 0.92× | 0.63× | 1.25× |
| 10,000 | 39 (1.8 s) | 37 (3.3 s) | 47 (3.3 s) | 24 (5.5 s) | 1.06× | 0.84× | 1.65× |
| 20,000 | 33 (3.0 s) | 28 (6.4 s) | 28 (6.7 s) | 16 (11.4 s) | 1.20× | 1.20× | 2.05× |

Aggregate tok/s (TTFT) at 8 requests:

| Prompt | Tuned | TP=2 no drafter | TP=2 DFlash2 | Mac | Tuned / TP=2 no drafter | Tuned / TP=2 DFlash2 | Tuned / Mac |
|---|---:|---:|---:|---:|---:|---:|---:|
| 512 | 296 (1.4 s) | 322 (2.5 s) | 433 (2.3 s) | 185 (2.6 s) | 0.92× | 0.68× | 1.60× |
| 2,000 | 233 (3.1 s) | 185 (5.6 s) | 196 (5.1 s) | 98 (11.7 s) | 1.26× | 1.19× | 2.38× |
| 5,000 | 190 (4.7 s) | 118 (9.9 s) | 113 (9.0 s) | 54 (31.7 s) | 1.61× | 1.69× | 3.52× |
| 10,000 | 137 (7.4 s) | 68 (16.7 s) | 67 (15.9 s) | 32 (53.4 s) | 2.02× | 2.05× | 4.29× |
| 20,000 | 91 (12.5 s) | 43 (30.2 s) | 40 (30.4 s) | 21 (99.4 s) | 2.10× | 2.29× | 4.40× |

#### Qwen3.8-27B, tuned

| Prompt | Aggregate tok/s, 1 req (TTFT) | Aggregate gain, 2 req | Aggregate gain, 4 req | Aggregate gain, 8 req | Aggregate tok/s, 8 req (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 79 (0.6 s) | 1.04× | 2.07× | 3.49× | 275 (1.2 s) |
| 2,000 | 78 (0.6 s) | 0.93× | 1.52× | 2.36× | 183 (2.6 s) |
| 5,000 | 62 (1.0 s) | 1.08× | 1.55× | 1.97× | 123 (4.1 s) |
| 10,000 | 54 (1.8 s) | 1.69× | 1.49× | 1.41× | 76 (8.0 s) |
| 20,000 | 48 (2.6 s) | 1.13× | 1.15× | 1.20× | 57 (17.2 s) |

Aggregate tok/s (TTFT) at 1 request:

| Prompt | Tuned | TP=2 MTP 3 | Mac | Tuned / TP=2 MTP 3 | Tuned / Mac |
|---|---:|---:|---:|---:|---:|
| 512 | 79 (0.6 s) | 121 (0.4 s) | 39 (1.0 s) | 0.65× | 2.01× |
| 2,000 | 78 (0.6 s) | 102 (0.6 s) | 49 (1.2 s) | 0.76× | 1.57× |
| 5,000 | 62 (1.0 s) | 68 (1.5 s) | 32 (3.5 s) | 0.91× | 1.94× |
| 10,000 | 54 (1.8 s) | 50 (2.8 s) | 24 (6.1 s) | 1.08× | 2.31× |
| 20,000 | 48 (2.6 s) | 34 (5.9 s) | 14 (12.9 s) | 1.42× | 3.46× |

Aggregate tok/s (TTFT) at 8 requests:

| Prompt | Tuned | TP=2 MTP 3 | Mac | Tuned / TP=2 MTP 3 | Tuned / Mac |
|---|---:|---:|---:|---:|---:|
| 512 | 275 (1.2 s) | 436 (1.4 s) | 150 (2.9 s) | 0.63× | 1.84× |
| 2,000 | 183 (2.6 s) | 221 (3.5 s) | 86 (8.3 s) | 0.83× | 2.14× |
| 5,000 | 123 (4.1 s) | 124 (7.1 s) | 44 (18.9 s) | 0.99× | 2.80× |
| 10,000 | 76 (8.0 s) | 72 (13.9 s) | 24 (38.1 s) | 1.06× | 3.19× |
| 20,000 | 57 (17.2 s) | 37 (27.2 s) | 14 (71.4 s) | 1.54× | 4.20× |

### Agent serving recipes

Each agent is one request. Answers were short (about 200 to 300 tokens), prompts were unique and the prefix cache was off in every measurement.

| Model | Use | Prompt | 4 agents: per-request decode tok/s / TTFT | 8 agents: per-request decode tok/s / TTFT | 8 agents: aggregate tok/s | KV pool | Peak °C |
|---|---|---|---|---|---|---|---|
| Qwen4-35B-A3B, PP=2 | agents, reasoning off | 5k | 69 / 1.2 s | 59 / 1.8 s | 289 | 210,100 | 67/60 |
| | | 10k | 62 / 1.9 s | 53 / 2.9 s | 232 | | |
| Muse 1.5, PP=2 + FP8 KV | agents, reasoning low | 5k | 47 / 3.1 s | 42 / 4.7 s | 190 | 879,465 | 74/67 |
| | | 10k | 45 / 4.9 s | 36 / 7.4 s | 137 | | |
| Qwen3.8-27B, TP=2 + MTP 3 | short prompts, reasoning off | 5k | 67 / 4.1 s | 41 / 7.1 s | 124 | 186,573 | 63/54 |
| | | 10k | 54 / 8.0 s | 31 / 13.9 s | 72 | | |
| Qwen3.8-27B, PP=2 + MTP 3, 41/23 layers | long prompts, reasoning off | 5k | 36 / 2.6 s | 35 / 4.1 s | 123 | 96,503 | 72/55 |
| | | 10k | 34 / 3.9 s | 28 / 8.0 s | 76 | | |

The Muse row was measured with FP8 KV. Since 1 January 2027 the Muse agents launcher defaults to the trained NVFP4/BF16 KV layout instead: pool 816,971 tokens, decode 10 to 13 % lower, and a mean of 76.7 against 75.5 at low (not significant). Use `-Fp8` for the configuration measured here, or `-Bf16` for the format with the highest score (77.8).

Peak °C is GPU0 / GPU1.

#### vLLM flags

Each block is what the server ran with for the measurement, minus host, port, model name and tool-call options. All four also set `--no-enable-prefix-caching`; leave that out for real agents. The containers also set `VLLM_FLASHINFER_WORKSPACE_BUFFER_SIZE=167772160`, and `VLLM_WSL2_ENABLE_PIN_MEMORY` to 0 for Qwen4 and Muse and 1 for Qwen3.8-27B.

**Qwen4-35B-A3B, PP=2** (vLLM 0.36.0rc1.dev845)

```
nvidia/Qwen4-35B-A3B-NVFP4 --trust-remote-code --quantization modelopt
--tensor-parallel-size 1 --pipeline-parallel-size 2
--max-model-len 131072 --max-num-seqs 8 --max-num-batched-tokens 4096
--gpu-memory-utilization 0.90 --kv-cache-memory-bytes 1200M --kv-cache-dtype fp8
--engram-config '{"cpu_offload":true,"disk_offload":false}'
--reasoning-parser qwen4 --language-model-only
```

**Muse Glimmer 1.5 30B, PP=2 + FP8 KV** (vLLM 0.36.0rc1.dev845)

```
Muse-Glimmer-1.5-30B-NVFP4 --quantization modelopt
--tensor-parallel-size 1 --pipeline-parallel-size 2
--max-model-len 262144 --max-num-seqs 16
--gpu-memory-utilization 0.90 --kv-cache-dtype fp8
--reasoning-parser muse_glimmer --limit-mm-per-prompt '{"image":0,"video":0}'
--default-chat-template-kwargs '{"reasoning_effort":"low"}'
```

**Qwen3.8-27B, TP=2 + MTP 3** (vLLM 0.34.0rc1.dev1014)

```
nvidia/Qwen3.8-27B-NVFP4-QAD --quantization modelopt
--tensor-parallel-size 2
--max-model-len 163840 --max-num-seqs 8
--gpu-memory-utilization 0.90 --kv-cache-memory-bytes 3300M --kv-cache-dtype fp8
--mamba-cache-dtype bfloat16 --mamba-ssm-cache-dtype bfloat16
--speculative-config '{"method":"mtp","num_speculative_tokens":3}'
--reasoning-parser qwen3
```

**Qwen3.8-27B, PP=2 + MTP 3, 41/23 layers** (vLLM 0.34.0rc1.dev1014, environment variable `VLLM_PP_LAYER_PARTITION=41,23`)

```
nvidia/Qwen3.8-27B-NVFP4-QAD --quantization modelopt
--tensor-parallel-size 1 --pipeline-parallel-size 2 --language-model-only
--max-model-len 65536 --max-num-seqs 8
--gpu-memory-utilization 0.90 --kv-cache-memory-bytes 2400M --kv-cache-dtype fp8
--mamba-cache-dtype bfloat16 --mamba-ssm-cache-dtype bfloat16
--speculative-config '{"method":"mtp","num_speculative_tokens":3}'
--reasoning-parser qwen3
```

### Findings

- **PP=2 is the change that helped.** With TP=2 the cards must exchange data at every layer; with PP=2 each works through its own layers. That is the likely reason they are busier: single-card power peaked at 281 W, against 183 W in the 28 December sweeps.
- **Qwen4 gains most.** At 8 requests it is 2.1 to 2.3 times faster than the same setup with TP=2 at 10k and 20k tokens, and 2.2 times faster than the Mac.
- **Muse gains almost as much.** At 8 requests it is 2.0 to 2.1 times faster than TP=2 without a drafter at 10k and 20k, and 1.6 to 4.4 times faster than the Mac over all sizes. At 512 tokens it is 8 % slower than TP=2.
- **Qwen3.8-27B gains only on long prompts.** At 8 requests PP=2 is slower than TP=2 with MTP up to 2k tokens, level at 5k and 10k, and 1.5 times faster at 20k. At 4 requests it already leads by 24 % at 10k. The first token comes sooner at every size with 8 requests.
- **PP=2 costs speed for one user on short prompts.** At 512 tokens and one request, Muse reaches 49 aggregate tok/s, against 67 with TP=2 and 196 with TP=2 and DFlash2. Qwen4 reaches 80, against 138 with TP=2 and MTP. At 20k tokens PP=2 is ahead for all three models. In short: TP=2 with speculative decoding for one user, PP=2 for several agents.
- **FP8 KV enlarges Muse's pool 1.8 times** (569,821 to 1,032,561 tokens with TP=2, 488,384 to 883,208 with PP=2). Alone it gave no clear speed gain. On quality, BF16 is ahead in both layouts: 40 of 960 questions are right only with BF16 and 27 only with FP8, under TP=2 and again under PP=2 (p = 0.14 each). Pooled, BF16 leads by 1.35 points (p = 0.034, a test added after seeing the data), which supports a direction, not a size. The KV layout Muse was trained with (NVFP4 on the global layers, BF16 on the sliding-window layers) also runs under PP=2, with an 816,971-token pool and decode 10 to 13 % below FP8 at 5k. It scored 76.7 at low on 1 January 2027 (`set-20270101-063736-acbaf9fc`), between PP=2 with FP8 (75.5) and with BF16 (77.8), with no significant difference to either (p = 0.39 and 0.61). The Muse agents launcher now defaults to this layout, with FP8 and BF16 as switches.
- **PP=2 showed no quality loss on Muse.** Muse at low was scored under PP=2 on 1 January 2027: mean 77.8 with BF16 KV (`set-20270101-030501-75713666`) and 75.5 with FP8 KV, the agent recipe (`set-20270101-000943-6ff0433b`). Against TP=2 (76.6 and 75.0) the layout shows no significant effect (p = 0.46 and 0.47).
- **Other settings gave nothing.** Larger batches and CUDA graph mode FULL did not raise Muse's throughput. 16 slots did not help at 4 or 8 requests. With PP=2, Muse did use them: 16 requests gave 238 aggregate tok/s at 5k and 167 at 10k, 28 to 39 % more than 8.
- **Heat:** GPU0 peaked at 74 °C, just under the 75 °C pause limit, with its fan at up to 60 %. The limit never paused a tuned sweep.

What this does not show:

- Prefix caching was off in every test. Real agents resend a long shared history, so caching should help them, but that was not measured.
- Qwen4 and Qwen3.8-27B were not scored with PP=2, so their accuracy in that layout is not confirmed.

## MoE serving study, 30-31 Dec 2026

### Method

Qwen3.8-Flash-Next and Mistral 5 Nano are mixture-of-experts models too large for the PC's two cards. Part of their experts stays in system RAM and is brought in, or computed on the CPU, while the model runs. This study asked how many simultaneous requests that setup can serve.

- **Protocol:** prompts of 5,000 and 10,000 tokens at 1, 4 and 8 requests, 512-token answer cap, 2 repeats, unique prompts. Other prompt sizes and 2 requests were not run. Reasoning was off for Flash-Next and low for Mistral.
- **Basalt 0.11** ran in split mode (layers divided between the cards) or peer mode (experts shared between the cards), with an 8 GB RAM reserve and int8 KV unless noted. Speculative decoding was on, with 7 draft tokens for Flash-Next and 3 for Mistral.
- **llama.cpp b13604** ran with part of the experts on the CPU, 8 slots, q8_0 KV and no speculative decoding.
- **Quants:** Flash-Next used the IQ3_S weights on both engines. Mistral used MXFP4 on Basalt and UD-Q4_K_XL on llama.cpp.
- **SSD:** Flash-Next does not fit in VRAM and RAM together. In split mode, 7.5 to 7.6 GiB of its 46.8 GiB of experts were read from the SSD; in peer mode, 11.9 GiB.

### Qwen3.8-Flash-Next

| Configuration | Prompt | Aggregate tok/s, 1 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 4 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 4 req | TTFT, 8 req |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Basalt split, 8 slots (reference) | 5k | 21 | 33 | 34 | 63 | 38 | 24 | 6.1 s | 18.7 s | 36.7 s |
| Basalt split, 8 slots (reference) | 10k | 21 | 29 | 31 | 101 | 40 | 24 | 6.7 s | 22.3 s | 41.8 s |
| Basalt split, 4 slots | 5k | 20 | 34 | 35 | 66 | 40 | 33 | 6.6 s | 17.3 s | 24.3 s |
| Basalt split, 4 slots | 10k | 26 | 30 | 33 | 95 | 40 | 46 | 5.5 s | 22.0 s | 29.5 s |
| Basalt peer, 8 slots | 5k | 16 | 26 | 28 | 55 | 22 | 13 | 8.8 s | 20.5 s | 37.8 s |
| Basalt peer, 8 slots | 10k | 12 | 17 | 18 | 89 | 60 | 51 | 14.5 s | 26.3 s | 48.8 s |
| Basalt split, 8 slots, FP16 KV | 5k | 21 | 31 | 33 | 63 | 32 | 24 | 5.9 s | 19.4 s | 38.2 s |
| Basalt split, 8 slots, FP16 KV | 10k | 22 | 26 | 29 | 99 | 33 | 20 | 6.5 s | 24.0 s | 44.5 s |
| Basalt split, 8 slots, 6.5 GB RAM reserve | 5k | 22 | 31 | 34 | 66 | 42 | 23 | 6.1 s | 19.8 s | 37.0 s |
| Basalt split, 8 slots, 6.5 GB RAM reserve | 10k | 26 | 30 | 32 | 111 | 44 | 24 | 5.5 s | 21.3 s | 41.0 s |
| Basalt split, 8 slots, `--adapt-every 1` | 5k | 19 | 32 | 33 | 60 | 39 | 25 | 6.2 s | 19.5 s | 37.6 s |
| Basalt split, 8 slots, `--adapt-every 1` | 10k | 23 | 28 | 30 | 93 | 39 | 24 | 6.9 s | 22.4 s | 43.0 s |
| Basalt split, 8 slots, `--prefill-cpu-share 0.3` | 5k | 22 | 32 | 35 | 68 | 40 | 21 | 6.0 s | 19.4 s | 36.7 s |
| Basalt split, 8 slots, `--prefill-cpu-share 0.3` | 10k | 23 | 28 | 32 | 100 | 43 | 24 | 6.4 s | 22.8 s | 42.2 s |
| llama.cpp, ub 2048 | 5k | 6.4 | 7.9 | 8.0 | 13 | 4.6 | 2.2 | 15.2 s | 56.1 s | 93.7 s |
| llama.cpp, ub 2048 | 10k | 4.5 | 5.0 | 5.2 | 13 | 3.6 | 1.7 | 25.6 s | 99.0 s | 162.2 s |
| Mac M5 Ultra, oMLX, oQ3e (24 Dec) | 5k | 56 | 72 | 71 | 109 | 39 | 21 | 1.8 s | 4.9 s | 9.0 s |
| Mac M5 Ultra, oMLX, oQ3e (24 Dec) | 10k | 42 | 48 | 45 | 109 | 35 | 23 | 2.9 s | 8.9 s | 16.9 s |

The Mac row is the 24 December sweep with the oQ3e quant, reasoning off, for reference.

llama.cpp with ub 512 is left out: it was stopped early when the PC ran low on memory. Its finished single-request cells were slower than with ub 2048.

### Mistral 5 Nano

| Configuration | Prompt | Aggregate tok/s, 1 req | Aggregate tok/s, 4 req | Aggregate tok/s, 8 req | Per-request decode tok/s, 1 req | Per-request decode tok/s, 4 req | Per-request decode tok/s, 8 req | TTFT, 1 req | TTFT, 4 req | TTFT, 8 req |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Basalt peer, 8 slots, int8 KV (reference) | 5k | 36 | 43 | 44 | 89 | 30 | 21 | 7.1 s | 29.7 s | 61.4 s |
| Basalt peer, 8 slots, int8 KV (reference) | 10k | 36 | 39 | 40 | 90 | 29 | 19 | 7.6 s | 32.4 s | 67.4 s |
| Basalt peer, 4 slots, int8 KV | 5k | 38 | 45 | 25 | 91 | 32 | 4.9 | 6.9 s | 28.1 s | 35.5 s |
| Basalt peer, 4 slots, int8 KV | 10k | 35 | 42 | 23 | 90 | 32 | 4.6 | 7.7 s | 29.8 s | 45.4 s |
| Basalt peer, 8 slots, FP8 KV | 5k | 38 | 44 | 44 | 92 | 33 | 20 | 7.1 s | 29.1 s | 61.7 s |
| Basalt peer, 8 slots, FP8 KV | 10k | 35 | 39 | 40 | 92 | 32 | 19 | 8.1 s | 32.7 s | 65.6 s |
| Basalt tensor (failed to start) | 5k | not run | not run | not run | not run | not run | not run | not run | not run | not run |
| Basalt tensor (failed to start) | 10k | not run | not run | not run | not run | not run | not run | not run | not run | not run |
| llama.cpp, ub 2048 | 5k | 18 | 25 | 27 | 24 | 9.5 | 5.1 | 6.4 s | 29.4 s | 52.6 s |
| llama.cpp, ub 2048 | 10k | 15 | 19 | 20 | 24 | 8.3 | 4.3 | 12.2 s | 47.5 s | 79.4 s |
| llama.cpp, ub 512 | 5k | 16 | 19 | 21 | 25 | 9.3 | 4.6 | 12.3 s | 52.3 s | 81.9 s |
| llama.cpp, ub 512 | 10k | 11 | 13 | 13 | 25 | 7.4 | 3.6 | 25.4 s | 86.7 s | 141.8 s |

Tensor mode did not load: Basalt could not pin the full expert store in RAM above the reserve. There is no Mac sweep for this model.

### Findings

- **Basalt is well ahead of llama.cpp.** With 8 slots its aggregate throughput is 1.6 to 2.4 times that of llama.cpp (ub 2048) for Mistral, and 3.3 to 5.9 times for Flash-Next in split mode. For Mistral the real gap may be larger: nearly all llama.cpp answers ran to the 512-token cap, while Basalt's averaged about 450 tokens, and longer answers raise aggregate throughput.
- **More requests barely raise the aggregate.** Mistral goes from 35 to 38 aggregate tok/s with one request to 39 to 45 with 4 or 8. Flash-Next in split mode goes from 19 to 26 to a ceiling of 26 to 35. The KV type and the other settings tested did not move that ceiling.
- **The likely cause is the PCIe link.** All requests share one stream of experts from RAM to the GPUs, at roughly 12 GB/s on this PCIe 3.0 board. That rate is an estimate; this study did not measure it.
- **4 slots suit up to 4 requests.** Flash-Next with 4 slots gives the same aggregate at 8 requests as with 8 slots, and the first token comes sooner (24 to 30 s against 37 to 42 s). Mistral with 4 slots is level at 4 requests but collapses at 8: 23 to 25 aggregate tok/s and about 5 per-request decode tok/s, with requests queueing.
- **One request streams fast after a wait.** Mistral has a per-request decode rate of about 90 tok/s after 7 to 8 s. Flash-Next in split mode takes 5 to 7 s, then reaches a per-request decode rate of 60 to 68 tok/s at 5k and 93 to 111 at 10k. Its first 5k repeat was always about half as fast as the second (39 to 45 against 81 to 92), so the 5k average is held down by a slow first run.
- **Peer mode is worse for Flash-Next.** Aggregate throughput was 17 to 43 % lower than in split mode, with more experts on the SSD.
- **The Mac is about 1.5 to 2.6 times faster on Flash-Next** in aggregate tok/s than Basalt in split mode with 8 slots.

**Recommendation:** on this PC, treat these two models as single-user models. Use Basalt with 4 slots, int8 KV and an 8 GB RAM reserve, in peer mode for Mistral and split mode for Flash-Next, and keep Mistral to 4 requests at most. No setting tested lifted the ceiling; more VRAM, so that fewer experts have to be streamed, is the likely fix.

### Run files

| Model | Configuration | Run file (`results/runs/`) |
|---|---|---|
| Flash-Next | Basalt split, 8 slots | `20261230-045455_rtx-5070-ti_529cdaab8c` |
| Flash-Next | Basalt split, 4 slots | `20261230-051630_rtx-5070-ti_3637ecce84` |
| Flash-Next | Basalt peer, 8 slots | `20261230-050434_rtx-5070-ti_95ff60671d` |
| Flash-Next | Basalt split, 8 slots, FP16 KV | `20261230-052558_rtx-5070-ti_32f2167bcb` |
| Flash-Next | Basalt split, 8 slots, 6.5 GB RAM reserve | `20261230-053522_rtx-5070-ti_44d4f23790` |
| Flash-Next | Basalt split, 8 slots, `--adapt-every 1` | `20261230-054418_rtx-5070-ti_97fde7ed13` |
| Flash-Next | Basalt split, 8 slots, `--prefill-cpu-share 0.3` | `20261230-055329_rtx-5070-ti_d9f80f9881` |
| Flash-Next | llama.cpp, ub 2048 | `20261231-043126_rtx-5070-ti_d1efb61139` |
| Flash-Next | Mac M5 Ultra, oMLX, oQ3e (24 Dec) | `20261224-135450_apple-m5-ultra_d603bbc2d6` |
| Mistral 5 Nano | Basalt peer, 8 slots, int8 KV | `20261231-052154_rtx-5070-ti_f14d7066af` |
| Mistral 5 Nano | Basalt peer, 4 slots, int8 KV | `20261231-053517_rtx-5070-ti_51d0193241` |
| Mistral 5 Nano | Basalt peer, 8 slots, FP8 KV | `20261231-055300_rtx-5070-ti_7b912509b3` |
| Mistral 5 Nano | llama.cpp, ub 2048 | `20261231-061004_rtx-5070-ti_3e1cd54397` |
| Mistral 5 Nano | llama.cpp, ub 512 | `20261231-063631_rtx-5070-ti_613f871aba` |
