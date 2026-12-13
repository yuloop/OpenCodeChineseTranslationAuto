# opencode-cli

`opencode-cli` 是 OpenCode V2 汉化版的源码构建与翻译工具。它可以取得上游源码、应用内嵌翻译、验证规则和编译。V1 管理工具及其预编译下载已退役；安装正式版或 dev 日更版请使用仓库根目录的 `install.sh` / `install.ps1`。

## 常用命令

```text
opencode-cli update
opencode-cli apply
opencode-cli verify
opencode-cli build
opencode-cli deploy
```

CI 中使用严格门禁：

```bash
opencode-cli apply --dry-run --strict --min-match-rate 1
opencode-cli verify --dry-run
```

## 开发

```bash
go test ./...
go vet ./...
go build -o ../dist/opencode-cli .
```

默认从 `yuloop/OpenCodeChineseTranslationAuto` 获取源码。派生仓库可通过环境变量覆盖：

```bash
export OPENCODE_I18N_REPO=owner/repository
```

Windows PowerShell 使用 `$env:OPENCODE_I18N_REPO = "owner/repository"`。
