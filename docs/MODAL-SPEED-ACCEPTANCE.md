# Modal speed acceptance — 28 November 2026

Canvas Studio 1.24 passed real image and reference-video requests through its
normal app worker and local agent interface. The remote functions use a private
model-only Volume and retain one loaded pipeline during a 30-second idle target.
There is no warm minimum. All four functions subsequently reported zero
containers, running inputs and backlog.

## Measured results

| Request | 1.23 cold-download baseline | 1.24 app wait | Change |
| --- | ---: | ---: | ---: |
| Qwen Image 2512, cached files / cold pipeline | 240.4 s | 164.33 s | 31.6% less waiting |
| Wan 2.2 I2V A14B, cached files / cold pipeline | 651.2 s | 237.47 s | 63.5% less waiting |
| Wan, immediate next request / loaded pipeline | 651.2 s | 168.07 s | 74.2% less waiting against the baseline |

The immediate second video was also 29.2% faster than the cached-files video.
Its model-loading time was **0.000 seconds**, compared with **70.910 seconds**
for that preceding cold pipeline. These are individual observations, not a
throughput guarantee. Queue placement, hardware availability and provider worker
reclamation vary. App wait includes request startup/preparation, generation and
delivery readiness; it excludes the preceding one-time cache fill.

The initial CPU-only cache fills took 235.246 seconds for Qwen and 213.675 seconds
for Wan. New or evicted models still incur this work. An earlier CPU preparation
attempt exposed Modal's alternate Volume mount path; the resolved-path fix and
regression test were applied before successful fills. That failed preparation
allocated no GPU. Do not interpret cached timings as first-ever-use latency.

## Same quality settings and verified outputs

- **Image:** NVIDIA A100-SXM4-80GB, 768 × 1024, BF16, 40 steps, guidance 4,
  seed 20261128. Model revision `25468b98e3276ca6700de15c6628e51b7de54a26`.
  Pipeline 67.03 s; model load 39.324 s; CPU cache hit 3.921 s.
- **Video:** NVIDIA H100 80GB HBM3, 448 × 832, 33 frames at 8 fps (4.125 s),
  BF16, 28 steps, guidance 3.5, seed 20261128, original reference unchanged.
  Revision `596658fd9ca6b7b71d5057529bbf319ecbc61d74`.
  Pipeline 137.28 s; model load 70.910 s; CPU cache hit 5.000 s.
- **Loaded-pipeline video:** same video settings/reference, seed 20261129.
  Pipeline 136.69 s; model load 0 s; CPU cache hit 16.159 s. The CPU worker
  still starts per request; disk-cache reuse and GPU pipeline reuse are separate.

The image and first video are byte-identical to the respective 1.23 baseline
outputs. No steps, dimensions or frame counts were reduced. The changed-seed
video has a different hash, demonstrating fresh generation rather than replay.
Both videos decoded all 33 frames, with 33 distinct frame hashes. First, middle
and final frames were visually inspected. Results passed image/design and
video/timeline import, portable save and native reopening.

| Output | SHA-256 |
| --- | --- |
| Image | `312ae458980748ee631e7fc49a27d129a8c4726e569560dfa6a3197d0e72964b` |
| Cached-files video | `1be608fc528c5ae6a78f6ad6a88ceb3e1829b26ce7d9581958c75b005dbb57c4` |
| Loaded-pipeline video | `d19b06216cef3f4d0544c53d1fe01a2dacaed4cac67149d0ed28c9d5135a28a1` |

## Credits, storage and scope

After these tests, the owner dashboard reported available compute credits and
zero out-of-pocket charges. The US$0 spend limit and US$25 usage limit remained
unchanged. Billing counters update asynchronously; the observed credit movement
is not an itemised price for these three calls. Private balance screenshots and
financial records are not published here.

The two cached models total 183,907,126,018 weight bytes (about 171.28 GiB), below
the application 256 GiB cap and the account's verified included 1 TiB Volume
allowance. The cache excludes prompts, references, outputs and credentials.
Short GPU idle time and CPU preparation consume compute credits; storage above
the provider's included allowance would be separately billable. Monthly review,
account limits and local allowance checks still apply. See
[performance and cost boundaries](MODAL-PERFORMANCE.md) and
[Modal pricing](https://modal.com/pricing).

Local validation passed **108 Rust, 36 existing generation, 20 Modal transport
and 10 cache checks**. Native navigation, browser editing, output delivery and
portable reopening also passed. Fake-SDK integration checks remain distinct from
the three real GPU measurements above. Live generation covers these two Hugging
Face recipes; it does not validate every model, Civitai checkpoint, adapter or
optional output classifier. See the [historical baseline](MODAL-GPU-ACCEPTANCE.md).
