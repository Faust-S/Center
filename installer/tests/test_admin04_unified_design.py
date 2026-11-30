"""Regression: Admin Center 0.4 must ship the shared IWXA Setup Core 1.0
and one canonical red mark, not the retired stub/icon placeholders.

This tests source/asset identity; native GUI acceptance is separate.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETUP = ROOT / "installer" / "windows"


class Admin04UnifiedDesign(unittest.TestCase):
    def test_shared_setup_core_1_0_is_the_real_experience(self):
        sources = sorted(SETUP.glob("SetupCore.*.cs"))
        self.assertEqual(len(sources), 11)
        form = (SETUP / "SetupCore.Form.cs").read_text(encoding="utf-8")
        experience = (SETUP / "SetupCore.Experience.cs").read_text(encoding="utf-8")
        unified = (SETUP / "SetupCore.Unified.cs").read_text(encoding="utf-8")
        program = (SETUP / "SetupCore.Program.cs").read_text(encoding="utf-8")
        installer = (SETUP / "SetupCore.Install.cs").read_text(encoding="utf-8")
        stub = (SETUP / "build-stub.ps1").read_text(encoding="utf-8")
        self.assertIn("internal sealed partial class SetupForm", form)
        self.assertIn("BuildExperienceLayout();", form)
        self.assertIn("BuildUnifiedLayout();", experience)
        self.assertIn("private void BuildUnifiedLayout()", unified)
        self.assertIn("priorDataChoices", unified)
        self.assertIn("locationInputs", experience)
        self.assertIn("CopyVerifiedStorage", installer)
        self.assertIn('AssemblyInformationalVersion("1.0.0")', program)
        self.assertIn("if ($sources.Count -ne 11)", stub)
        self.assertIn("/win32manifest:$manifestPath", stub)
        self.assertIn("create-brand-icon.ps1", stub)

    def test_windows_launcher_and_react_use_one_approved_iwxa_red_mark(self):
        official = (SETUP / "iwxa-admin-center.svg").read_bytes()
        self.assertEqual(official, (ROOT / "src/assets/iwxa-admin-center.svg").read_bytes())
        self.assertEqual(official, (ROOT / "public/favicon.svg").read_bytes())
        self.assertIn(b'fill="#EF5350"', official)
        self.assertIn(b'd="M29 14 L51 50 M51 14 L29 50"', official)
        self.assertGreater((ROOT / "src-tauri/icons/icon.ico").stat().st_size, 4096)
        self.assertGreater((ROOT / "src-tauri/icons/icon.png").stat().st_size, 4096)
        self.assertIn(
            "FromArgb(239,83,80)",
            (SETUP / "create-brand-icon.ps1").read_text(encoding="utf-8"),
        )
        app = (ROOT / "src/App.tsx").read_text(encoding="utf-8")
        self.assertIn("import iwxaBrandMark from './assets/iwxa-admin-center.svg?url'", app)
        self.assertIn('src={iwxaBrandMark}', app)
        self.assertNotIn('<svg className="v8-logo"', app)
        self.assertNotIn('fill="#eb4e58"', app)

    def test_product_version_and_desktop_shell_match_prototype(self):
        versions = [
            json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"],
            json.loads((ROOT / "src-tauri/tauri.conf.json").read_text(encoding="utf-8"))["version"],
            json.loads((ROOT / "installer/products/center.json").read_text(encoding="utf-8"))["version"],
        ]
        cargo = (ROOT / "src-tauri/Cargo.toml").read_text(encoding="utf-8")
        # Source package identity is shared by all packaging profiles; the
        # actual displayed value is checked by the browser smoke test.
        version = versions[0]
        self.assertTrue(version)
        self.assertEqual(versions, [version] * 3)
        self.assertIn(f'version = "{version}"', cargo)
        app = (ROOT / "src/App.tsx").read_text(encoding="utf-8")
        product_version = (ROOT / "src/product-version.mjs").read_text(encoding="utf-8")
        theme = (ROOT / "src/admin-v8.css").read_text(encoding="utf-8")
        self.assertIn("import {CENTER_PRODUCT_VERSION} from './product-version.mjs'", app)
        self.assertIn("Версия программы: {CENTER_PRODUCT_VERSION}", app)
        self.assertIn("import packageInfo from '../package.json'", product_version)
        self.assertIn("CENTER_PRODUCT_VERSION=packageInfo.version", product_version)
        self.assertIn('className="v8-page-location"', app)
        self.assertIn('className="v8-profile-mark"', app)
        # 0.6 extends the original rail with the unified navigation layout.
        # Check class tokens on the actual aside, not an exact attribute string.
        rail_classes = [
            set(classes.split())
            for classes in re.findall(r'<aside\b[^>]*\bclassName="([^"]+)"', app)
        ]
        self.assertTrue(
            any({"v8-rail", "v8-unified-nav"} <= classes for classes in rail_classes),
            "The unified navigation must retain the original branded rail",
        )
        self.assertIn(".v8-rail{", theme)
        self.assertIn(".v8-app .v8-unified-nav", theme)
        self.assertIn('className="v8-titlebar"', app)
        self.assertIn('className="v8-inspector-grip"', app)
        self.assertIn("v8-app .main .nested-form", theme)
        self.assertIn(".v8-page-location", theme)
        self.assertNotIn('className="v8-dock-toggle"', app)


if __name__ == "__main__":
    unittest.main()
