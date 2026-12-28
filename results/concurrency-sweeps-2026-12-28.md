# Concurrency sweeps: 2x RTX 5070 Ti (vLLM) against Mac Studio M5 Ultra 96 GB (oMLX)

## Protocol

Prompts of 512, 2,000, 5,000, 10,000 and 20,000 tokens were sent as 1, 2, 4 and 8 simultaneous requests, each with a unique prompt. The prefix cache was off, answers were capped at 512 tokens, temperature was 0, warm-up was on, and every cell ran twice. No cell failed or was refused.

- **Out tok/s** is the total output tokens per second of wall time over all requests in the cell, prompt reading included, averaged over the 2 repeats.
- **2, 4 and 8 req** columns give that throughput divided by the 1-request figure. **TTFT** is the time to first token, averaged over the 2 repeats.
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

| Model | PC variant | PC / Mac at 1 req, range | PC / Mac at 8 req, range | Where the Mac leads |
|---|---|---:|---:|---|
| Qwen4-35B-A3B | no MTP | 0.57–0.71× | 0.91–1.05× | Every size at 1, 2 and 4 requests; within about 10 % either way at 8 |
| Qwen4-35B-A3B | MTP 2 | 0.85–1.25× | 0.96–1.04× | 20k at 1 request (by 15 %), 10k at 2 requests (by 11 %); otherwise level or behind |
| Qwen3.8-27B | no MTP | 1.18–1.96× | 2.15–2.97× | Nowhere |
| Qwen3.8-27B | MTP 3 | 2.07–3.07× | 2.59–3.02× | Nowhere |
| Muse Glimmer 1.5 30B | no drafter | 1.33–1.71× | 1.74–2.18× | Nowhere |
| Muse Glimmer 1.5 30B | DFlash2 | 1.71–4.06× | 1.92–2.34× | Nowhere |

A ratio above 1 means the PC is faster. Each range covers the five prompt sizes.

## Qwen4-35B-A3B

**PC, no MTP**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 72 (0.3 s) | 1.44× | 2.82× | 4.48× | 322 (1.3 s) |
| 2,000 | 66 (0.7 s) | 1.61× | 2.38× | 3.46× | 227 (2.3 s) |
| 5,000 | 55 (1.2 s) | 1.50× | 2.34× | 2.86× | 156 (4.2 s) |
| 10,000 | 44 (2.2 s) | 1.60× | 1.99× | 2.50× | 110 (7.2 s) |
| 20,000 | 37 (3.1 s) | 1.21× | 1.43× | 1.57× | 59 (13.0 s) |

**PC, MTP 2**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 138 (0.3 s) | 1.31× | 1.84× | 2.35× | 324 (1.1 s) |
| 2,000 | 121 (0.6 s) | 1.18× | 1.88× | 1.98× | 239 (2.3 s) |
| 5,000 | 86 (1.1 s) | 1.52× | 1.75× | 1.86× | 160 (3.9 s) |
| 10,000 | 80 (1.5 s) | 1.11× | 1.38× | 1.37× | 109 (7.2 s) |
| 20,000 | 47 (3.0 s) | 1.30× | 1.31× | 1.35× | 63 (14.2 s) |

**Mac, native MTP**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 111 (0.9 s) | 1.26× | 2.19× | 2.83× | 313 (0.9 s) |
| 2,000 | 110 (0.7 s) | 1.30× | 1.78× | 2.28× | 250 (1.9 s) |
| 5,000 | 77 (1.3 s) | 1.68× | 1.87× | 1.99× | 153 (3.8 s) |
| 10,000 | 78 (1.4 s) | 1.28× | 1.43× | 1.35× | 105 (6.9 s) |
| 20,000 | 55 (2.1 s) | 1.13× | 1.15× | 1.10× | 61 (12.9 s) |

**PC / Mac**

| Prompt | no MTP, 1 req | no MTP, 8 req | MTP 2, 1 req | MTP 2, 8 req |
|---|---:|---:|---:|---:|
| 512 | 0.65× | 1.03× | 1.25× | 1.03× |
| 2,000 | 0.60× | 0.91× | 1.10× | 0.96× |
| 5,000 | 0.71× | 1.02× | 1.12× | 1.04× |
| 10,000 | 0.57× | 1.05× | 1.03× | 1.04× |
| 20,000 | 0.68× | 0.96× | 0.85× | 1.04× |

- With MTP on both systems, this is close to a tie. The PC averages 3 to 25 % more with one request up to 10k tokens and 15 % less at 20k. At 8 requests the two are within 5 %.
- The PC's single-request lead is not solid. The Mac's two repeats were 42 and 180 tok/s at 512 tokens, and 55 and 99 at 5k. Comparing the better repeat of each system, the PC leads only at 2k.
- Without MTP the PC reaches only 57 to 71 % of the Mac with one request, but draws level at 8.
- On the PC, MTP adds 26 to 92 % with one request and at most 8 % with 8.

## Qwen3.8-27B

