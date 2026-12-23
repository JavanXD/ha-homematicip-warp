# Home Assistant integration overlays

Place project-owned unified diff files in this directory. The upstream sync replaces the generated mirror directory, then `scripts/apply_patches.py` applies these diffs.

Rules:

- Keep each patch narrowly scoped and named in deterministic order, for example `0001-proxy-transport.patch`.
- Never edit generated files in `custom_components/homematicip_cloud_warp/` directly as the only source of a change.
- Every patch must apply cleanly to the freshly synchronized upstream source. If upstream changes conflict, CI must fail and require a human review.
- Keep patches and their tests in the same commit.
- Do not use fuzzy patching or force application.
- Prefer one patch per logical concern and avoid overlapping hunks.

No integration patch has been added yet. The proxy transport implementation is blocked on the reviewed transport design and tests.
