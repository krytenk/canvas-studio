# Modal GPU acceptance - 28 November 2026

Canvas Studio 1.23.0 completed real image and reference-video inference through
its live editor MCP, Rust job manager, Python worker and private deployed Modal
functions. No fake SDK or random test weights were used for these two outputs.
The user authorised free-credit consumption only; credit controls were reviewed
privately before deployment and after testing. Credentials, billing details,
personal account identifiers and generated media are excluded from this report.

## Measured results

| Check | Qwen Image 2512 | Wan 2.2 I2V A14B |
| --- | --- | --- |
| Actual GPU from receipt | NVIDIA A100-SXM4-80GB | NVIDIA H100 80GB HBM3 |
| Output | 768 × 1024 PNG | 448 × 832 H.264 MP4 |
| Sampling | 40 steps, BF16, guidance 4 | 28 steps, BF16, guidance 3.5 |
| Seed | 20261128 | 20261128 |
| Pipeline execution, after loading | 56.8 seconds | 112.42 seconds |
| Approximate app wait, including startup/download/loading | 240.4 seconds | 651.2 seconds |
| Uploaded reference | None | Generated fictional adult-fashion image |
| Frames and playback | Static image | 33 unique decoded frames, 8 fps, 4.125 seconds |
| Verified output hash, design/timeline import, portable native reopen | Passed | Passed |

App-wait timings are measured from queue creation to observed completion, with
approximately five-second polling resolution. They are single-run observations,
not warm latency benchmarks. The video timing covers the completed replacement
call; it excludes the earlier cancelled attempt. Pipeline execution includes
prompt encoding, denoising and decoding, and excludes loading the weights.

The image uses `Qwen/Qwen-Image-2512` at
`25468b98e3276ca6700de15c6628e51b7de54a26`.
The video uses `Wan-AI/Wan2.2-I2V-A14B-Diffusers` at
`596658fd9ca6b7b71d5057529bbf319ecbc61d74`.

Output SHA-256:

- PNG: `312ae458980748ee631e7fc49a27d129a8c4726e569560dfa6a3197d0e72964b`
- MP4: `1be608fc528c5ae6a78f6ad6a88ceb3e1829b26ce7d9581958c75b005dbb57c4`

The app normalised the uploaded reference and checked the ordered reference hash
and set fingerprint against the remote receipt. Every MP4 frame decoded without
errors; all 33 frames were distinct. A first/middle/last-frame visual review found
the subject, emerald dress and atrium recognisable, with head movement, a smile
and a camera push. These checks establish a working short reference-video path;
they are not a face-identity guarantee or an exhaustive model-quality evaluation.
The PNG was visually inspected and checked for dimensions and nonconstant pixels.

## Fixes verified by the deployment and runs

1. Moved image environment configuration before `add_local_file`; Modal rejects
   build layers after runtime source mounts. The successfully built dependency
   image was reused for the corrected deployment.
2. Set temporary disk to Modal's accepted 512 GiB minimum. Original Wan weights
   total approximately 118 GiB; the recipe's 130 GiB download allowance passes
   the local provider-metadata preflight before reserving GPU credits.
3. Added A100 80 GB → H100 GPU fallback. The original video call encountered an
   A100 capacity queue. It began downloading shortly before cancellation reached
   it, so that attempt may consume credits. Canvas Studio confirmed remote
   termination and persisted the cancelled state before a replacement was
   submitted. The replacement ran on H100 and completed successfully.
   [Modal GPU fallbacks](https://modal.com/docs/guide/gpu#gpu-fallbacks).

No persistent Modal Volumes, minimum warm containers, scheduled inference or
public web endpoints were created. At the end of testing, all three deployed
functions reported zero backlog, zero running inputs and zero containers.
The local credit ledger retains conservative reservations for completed and
cancelled jobs; those reservations are not an actual invoice measurement.

## Automated and desktop/browser checks

108 Rust engine tests, 36 existing generation tests and 14 Modal transport tests
passed. The browser/worker fixture independently checks delivery, image and
reference-video import, exactly-once submission and native portable reopening.
Native creation/video navigation was checked at 1280 × 900 and 1024 × 680.
The existing editor and agent regressions passed. The fixture uses an explicitly
fake SDK and makes no live-GPU claim; the measurements above come from the
separate real Modal calls.

[Full Linux checks for code revision 37eff38](https://github.com/krytenk/canvas-studio/actions/runs/46181520241)
passed, including native/browser editing, publishing profile, Research, MCP,
campaigns, Film, HyperFrames, Three.js and generation checks.

## Practical limits

Both tests used public, ungated Hugging Face pipelines with model defaults.
Civitai checkpoint execution, gated repositories, text-to-video and multi-reference
conditioning were not exercised by these two cloud runs. Their recipe and
provider requirements remain in the [setup guide](MODAL-GENERATION.md).
Publisher safeguards remain intact; this fashion test does not establish an
unrestricted-content service.

In the measured 1.23.0 implementation, single-use containers redownload model weights for every cold job.
Wan's original weights make that delay substantial. Cached/quantised recipes or
an explicitly budgeted reusable-worker design would be a separate performance
improvement. The publishing profile remains the explicit choice for public hosting.

The subsequent [1.24 cache design](MODAL-PERFORMANCE.md) changes this loading path.
