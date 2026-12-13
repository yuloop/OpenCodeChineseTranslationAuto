# OpenCode CLI / TUI 简体中文自动构建

[![CI](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/ci.yml/badge.svg)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/ci.yml)
[![V2 Stable](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-stable.yml/badge.svg)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-stable.yml)
[![V2 Nightly](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-nightly.yml/badge.svg)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/actions/workflows/opencode-cn-v2-nightly.yml)
[![Latest Release](https://img.shields.io/github/v/release/yuloop/OpenCodeChineseTranslationAuto?label=最新版)](https://github.com/yuloop/OpenCodeChineseTranslationAuto/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## 维护范围

本项目只维护 **OpenCode V2**，提供两条相互独立的发布线：

| 通道 | 上游来源 | 本仓库 Release tag | 更新频率 |
|---|---|---|---|
| 正式版 | 最新 `v2.x.y` 稳定 tag | `v2-cn-<version>` | 每天检查一次 |
| dev 日更版 | 上游 `dev` 最新提交 | `v2-cn-nightly`（prerelease） | 每天构建一次，仅在 commit 变化时更新 |

**V1 已退役**：不再构建、不再自动发布，也不再运行 V1 翻译自愈。已有 V1 Release 和 tag 保留作为历史记录。

> 非官方项目，与 OpenCode 官方团队没有隶属关系。账号、模型配置和工作目录格式均沿用官方 OpenCode。

## 支持平台

| 平台 | 正式版 | dev 日更版 |
|---|---:|---:|
| Windows x64 | ✅ | ✅ |
| Linux x64 / WSL x64 | ✅ | ✅ |
| Windows ARM64、macOS、Linux ARM64 | 暂未自动发布 | 暂未自动发布 |

## 快速安装

安装器会从所选 Release 的 `assets` 中唯一匹配对应平台的 V2 二进制，并使用 `SHA256SUMS` 校验后再安装。正式版和日更版安装目录不同，但都会提供 `opencode` 命令；同时安装时，实际生效的是 PATH 中排在前面的目录。

Linux 安装器需要 `jq`、`curl` 或 `wget`，以及 `sha256sum` 或 `shasum`。

### 正式版（推荐）

Windows x64：

```powershell
irm https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.ps1 | iex
```

Linux x64 / WSL x64：

```bash
curl -fsSL https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.sh | bash
```

重新打开终端后运行：

```bash
opencode
```

### dev 日更版

Windows x64：

```powershell
powershell -Command "irm https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install-preview.ps1 | iex"
```

Linux x64 / WSL x64：

```bash
curl -fsSL https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.sh | bash -s -- --preview
```

> 日更版安装到独立目录（Linux `~/.opencode-i18n-preview/bin`，Windows `%LOCALAPPDATA%\opencode-i18n-preview\bin`），不会覆盖正式版。重跑同一命令即可更新。

### 指定版本

```bash
# Linux：安装指定正式版 tag
curl -fsSL https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.sh | bash -s -- --version v2-cn-2.5.1

# Linux：安装指定日更版 tag
curl -fsSL https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.sh | bash -s -- --preview --version v2-cn-nightly
```

```powershell
# Windows：安装指定正式版 tag
& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/yuloop/OpenCodeChineseTranslationAuto/main/install.ps1' -UseBasicParsing))) -Version v2-cn-2.5.1
```

旧版 `opencode-cli` 管理工具不再发布；已安装旧工具的用户请重新运行上面的 V2 安装脚本。

## 自动构建流程

```text
正式版：上游最新 v2.x.y tag ──┐
                            ├─ 注入 V2 中文 → 翻译门禁 → 构建 linux/windows
dev 日更：上游 dev commit ──┘       → --version / PE / serve 冒烟 → SHA256SUMS → Release
```

- 翻译门禁按 100% 目标统计；失配时在 Release 正文中明确告警，但不再阻断整个发布线。
- Linux 产物必须通过 `--version` 和 `serve` 启动冒烟；Windows 产物在 Linux runner 上校验 PE 结构。
- Bun 版本跟随上游根 `package.json` 的 `packageManager`，不再写死。
- 正式版标记为 GitHub `Latest`；dev 日更版始终为 prerelease，不抢占 `Latest`。

### 定时频率（UTC，括号内为北京时间）

| 流水线 | cron | 频率 |
|---|---|---|
| `opencode-cn-sync.yml`（同步上游 dev） | `5 6,14,22 * * *` | 每天 3 次（14:05 / 22:05 / 06:05） |
| `opencode-cn-v2-stable.yml`（V2 正式版） | `41 2 * * *` | 每天 1 次（10:41） |
| `opencode-cn-autoheal.yml`（V2 汉化自愈） | `25 3,15 * * *` | 每天 2 次（11:25 / 23:25） |
| `opencode-cn-v2-nightly.yml`（V2 dev 日更版） | `23 23 * * *` | 每天 1 次（07:23） |

同一通道的构建使用 concurrency 串行执行；定时任务发现正式版已通过新构建验证，或日更版已包含相同上游 commit 时跳过。工作流或安装脚本变更推送到 `main` 时，正式版会立即重建，用于迁移到新的安装方式。

## 许可证

MIT — 与官方 OpenCode 保持一致。

汉化翻译文件由 yuloop 社区维护，遵循原项目的 MIT 许可证。
