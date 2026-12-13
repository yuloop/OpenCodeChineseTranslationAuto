# Automated Simplified Chinese Builds for OpenCode CLI / TUI

[![CI](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/ci.yml/badge.svg)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/ci.yml)
[![V2 Stable](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-stable.yml/badge.svg)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-stable.yml)
[![V2 Nightly](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-nightly.yml/badge.svg)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-nightly.yml)
[![Latest Release](https://img.shields.io/github/v/release/yuloop/OpenCodeChineseTranslationAuto?label=latest)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

This community project maintains **OpenCode V2 only**. It applies Simplified Chinese translations, builds portable Linux x64 and Windows x64 binaries, verifies them, and publishes two independent channels.

V1 is retired: its workflows and automated self-healing are removed, while existing V1 releases and tags remain as history.

## Install

The installers select exactly one V2 asset for the current platform from the chosen release's `assets`, verify it against `SHA256SUMS`, and install the bare binary. Stable and nightly use separate directories but both provide an `opencode` command. If both are installed, the directory earlier in `PATH` wins.

The Linux installer requires `jq`, `curl` or `wget`, and `sha256sum` or `shasum`.

### Stable

Windows x64:

```powershell
irm https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.ps1 | iex
```

Linux x64 or WSL x64:

```bash
curl -fsSL https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.sh | bash
```

Open a new terminal, then run `opencode`.

### Dev nightly

Windows x64:

```powershell
powershell -Command "irm https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install-preview.ps1 | iex"
```

Linux x64 or WSL x64:

```bash
curl -fsSL https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.sh | bash -s -- --preview
```

The nightly binary is installed under `~/.opencode-i18n-preview/bin` on Linux or `%LOCALAPPDATA%\opencode-i18n-preview\bin` on Windows. Re-run the same command to update it.

To select a release tag explicitly, use `--version v2-cn-2.5.1` with `install.sh` or `-Version v2-cn-2.5.1` with `install.ps1`. Add `--preview` / `-Preview` when installing `v2-cn-nightly`.

The legacy `opencode-cli` management tool is no longer published. If it is already installed, re-run the V2 installer above.

For an explicit Windows release tag, invoke the downloaded script block with the parameter:

```powershell
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.ps1' -UseBasicParsing))) -Version v2-cn-2.5.1
```

## Release policy

| Channel | Upstream source | Release tag | Schedule |
|---|---|---|---|
| Stable | Newest stable `v2.x.y` tag | `v2-cn-<version>` | Daily |
| Dev nightly | Latest `dev` commit | `v2-cn-nightly` (prerelease) | Daily, only when the commit changes |

The shared build workflow injects V2 translations, reports translation-gate drift, builds both platforms, and checks the results before publishing:

- Linux: exact `--version` plus a real `serve` startup probe against `/api/info`.
- Windows: PE header and x64 machine validation on the Linux runner; not executed on Windows.
- Both platforms: sampled Chinese strings and SHA-256 checksums.
- Bun follows the upstream root `package.json` `packageManager` field instead of a pinned version.

Translation mismatches are advisory and are recorded in the release notes. Build or smoke-test failures block publication. Stable releases are marked `Latest`; nightly releases remain prereleases.

Changes to the V2 workflows or installers pushed to `main` also rebuild the stable release immediately, so the existing latest release can migrate to the new asset layout.

## Credits and license

This repository continues community work from [1186258278/OpenCodeChineseTranslation](https://github.com/1186258278/OpenCodeChineseTranslation) and [Jarrel2024/OpenCodeChineseTranslation](https://github.com/Jarrel2024/OpenCodeChineseTranslation).

Repository tooling and translation resources are available under the [MIT License](LICENSE). OpenCode itself remains subject to its upstream license.
