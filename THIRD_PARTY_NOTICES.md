# Third-party notices

## homematicip

- Project: [homematicip-rest-api](https://github.com/hahn-th/homematicip-rest-api)
- Package: `homematicip`
- Copyright holder / author: Thomas Hahn
- License: GNU General Public License v3.0 or later (GPL-3.0-or-later)
- License text: [LICENSES/GPL-3.0-or-later.txt](LICENSES/GPL-3.0-or-later.txt)
- Runtime dependency: Home Assistant manifest uses the minimum supported version `homematicip>=2.23.1`, as required by hassfest for a dependency managed by Home Assistant. CI tests against `homematicip==2.24.0` for the pinned Home Assistant Core 2026.12.3 environment.
- Source modifications: this repository does not vendor the third-party package. The optional egress-coordination API is developed in the separate `JavanXD/homematicip-rest-api` fork and is tested by a CI-only compatibility job. It is not yet selected as the production dependency.

The dependency is distributed separately through Python packaging. Before publishing a combined binary image or otherwise conveying a distribution that includes this dependency, review the GPL-3.0-or-later source and corresponding-source obligations for that distribution.
