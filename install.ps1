# Install the OpenCode V2 Chinese stable or nightly binary on Windows x64.
param(
    [string]$Version = "",
    [switch]$Preview
)

$ErrorActionPreference = "Stop"
# install-preview.ps1 may set this before invoking the script block.
$IsPreview = $Preview -or [bool]$script:Preview
$Repo = if ($env:OPENCODE_I18N_REPO) { $env:OPENCODE_I18N_REPO } else { "yuloop/OpenCodeChineseTranslationAuto" }
if ($Repo -cnotmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') {
    throw "OPENCODE_I18N_REPO 必须使用 owner/repository 格式。"
}

try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    $OutputEncoding = [System.Text.Encoding]::UTF8
} catch {
    # Older hosts can continue with their current console encoding.
}

if (-not [Environment]::Is64BitOperatingSystem) {
    throw "仅支持 64 位 Windows。"
}
if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64" -or $env:PROCESSOR_ARCHITEW6432 -eq "ARM64") {
    throw "当前自动发布暂不提供 Windows ARM64，请使用 Windows x64 或 WSL x64。"
}

if ($Version) {
    if ($IsPreview -and $Version -cne "v2-cn-nightly") {
        throw "预览版 tag 必须为 v2-cn-nightly。"
    }
    if (-not $IsPreview -and $Version -cnotmatch '^v2-cn-2\.[0-9]+\.[0-9]+$') {
        throw "正式版 tag 必须为 v2-cn-2.x.y。"
    }
    $ApiUrl = "https://api.github.com/repos/$Repo/releases/tags/$Version"
} elseif ($IsPreview) {
    $ApiUrl = "https://api.github.com/repos/$Repo/releases/tags/v2-cn-nightly"
} else {
    $ApiUrl = "https://api.github.com/repos/$Repo/releases/latest"
}

$Release = Invoke-RestMethod `
    -Headers @{ Accept = "application/vnd.github+json"; "User-Agent" = "opencode-i18n-installer" } `
    -Uri $ApiUrl
if ($Version -and $Release.tag_name -cne $Version) {
    throw "请求 $Version，但 GitHub 返回了 $($Release.tag_name)。"
}
$Version = $Release.tag_name
if ($IsPreview) {
    if ($Version -cne "v2-cn-nightly" -or $Release.prerelease -ne $true -or $Release.draft -ne $false -or $Release.body -notlike '*linux serve 冒烟通过*') {
        throw "所选 Release 不是已发布的 v2-cn-nightly 预发布版。"
    }
} elseif ($Version -cnotmatch '^v2-cn-2\.[0-9]+\.[0-9]+$' -or $Release.prerelease -ne $false -or $Release.draft -ne $false -or $Release.body -notlike '*linux serve 冒烟通过*') {
    throw "所选 Release 不是已发布的 V2 正式版（v2-cn-2.x.y）。"
}

$Assets = @($Release.assets | Where-Object { $_.name -cmatch '^opencode-v2-[A-Za-z0-9._-]+-windows-x64$' })
if ($Assets.Count -ne 1) {
    throw "Release 必须包含且只能包含一个 Windows x64 V2 二进制文件。"
}
$AssetName = $Assets[0].name
$InstallDir = if ($IsPreview) {
    Join-Path $env:LOCALAPPDATA "opencode-i18n-preview"
} else {
    Join-Path $env:USERPROFILE ".opencode-i18n"
}
$BinDir = Join-Path $InstallDir "bin"
$ExePath = Join-Path $BinDir "opencode.exe"
$BaseUrl = "https://github.com/$Repo/releases/download/$Version"
$TempRoot = Join-Path ([IO.Path]::GetTempPath()) ("opencode-i18n-" + [guid]::NewGuid().ToString("N"))
$TempExe = Join-Path $TempRoot $AssetName
$TempSums = Join-Path $TempRoot "SHA256SUMS"
$StagedExe = $null
New-Item -ItemType Directory -Path $TempRoot | Out-Null

try {
    Write-Host "下载 $Repo $Version ($AssetName)..." -ForegroundColor Yellow
    Invoke-WebRequest -Uri "$BaseUrl/$AssetName" -OutFile $TempExe -UseBasicParsing
    Invoke-WebRequest -Uri "$BaseUrl/SHA256SUMS" -OutFile $TempSums -UseBasicParsing

    $Pattern = "^([0-9a-fA-F]{64})\s+\*?$([regex]::Escape($AssetName))$"
    $ChecksumLines = @(Get-Content -LiteralPath $TempSums | Where-Object { $_ -cmatch "\s+\*?$([regex]::Escape($AssetName))$" })
    if ($ChecksumLines.Count -ne 1) {
        throw "SHA256SUMS 中必须恰好包含一条 $AssetName 的有效校验值。"
    }
    $ChecksumMatch = [regex]::Match($ChecksumLines[0], $Pattern)
    if (-not $ChecksumMatch.Success) {
        throw "SHA256SUMS 中 $AssetName 的校验值格式无效。"
    }
    $Expected = $ChecksumMatch.Groups[1].Value.ToLowerInvariant()
    $Actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $TempExe).Hash.ToLowerInvariant()
    if ($Expected -ne $Actual) {
        throw "SHA-256 校验失败。期望 $Expected，实际 $Actual"
    }

    New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
    $StagedExe = Join-Path $BinDir (".opencode-install-" + [guid]::NewGuid().ToString("N") + ".exe")
    Copy-Item -LiteralPath $TempExe -Destination $StagedExe
    $Backup = "$ExePath.old"
    if (Test-Path -LiteralPath $ExePath) {
        if (Test-Path -LiteralPath $Backup) {
            Remove-Item -Force -LiteralPath $Backup
        }
        Copy-Item -Force -LiteralPath $ExePath -Destination $Backup
    }
    try {
        Move-Item -Force -LiteralPath $StagedExe -Destination $ExePath
        $StagedExe = $null
    } catch {
        throw "替换失败；原文件或其备份仍保留。请关闭正在运行的 OpenCode 后重试。`n$($_.Exception.Message)"
    }
} finally {
    if ($StagedExe -and (Test-Path -LiteralPath $StagedExe)) {
        Remove-Item -Force -LiteralPath $StagedExe
    }
    if (Test-Path -LiteralPath $TempRoot) {
        Remove-Item -Recurse -Force -LiteralPath $TempRoot
    }
}

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
$PathEntries = @($UserPath -split ";" | Where-Object { $_ })
if ($PathEntries -notcontains $BinDir) {
    $NewPath = (@($BinDir) + $PathEntries) -join ";"
    [Environment]::SetEnvironmentVariable("Path", $NewPath, "User")
}

Write-Host "安装完成：$ExePath" -ForegroundColor Green
Write-Host "重新打开终端后运行：opencode。正式版与预览版目录隔离，实际运行版本取决于 PATH 顺序。" -ForegroundColor Cyan
Write-Host "直接运行本次安装：$ExePath" -ForegroundColor Cyan
