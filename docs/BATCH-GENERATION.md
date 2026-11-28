# Consistent image and video series

Canvas Studio 1.25 adds **Create a series** to the same desktop and browser Generate workspace. Choose an image or reference-video model, write the shared character/style prompt, add the reference photo(s) supported by that model, and open Create a series. Enter one shot direction per line, up to eight, then Generate series. Use one series for images and another for clips. Every shot uses the same selected model, pinned revision, reference set and quality settings. Seeds stay fixed unless Vary the seed is selected.

References improve continuity; the model still determines resemblance and motion. Text-only models cannot lock identity, and a shared seed is not a substitute for photos. The app does not automatically feed generated outputs into later shots, which can compound identity drift.

## Free-credit controls

Serial batches currently use Modal. They inherit the monthly credit review, per-call US$2.50 provisional reservation, private bounded weights cache, provider zero-spend limit and usage cap. No allowance is increased automatically. A series has its own **US$5 default local allowance**, adjustable from US$2.50 to US$10 from existing free credits. It checks room for the next US$2.50 reservation before submitting each new shot. Completed verified calls use the existing conservative time estimate; failed/uncertain work retains its reservation. These estimates are local bookkeeping, not a provider balance or invoice.

The queue pauses on insufficient local allowance, an error, lost session or uncertain remote submission. It does not skip failed shots, retry blindly, start parallel GPUs, buy credits or top up an account. Review actual free credits before changing a paused series allowance. Provider spend and usage limits remain essential; the app cannot query a real-time Modal billing balance. [Modal budget controls](https://modal.com/docs/guide/budgets), [owner setup](MODAL-GENERATION.md).

## Pause, stop and recovery

- **Pause after this shot** lets the current shot finish, then saves the remainder.
- **Resume series** checks the saved shot/job first. A completed shot is retained; an existing remote call is continued instead of submitting it again. A changed model revision is rejected.
- **Stop series** prevents later shots and requests cancellation of the current local/Modal job. Its creation card reports any cancellation that cannot be confirmed. Completed outputs remain available.
- Keep the app engine running. Closing a browser tab does not stop its engine. If the engine closes, reopen the same saved `.canvas` document and resume explicitly. Completed items are not regenerated automatically.

Queue records are private local files outside the repository/project. Reference photos are snapshotted by content identity; editing the prompt or selected photos after launch does not change an existing series. Save the project and download/import important outputs before clearing finished media history. Finish or stop unfinished series first; the app protects their task history. If task files are missing, Resume requests review and never silently regenerates the shot. Queue records do not travel to another machine in a portable project.

## Allowance error in an older window

An already-running 1.23 window retains its US$20 maximum even after replacing the executable. It rejects a saved US$23 allowance supported by 1.24/1.25. Save work and reopen the installed app, or use a fresh browser engine; refreshing an old engine's tab cannot upgrade that process. Version 1.25 displays the local available allowance and explains which review/setting/job needs attention. Setting an allowance allocates existing credits; it does not purchase credits. Never clear old records merely to evade the limit.

## Agent interface

`studio_generation` supports `batch_create` with `shots`, `batch_name`, `budget_usd`, `vary_seed` and the usual shared generation fields. `batches` reads saved progress. `batch_pause`, `batch_resume` and `batch_stop` take `id`; resume may include an explicitly reviewed `budget_usd`. `credits` returns local allowance metadata, never tokens. Existing document/revision and publishing-profile guards apply. Each shot has a normal media job ID, so the existing inspect, download and `ai_import` tools work unchanged.

## Verification

The isolated integration test drives the real engine, UI, subprocess workers and MCP against a deliberately slow fake SDK. It checks whole-list validation before submission, a reviewed US$23 allowance, sequential image/reference-video delivery, fixed/varying seeds, saved references, pause/restart/resume without duplicate submissions, a small allowance pausing before the next call, interrupted delivery recovery, stop behaviour and document scope. These fixtures do not establish model quality or live cloud execution. See the separate [four-output live acceptance](BATCH-GENERATION-ACCEPTANCE.md) for devices, unchanged quality settings, warm-model reuse and scope.
