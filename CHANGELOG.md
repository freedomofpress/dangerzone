# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
since 0.4.1, and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased](https://github.com/freedomofpress/dangerzone/compare/v0.11.2...HEAD)
## [0.11.2](https://github.com/freedomofpress/dangerzone/compare/v0.11.1...v0.11.2)

### Security fixes

- Escape attacker-controlled filenames in tooltips
- Reject image manifest digests which do not match the content
- Reject image manifests with ambiguous keys (case folding)
- Refuse to move original files to a symlink directory
- Sanitize the archive dir when printing it to the terminal (CLI only)
- Slightly and randomly alter untrusted pixels before reconstructing the PDF
- Reject parent dirs containing control characters

Have a look at [our security advisory](https://docs.dangerzone.rocks/latest/advisories/2026-12-09/) for details.

### Support

- Drop support for Ubuntu Questing (25.10) as it reached end of life

### Fixed

- Preserve the original document when archiving it and writing the safe PDF to
  the same path, and refuse to write the safe PDF in the directory where unsafe
  documents are archived
  ([#1627](https://github.com/freedomofpress/dangerzone/issues/1627))

### Development changes

- Restrict Pyside6 to <6.12.0
- Remove Pyside6-Addons
- Mention the Python runtime and dependencies that Dangerzone bundles in
  `THIRD_PARTY_NOTICE.md`, list the ones with restrictive licenses, and
  explain the licensing of the sandbox container image
  ([#1554](https://github.com/freedomofpress/dangerzone/issues/1554))

## [0.11.1](https://github.com/freedomofpress/dangerzone/compare/v0.11.0...v0.11.1)

### Changes

- We no longer render the Github release notes from Markdown to HTML within the
  Dangerzone application. This unfortunately makes release notes less readable,
  but most importantly, it reduces our application's attack surface.
  ([1542](https://github.com/freedomofpress/dangerzone/pull/1542))
- Disable cgroups to support systems with restrictive umasks
  ([1574](https://github.com/freedomofpress/dangerzone/pull/1574))

### Added

- Accept documents from stdin, and write safe PDFs to stdout, by passing `-` as the input filename and `--output-filename -` for the output, enabling standard Unix pipe workflows like `cat file.pdf | dangerzone-cli - -o - > safe.pdf`
  ([#1522](https://github.com/freedomofpress/dangerzone/issues/1522))
- (Linux) Show a progress bar when downloading the sandbox
  ([#1164](https://github.com/freedomofpress/dangerzone/issues/1164))

### Fixed

- Accept OCI image indexes as multi-arch container images, in addition to Docker manifest lists. BuildKit 0.31.0 and later pushes OCI image indexes by default, which made `dangerzone-image prepare-archive` fail with `InvalidMutliArchImage` against newly published images ([#1534](https://github.com/freedomofpress/dangerzone/pulls/1534)).
- Respect's user choice to disable or skip update checks ([#1517](https://github.com/freedomofpress/dangerzone/issues/1517), [#1543](https://github.com/freedomofpress/dangerzone/issues/1543))
- Alert users when a file can't be processed due to a permission error
  ([#1513](https://github.com/freedomofpress/dangerzone/issues/1513))
- Build Qubes packages from tagged released of the https://github.com/freedomofpress/dangerzone-image repo
  ([#1545](https://github.com/freedomofpress/dangerzone/issues/1517))
- Fix two small copy issues in the wording of the "download sandbox" dialog
  ([#1578](https://github.com/freedomofpress/dangerzone/pull/1578))

### Platform changes

- Add support for Fedora 45
  ([#1568](https://github.com/freedomofpress/dangerzone/issues/1568))
- Add support for Ubuntu 26.10 (Stonking Stingray)
  ([#1569](https://github.com/freedomofpress/dangerzone/issues/1569))

### Development changes

- The documentation is now published at [https://docs.dangerzone.rocks](https://docs.dangerzone.rocks) ([#903](https://github.com/freedomofpress/dangerzone/issues/903))
- Add a security policy for our project
  ([#1278](https://github.com/freedomofpress/dangerzone/issues/1278))
- Set the severity cutoff of our code scans from Critical to High, on a
  biweekly basis
  ([#1438](https://github.com/freedomofpress/dangerzone/pull/1438))

## [0.11.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.11.0)

### Changes

- Linux packages dropped the `container.tar` file. It is expected to be downloaded at the first usage, and then kept up to date. If you prefer to use packages with the `container.tar`, use the `dangerzone-full` variant ([#1069](https://github.com/freedomofpress/dangerzone/issues/1069))
- **Breaking change (Linux CLI)**: with the slim `dangerzone` package, the CLI no longer auto-downloads the conversion sandbox. New installations must initialize the sandbox once with `dangerzone-image upgrade` (or run the GUI, which prompts for the download) before `dangerzone-cli` can convert documents. Users of the `dangerzone-full` package or who already have an image installed are unaffected.

### Fixed

- Remember user-selected output directory across sessions
  ([#1123](https://github.com/freedomofpress/dangerzone/issues/1123))
- Fix default PDF reader selection on Linux ([#814](https://github.com/freedomofpress/dangerzone/issues/814))
- Update the theme correctly on dark/light mode changes
  ([#1238](https://github.com/freedomofpress/dangerzone/issues/1238))
- Update Linux `.desktop` file with missing MIME types for HWP and ODF formats ([#646](https://github.com/freedomofpress/dangerzone/issues/646))
- Elide long filenames in the filename label to prevent UI elements from being pushed off-screen ([#143](https://github.com/freedomofpress/dangerzone/issues/143))
- Fix macOS app bundle build, which crashed at startup with `module 'dangerzone' has no attribute 'main'` after the CLI parsing refactor ([#1470](https://github.com/freedomofpress/dangerzone/issues/1470))

### Added

- Dangerzone is able to function without a bundled `container.tar` file
  ([#1400](https://github.com/freedomofpress/dangerzone/pull/1400))
- Look for desktop entries in `XDG_DATA_DIRS` paths on Linux ([#1413](https://github.com/freedomofpress/dangerzone/issues/1413))
- It is now possible to convert another set of documents after a first batch
  ([#549](https://github.com/freedomofpress/dangerzone/issues/549)),
  or add more documents to an ongoing conversion
  ([#1464](https://github.com/freedomofpress/dangerzone/pull/1464))
- OCR tasks are now queued, resulting in up to x6 speedup
  ([#1329](https://github.com/freedomofpress/dangerzone/issues/1329))

### Platform changes

- Add support for Ubuntu 26.04 (Resolute Raccoon)
  ([#1467](https://github.com/freedomofpress/dangerzone/issues/1467))
- Drop support for Ubuntu 25.04 as it has reached end of life
  ([#1468](https://github.com/freedomofpress/dangerzone/issues/1468))
- Add a deprecation warning for Windows 10
  ([#1357](https://github.com/freedomofpress/dangerzone/issues/1357))
- Add support for Fedora 44
  ([#1462](https://github.com/freedomofpress/dangerzone/issues/1462))
- Drop support for Fedora 41 and Fedora 42 as they have reached end of life
- Drop support for Debian bullseye
  ([#1482](https://github.com/freedomofpress/dangerzone/issues/1482))

### Development changes

- Run macOS Intel CI tests only on scheduled/manual runs to reduce PR CI time
  ([#1338](https://github.com/freedomofpress/dangerzone/issues/1338))
- Pin Podman to v5.x.x, to support Windows 10 installations for one last release
  ([#1357](https://github.com/freedomofpress/dangerzone/issues/1357))
- Move the conversion error definitions out of the now-removed `conversion/`
  package and into `dangerzone.conversion_errors`, so the host code keeps a
  single source of truth for the error codes raised inside the sandbox.
- Move the code for the container image into a separate
  [`freedomofpress/dangerzone-image`](https://github.com/freedomofpress/dangerzone-image)
  repository. CI now consumes the published image via
  `dangerzone-image prepare-archive` instead of building it in-tree, and the
  resulting `container.tar` is cached against the registry digest.
- Drop the format-specific conversion tests and their sample assets. The
  remaining tests cover the host-side isolation provider interface only;
  document-format coverage now lives alongside the container image in
  `freedomofpress/dangerzone-image`.
- Narrow the isolation provider tests to the host/sandbox interface
  (max-pages and max-dimensions client enforcement, error propagation),
  using a single canonical sample PDF.
- Run the GUI tests headless by default via `QT_QPA_PLATFORM=offscreen` and
  drop the `xvfb`/`xvfb-run` setup from CI. A new `--onscreen` pytest flag
  re-enables the on-screen mode for local debugging.
- Run pytest with `pytest-xdist` and group container-backed and GUI tests
  into dedicated `xdist_group`s so each group runs on a single worker,
  avoiding contention over the container runtime and the offscreen Qt
  platform.
- Pin `XDG_DATA_DIRS` in the GUI logic tests that walk it for `.desktop`
  files, so the tests don't pick up arbitrary entries from the developer's
  or CI runner's environment.
- Bump `vfkit` to 0.6.3 (now signed upstream, switching to `vfkit-unsigned`
  with a relaxed `>=0.6.1` pin) and `cosign` to 2.6.3 in `mazette.lock`,
  and regenerate `poetry.lock` with Poetry 2.3.
- Update the build instructions for Qubes, in order to work with the new
  `dangerzone-insecure-converter-qubes` RPM package.
  ([#1463](https://github.com/freedomofpress/dangerzone/pull/1463))
- Drop the `cx_Freeze < 8.5.0` workaround now that the upstream MSI build bug
  has been fixed
  ([#1443](https://github.com/freedomofpress/dangerzone/issues/1443))
- Extend `dev_scripts/env.py` to create end-user Dangerzone environments from
  our APT/YUM repos, with the `--qa` / `--prod` flags

## [0.10.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.10.0) - 2025-12-02

### Added

- Sign the sandbox/container images and automatically upgrade them to their latest version
  ([#1006](https://github.com/freedomofpress/dangerzone/issues/1006)).
  Read more about this feature [in our docs](https://docs.dangerzone.rocks/latest/how-to/install/update-the-sandbox/).
- Make Dangerzone use an embedded version of Podman under the hood
  ([#1145](https://github.com/freedomofpress/dangerzone/issues/1145))
- Bundle Podman images for Windows and macOS alongside our application
  ([#1170](https://github.com/freedomofpress/dangerzone/issues/1170))
- Introduce a new CLI helper called `dangerzone-machine` to manage the Podman
  machine the Dangerzone uses under the hood
  ([#1172](https://github.com/freedomofpress/dangerzone/issues/1172))
- Capture all the command outputs in the logs ([#1236](https://github.com/freedomofpress/dangerzone/issues/1172))
- Make the `podman pull` command and registry lookups go through Tor on Tails ([#1335](https://github.com/freedomofpress/dangerzone/issues/1335))
- Add a startup task that installs WSL ([#1312](https://github.com/freedomofpress/dangerzone/issues/1312))

### Removed

- Docker Desktop is no longer required to run Dangerzone. In fact, they are no
  longer compatible, due to some changes in the bundled container image.
  Instead, Podman Desktop is used under the hood
  ([#118](https://github.com/freedomofpress/dangerzone/issues/118))

### Fixed

- Fix a Dangerzone error that manifested in recent Debian-based environments
  that included both PySide6 and PySide2 libraries
  ([#1218](https://github.com/freedomofpress/dangerzone/issues/1218))
- Issue templates have been updated to work on Windows
  ([#1237](https://github.com/freedomofpress/dangerzone/issues/1237))
- Question dialogs now show a question mark instead of an alert
  ([#1198](https://github.com/freedomofpress/dangerzone/issues/1198))

### Changed

- Update our container image from Debian Bookworm to Debian Trixie
  ([#1243](https://github.com/freedomofpress/dangerzone/issues/1243))
- Upgrade the bundled LibreOffice version from 7.x to 25.x, as a result of our
  Debian Trixie switch ([#1165](https://github.com/freedomofpress/dangerzone/issues/1165))

### Platform changes

- Add support for Ubuntu 25.10 (Questing Quokka)
  ([#1264](https://github.com/freedomofpress/dangerzone/issues/1264))
- Add support for Fedora 43
  ([#1263](https://github.com/freedomofpress/dangerzone/issues/1263))
- Add support for the new Debian Testing (Forky)
  ([#1265](https://github.com/freedomofpress/dangerzone/issues/1265))
- Drop support for Ubuntu Oracular (24.10) since it is end of life
  ([#1246](https://github.com/freedomofpress/dangerzone/issues/1246))
- Add a deprecation warning for Debian bullseye
  ([#1214](https://github.com/freedomofpress/dangerzone/issues/1214))

### Development changes

- Use the archived backports for Debian bullseye
  ([#1213](https://github.com/freedomofpress/dangerzone/issues/1213))
- Install `numpy` 2.0.0 in Python 3.9 envs, and use more recent `numpy` in
  Python environments >= 3.10, to avoid some compatibility issues with Python
  3.13
  ([#1206](https://github.com/freedomofpress/dangerzone/issues/1206))
- Improve our release instructions by splitting the large `RELEASE.md` file
  into distinct docs, whose instructions can be executed sequentially
  ([#1212](https://github.com/freedomofpress/dangerzone/pull/1212))
- Run our full CI test suite on Windows and macOS GitHub runners
  ([#1009](https://github.com/freedomofpress/dangerzone/issues/1009))
- Add end to end functional tests for independent container updates
  ([#1157](https://github.com/freedomofpress/dangerzone/issues/1157))
- Add developer instructions for releasing container images independently
  ([#1162](https://github.com/freedomofpress/dangerzone/issues/1162))
- Do not check the Git commit/branch when attesting provenance info
  ([#1270](https://github.com/freedomofpress/dangerzone/issues/1270))

## [0.9.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.9.1) - 2025-07-10

### Fixed

- Enforce passing our own seccomp profile when running the sandbox, to avoid a
  regression that has manifested since Docker Desktop 4.42.0
  ([#1191](https://github.com/freedomofpress/dangerzone/issues/1191))
- Fix a conversion failure when a user has enabled Podman Desktop, whereby the
  Podman VM cannot find the necessary seccomp profile
  ([#1187](https://github.com/freedomofpress/dangerzone/issues/1187))
- Make our seccomp policy allow unknown syscalls for podman versions < 4.0
  ([#1201](https://github.com/freedomofpress/dangerzone/issues/1201))

### Changed

- Upgrade the Python version we ship in Windows / macOS to 3.13
  ([#1120](https://github.com/freedomofpress/dangerzone/issues/1120))
- (Docs) Update installation instructions for Fedora. `dnf config-manager` is not a plugin ([#1176](https://github.com/freedomofpress/dangerzone/pull/1176))
- (Docs) Update installation instructions (and CI checks) for Debian derivatives ([#1141](https://github.com/freedomofpress/dangerzone/pull/1141),
  [#1163](https://github.com/freedomofpress/dangerzone/pull/1163))
- (Docs) Point to relevant install sections in the OS-support table ([#1160](https://github.com/freedomofpress/dangerzone/pull/1160))
- (Docs) Remove the need to create a `containers.conf` file, when integrating
  Dangerzone with Podman Desktop
  ([#1127](https://github.com/freedomofpress/dangerzone/issues/1127))

### Removed

- Platform support: Drop support for Fedora 41 as security support has ended ([#1178](https://github.com/freedomofpress/dangerzone/issues/1178))

### Development changes

- Vendor GitHub assets using the `mazette` tool (see [#1146](https://github.com/freedomofpress/dangerzone/issues/1146) for the original implementation, renamed later from `assets` to `mazette`)
- Use a newer `cx_Freeze` version that fixes an issue with bundling PyMuPDF
  ([1128](https://github.com/freedomofpress/dangerzone/issues/1128))

## [0.9.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.9.0) - 2025-04-09

### Added

- Platform support: Add support for Fedora 42 ([#1091](https://github.com/freedomofpress/dangerzone/issues/1091))
- Platform support: Add support for Ubuntu 25.04 (Plucky Puffin) ([#1090](https://github.com/freedomofpress/dangerzone/issues/1090))
- (experimental): It is now possible to specify a custom container runtime in
  the settings, by using the `container_runtime` key. It should contain the path
  to the container runtime you want to use. Please note that this doesn't mean
  we support more container runtimes than Podman and Docker for the time being,
  but enables you to chose which one you want to use, independently of your
  platform. ([#925](https://github.com/freedomofpress/dangerzone/issues/925))
- Document Operating System support [#986](https://github.com/freedomofpress/dangerzone/issues/986)
- Tests: Look for regressions when converting PDFs [#321](https://github.com/freedomofpress/dangerzone/issues/321)
- Ensure container image reproducibilty across different container runtimes and versions ([#1074](https://github.com/freedomofpress/dangerzone/issues/1074))
- Implement container image attestations ([#1035](https://github.com/freedomofpress/dangerzone/issues/1035))
- Inform user of outdated Docker Desktop Version ([#693](https://github.com/freedomofpress/dangerzone/issues/693))
- Add support for Python 3.13 ([#992](https://github.com/freedomofpress/dangerzone/issues/992))
- Publish the built artifacts in our CI pipelines ([#972](https://github.com/freedomofpress/dangerzone/pull/972))

### Fixed

- Fix our Debian Trixie installation instructions using Sequoia PGP ([#1052](https://github.com/freedomofpress/dangerzone/issues/1052))
- Fix the way multiprocessing works on macOS ([#873](https://github.com/freedomofpress/dangerzone/issues/873))
- Update minimum Docker Desktop version to fix an stdout truncation issue ([#1101](https://github.com/freedomofpress/dangerzone/issues/1101))

### Removed

- Platform support: Drop support for Ubuntu Focal, since it's nearing end-of-life ([#1018](https://github.com/freedomofpress/dangerzone/issues/1018))
- Platform support: Drop support for Fedora 39 ([#999](https://github.com/freedomofpress/dangerzone/issues/999))

### Changed

- Switch base image to Debian Stable ([#1046](https://github.com/freedomofpress/dangerzone/issues/1046))
- Track image tags instead of image IDs in `image-id.txt` ([#1020](https://github.com/freedomofpress/dangerzone/issues/1020))
- Migrate to Wix 4 (windows building tool) ([#602](https://github.com/freedomofpress/dangerzone/issues/602)).
  Thanks [@jkarasti](https://github.com/jkarasti) for the contribution.
- Add a `--debug` flag to the CLI to help retrieve more logs ([#941](https://github.com/freedomofpress/dangerzone/pull/941))
- The `debian` base image is now fetched by digest. As a result, your local
  container storage will no longer show a tag for this dependency
  ([#1116](https://github.com/freedomofpress/dangerzone/pull/1116)).
  Thanks [@sudoforge](https://github.com/sudoforge) for the contribution.
- The `debian` base image is now referenced with a fully qualified URI,
  including the registry hostname ([#1118](https://github.com/freedomofpress/dangerzone/pull/1118)).
  Thanks [@sudoforge](https://github.com/sudoforge) for the contribution.
- Update the Dangerzone container image and its dependencies (gVisor, Debian base image, H2Orestart) to the latest versions:
  - Debian image release: `bookworm-20250317-slim@sha256:1209d8fd77def86ceb6663deef7956481cc6c14a25e1e64daec12c0ceffcc19d`
  - Debian snapshots date: `2025-03-31`
  - gVisor release date: `2025-03-26`
  - H2Orestart plugin: `v0.7.2` (`d09bc5c93fe2483a7e4a57985d2a8d0e4efae2efb04375fe4b59a68afd7241e2`)

### Development changes

- Make container image scanning work for Silicon macOS ([#1008](https://github.com/freedomofpress/dangerzone/issues/1008))
- Automate the main bulk of our release tasks ([#1016](https://github.com/freedomofpress/dangerzone/issues/1016))
- CI: Enforce updating the CHANGELOG in the CI ([#1108](https://github.com/freedomofpress/dangerzone/pull/1108))
- Add reference to funding.json (required by floss.fund application) ([#1092](https://github.com/freedomofpress/dangerzone/pull/1092))
- Lint: add ruff for linting and formatting ([#1029](https://github.com/freedomofpress/dangerzone/pull/1029)).
  Thanks [@jkarasti](https://github.com/jkarasti) for the contribution.
- Work around a `cx_freeze` build issue ([#974](https://github.com/freedomofpress/dangerzone/issues/974))
- tests: mark the hancom office suite tests for rerun on failures ([#991](https://github.com/freedomofpress/dangerzone/pull/991))
- Update reference template for Qubes to Fedora 41 ([#1078](https://github.com/freedomofpress/dangerzone/issues/1078))

## [0.8.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.8.1) - 2024-12-24

- Update the container image

### Added

- Disable gVisor's DirectFS feature ([#226](https://github.com/freedomofpress/dangerzone/issues/226)).
  Thanks [EtiennePerot](https://github.com/EtiennePerot) for the contribution.

### Removed

- Platform support: Drop support for Fedora 39, since it's end-of-life ([#999](https://github.com/freedomofpress/dangerzone/pull/999))

### Updated

- Bump `slsa-framework/slsa-github-generator` from 2.0.0 to 2.1.0 ([#1109](https://github.com/freedomofpress/dangerzone/pull/1109))

### Development changes

Thanks [@jkarasti](https://github.com/jkarasti) for the contribution.

- Automate a large portion of our release tasks with `doit` ([#1016](https://github.com/freedomofpress/dangerzone/issues/1016))

## [0.8.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.8.0) - 2024-11-06

### Added

- Point to the installation instructions that the Tails team maintains for Dangerzone ([announcement](https://tails.net/news/dangerzone/index.en.html))
- Installation and execution errors are now caught and displayed in the interface ([#193](https://github.com/freedomofpress/dangerzone/issues/193))
- Prevent users from using illegal characters in output filename ([#362](https://github.com/freedomofpress/dangerzone/issues/362)). Thanks [@bnewc](https://github.com/bnewc) for the contribution!
- Add support for Fedora 41 ([#947](https://github.com/freedomofpress/dangerzone/issues/947))
- Add support for Ubuntu Oracular (24.10) ([#954](https://github.com/freedomofpress/dangerzone/pull/954))

### Fixed

- Update our macOS entitlements, removing now unneeded privileges ([#638](https://github.com/freedomofpress/dangerzone/issues/638))
- Make Dangerzone work on Linux systems with SELinux in enforcing mode ([#880](https://github.com/freedomofpress/dangerzone/issues/880))
- Process documents with embedded multimedia files without crashing ([#877](https://github.com/freedomofpress/dangerzone/issues/877))
- Search for applications that can read PDF files in a more reliable way on Linux ([#899](https://github.com/freedomofpress/dangerzone/issues/899))
- Handle and report some stray conversion errors ([#776](https://github.com/freedomofpress/dangerzone/issues/776)). Thanks [@amnak613](https://github.com/amnak613) for the contribution!
- Replace occurrences of the word "Docker" in Podman-related error messages in Linux ([#212](https://github.com/freedomofpress/dangerzone/issues/212))

### Changed

- The second phase of the conversion (pixels to PDF) now happens on the host. Instead of first grabbing all of the pixel data from the first container, storing them on disk, and then reconstructing the PDF on a second container, Dangerzone now immediately reconstructs the PDF **on the host**, while the doc to pixels conversion is still running on the first container. The sanitation is no less safe, since the boundaries between the sandbox and the host are still respected ([#625](https://github.com/freedomofpress/dangerzone/issues/625))
- PyMuPDF is now vendorized for Debian packages. This is done because the PyMuPDF package from the Debian repos lacks OCR support ([#940](https://github.com/freedomofpress/dangerzone/pull/940))
- Always use our own seccomp policy as a default ([#908](https://github.com/freedomofpress/dangerzone/issues/908))
- Debian packages are now amd64 only, which removes some warnings in Linux distros with 32-bit repos enabled ([#394](https://github.com/freedomofpress/dangerzone/issues/394))
- Allow choosing installation directory on Windows platforms ([#148](https://github.com/freedomofpress/dangerzone/issues/148)). Thanks [@jkarasti](https://github.com/jkarasti) for the contribution!
- Bumped H2ORestart LibreOffice extension to version 0.6.6 ([#943](https://github.com/freedomofpress/dangerzone/issues/943))
- Platform support: Ubuntu Focal (20.04) is now deprecated, and support will be dropped with the next release ([#965](https://github.com/freedomofpress/dangerzone/issues/965))

### Removed

- Platform support: Drop Ubuntu Mantic (23.10), since it's end-of-life ([#977](https://github.com/freedomofpress/dangerzone/pull/977))

### Development changes

- Build Debian packages with pybuild ([#773](https://github.com/freedomofpress/dangerzone/issues/773))
- Test Dangerzone on Intel macOS machines as well ([#932](https://github.com/freedomofpress/dangerzone/issues/932))
- Switch from CircleCI runners to Github actions ([#674](https://github.com/freedomofpress/dangerzone/issues/674))
- Sign Windows executables and installer with SHA256 rather than SHA1 ([#931](https://github.com/freedomofpress/dangerzone/pull/931)). Thanks [@jkarasti](https://github.com/jkarasti) for the contribution!

## [0.7.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.7.1) - 2024-10-01

### Fixed

- Fix an `image-id.txt` mismatch happening on Docker Desktop >= 4.30.0 ([#933](https://github.com/freedomofpress/dangerzone/issues/933))

## [0.7.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.7.0) - 2024-07-10

### Added

- Integrate Dangerzone with gVisor, a memory-safe application kernel, thanks to [@EtiennePerot](https://github.com/EtiennePerot) ([#126](https://github.com/freedomofpress/dangerzone/issues/126)).
  As a result of this integration, we have also improved Dangerzone's security in the following ways:
  - Prevent attacker from becoming root within the container ([#224](https://github.com/freedomofpress/dangerzone/issues/224))
  - Use a restricted seccomp profile ([#225](https://github.com/freedomofpress/dangerzone/issues/225))
  - Make use of user namespaces ([#228](https://github.com/freedomofpress/dangerzone/issues/228))
- Files can now be drag-n-dropped to Dangerzone ([issue #409](https://github.com/freedomofpress/dangerzone/issues/409))

### Fixed

- Fix a deprecation warning in PySide6, thanks to [@naglis](https://github.com/naglis) ([issue #595](https://github.com/freedomofpress/dangerzone/issues/595))
- Make update notifications work in systems with PySide2, thanks to [@naglis](https://github.com/naglis) ([issue #788](https://github.com/freedomofpress/dangerzone/issues/788))
- Updated the Dangerzone container image to use Alpine Linux 3.20 ([#812](https://github.com/freedomofpress/dangerzone/pull/812))
- Fix wrong file permissions in Fedora packages ([issue #727](https://github.com/freedomofpress/dangerzone/pull/727))
- Quote commands in installation instructions, making it compatible with `zsh` based shells. (issue [#805](https://github.com/freedomofpress/dangerzone/issues/805))
- Order the list of PDF viewers and return the default application first on Linux, thanks to [@rocodes](https://github.com/rocodes) (issue [#814](https://github.com/freedomofpress/dangerzone/pull/814))

### Removed

- Platform support: Drop Fedora 38, since it's end-of-life ([issue #840](https://github.com/freedomofpress/dangerzone/pull/840))

### Development changes

- Bumped the minimum python version to 3.9, due to Pyside6 dropping support for python 3.8 ([#780](https://github.com/freedomofpress/dangerzone/pull/780))
- Minor amendments to the codebase (in [#811](https://github.com/freedomofpress/dangerzone/pull/811))
- Use the original line ending (usually `LF`) for all content except images ([#838](https://github.com/freedomofpress/dangerzone/pull/838))
- Explained how to create, sign, and verify source tarballs ([#823](https://github.com/freedomofpress/dangerzone/pull/823))
- Added a design doc for the update notifications
- Added a design doc for the gVisor integration ([#815](https://github.com/freedomofpress/dangerzone/pull/815))
- Removed the python shebang from some files

## [0.6.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.6.1) - 2024-05-13

### Added

- Platform support: Ubuntu 24.04 and Fedora 40 ([issue #762](https://github.com/freedomofpress/dangerzone/issues/762))

### Fixed

- Handle timeout errors (`"Timeout after 3 seconds"`) more gracefully ([issue #749](https://github.com/freedomofpress/dangerzone/issues/749))
- Make Dangerzone work in macOS versions prior to Ventura (13), thanks to [@maltfield](https://github.com/maltfield) ([issue #471](https://github.com/freedomofpress/dangerzone/issues/471))
- Make OCR work again in Qubes Fedora 38 templates ([issue #737](https://github.com/freedomofpress/dangerzone/issues/737))
- Make .svg / .bmp files selectable when browsing files via the Dangerzone GUI ([#722](https://github.com/freedomofpress/dangerzone/pull/722))
- Linux: Show the proper application name and icon for Dangerzone, in the user's window manager, thanks to [@naglis](https://github.com/naglis) ([issue #402](https://github.com/freedomofpress/dangerzone/issues/402))
- Linux: Allow opening multiple files at once, when selecting them from the user's file manager, thanks to [@naglis](https://github.com/naglis) ([issue #797](https://github.com/freedomofpress/dangerzone/issues/797))
- Linux: Do not include Dangerzone in the list of available PDF viewers, thanks to [@naglis](https://github.com/naglis) ([issue #790](https://github.com/freedomofpress/dangerzone/issues/790))
- Linux: Handle filenames with invalid Unicode characters in the Dangerzone CLI, thanks to [@naglis](https://github.com/naglis) ([issue #768](https://github.com/freedomofpress/dangerzone/issues/768))

### Changed

- Sign our release assets with the Dangerzone signing key, and provide
  instructions to end-users ([issue #761](https://github.com/freedomofpress/dangerzone/issues/761)
- Use the newest reimplementation of the PyMuPDF rendering engine (`fitz`) ([issue #700](https://github.com/freedomofpress/dangerzone/issues/700))
- Development: Build Dangerzone using the latest Wix 3.14 release ([#746](https://github.com/freedomofpress/dangerzone/pull/746)

## [0.6.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.6.0) - 2024-02-26

### Added

- Platform support: Fedora 39 ([issue #606](https://github.com/freedomofpress/dangerzone/issues/606))
- Add new file formats: epub svg and several image formats (BMP, PNM, BPM, PPM) ([issue #697](https://github.com/freedomofpress/dangerzone/issues/697))

### Fixed

- Fix mismatched between between original document and converted one ([issue #626](https://github.com/freedomofpress/dangerzone/issues/)). This does not affect the quality of the final document.
- Capitalize "dangerzone" on the application as well as on the Linux desktop shortcut, thanks to [@sudwhiwdh](https://github.com/sudwhiwdh) [#676](https://github.com/freedomofpress/dangerzone/pull/676)
- Fedora (Linux): Add missing Dangerzone logo on application launcher ([issue #645](https://github.com/freedomofpress/dangerzone/issues/645))
- Prevent document conversion from failing due to lack of space in the converter. This affected mainly systems with low computing resources such as Qubes OS ([issue #574](https://github.com/freedomofpress/dangerzone/issues/574))
- Add a missing dependency to our Apple Silicon container image, which affected dev environments only, thanks to [@prateekj117](https://github.com/prateekj117) ([#671](https://github.com/freedomofpress/dangerzone/pull/671))
- Development: Add missing check when building container image, thanks to [@EtiennePerot](https://github.com/EtiennePerot) ([#721](https://github.com/freedomofpress/dangerzone/pull/721))

### Changed

- Feature: Add support for HWP/HWPX files (Hancom Office) for macOS Apple Silicon devices ([issue #498](https://github.com/freedomofpress/dangerzone/issues/498), thanks to [@OctopusET](https://github.com/OctopusET))
- Replace Dangerzone document rendering engine from pdftoppm PyMuPDF, essentially replacing a variety of tools (gm / tesseract / pdfunite / ps2pdf) ([issue #658](https://github.com/freedomofpress/dangerzone/issues/658))
- Changed project license from MIT to AGPLv3 (related to [issue #658](https://github.com/freedomofpress/dangerzone/issues/658))
- Containers: stream pages instead of mounting directories. For users in practice this doesn't change much, but it opens up technical possibilities that go from security to usability. ([issue #443](https://github.com/freedomofpress/dangerzone/issues/443))
- Ubuntu Jammy (Linux): add external depedency (provided by the Dangerzone repository) which fixes podman crashing during standar stream I/O ([issue #685](https://github.com/freedomofpress/dangerzone/issues/685))

### Removed

- Removed timeouts ([issue #687](https://github.com/freedomofpress/dangerzone/issues/687))
- Platform support: Drop Ubuntu 23.04 (Lunar Lobster), since it's end-of-life ([issue #705](https://github.com/freedomofpress/dangerzone/issues/705))

## [0.5.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.5.1) - 2023-12-08

### Fixed

- Our Qubes RPM package was missing critical dependencies for the conversion of a document from pixels to PDF ([issue #647](https://github.com/freedomofpress/dangerzone/issues/647))

### Changed

- Use more descriptive button labels in update check prompt ([issue #527](https://github.com/freedomofpress/dangerzone/issues/527), thanks to [@garrettr](https://github.com/garrettr))

### Removed

- Platform support: Drop Fedora 37, since it reached end-of-life ([issue #637](https://github.com/freedomofpress/dangerzone/issues/637))

### Security

- [Security advisory 2023-12-07](https://github.com/freedomofpress/dangerzone/blob/main/docs/advisories/2023-12-07.md): Protect our container image against
  CVE-2023-43115, by updating GhostScript to version 10.02.0.
- [Security advisory 2023-10-25](https://github.com/freedomofpress/dangerzone/blob/main/docs/advisories/2023-10-25.md): prevent dz-dvm network via dispVMs. This was
  officially communicated on the advisory date and is only included here since
  this is the first release since it was announced.

## [0.5.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.5.0) - 2023-10-19

### Added

- Platform support: Beta integration with Qubes OS ([issue #412](https://github.com/freedomofpress/dangerzone/issues/412))
- Platform support: Ubuntu 23.10 (Mantic Minotaur) ([issue #601](https://github.com/freedomofpress/dangerzone/issues/601))
- Add client-side timeouts in Qubes ([issue #446](https://github.com/freedomofpress/dangerzone/issues/446))
- Add installation instructions for Qubes ([issue #431](https://github.com/freedomofpress/dangerzone/issues/431))
- Development: Add tests that run Dangerzone against a pool of roughly 11K documents ([PR #386](https://github.com/freedomofpress/dangerzone/pull/386))
- Development: Grab the output of commands when in development mode ([issue #319](https://github.com/freedomofpress/dangerzone/issues/319))

### Fixed

- Fix a bug that was introduced in version 0.4.1 and could potentially lead to
  excluding the last page of the sanitized document ([issue #560](https://github.com/freedomofpress/dangerzone/issues/560))
- Fix the parsing of a document's page count ([issue #565](https://github.com/freedomofpress/dangerzone/issues/565))
- Platform support: Fix broken Dangerzone upgrades in Fedora ([issue #514](https://github.com/freedomofpress/dangerzone/issues/514))
- Make progress reports in Qubes real-time ([issue #557](https://github.com/freedomofpress/dangerzone/issues/557))
- Improve the handling of various runtime errors in Qubes ([issue #430](https://github.com/freedomofpress/dangerzone/issues/430))
- Pass OCR parameters properly in Qubes ([issue #455](https://github.com/freedomofpress/dangerzone/issues/455))
- Fix dark mode support ([issue #550](https://github.com/freedomofpress/dangerzone/issues/550),
  thanks to [@garrettr](https://github.com/garrettr))
- MacOS/Windows: Sync "Check for updates" checkbox with the user's choice ([issue #513](https://github.com/freedomofpress/dangerzone/issues/513))
- Fix issue where changing document selection to a file from a different directory would lead to an error ([issue #581](https://github.com/freedomofpress/dangerzone/issues/581))
- Qubes: in the cli version "Safe PDF created" would be shown twice ([issue #555](https://github.com/freedomofpress/dangerzone/issues/555))
- Qubes: in the cli version the percentage is now rounded to the unit ([issue #553](https://github.com/freedomofpress/dangerzone/issues/553))
- Qubes: clean up temporary files ([issue #575](https://github.com/freedomofpress/dangerzone/issues/575))
- Qubes: do not open document if the conversion failed ([issue #581](https://github.com/freedomofpress/dangerzone/issues/581))
- Development: Switch from the deprecated `bdist_rpm` toolchain to the more
  modern RPM SPEC files, when building Fedora packages ([issue #298](https://github.com/freedomofpress/dangerzone/issues/298))
- Development: Make our dev scripts properly invoke Docker in MacOS / windows
  ([issue #519](https://github.com/freedomofpress/dangerzone/issues/519))

### Changed

- Shave off ~300MiB from our container image, using the fast variant of the
  Tesseract OCR language models ([issue #545](https://github.com/freedomofpress/dangerzone/issues/545))
- When a user is asked to enable updates, make "Yes" the default option ([issue #507](https://github.com/freedomofpress/dangerzone/issues/507))
- Use Fedora 38 as a template in our Qubes build instructions ([PR #533](https://github.com/freedomofpress/dangerzone/issues/533))
- Improve the installation docs for newcomers ([issue #475](https://github.com/freedomofpress/dangerzone/issues/475))
- Development: Explain how to get the application password from the MacOS keychain ([issue #522](https://github.com/freedomofpress/dangerzone/issues/522))

### Removed

- Remove the `dangerzone-container` executable, since it was not used in practice by any user ([PR #538](https://github.com/freedomofpress/dangerzone/issues/538))

### Security

- Do not allow attackers to show error or log messages to Qubes users ([issue #456](https://github.com/freedomofpress/dangerzone/issues/456))

## [0.4.2](https://github.com/freedomofpress/dangerzone/releases/tag/v0.4.2) - 2023-08-08

### Added

- Inform about new updates on MacOS/Windows platforms, by periodically checking
  our GitHub releases page ([issue #189](https://github.com/freedomofpress/dangerzone/issues/189))
- Feature: Add support for HWP/HWPX files (Hancom Office) ([issue #243](https://github.com/freedomofpress/dangerzone/issues/243), thanks to [@OctopusET](https://github.com/OctopusET))
  - **NOTE:** This feature is not yet supported on MacOS with Apple Silicon CPU
    or Qubes OS ([issue #494](https://github.com/freedomofpress/dangerzone/issues/494),
    [issue #498](https://github.com/freedomofpress/dangerzone/issues/498))
- Allow users to change their document selection from the UI ([issue #428](https://github.com/freedomofpress/dangerzone/issues/428))
- Add a note in our README for MacOS 11+ users blocked by SIP ([PR #401](https://github.com/freedomofpress/dangerzone/pull/401), thanks to [@keywordnew](https://github.com/keywordnew))
- Platform support: Alpha integration with Qubes OS ([issue #411](https://github.com/freedomofpress/dangerzone/issues/411))
- Platform support: Debian Trixie (13) ([issue #452](https://github.com/freedomofpress/dangerzone/issues/452))
- Platform support: Ubuntu 23.04 (Lunar Lobster) ([issue #453](https://github.com/freedomofpress/dangerzone/issues/453))
- Development: Use Qt6 in our CI runners and dev environments ([issue #482](https://github.com/freedomofpress/dangerzone/issues/482))

### Removed

- Platform support: Drop Fedora 36, since it's end-of-life ([issue #420](https://github.com/freedomofpress/dangerzone/issues/420))
- Platform support: Drop Ubuntu 22.10 (Kinetic Kudu), since it's end-of-life ([issue #485](https://github.com/freedomofpress/dangerzone/issues/485))

### Fixed

- Add missing language detection (OCR) models ([issue #357](https://github.com/freedomofpress/dangerzone/issues/357))
- Replace deprecated `pipes` module with `shlex` ([issue #373](https://github.com/freedomofpress/dangerzone/issues/373), thanks to [@OctopusET](https://github.com/OctopusET))
- Shrink container image with `--no-cache` option on `apk` ([issue #459](https://github.com/freedomofpress/dangerzone/issues/459), thanks to [@OctopusET](https://github.com/OctopusET))

### Security

- Continuously scan our Python dependencies and container image for
  vulnerabilities ([issue #222](https://github.com/freedomofpress/dangerzone/issues/222))
- Sanitize potentially unsafe characters from strings that are shown in the
  GUI/terminal ([PR #491](https://github.com/freedomofpress/dangerzone/pull/491))

## [0.4.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.4.1) - 2023-04-24

### Added

- Feature: Add version info in the CLI and GUI ([issue #219](https://github.com/freedomofpress/dangerzone/issues/219))
- Development: Improve CI stability and coverage
  ([issue #292](https://github.com/freedomofpress/dangerzone/issues/292),
  [issue #217](https://github.com/freedomofpress/dangerzone/issues/217),
  [issue #229](https://github.com/freedomofpress/dangerzone/issues/229))
- Development: Provide dev scripts for testing Dangerzone in a container and
  running our QA pipeline
  ([issue #286](https://github.com/freedomofpress/dangerzone/issues/286),
  [issue #287](https://github.com/freedomofpress/dangerzone/issues/287))
- Development: Support Dangerzone development on Fedora 37
  ([issue #294](https://github.com/freedomofpress/dangerzone/issues/294))
- Development: Allow running Mypy on MacOS M1 machines ([issue #177](https://github.com/freedomofpress/dangerzone/issues/177))
- Development: Add dummy isolation provider for testing non-conversion-related
  issues in virtualized Windows and MacOS, where Docker can't run, due to the
  lack of nested virtualization ([issue #229](https://github.com/freedomofpress/dangerzone/issues/229))
- Add support for more MIME types that were previously disregarded ([issue #369](https://github.com/freedomofpress/dangerzone/issues/369))
- Platform support: Add support for Fedora 38

### Changed

- Full release under Freedom of the Press Foundation: signing keys have changed from the original developer Micah Lee / First Look Media to FPF's signing keys. Linux packages moved from Packagecloud to FPF's servers
- [Installation instructions updated](https://github.com/freedomofpress/dangerzone/blob/v0.4.1/INSTALL.md) to reflect change in key owership to FPF
- Platform support: MacOS (Apple Silicon) native application with significant
  performance boost ([issue #50](https://github.com/freedomofpress/dangerzone/issues/50))
- Feature: Introduce PySide6 / Qt6 support on Windows, MacOS, and Linux (dev-only) ([issue #219](https://github.com/freedomofpress/dangerzone/issues/219))
- Feature: Adjust conversion timeouts based on the document's pages/size, and
  allow users to disable them with `--disable-timeouts` (available when you run
  the Dangerzone from the terminal) ([issue #327](https://github.com/freedomofpress/dangerzone/issues/327))
- Development: Update Linux instructions for development on Qubes

### Removed

- Platform support: Drop Fedora 35, since it's end-of-life ([issue #308](https://github.com/freedomofpress/dangerzone/issues/308))
- Bug fix: Remove unused PDFtk and sudo libraries from the container image, to
  lower its attack surface and reduce its size ([issue #232](https://github.com/freedomofpress/dangerzone/issues/232))

### Fixed

- Feature: Convert documents with non-standard permissions or SELinux labels ([issue #335](https://github.com/freedomofpress/dangerzone/issues/335))
- Bug fix: Report exceptions during conversions ([issue #309](https://github.com/freedomofpress/dangerzone/issues/309))
- Bug fix: (Windows) Fix Dangerzone description on "Open With" ([issue #283](https://github.com/freedomofpress/dangerzone/issues/283))
- Bug fix: Remove document conversion artifacts when conversion fails and store
  them on volatile memory instead of on a disk directory
  ([issue #317](https://github.com/freedomofpress/dangerzone/issues/317))

### Security

- Bug fix: Do not print debug logs in end-user executables ([issue #316](https://github.com/freedomofpress/dangerzone/issues/316))

## [0.4.0](https://github.com/freedomofpress/dangerzone/releases/tag/v0.4.0) - 2022-12-01

- Platform support: Re-add Fedora 37 support
- Platform support: Add Debian Bookworm (12) support ([issue #172](https://github.com/freedomofpress/dangerzone/issues/172))
- Platform support: Reinstate Ubuntu Focal support ([issue #206](https://github.com/freedomofpress/dangerzone/issues/206))
- Platform support: Add Ubuntu 22.10 "Kinetic Kudu" support ([issue #265](https://github.com/freedomofpress/dangerzone/issues/265))
- Feature: Support bulk conversion to safe PDFs ([issue #77](https://github.com/freedomofpress/dangerzone/issues/77))
- Feature: Option to archive unsafe directories ([issue #255](https://github.com/freedomofpress/dangerzone/pull/255))
- Feature: Support python 3.10
- Feature: When quitting while still converting, confirm if user is sure
- Bug fix: Fix unit tests on Windows
- Bug fix: Do not hardcode "docker" in help messages, now that Podman is also used ([issue #122](https://github.com/freedomofpress/dangerzone/issues/122))
- Bug fix: Failed execution no longer produces an empty "safe" documents ([issue #214](https://github.com/freedomofpress/dangerzone/issues/214))
- Bug fix: Malfunctioning "New window" logic was replaced with multi-doc support ([issue #204](https://github.com/freedomofpress/dangerzone/issues/204))
- Bug fix: re-adds support for 'open with Dangerzone' from finder on macOS ([issue #268](https://github.com/freedomofpress/dangerzone/issues/268))
- Bug fix: (macOS) quit Dangerzone when main window is closed ([issue #271](https://github.com/freedomofpress/dangerzone/issues/271))

## [0.3.2](https://github.com/freedomofpress/dangerzone/releases/tag/v0.3.2) - 2022-09-06

- Bug fix: some non-ascii characters like “ would prevent Dangerzone from working ([issue #144](https://github.com/freedomofpress/dangerzone/issues/144))
- Bug fix: error where Dangerzone would show "permission denied: '/tmp/input_file'" ([issue #157](https://github.com/freedomofpress/dangerzone/issues/157))
- Bug fix: remove containers after use, enabling Dangerzone to run after 1000+ converted docs ([issue #197](https://github.com/freedomofpress/dangerzone/pull/197))
- Security: limit container capabilities, run in container as non-root and limit privilege escalation ([issue #169](https://github.com/freedomofpress/dangerzone/issues/169))

## [0.3.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.3.1) - 2021-12-14

- Bug fix: Allow converting documents on different mounted filesystems than the container volume
- Bug fix: In GUI mode, don't always OCR document
- Bug fix: In macOS, fix "open with" Dangerzone so documents are automatically selected
- Windows: Change packaging to avoid anti-virus false positives

## [0.3](https://github.com/freedomofpress/dangerzone/releases/tag/v0.3) - 2021-12-01

- Removes the need for internet access by shipping the Dangerzone container image directly with the software
- Friendly user experience with a progress bar
- Support for Macs with M1 chips

## [0.2.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.2.1) - 2021-06-22

- Switch from Docker to Podman for Linux
- Improve CLI colors

## [0.2](https://github.com/freedomofpress/dangerzone/releases/tag/v0.2) - 2021-06-22

- Command line support and improved terminal output
- Additional container hardening
- Fix macOS crash on quit
- Fix --custom-container CLI argument

## [0.1.5](https://github.com/freedomofpress/dangerzone/releases/tag/v0.1.5) - 2021-02-11

- Add support for macOS Big Sur
- Drop support for Ubuntu 19.10

## [0.1.4](https://github.com/freedomofpress/dangerzone/releases/tag/v0.1.4) - 2020-10-30

- Suppress confusing stderr output, and fix bug when converting specific documents
- Switch from PyQt5 to PySide2
- Improve Windows and Mac packaging
- Add support for Fedora 32

## [0.1.3](https://github.com/freedomofpress/dangerzone/releases/tag/v0.1.3) - 2020-09-25

- Add support for Ubuntu 20.04 LTS (#79)
- Prevent crash in macOS if specific PDF viewers are installed (#75)

## [0.1.2](https://github.com/freedomofpress/dangerzone/releases/tag/v0.1.2) - 2020-04-09

- (Linux only)
- Add support for Ubuntu 18.04 LTS

## [0.1.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.1.1) - 2020-03-17

- Fix macOS bug that caused a crash on versions earlier than Catalina
- Fix macOS app bundle ODF extensions (`.ods .odt`)
- Allow Linux users to type their password instead of adding their user to the `docker` group
- Use Docker instead of Podman in Fedora
- Allow the use of either OS-packaged Docker or Docker CE in Linux
- Allow opening `.docm` files
- Allow using a custom container for testing

## [0.1](https://github.com/freedomofpress/dangerzone/releases/tag/v0.1) - 2020-02-29

- First release