**PC, no MTP**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 63 (0.3 s) | 1.72× | 3.09× | 5.15× | 322 (1.4 s) |
| 2,000 | 58 (0.6 s) | 1.57× | 2.34× | 3.41× | 198 (3.3 s) |
| 5,000 | 47 (1.4 s) | 1.38× | 1.98× | 2.40× | 113 (6.7 s) |
| 10,000 | 41 (2.7 s) | 1.25× | 1.53× | 1.75× | 71 (13.2 s) |
| 20,000 | 27 (5.6 s) | 1.19× | 1.23× | 1.39× | 37 (25.7 s) |

**PC, MTP 3**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 121 (0.4 s) | 1.49× | 2.58× | 3.61× | 436 (1.4 s) |
| 2,000 | 102 (0.6 s) | 1.30× | 1.66× | 2.17× | 221 (3.5 s) |
| 5,000 | 68 (1.5 s) | 1.19× | 1.57× | 1.82× | 124 (7.1 s) |
| 10,000 | 50 (2.8 s) | 1.16× | 1.29× | 1.43× | 72 (13.9 s) |
| 20,000 | 34 (5.9 s) | 1.01× | 1.01× | 1.10× | 37 (27.2 s) |

**Mac, native MTP**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 39 (1.0 s) | 1.67× | 2.82× | 3.82× | 150 (2.9 s) |
| 2,000 | 49 (1.2 s) | 0.92× | 1.57× | 1.73× | 86 (8.3 s) |
| 5,000 | 32 (3.5 s) | 0.98× | 0.78× | 1.37× | 44 (18.9 s) |
| 10,000 | 24 (6.1 s) | 0.85× | 1.00× | 1.02× | 24 (38.1 s) |
| 20,000 | 14 (12.9 s) | 0.95× | 0.99× | 0.98× | 14 (71.4 s) |

**PC / Mac**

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

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 67 (0.4 s) | 1.65× | 3.09× | 4.81× | 322 (2.5 s) |
| 2,000 | 56 (0.8 s) | 1.50× | 2.42× | 3.30× | 185 (5.6 s) |
| 5,000 | 46 (1.9 s) | 1.49× | 2.13× | 2.59× | 118 (9.9 s) |
| 10,000 | 37 (3.3 s) | 1.30× | 1.64× | 1.85× | 68 (16.7 s) |
| 20,000 | 28 (6.4 s) | 1.22× | 1.38× | 1.57× | 43 (30.2 s) |

**PC, DFlash2**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 196 (0.3 s) | 1.38× | 1.80× | 2.21× | 433 (2.3 s) |
| 2,000 | 105 (1.0 s) | 1.34× | 1.64× | 1.86× | 196 (5.1 s) |
| 5,000 | 66 (1.8 s) | 1.34× | 1.62× | 1.70× | 113 (9.0 s) |
| 10,000 | 47 (3.3 s) | 1.24× | 1.35× | 1.44× | 67 (15.9 s) |
| 20,000 | 28 (6.7 s) | 1.30× | 1.38× | 1.44× | 40 (30.4 s) |

**Mac, no drafter**

| Prompt | 1 req: out tok/s (TTFT) | 2 req | 4 req | 8 req | 8 req: out tok/s (TTFT) |
|---|---:|---:|---:|---:|---:|
| 512 | 48 (0.5 s) | 1.53× | 2.43× | 3.83× | 185 (2.6 s) |
| 2,000 | 42 (1.1 s) | 1.33× | 1.79× | 2.31× | 98 (11.7 s) |
| 5,000 | 33 (2.8 s) | 1.16× | 1.39× | 1.62× | 54 (31.7 s) |
| 10,000 | 24 (5.5 s) | 1.13× | 1.22× | 1.35× | 32 (53.4 s) |
| 20,000 | 16 (11.4 s) | 1.06× | 1.12× | 1.28× | 21 (99.4 s) |

**PC / Mac**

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

## PC cooling during the sweeps

| Sweep | Peak °C (GPU0 / GPU1) | GPU0 fan mean / max | GPU1 fan mean / max | GPU0 power mean / max | GPU1 power mean / max |
|---|---:|---:|---:|---:|---:|
| Qwen4, no MTP | 58 / 52 | 22 / 32 % | 14 / 33 % | 104 / 149 W | 81 / 133 W |
| Qwen4, MTP 2 (small pool, superseded) | 63 / 53 | 26 / 32 % | 0 / 0 % | 117 / 153 W | 84 / 112 W |
| Qwen4, MTP 2 | 61 / 52 | 24 / 32 % | 0 / 0 % | 109 / 142 W | 78 / 100 W |
| Qwen3.8-27B, no MTP | 62 / 54 | 28 / 32 % | 28 / 32 % | 129 / 173 W | 125 / 172 W |
| Qwen3.8-27B, MTP 3 | 63 / 54 | 28 / 32 % | 27 / 31 % | 122 / 165 W | 117 / 166 W |
| Muse, DFlash2 | 64 / 56 | 28 / 32 % | 28 / 31 % | 128 / 171 W | 125 / 170 W |
| Muse, no drafter | 63 / 55 | 30 / 33 % | 29 / 33 % | 133 / 183 W | 130 / 182 W |

Neither card passed 64 °C. GPU1 reported 0 % fan speed throughout both Qwen4 MTP sweeps.
