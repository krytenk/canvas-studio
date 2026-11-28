# Modal model caching and performance

Canvas Studio 1.24 keeps the same model, prompt, optional photo and Generate
workflow. A new model's files are prepared on a CPU worker before a GPU is
allocated. Later requests reuse those pinned files. A GPU worker also retains
one loaded pipeline for a short, 30-second idle window, with no minimum number
of warm workers. The provider may still reclaim workers; reuse is not guaranteed.

## Credit-only boundaries

Modal's current Starter pricing includes 1 TiB of Volume storage. On 28 November
2026 the owner account was confirmed to be Starter, with no pre-existing Volumes
and a zero spend limit. This deployment uses one private v2 Volume,
`canvas-studio-model-cache-v1`, capped in the application at **256 GiB**, with a
3 GiB working reserve. This leaves substantial room below the included storage
allowance. Review the provider's included storage alongside credits each month.
Storage above the provider allowance is billed separately from compute credits.
[Current pricing](https://modal.com/pricing),
[model-weight storage](https://modal.com/docs/guide/model-weights).

The CPU preparer has one container maximum, no warm minimum and a 20-minute
execution limit. GPU workers have one container maximum per class, no warm
minimum, no buffer and a 15-minute execution limit. The app permits one unresolved
creation at a time across model classes. The short GPU idle window consumes
credits; it can save the much larger cost of reloading a model between requests.
There are no scheduled warmers. A fresh request still requires this month's
credit review and a conservative US$2.50 local reservation. The owner can review
an allowance up to US$25, bounded by verified free credits with a US$5 setup
buffer. Changing the allowance does not clear earlier jobs. Verified completed calls use
a conservative bookkeeping estimate of US$0.002 per elapsed second, including
CPU preparation and queue/startup time, plus 90 seconds of headroom, capped at the
original US$2.50 reservation. Cancelled, failed, active or uncertain calls retain
their full reservation. This restores unused provisional allowance without
claiming to measure the provider invoice. The zero spend limit and provider usage
cap remain the enforcement controls for credit-only operation.
[Scaling](https://modal.com/docs/guide/scale).

## Cache contents and eviction

Only pinned base-model files, their loading metadata and cache manifests belong
in the Volume. Prompts, uploaded photos, output images/videos and Modal/provider
credentials are excluded. Requests and outputs remain in per-call temporary
folders. Provider keys continue to be resolved through owner-created Secrets.

The CPU preparer is the sole cache writer. It verifies provider-reported sizes
before download, enforces each request's weight allowance, removes interrupted
entries and evicts the least recently used complete models when space is needed.
An oversized model is rejected before downloading. A committed manifest records
model identity, precision and required file sizes; missing/truncated files and
paths escaping the cache are rejected. Hugging Face's pinned, content-addressed
files and Civitai's checksum-pinned safetensors remain the sources. Cache hits do
not rehash hundreds of gigabytes or revisit provider APIs on every generation.
This is a private, owner-controlled cache, not a writable public upload area.

Loaded-pipeline identity includes the model revision, loader family, precision,
quantization, offload/device choice and adapters. A change replaces the previous
pipeline and releases its memory. Each invocation creates fresh generators and
prepares its own prompt/reference inputs; it never reuses a previous output.
Sampling failure invalidates the warm pipeline. The optional output check is
performed for each request. Publisher safeguards are preserved.

CPU preparation and GPU execution have separate durable call IDs under one local
creation ID. Continue resumes the existing stage; it does not redownload or
allocate a second GPU blindly. A GPU submission is marked before its RPC so an
ambiguous response cannot trigger automatic resubmission. Cancellation targets
the active CPU or GPU call. Existing 1.23 call records can still be resumed.
Older clients can use the service through a compatibility path, but should be
reopened with 1.24 to get CPU preparation before GPU allocation.

## Measuring the improvement

The receipt includes `performance.pipeline_reused`, `model_load_seconds` and
`worker_seconds`. The app result also records CPU `preparation` time and whether
its model files were already cached. Compare identical models, frame counts,
dimensions and inference steps; include model preparation in a first-use latency
measurement and distinguish it from cached requests.

The [1.23 baseline](MODAL-GPU-ACCEPTANCE.md) took approximately 240 seconds for a
Qwen image and 651 seconds for Wan reference video, including cold downloads.
The [1.24 live speed acceptance](MODAL-SPEED-ACCEPTANCE.md) measured 164 seconds
for the cached-files image, 237 seconds for cached-files video and 168 seconds
for an immediate video with the pipeline still loaded. Matching-settings outputs
were byte-identical to the baseline; the changed-seed warm video was fresh.

This cache targets base-model loading. Existing adapter downloads and optional
output-classifier loading retain their existing paths. New model revisions can
still need a substantial first transfer. GPU queues, the sampler and video
decoding also contribute to latency. Memory snapshot/GPU snapshot alpha features
are not required by this implementation.
