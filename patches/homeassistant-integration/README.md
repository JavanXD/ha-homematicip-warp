# Home Assistant integration overlays

The upstream sync replaces the generated integration directory. Project-owned changes are preserved in the adjacent files directory and applied by scripts/apply_patches.py after every sync.

## Overlay contract

- files/ contains the complete reviewed source for files that differ from upstream or are newly added.
- overlay.json pins the overlay to the exact Home Assistant Core repository, ref, and commit.
- apply_patches.py verifies the upstream.json metadata written by sync_upstream.py before copying any file.
- If the upstream commit changes, overlay application fails closed. Review the new upstream code and deliberately update the overlay source and pin.
- File paths must remain inside custom_components/homematicip_cloud_warp. Symlinks and path traversal are rejected.
- Optional narrow unified diff files (*.patch) are still supported and are checked as a group before application.

Do not edit generated integration files as the only source of a change. Update the source overlay and generated mirror together, then run CI.
