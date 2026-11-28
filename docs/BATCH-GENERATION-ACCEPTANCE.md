# Live batch generation acceptance — 28 November 2026

Canvas Studio 1.25 completed two serial batches through the real app worker and its existing agent interface: two reference images, then two reference-video clips. A fictional adult fashion portrait was reused as the input. Each queue used one pinned model, the same reference/seed/settings and two distinct shot directions. No new manual submission was needed between shots.

## Measured calls

| Shot | GPU | App wait | Model loading | Loaded pipeline reused |
| --- | --- | ---: | ---: | --- |
| Image 1 | NVIDIA L40S | 146.38 s | 11.748 s | No |
| Image 2 | NVIDIA L40S | 17.35 s | 0.000 s | Yes |
| Video 1 | NVIDIA A100-SXM4-80GB | 277.17 s | 61.966 s | No |
| Video 2 | NVIDIA A100-SXM4-80GB | 209.07 s | 0.000 s | Yes |

App wait covers job creation through the local verified result. The first image includes its initial CPU cache fill: 15,980,131,745 weight bytes prepared in 93.975 seconds. Other requests hit the existing cache. Zero loading on both second shots confirms loaded-model reuse. These are individual observations with different shot prompts, not a controlled throughput benchmark or a promise of identical latency. Model queues and hardware vary.

## Recipes and output checks

- **Images:** FLUX.2 Klein 4B, revision `e7b7dc27f91deacad38e78976d1f2b499d76a294`, 768 × 1024, BF16, four steps, guidance 1, seed 20261128.
- **Clips:** Wan 2.2 I2V A14B, revision `596658fd9ca6b7b71d5057529bbf319ecbc61d74`, 448 × 832, BF16, 28 steps, guidance 3.5, seed 20261128, 33 frames at 8 fps (4.125 seconds each).

All four receipts accounted for the same reference identity. All outputs passed SHA-256 delivery checks; the two prompts in each pair produced different outputs. Both clips decoded all 33 frames with 33 distinct frame hashes. Image pairs and first/middle/final video frames were visually inspected for coherent appearance and motion. Both image imports and both video/timeline imports passed, followed by portable save and native reopening. Visual resemblance remains model-dependent; these checks do not establish an identity guarantee or exact adherence to every requested movement.

| Output | SHA-256 |
| --- | --- |
| batch-image-1.png | `528399a1a19b72e27fc2d7db64d0c62750b997bbbc9e299fdf21db664359dbfb` |
| batch-image-2.png | `3ed80e4c3afca25abfa5ec49cce47f1bf8b0f9030050d83b3bc88d2b3685cc9f` |
| batch-video-1.mp4 | `b009ebaa847f7a3226c2bd671def85d1ddd740f500680aeb843f2b4687e24faa` |
| batch-video-2.mp4 | `2de3ac4be0f4d220fd42de7479d8513578e40339e3461e4aab65640151355418` |

## Credit and recovery controls

The live batches used existing owner-reviewed free credits. The account spend and usage limits were unchanged; the post-run dashboard reported zero out-of-pocket charges and remaining credits. Billing counters update asynchronously, so no itemised cost is inferred from the balance movement. Private balance observations and media are kept locally. The model cache remains capped at 256 GiB; the added Klein weights bring the three accepted cached models to approximately 186.16 GiB, within the verified included storage allowance. All workers were checked for scale-to-zero after the run. [Provider budget controls](https://modal.com/docs/guide/budgets), [pricing](https://modal.com/pricing).

The separate isolated app/UI/MCP test covers whole-list validation before any submission, shared references and fixed/varying seeds, pause/restart/resume without duplicate calls, a series allowance stopping before the next call, delivery failure recovery, current-shot cancellation, missing-history refusal and document scope. Unfinished series protect their task history. Missing files never cause silent replacement generation; Stop still works when history is missing. Offline fixtures make no cloud/model-quality claim.

Validation includes 108 Rust, 36 existing generation, 22 Modal transport and 10 model-cache checks, native desktop navigation/form review and browser/worker integration. The real calls exercised the batch core at `10db690`; the final history/cancellation and UI refinements were separately exercised against the real app with isolated SDK fixtures. Full final-source [Linux checks](https://github.com/krytenk/canvas-studio/actions/runs/46203042114) cover the complete build and existing design, research, campaign, media, motion, mockup and generation workflows.

Live scope is these two Hugging Face recipes with one reference. Other models, adapters, multi-reference recipes and optional output checks require their own acceptance. [Usage and limitations](BATCH-GENERATION.md).
