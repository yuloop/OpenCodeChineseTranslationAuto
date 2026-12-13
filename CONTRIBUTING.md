# 贡献指南 (Contributing Guide)

感谢你对 OpenCode 中文汉化项目的关注和贡献！为了保持项目代码质量和协作效率，请遵守以下规范。

## 核心架构变更说明

从 v7.3 开始，本项目已全面迁移到 **Go 语言** 开发的 CLI 管理工具。旧的 Node.js/JavaScript 脚本 (`scripts/`) 已被标记为过时，并移入 `legacy/` 目录。

新的 CLI 源码位于 `cli-go/` 目录。

---

## 开发环境搭建

### 1. 基础要求
*   **Go**: v1.21+ (推荐 v1.25+)
*   **Git**: 用于版本控制
*   **Node.js 18+** / **Bun 1.3.8+** (可选): 仅当需要编译 OpenCode 源码时需要

### 2. 目录结构

CLI 统一使用 `~/.opencode-i18n/` 目录：

```
~/.opencode-i18n/
├── bin/              # CLI 工具和 OpenCode 可执行文件
├── opencode/         # OpenCode 源码
└── build/            # 编译输出
```

**本地开发时**，可通过环境变量覆盖：
```bash
export OPENCODE_SOURCE_DIR=/path/to/opencode   # 覆盖源码目录
export OPENCODE_BUILD_DIR=/path/to/bin         # 覆盖编译输出
```

汉化配置已内嵌到二进制文件中，无需外部文件。

### 3. 编译 CLI 工具

```bash
cd cli-go

# 编译当前平台版本
go build -o opencode-cli.exe .

# 运行测试
go test ./...
```

### 4. 交叉编译

我们提供了一键编译脚本：

```bash
# Windows
.\build.ps1

# macOS/Linux
./build.sh
```

---

## 汉化指南

从 v8.5+ 开始，汉化资源已内嵌到 CLI 工具中：

*   汉化 JSON 文件位于 `cli-go/internal/core/assets/opencode-i18n/` 目录下
*   修改后需要重新编译 CLI 工具才能生效
*   验证汉化配置：
    ```bash
    opencode-cli verify --detailed
    ```
*   JSON 文件格式要求：无注释，UTF-8 编码

---

## Git 提交规范 (Commit Convention)

我们遵循 [Angular Commit Message Guidelines](https://github.com/angular/angular/blob/master/CONTRIBUTING.md#commit) 规范。

```
<type>(<scope>): <subject>
```

### Type (类型)
*   **feat**: 新功能 (A new feature)
*   **fix**: 修补 Bug (A bug fix)
*   **docs**: 文档修改 (Documentation only changes)
*   **style**: 代码格式修改 (Changes that do not affect the meaning of the code)
*   **refactor**: 代码重构 (A code change that neither fixes a bug nor adds a feature)
*   **perf**: 性能优化 (A code change that improves performance)
*   **test**: 测试相关 (Adding missing tests or correcting existing tests)
*   **build**: 构建系统或外部依赖变更 (Changes that affect the build system or external dependencies)
*   **ci**: CI 配置文件或脚本修改 (Changes to our CI configuration files and scripts)
*   **chore**: 其他变动 (Other changes that don't modify src or test files)

### Scope (范围)
*   `cli`: Go CLI 工具相关
*   `i18n`: 汉化文件相关
*   `docs`: 文档相关
*   `ci`: GitHub Actions 相关

### 示例
```
feat(cli): add shortcut creation support for deploy command
fix(i18n): correct translation for search panel
docs: update installation guide for go cli
chore: cleanup legacy scripts
```

---

## 版本管理

V2 版本号跟随上游 `packages/cli/package.json`，不需要手动改版本号或创建发布 tag。正式版由稳定 tag 生成 `v2-cn-<version>`，dev 日更版固定使用 `v2-cn-nightly`。

`cli-go/internal/core/version.go` 的 `VERSION` 只管理源码构建工具自身，不代表 OpenCode V2 产品版本。

---

## CI/CD 工作流

本项目只维护 OpenCode V2，V1 工作流与翻译自愈已退役。已有 V1 Release/tag 保留为历史记录。

### V2 正式版

*   **文件**: `.github/workflows/opencode-cn-v2-stable.yml`
*   **触发条件**:
    *   Schedule: 每天检查上游最新 `v2.x.y` 正式版
    *   Workflow Dispatch: 手动指定 `upstream_tag`
*   **产物**: `v2-cn-<version>` 正式 Release，包含 Linux x64 与 Windows x64 二进制

### V2 dev 日更版

*   **文件**: `.github/workflows/opencode-cn-v2-nightly.yml`
*   **触发条件**:
    *   Schedule: 每天检查上游 `dev` 最新 commit
    *   Workflow Dispatch: 手动指定 `upstream_ref`
*   **产物**: `v2-cn-nightly` prerelease，固定 tag 覆盖更新

两条通道共用 `.github/workflows/opencode-cn-v2-build.yml`。Bun 版本跟随上游 `package.json`，翻译门禁失配只告警，Linux `serve` 冒烟和产物校验失败会阻止发布。

```bash
# 构建指定 V2 正式版
gh workflow run opencode-cn-v2-stable.yml -f upstream_tag=v2.5.1

# 构建 dev 日更版
gh workflow run opencode-cn-v2-nightly.yml -f upstream_ref=dev
```

---

再次感谢你的贡献！
