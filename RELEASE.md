# 发布说明

本项目只维护 **OpenCode V2**。V1 工作流和自愈已退役，已有 V1 Release/tag 保留为历史记录。

## 两条发布线

| 通道 | 上游来源 | Release tag | 类型 |
|---|---|---|---|
| 正式版 | 最新 `v2.x.y` 稳定 tag | `v2-cn-<version>` | 正式 Release，标记 `Latest` |
| dev 日更版 | 上游 `dev` 最新 commit | `v2-cn-nightly` | prerelease，固定 tag 覆盖更新 |

正式版和日更版共用 [V2 构建工作流](.github/workflows/opencode-cn-v2-build.yml)，分别由以下入口触发：

- [V2 Stable](.github/workflows/opencode-cn-v2-stable.yml)：每天检查一次，也可手动指定 `upstream_tag`。
- [V2 Nightly](.github/workflows/opencode-cn-v2-nightly.yml)：每天检查 `dev`，也可手动指定 `upstream_ref`。

工作流或安装脚本变更推送到 `main` 时，正式版会立即重建，以便现有 Latest 迁移到新的安装与验证方式。

## 构建与验收

1. 按上游精确 commit 检出源码。
2. 使用上游根 `package.json` 中 `packageManager` 指定的 Bun 版本。
3. 注入 `cli-go/internal/core/assets/opencode-i18n-v2/` 中的 V2 中文翻译。
4. 运行翻译门禁并统计匹配率；失配写进 Release 正文，不阻断构建。
5. 构建 Linux x64 与 Windows x64 二进制。
6. 上游 `dev` 要求 Rune Web 时，先构建 `packages/desktop/apps/web` 的 wasm 资源并嵌入二进制；正式版若上游无此要求则跳过。
7. Linux 校验精确版本号并启动 `serve`，探测 `/api/info`；Windows 校验 PE 头和 x64 架构。
8. 校验中文落地，生成 `SHA256SUMS`，通过后才发布。

翻译失配是可接受的已知降级；二进制无法启动、版本不符或校验失败会阻止发布。

自愈只修改 `cli-go/internal/core/assets/opencode-i18n-v2/`；若布局探测误判导致改动落到已退役的 V1 目录，工作流会回滚并失败，不会静默提交。

## 手动发布

在 GitHub Actions 页面选择对应工作流 → **Run workflow**：

```bash
# 正式版：构建指定 V2 稳定 tag
gh workflow run opencode-cn-v2-stable.yml -f upstream_tag=v2.5.1

# dev 日更版：构建 dev 或指定 commit
gh workflow run opencode-cn-v2-nightly.yml -f upstream_ref=dev
```

同一正式版 tag 重跑会覆盖附件并刷新说明；日更版固定使用 `v2-cn-nightly`，只保留最新一个日更 Release。不要把未经验证的分支名传给正式版入口。

## 产物

| 文件 | 说明 |
|---|---|
| `opencode-v2-<asset-tag>-linux-x64` | Linux x64 汉化二进制；正式版为上游 tag，日更版为 `nightly` |
| `opencode-v2-<asset-tag>-windows-x64` | Windows x64 PE 二进制；在 Windows 上重命名为 `.exe` 后运行 |
| `SHA256SUMS` | 两个二进制的 SHA-256 摘要 |

Release tag 与资产名中的 `<asset-tag>` 不一定相同，安装器通过 Release JSON 的 `assets` 匹配，不自行拼接。

## 翻译资产维护

V2 翻译资源位于 `cli-go/internal/core/assets/opencode-i18n-v2/`。上游文案变化导致失配时，可等待 `opencode-cn-autoheal.yml` 自动修复，也可人工补锚点。修改后可手动重跑对应通道：

```bash
OPENCODE_SOURCE_DIR=/path/to/upstream opencode-cli apply --dry-run --strict --min-match-rate 1
OPENCODE_SOURCE_DIR=/path/to/upstream opencode-cli verify --dry-run
```
