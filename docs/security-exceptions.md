# Dependency audit exceptions

Reviewed: 2026-12-24

The scheduled dependency audit scans the pinned Home Assistant Core test environment as well as the integration's direct Python dependency. The current Home Assistant Core 2026.12.3 test dependency resolution includes the following upstream advisories:

| Package | Resolved version | Advisory | Current status |
|---|---:|---|---|
| orjson | 3.13.0 | PYSEC-2026-4403 | No fixed upstream release identified in the advisory database at review time |
| orjson | 3.13.0 | PYSEC-2026-4404 | No fixed upstream release identified in the advisory database at review time |
| orjson | 3.13.0 | PYSEC-2026-4405 | No fixed upstream release identified in the advisory database at review time |
| orjson | 3.13.0 | PYSEC-2026-4406 | No fixed upstream release identified in the advisory database at review time |
| Pillow | 13.0.0 | CVE-2026-137940 | Upstream advisory reported no fixed PyPI release at review time |

These are transitive dependencies of the Home Assistant Core package installed solely for the CI import-compatibility test. They are not direct dependencies declared by this custom integration and are not bundled by this repository. Home Assistant Core maintainers own their dependency resolution.

The CI audit explicitly ignores only these advisory identifiers so that new findings still fail the workflow. Do not add blanket ignores, package-wide ignores, or ignores for vulnerabilities in the integration's own declared runtime dependency. Recheck this file whenever the pinned Home Assistant Core version changes and remove an exception as soon as the upstream dependency is no longer affected.

References:
- https://osv.dev/vulnerability/PYSEC-2026-4406
- https://osv.dev/vulnerability/PYSEC-2026-4405
- https://security-tracker.debian.org/tracker/CVE-2026-137940
- https://github.com/JavanXD/ha-homematicip-warp/blob/main/requirements-ci.txt
