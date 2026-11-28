# Personal generation with Modal

Modal supplies the GPU. Hugging Face and Civitai supply compatible model weights;
their paid generation services are not used. Canvas Studio's normal workflow is
still **choose a model, write a prompt, add photos where supported, Generate**.
The existing worker delivers the result and Use opens the design or video editor.

Use [Create a series](BATCH-GENERATION.md) for sequential image/video batches with shared references and a separate local series allowance.

See [model caching and performance](MODAL-PERFORMANCE.md) for the CPU preparation,
256 GiB private weights cache and short loaded-model reuse window.

## One-time owner setup

1. Review Modal's **Usage & billing → Usage limit**. For credit-only use, set the
   **spend limit to US$0** and a usage cap below verified available credits.
   Confirm that your plan includes enough free Volume storage for the 256 GiB
   cache (current Starter pricing includes 1 TiB). These are different controls: usage counts before credits, spend is out of
   pocket. Keep a buffer. [Modal budgets](https://modal.com/docs/guide/budgets).
2. Run `python3 scripts/setup_generation.py`. It installs the official pinned
   Modal client alongside the existing tools, without downloading model weights.
3. Connect the SDK from the computer running the Canvas Studio engine:
   `~/.local/share/canvas-studio/generation-tools/bin/python -m modal token new --profile canvas-studio --activate --expires-in 30d`.
   Review and authorise the browser request yourself. The SDK stores its token
   locally; never paste it into a design, GitHub or chat. Renew when it expires.
4. Deploy after reviewing the source and credit controls. Example **only when
   US$30 credits are actually available**:

   ```bash
   python3 scripts/setup_modal.py --deploy --credits-only-reviewed --free-storage-reviewed \
     --credit-balance 30 --allowance 20 --enable-personal
   ```

   Deployment builds the container using credits, but does not invoke a GPU
   function. The helper configures this month's local allowance and an owner-only
   personal profile preference. Save work and reopen desktop/browser launches.
   An explicit `CANVAS_STUDIO_PROFILE=publishing` still disables generation.

Review credits and limits again each month. A stale review month blocks new Modal
jobs. The personal preference is outside the repository; fresh installations
retain publishing defaults. One deployment is shared by desktop and browser.

## Model access and content profiles

Public, ungated pipelines need no Hugging Face token. For authenticated downloads,
create a **private Modal Secret** directly in Modal containing `HF_TOKEN` and/or
`CIVITAI_API_KEY`, using download/read permissions appropriate to the model. Do
not expose the values to an agent. Pass its **name**, not its contents:

```bash
python3 scripts/setup_modal.py --deploy --credits-only-reviewed --free-storage-reviewed \
  --credit-balance 30 --allowance 20 --enable-personal \
  --provider-secret canvas-studio-providers
```

Existing local source keys remain for local catalog access and local/Kaggle tools;
they are not silently copied to Modal. Gated access must be accepted directly by
the owner on the model provider. Civitai bearer headers are stripped on cross-host
redirects; checkpoint downloads must match the publisher's pinned SHA-256.
[Civitai authentication](https://github.com/civitai/civitai-developer-docs/blob/main/site/guide/authentication.md).

**Model defaults** preserves the chosen pipeline's behaviour without adding the
optional adult-content classifier. **Additional output check** remains an opt-in
app check. Mature listing tags and publisher-declared uncensored labels describe
metadata; neither guarantees what a model generates. No publisher safeguards are
removed. Modal's contract still applies, including its prohibited-content clause;
this is not a promise of unrestricted hosting.
[Modal terms](https://modal.com/legal/terms).

## Current compatibility

| Source / recipe | Modal target | Scope |
| --- | --- | --- |
| Qwen Image 2512 | A100 80 GB, H100 fallback | Larger image pipeline, BF16, true CFG; pinned public Apache-2.0 model |
| Wan 2.2 A14B text-to-video | A100 80 GB, H100 fallback | Dual-denoiser video; approximately 118 GiB original weights |
| Wan 2.2 A14B image-to-video | A100 80 GB, H100 fallback | One initial reference frame; approximately 118 GiB original weights |
| Existing SDXL, Z-Image, FLUX Klein, smaller Wan/LTX/VACE recipes | L40S or A100 80 GB according to recipe | Compatibility remains recipe-specific; VACE retains multi-reference input |
| Civitai complete SDXL / SD 1.5 safetensors checkpoints | L40S | Existing checked single-file loader; source and base-model terms must allow the intended use |

GPU selection is automatic. The 80 GB class prefers A100 and allows H100
(including Modal’s same-price H200 upgrades) when A100 capacity is unavailable;
explicitly reviewed recipes can also select H100 directly. The selected device
is recorded in the receipt. [GPU fallbacks](https://modal.com/docs/guide/gpu#gpu-fallbacks). Larger hardware does not make every discovered model compatible.
Civitai transformer-only files, unsupported base families and standalone LoRAs
need dedicated loaders before they can be generated. Model discovery keeps this
distinction; metadata is not proof of quality, licensing or content behaviour.

[Qwen model](https://huggingface.co/Qwen/Qwen-Image-2512),
[Wan text-to-video](https://huggingface.co/Wan-AI/Wan2.2-T2V-A14B-Diffusers),
[Wan image-to-video](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B-Diffusers).

## Cost and data boundaries

- Model files are prepared on a bounded CPU worker before GPU allocation. A
  model-only Volume cache is capped at 256 GiB within the currently included
  storage allowance. CPU preparation is limited to 20 minutes; GPU execution to
  15 minutes with a 10-minute startup limit. GPU workers have no warm minimum,
  one container maximum and a 30-second idle target for loaded-model reuse.
  Temporary disk requests Modal's accepted 512 GiB minimum; the larger Wan
  presets allow 130 GiB of downloads. No scheduled generation is created.
- Each new job reserves **US$2.50** from a local monthly allowance capped at US$25.
  This is conservative bookkeeping, not an actual price or a provider billing
  guarantee. Completed calls retain a conservative time-based allowance; failed, cancelled
  and uncertain jobs retain their full reservation;
  confirmed authentication/not-found failures before submission do not.
- The local ledger permits one unresolved Modal job at a time. It supplements
  account controls and is not a public-service security boundary. Modal's dashboard
  warns that Volume charges can continue after workloads stop. Keep total workspace
  storage within its verified free allowance; this app's cache has a separate 256 GiB cap. [Scaling](https://modal.com/docs/guide/scale),
  [pricing](https://modal.com/pricing).
- A submission intent is saved before the RPC. Continue polls the recorded call;
  it does not submit another GPU job. An ambiguous response requires checking
  Modal, rather than blindly retrying. Cancel requests remote termination; an
  unconfirmed cancellation is reported explicitly.
- Prompts and chosen references go to the private Modal function. Credentials are
  resolved by the SDK/Modal Secrets, not included in input payloads. Reference paths
  are replaced with portable names, hashes verified, and every supplied reference
  must be accounted for. No custom model Python or pickle weights execute.
- Results are returned to the computer running the engine, checked against a
  request nonce, model revision, output hash and reference hashes, then made
  available for import. Save local PNG/MP4 and portable masters independently.

## Acceptance status

Local checks on 28 November 2026 passed 108 Rust engine tests, 36 existing
generation tests, 20 Modal transport tests and 10 model-cache tests. Native startup and creation/video
navigation were checked at 1280×900 and 1024×680.

Provider-independent tests cover the budget, monthly-review guard, single active
job, duplicate prevention, uncertain submission, authentication recovery, scoped
records, cancellation, references and output integrity. An isolated fake SDK drives
actual browser/app workers through PNG/MP4 delivery, design/timeline import and
native portable reopening. These checks make no model-quality or live-GPU claim.

Real Qwen image and Wan reference-video calls subsequently passed on A100 80 GB
and H100 80 GB respectively. See the separate [live GPU acceptance report](MODAL-GPU-ACCEPTANCE.md)
for device receipts, timing, output hashes, cancellation and scope. Offline fixtures
remain distinct from evidence of cloud execution.

The [1.24 speed acceptance](MODAL-SPEED-ACCEPTANCE.md) separately verifies cached
weights, loaded-pipeline reuse, unchanged quality settings and scale-to-zero.
