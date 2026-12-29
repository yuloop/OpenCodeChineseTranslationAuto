#!/usr/bin/env python3
"""web_i18n_merge.py 的回归测试（仅用标准库，可离线运行）。"""

from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web_i18n_merge as m  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
ASSET = REPO / "web-i18n" / "zh.json"
UPSTREAM_LOCALES = REPO / "packages" / "desktop" / "crates" / "opencode-i18n" / "locales"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class MergeLocalesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="web-i18n-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.locales = self.tmp / "locales"
        write_json(self.locales / "locales.json", {"layers": ["fill", "official", "rune"], "locales": [{"id": "en"}, {"id": "zh"}]})
        write_json(self.locales / "fill" / "en.json", {"a": "A", "c": "Hello {{name}}", "e": "Bye {{name}}", "x": "X", "n": "New upstream key"})
        write_json(
            self.locales / "official" / "en.json",
            {"b": "B", "d": "D", "command.prompt.mode.normal": "Prompt", "prompt.mode.normal": "Prompt"},
        )
        write_json(self.locales / "fill" / "zh.json", {"a": "甲"})
        write_json(
            self.locales / "official" / "zh.json",
            {"b": "乙", "command.prompt.mode.normal": "Prompt", "prompt.mode.normal": "Prompt"},
        )
        self.assets = self.tmp / "assets"
        write_json(
            self.assets / "zh.json",
            {"a": "覆盖甲", "b": "覆盖乙", "c": "你好 {{name}}", "d": "丁", "e": "再见 {{other}}", "x": "叉", "y": "上游没有"},
        )

    def test_adds_only_missing_preserves_existing_and_is_idempotent(self) -> None:
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["added"], ["c", "d", "x"])
        self.assertEqual(result["already"], ["a", "b"])
        self.assertEqual(result["unknown"], ["y"])
        self.assertEqual([x["key"] for x in result["placeholder_mismatch"]], ["e"])
        fill = json.loads((self.locales / "fill" / "zh.json").read_text(encoding="utf-8"))
        self.assertEqual(fill["a"], "甲")  # 已有译文不被覆盖
        self.assertEqual(fill["c"], "你好 {{name}}")
        self.assertEqual(fill["d"], "丁")
        self.assertEqual(fill["x"], "叉")
        self.assertNotIn("e", fill)
        self.assertNotIn("y", fill)
        self.assertNotIn("n", fill)  # 上游新 key 不在词表里：保持英文回退
        official = json.loads((self.locales / "official" / "zh.json").read_text(encoding="utf-8"))
        self.assertEqual(
            official,
            {
                "b": "乙",
                "command.prompt.mode.normal": "提示词",
                "prompt.mode.normal": "提示词",
            },
        )
        self.assertEqual(result["prompt_fixed"], ["command.prompt.mode.normal", "prompt.mode.normal"])

        again = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(again["added"], [])
        self.assertEqual(sorted(again["already"]), ["a", "b", "c", "d", "x"])
        self.assertEqual(again["prompt_fixed"], [])

    def test_prompt_fix_respects_higher_layer_and_en_changes(self) -> None:
        # 高层 rune 已定义 prompt.mode.normal：official 不是有效层，不更正该项
        write_json(self.locales / "rune" / "zh.json", {"prompt.mode.normal": "Prompt"})
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(result["prompt_fixed"], ["command.prompt.mode.normal"])
        official = json.loads((self.locales / "official" / "zh.json").read_text(encoding="utf-8"))
        self.assertEqual(official["command.prompt.mode.normal"], "提示词")
        self.assertEqual(official["prompt.mode.normal"], "Prompt")

        # source locale 值不再是 Prompt：不更正
        write_json(
            self.locales / "official" / "en.json",
            {"b": "B", "d": "D", "command.prompt.mode.normal": "Prompt", "prompt.mode.normal": "Invite"},
        )
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(result["prompt_fixed"], [])
        official = json.loads((self.locales / "official" / "zh.json").read_text(encoding="utf-8"))
        self.assertEqual(official["prompt.mode.normal"], "Prompt")

    def test_prompt_fix_skipped_when_target_already_translated(self) -> None:
        write_json(
            self.locales / "official" / "zh.json",
            {"b": "乙", "command.prompt.mode.normal": "提示词", "prompt.mode.normal": "Prompt"},
        )
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(result["prompt_fixed"], ["prompt.mode.normal"])

    def test_strict_fails_on_placeholder_mismatch(self) -> None:
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=True)
        self.assertEqual(result["status"], "failed:placeholder-mismatch")
        fill = json.loads((self.locales / "fill" / "zh.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(fill), ["a", "c", "d", "x"])

    def test_dry_run_writes_nothing(self) -> None:
        before = (self.locales / "fill" / "zh.json").read_text(encoding="utf-8")
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=True, strict=False)
        self.assertEqual(result["added"], ["c", "d", "x"])
        self.assertEqual((self.locales / "fill" / "zh.json").read_text(encoding="utf-8"), before)

    def test_skips_when_upstream_has_no_web_locales(self) -> None:
        missing = self.tmp / "old-stable"
        missing.mkdir()
        result = m.merge_locales(self.assets, missing / "locales", "zh", dry_run=False, strict=True)
        self.assertEqual(result["status"], "skipped:no-locales")

    def test_skips_when_fill_layer_or_locale_missing(self) -> None:
        write_json(self.locales / "locales.json", {"layers": ["official", "rune"], "locales": [{"id": "en"}, {"id": "zh"}]})
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(result["status"], "skipped:no-fill-layer")
        write_json(self.locales / "locales.json", {"layers": ["fill", "official", "rune"], "locales": [{"id": "en"}, {"id": "zht"}]})
        result = m.merge_locales(self.assets, self.locales, "zh", dry_run=False, strict=False)
        self.assertEqual(result["status"], "skipped:no-locale-zh")


class ShellPatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="web-shell-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        web = self.tmp / "packages" / "desktop" / "apps" / "web"
        web.mkdir(parents=True)
        self.boot = web / "boot.js"
        self.index = web / "index.html"
        self.boot.write_text(
            "\n".join(
                [
                    "window.addEventListener('runepanic', event => {",
                    "  const message = ok",
                    "    : 'An unexpected error interrupted this tab.';",
                    "  heading.textContent = 'OpenCode ran into a problem';",
                    "  body.textContent = 'Reload this tab to continue. Unsaved changes from the last few seconds may need to be re-entered.';",
                    "  btn.textContent = 'Reload';",
                    "});",
                    "    const showBootError = error => {",
                    "      setStatus({ kind: 'error', text: error instanceof Error ? error.message : String(error) });",
                    "      console.error(error);",
                    "    };",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        self.index.write_text(
            "<html><body><noscript>You need to enable JavaScript to run this app.</noscript></body></html>\n",
            encoding="utf-8",
        )

    def test_patches_only_for_zh_and_is_idempotent(self) -> None:
        result = m.patch_shell(self.tmp, "zh", dry_run=False)
        self.assertEqual(result["status"], "applied")
        boot = self.boot.read_text(encoding="utf-8")
        self.assertIn("/^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? '此标签页被意外错误中断。'", boot)
        self.assertIn("/^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? 'OpenCode 遇到问题'", boot)
        self.assertIn("/^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? '重新加载'", boot)
        self.assertIn("'OpenCode ran into a problem'", boot)  # 英文 fallback 保留
        self.assertIn("Build version mismatch while fetching (.+)", boot)
        self.assertIn("获取 ${mismatch[1]} 时版本不匹配（${mismatch[2]}）", boot)
        self.assertIn("console.error(error);", boot)
        index = self.index.read_text(encoding="utf-8")
        self.assertIn("需要启用 JavaScript 才能运行此应用。", index)
        self.assertIn("You need to enable JavaScript to run this app.", index)
        self.assertIn('lang="zh-Hans"', index)

        again = m.patch_shell(self.tmp, "zh", dry_run=False)
        self.assertEqual(again["status"], "already")
        self.assertEqual(self.boot.read_text(encoding="utf-8"), boot)
        self.assertEqual(self.index.read_text(encoding="utf-8"), index)

    def test_does_not_touch_other_locales(self) -> None:
        before_boot = self.boot.read_text(encoding="utf-8")
        before_index = self.index.read_text(encoding="utf-8")
        for locale in ("en", "zht", "ja"):
            result = m.patch_shell(self.tmp, locale, dry_run=False)
            self.assertEqual(result["status"], "skipped:not-zh")
        self.assertEqual(self.boot.read_text(encoding="utf-8"), before_boot)
        self.assertEqual(self.index.read_text(encoding="utf-8"), before_index)

    def test_missing_anchor_leaves_file_untouched(self) -> None:
        self.boot.write_text("console.log('changed upstream');\n", encoding="utf-8")
        before = self.boot.read_text(encoding="utf-8")
        result = m.patch_shell(self.tmp, "zh", dry_run=False)
        self.assertEqual(result["status"], "partial:missing-anchor")
        self.assertEqual(self.boot.read_text(encoding="utf-8"), before)
        # index.html 仍能独立补齐
        self.assertIn("需要启用 JavaScript", self.index.read_text(encoding="utf-8"))

    def test_missing_shell_file_reported_not_already(self) -> None:
        self.boot.unlink()
        result = m.patch_shell(self.tmp, "zh", dry_run=False)
        self.assertEqual(result["status"], "partial:missing-file")
        boot_info = next(f for f in result["files"] if f["path"].endswith("boot.js"))
        self.assertEqual(boot_info["status"], "skipped:missing-file")
        self.assertIn("需要启用 JavaScript", self.index.read_text(encoding="utf-8"))

        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = m.main(["--source", str(self.tmp), "--assets", str(self.tmp / "no-assets")])
        self.assertEqual(code, 0)
        self.assertIn("boot.js 文件缺失", err.getvalue())
        self.assertNotIn("boot.js: already", out.getvalue())

    def test_cli_skips_old_stable_without_web(self) -> None:
        source = self.tmp / "old-stable"
        source.mkdir()
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = m.main(["--source", str(source), "--assets", str(self.tmp / "no-assets")])
        self.assertEqual(code, 0)
        self.assertIn("跳过", out.getvalue())


@unittest.skipUnless(UPSTREAM_LOCALES.is_dir() and ASSET.is_file(), "需要本仓的上游 locales 与 web-i18n/zh.json")
class PinnedV270AssetTests(unittest.TestCase):
    def test_asset_matches_pinned_upstream_keys_and_placeholders(self) -> None:
        manifest = json.loads((UPSTREAM_LOCALES / "locales.json").read_text(encoding="utf-8"))
        source_id = manifest["locales"][0]["id"]
        en = m.merged_strings(UPSTREAM_LOCALES, manifest, source_id)
        asset = json.loads(ASSET.read_text(encoding="utf-8"))
        self.assertEqual(len(asset), 259)
        for key, value in asset.items():
            self.assertIn(key, en, f"资产键不在上游 en：{key}")
            self.assertEqual(m.placeholders(value), m.placeholders(en[key]), f"占位符不一致：{key}")

    def test_merge_into_isolated_copy_fills_every_en_key(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="web-i18n-e2e-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        locales = tmp / "locales"
        shutil.copytree(UPSTREAM_LOCALES, locales)
        result = m.merge_locales(ASSET.parent, locales, "zh", dry_run=False, strict=True)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["added"]), 259)
        self.assertEqual(result["prompt_fixed"], ["command.prompt.mode.normal", "prompt.mode.normal"])
        manifest = json.loads((locales / "locales.json").read_text(encoding="utf-8"))
        source_id = manifest["locales"][0]["id"]
        en = m.merged_strings(locales, manifest, source_id)
        zh = m.merged_strings(locales, manifest, "zh")
        self.assertEqual([k for k in en if k not in zh], [])
        self.assertEqual(zh["command.prompt.mode.normal"], "提示词")
        self.assertEqual(zh["prompt.mode.normal"], "提示词")
        # 再次运行幂等：Prompt 已不是 Prompt，不再更正
        again = m.merge_locales(ASSET.parent, locales, "zh", dry_run=False, strict=True)
        self.assertEqual(again["prompt_fixed"], [])


@unittest.skipUnless((REPO / "packages" / "desktop" / "apps" / "web" / "boot.js").is_file(), "需要本仓上游 Web shell")
class PinnedV270ShellTests(unittest.TestCase):
    def test_actual_web_shell_patches_cleanly_and_keeps_english_fallback(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="web-shell-e2e-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        web = tmp / "packages" / "desktop" / "apps" / "web"
        shutil.copytree(REPO / "packages" / "desktop" / "apps" / "web", web)
        result = m.patch_shell(tmp, "zh", dry_run=False)
        self.assertEqual(result["status"], "applied")
        boot = (web / "boot.js").read_text(encoding="utf-8")
        self.assertIn("/^zh(?:-(?!hant)|$)/i.test(document.documentElement.lang) ? 'OpenCode 遇到问题'", boot)
        self.assertIn("'OpenCode ran into a problem'", boot)
        self.assertIn("'An unexpected error interrupted this tab.'", boot)
        self.assertIn("'Reload'", boot)
        self.assertIn("Build version mismatch while fetching (.+)", boot)
        self.assertIn("获取 ${mismatch[1]} 时版本不匹配（${mismatch[2]}）", boot)
        self.assertIn("console.error(error);", boot)
        index = (web / "index.html").read_text(encoding="utf-8")
        self.assertIn("需要启用 JavaScript 才能运行此应用。", index)
        self.assertIn("You need to enable JavaScript to run this app.", index)


if __name__ == "__main__":
    unittest.main()
