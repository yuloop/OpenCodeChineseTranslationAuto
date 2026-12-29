#!/usr/bin/env python3
"""把本仓维护的 Web 中文词表合并进上游检出目录的 fill 层，并补 Web shell 静态文案。

用法：
    python3 scripts/web_i18n_merge.py --source build/upstream \
        --assets web-i18n [--locale zh] [--dry-run] [--strict]

行为（面向 CI 的「最薄接入」）：
  * 主写入上游 `packages/desktop/crates/opencode-i18n/locales/fill/<locale>.json`，
    即层序 fill → official → intl → rune 中最低的 fill 层；已有 official/intl/rune
    译文不会被覆盖。
  * 只补「上游 source locale（manifest 首项）有、当前合并后的 zh 没有」的键；上游
    新增/改名的键不会被本仓强行添加，缺失时保持英文回退，不阻断构建。
  * 占位符（`{{name}}`）与 source locale 不一致的条目跳过并告警；`--strict` 时视为失败。
  * 仅两键的 Prompt 最小更正：`command.prompt.mode.normal`、`prompt.mode.normal`
    当且仅当它们位于 official 层、当前合并后的 source locale 与 zh 都仍为 `Prompt`
    时，把 `official/zh.json` 的这两项改为“提示词”；上游已翻译/改词/移层即跳过。
  * 仅当 `--source` 指向的检出含 Web shell 时，按 zh 条件补 `apps/web/boot.js` 的
    崩溃恢复界面与启动错误展示（其他语言保留原英文 fallback）；`apps/web/index.html`
    的无 JS 提示为双语例外：英文原句 + 中文 `<span lang="zh-Hans">`（无 JS 时无法
    探测语言，因此其他语言也会看到补充的中文）。找不到对应原文或文件时跳过并告警，
    不阻断构建（非 `--strict`）。
  * 上游没有 Web 语言目录（旧稳定版无 Rune Web）时直接跳过，退出码 0。

默认只做增量合并，可重复运行（幂等）。不修改 locales.json、PWA manifest/sw.js 或
除上述 fill/两键 Prompt/boot.js/index.html 之外的上游源码。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")
DEFAULT_LOCALES = Path("packages/desktop/crates/opencode-i18n/locales")
# 仅两键的最小 Prompt 更正；不引入通用 overrides。
PROMPT_KEYS = ("command.prompt.mode.normal", "prompt.mode.normal")
PROMPT_SOURCE = "Prompt"
PROMPT_ZH = "提示词"

# 仅 zh 生效的 Web shell 静态文案（其他语言保留原 fallback）。
BOOT_PATCHES = [
    (
        "    : 'An unexpected error interrupted this tab.';",
        "    : /^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? '此标签页被意外错误中断。' : 'An unexpected error interrupted this tab.';",
    ),
    (
        "  heading.textContent = 'OpenCode ran into a problem';",
        "  heading.textContent = /^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? 'OpenCode 遇到问题' : 'OpenCode ran into a problem';",
    ),
    (
        "  body.textContent = 'Reload this tab to continue. Unsaved changes from the last few seconds may need to be re-entered.';",
        "  body.textContent = /^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? '请重新加载此标签页以继续。最近几秒内未保存的更改可能需要重新输入。' : 'Reload this tab to continue. Unsaved changes from the last few seconds may need to be re-entered.';",
    ),
    (
        "  btn.textContent = 'Reload';",
        "  btn.textContent = /^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? '重新加载' : 'Reload';",
    ),
    (
        """    const showBootError = error => {
      setStatus({ kind: 'error', text: error instanceof Error ? error.message : String(error) });
      console.error(error);
    };""",
        """    const showBootError = error => {
      const raw = error instanceof Error ? error.message : String(error);
      const mismatch = /^Build version mismatch while fetching (.+) \\((\\d+)\\)$/.exec(raw);
      const text = mismatch && /^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang)
        ? `获取 ${mismatch[1]} 时版本不匹配（${mismatch[2]}）`
        : raw;
      setStatus({ kind: 'error', text });
      console.error(error);
    };""",
    ),
]
INDEX_PATCHES = [
    (
        "<noscript>You need to enable JavaScript to run this app.</noscript>",
        '<noscript>You need to enable JavaScript to run this app. <span lang="zh-Hans">需要启用 JavaScript 才能运行此应用。</span></noscript>',
    ),
]


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_json_atomic(path: Path, data: dict) -> None:
    write_text_atomic(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def merged_strings(locales_dir: Path, manifest: dict, locale: str) -> dict:
    merged: dict[str, str] = {}
    for layer in manifest.get("layers", []):
        if not isinstance(layer, str):
            continue
        path = locales_dir / layer / f"{locale}.json"
        if not path.is_file():
            continue
        for key, value in load_json(path).items():
            if isinstance(value, str):
                merged[key] = value
    return merged


def placeholders(text: str) -> Counter:
    return Counter(PLACEHOLDER.findall(text))


def patch_file(path: Path, patches: list[tuple[str, str]], dry_run: bool) -> dict:
    """按 (old, new) 补丁一个文件；整文件要么全部应用，要么因缺失跳过。"""
    info = {"path": str(path), "status": "skipped:missing-file", "applied": 0, "already": 0, "missing": []}
    if not path.is_file():
        return info
    text = path.read_text(encoding="utf-8")
    pending = []
    for old, new in patches:
        if new in text:
            info["already"] += 1
        elif old in text:
            pending.append((old, new))
        else:
            info["missing"].append(old)
    if info["missing"]:
        info["status"] = "skipped:missing-anchor"
        return info
    if not pending:
        info["status"] = "already"
        return info
    updated = text
    for old, new in pending:
        updated = updated.replace(old, new, 1)
    info["applied"] = len(pending)
    info["status"] = "would-apply" if dry_run else "applied"
    if not dry_run:
        write_text_atomic(path, updated)
    return info


def fix_prompt_labels(
    locales_dir: Path,
    manifest: dict,
    source_id: str,
    locale: str,
    source_merged: dict,
    target_merged: dict,
    dry_run: bool,
) -> dict:
    """两键最小更正：仅当 official 层明确承载、且合并后的 source/zh 都仍为 Prompt。"""
    result = {"fixed": [], "path": None}
    if locale != "zh" or source_id == locale:
        return result
    layers = [layer for layer in manifest.get("layers", []) if isinstance(layer, str)]
    if "official" not in layers:
        return result
    official_target_path = locales_dir / "official" / f"{locale}.json"
    official_source_path = locales_dir / "official" / f"{source_id}.json"
    if not official_target_path.is_file() or not official_source_path.is_file():
        return result
    official_target = load_json(official_target_path)
    official_source = load_json(official_source_path)
    if not isinstance(official_target, dict) or not isinstance(official_source, dict):
        return result

    higher_layers = layers[layers.index("official") + 1 :]

    def defined_higher(key: str, loc: str) -> bool:
        for layer in higher_layers:
            path = locales_dir / layer / f"{loc}.json"
            if not path.is_file():
                continue
            data = load_json(path)
            if isinstance(data, dict) and isinstance(data.get(key), str):
                return True
        return False

    changed = False
    for key in PROMPT_KEYS:
        if (
            source_merged.get(key) != PROMPT_SOURCE
            or target_merged.get(key) != PROMPT_SOURCE
            or official_source.get(key) != PROMPT_SOURCE
            or official_target.get(key) != PROMPT_SOURCE
            or defined_higher(key, source_id)
            or defined_higher(key, locale)
        ):
            continue
        official_target[key] = PROMPT_ZH
        result["fixed"].append(key)
        changed = True

    result["path"] = str(official_target_path)
    if changed and not dry_run:
        write_json_atomic(official_target_path, official_target)
    return result


def merge_locales(assets: Path, locales_dir: Path, locale: str, dry_run: bool, strict: bool) -> dict:
    result = {
        "status": "ok",
        "added": [],
        "already": [],
        "unknown": [],
        "placeholder_mismatch": [],
        "prompt_fixed": [],
        "fill_path": None,
        "prompt_path": None,
    }

    if not locales_dir.is_dir():
        result["status"] = "skipped:no-locales"
        return result

    manifest_path = locales_dir / "locales.json"
    if not manifest_path.is_file():
        result["status"] = "skipped:no-manifest"
        return result
    manifest = load_json(manifest_path)
    layers = [layer for layer in manifest.get("layers", []) if isinstance(layer, str)]
    if "fill" not in layers:
        result["status"] = "skipped:no-fill-layer"
        return result
    locale_ids = [entry.get("id") for entry in manifest.get("locales", []) if isinstance(entry, dict)]
    if not locale_ids or locale not in locale_ids:
        result["status"] = f"skipped:no-locale-{locale}"
        return result
    source_id = locale_ids[0]

    asset_path = assets / f"{locale}.json"
    if not asset_path.is_file():
        raise FileNotFoundError(f"缺少 Web 中文词表：{asset_path}")
    asset = load_json(asset_path)
    if not isinstance(asset, dict):
        raise ValueError(f"{asset_path} 必须是 JSON 对象")
    for key, value in asset.items():
        if not isinstance(key, str) or not isinstance(value, str) or not value:
            raise ValueError(f"{asset_path} 存在非字符串或空译文：{key!r}")

    en = merged_strings(locales_dir, manifest, source_id)
    zh = merged_strings(locales_dir, manifest, locale)
    fill_path = locales_dir / "fill" / f"{locale}.json"
    fill = load_json(fill_path) if fill_path.is_file() else {}
    if not isinstance(fill, dict):
        raise ValueError(f"{fill_path} 必须是 JSON 对象")

    additions: dict[str, str] = {}
    for key in sorted(asset):
        value = asset[key]
        if key not in en:
            result["unknown"].append(key)
            continue
        if key in zh:
            result["already"].append(key)
            continue
        expected, actual = placeholders(en[key]), placeholders(value)
        if expected != actual:
            result["placeholder_mismatch"].append(
                {"key": key, "expected": sorted(expected.elements()), "actual": sorted(actual.elements())}
            )
            continue
        additions[key] = value

    result["added"] = sorted(additions)
    result["fill_path"] = str(fill_path)
    if additions and not dry_run:
        fill.update(additions)
        write_json_atomic(fill_path, fill)

    prompt_result = fix_prompt_labels(locales_dir, manifest, source_id, locale, en, zh, dry_run)
    result["prompt_fixed"] = sorted(prompt_result["fixed"])
    result["prompt_path"] = prompt_result["path"]

    if strict and result["placeholder_mismatch"]:
        result["status"] = "failed:placeholder-mismatch"
    return result


def patch_shell(source: Path, locale: str, dry_run: bool) -> dict:
    """补上游 Web shell 中可确定的静态文案（仅 zh，且只在锚点存在时应用）。"""
    result = {"status": "skipped:not-zh", "files": []}
    if locale != "zh":
        return result
    web_dir = source / "packages/desktop/apps/web"
    if not web_dir.is_dir():
        result["status"] = "skipped:no-web-shell"
        return result
    files = [
        patch_file(web_dir / "boot.js", BOOT_PATCHES, dry_run),
        patch_file(web_dir / "index.html", INDEX_PATCHES, dry_run),
    ]
    result["files"] = files
    if any(file["status"] == "skipped:missing-anchor" for file in files):
        result["status"] = "partial:missing-anchor"
    elif any(file["status"] == "skipped:missing-file" for file in files):
        result["status"] = "partial:missing-file"
    elif any(file["status"] == "would-apply" for file in files):
        result["status"] = "would-apply"
    elif any(file["status"] == "applied" for file in files):
        result["status"] = "applied"
    else:
        result["status"] = "already"
    return result


def main(argv: list[str] | None = None) -> int:
    repo = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Merge the repository's Web zh translations into upstream fill/zh.json")
    parser.add_argument("--source", help="上游检出目录（默认 build/upstream）", default=None)
    parser.add_argument("--locales", help="直接指定 locales 目录（优先于 --source 下的默认路径）", default=None)
    parser.add_argument("--assets", help="本仓词表目录（默认 web-i18n）", default=str(repo / "web-i18n"))
    parser.add_argument("--locale", default="zh", help="目标 locale id（默认 zh）")
    parser.add_argument("--dry-run", action="store_true", help="只计算不写入")
    parser.add_argument("--strict", action="store_true", help="占位符不一致或 Web shell 锚点缺失时以非零退出")
    args = parser.parse_args(argv)

    source = Path(args.source) if args.source else (None if args.locales else Path("build/upstream"))
    locales_dir = Path(args.locales) if args.locales else (source / DEFAULT_LOCALES if source else None)
    assets = Path(args.assets)

    try:
        locale_result = merge_locales(assets, locales_dir, args.locale, args.dry_run, args.strict) if locales_dir else {"status": "skipped:no-locales"}
        shell_result = patch_shell(source, args.locale, args.dry_run) if source else {"status": "skipped:no-source", "files": []}
    except Exception as exc:  # noqa: BLE001 - CI 需要明确的一行错误
        print(f"[web-i18n] 失败：{exc}", file=sys.stderr)
        return 1

    failed = locale_result["status"].startswith("failed:")
    locale_skipped = locale_result["status"].startswith("skipped:")
    if locale_skipped:
        print(f"[web-i18n] 语言层跳过（{locale_result['status']}）：{locales_dir}")
    else:
        mode = "dry-run" if args.dry_run else "applied"
        print(
            f"[web-i18n] {mode}: 新增 {len(locale_result['added'])}，已有译文 {len(locale_result['already'])}，"
            f"上游不存在 {len(locale_result['unknown'])}，占位符不一致 {len(locale_result['placeholder_mismatch'])}，"
            f"Prompt 更正 {len(locale_result['prompt_fixed'])}；目标 {locale_result['fill_path']}"
        )
        if locale_result["prompt_fixed"]:
            print(
                f"[web-i18n] Prompt 最小更正（official/{args.locale}.json）："
                + ", ".join(locale_result["prompt_fixed"])
            )
        if locale_result["unknown"]:
            preview = ", ".join(locale_result["unknown"][:5])
            more = " …" if len(locale_result["unknown"]) > 5 else ""
            print(f"[web-i18n] 忽略上游已移除/改名的键（保持英文回退）：{preview}{more}")
        for item in locale_result["placeholder_mismatch"]:
            print(
                f"[web-i18n] 占位符不一致，跳过：{item['key']} 期望 {item['expected']} 实际 {item['actual']}",
                file=sys.stderr,
            )

    shell_skipped = shell_result["status"].startswith("skipped:")
    if shell_skipped:
        print(f"[web-i18n] Web shell 跳过（{shell_result['status']}）")
    else:
        for file in shell_result["files"]:
            name = Path(file["path"]).name
            if file["status"] == "skipped:missing-anchor":
                print(f"[web-i18n] Web shell {name} 未找到锚点，保持原样（跳过）", file=sys.stderr)
            elif file["status"] == "skipped:missing-file":
                print(f"[web-i18n] Web shell {name} 文件缺失，跳过", file=sys.stderr)
            else:
                print(f"[web-i18n] Web shell {name}: {file['status']}（补 {file['applied']} 处，已存在 {file['already']} 处）")
        if shell_result["status"] in ("partial:missing-anchor", "partial:missing-file"):
            failed = failed or args.strict

    if failed:
        print("[web-i18n] 失败（strict）", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
