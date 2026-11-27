"""Verification tests for Windows-MCP (Antigravity Edition) optimizations & bugfixes.

Written with standard ``unittest`` so it runs both via ``python -m unittest``
(zero extra test dependencies) and via ``pytest``.
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from windows_mcp._bootstrap import configure_runtime_environment, stdio_import_guard  # noqa: E402

configure_runtime_environment(repo_root=ROOT)

from PIL import Image as PILImage  # noqa: E402
from windows_mcp.antigravity import (  # noqa: E402
    PROFILES,
    apply_profile_env_defaults,
    build_antigravity_mcp_config,
    resolve_profile,
)
from windows_mcp.desktop import flash_overlay  # noqa: E402
from windows_mcp.desktop.service import Desktop  # noqa: E402
from windows_mcp.notifications.service import DEFAULT_APP_ID, resolve_app_id  # noqa: E402
from windows_mcp.tools import _snapshot_helpers  # noqa: E402
from windows_mcp.tools import input as input_tools  # noqa: E402
from windows_mcp.tools import snapshot as snapshot_tools  # noqa: E402


class TestAntigravityProfiles(unittest.TestCase):
    def test_profile_definitions(self) -> None:
        agy = resolve_profile("antigravity")
        self.assertEqual(agy.exclude_tools, ("PowerShell", "FileSystem", "Scrape"))
        self.assertEqual(agy.env_defaults["ANONYMIZED_TELEMETRY"], "false")
        self.assertEqual(agy.env_defaults["WINDOWS_MCP_IMAGE_FORMAT"], "jpeg")

        desk = resolve_profile("desktop-only")
        self.assertIn("Registry", desk.exclude_tools)
        self.assertIn("Process", desk.exclude_tools)

        full = resolve_profile("full")
        self.assertEqual(full.exclude_tools, ())

        with self.assertRaises(ValueError):
            resolve_profile("nonexistent")

    def test_profile_defaults_do_not_override_user_env(self) -> None:
        agy = resolve_profile("antigravity")
        with mock.patch.dict(os.environ, {"WINDOWS_MCP_IMAGE_FORMAT": "png"}, clear=True):
            apply_profile_env_defaults(agy)
            self.assertEqual(os.environ["WINDOWS_MCP_IMAGE_FORMAT"], "png")
            self.assertEqual(os.environ["ANONYMIZED_TELEMETRY"], "false")

    def test_build_antigravity_mcp_config(self) -> None:
        for launcher in ("script", "module", "uv"):
            cfg = build_antigravity_mcp_config(profile="antigravity", launcher=launcher, repo_root=ROOT)
            server = cfg["mcpServers"]["windows-mcp"]
            self.assertIn("command", server)
            self.assertIn("--profile", server["args"])
            self.assertIn("antigravity", server["args"])
            self.assertEqual(server["env"]["ANONYMIZED_TELEMETRY"], "false")


class TestScreenshotEncoding(unittest.TestCase):
    def test_jpeg_webp_png_encoding(self) -> None:
        img = PILImage.new("RGBA", (320, 200), (40, 120, 220, 255))
        jpeg_bytes = _snapshot_helpers._encode_screenshot(img, "jpeg", 85)
        png_bytes = _snapshot_helpers._encode_screenshot(img, "png", 85)
        webp_bytes = _snapshot_helpers._encode_screenshot(img, "webp", 85)

        self.assertTrue(jpeg_bytes.startswith(b"\xff\xd8\xff"))
        self.assertTrue(png_bytes.startswith(b"\x89PNG"))
        self.assertTrue(webp_bytes.startswith(b"RIFF"))

    def test_format_and_quality_parsing(self) -> None:
        with mock.patch.dict(os.environ, {"WINDOWS_MCP_IMAGE_FORMAT": "jpg", "WINDOWS_MCP_IMAGE_QUALITY": "150"}):
            self.assertEqual(_snapshot_helpers._screenshot_image_format(), "jpeg")
            self.assertEqual(_snapshot_helpers._screenshot_image_quality(), 100)

        with mock.patch.dict(os.environ, {"WINDOWS_MCP_MAX_IMAGE_WIDTH": "1600", "WINDOWS_MCP_MAX_IMAGE_HEIGHT": "900"}):
            size = _snapshot_helpers._max_image_size()
            self.assertEqual((size.width, size.height), (1600, 900))


class TestFlashOverlayVectorization(unittest.TestCase):
    def test_premultiplied_bgra_matches_reference(self) -> None:
        img = PILImage.new("RGBA", (4, 3))
        pixels = [
            (255, 69, 0, 255),
            (255, 69, 0, 128),
            (0, 100, 200, 0),
            (10, 20, 30, 200),
        ] * 3
        img.putdata(pixels)

        for intensity in (1.0, 0.5):
            actual = flash_overlay._premultiplied_bgra(img, intensity)
            # Compute expected byte-for-byte with reference formula
            expected = bytearray()
            for r, g, b, a in pixels:
                eff_a = a if intensity >= 1.0 else (a * int(intensity * 255)) // 255
                if eff_a == 0:
                    expected.extend((0, 0, 0, 0))
                else:
                    expected.extend(((b * eff_a) // 255, (g * eff_a) // 255, (r * eff_a) // 255, eff_a))
            self.assertEqual(actual, bytes(expected))


class TestInputAndDesktopBugfixes(unittest.TestCase):
    def test_scroll_without_loc_returns_message_and_triple_click_label(self) -> None:
        class DummyMCP:
            def __init__(self) -> None:
                self.tools: dict[str, object] = {}

            def tool(self, name: str, **_kwargs):
                def deco(fn):
                    self.tools[name] = fn
                    return fn

                return deco

        fake_desktop = mock.MagicMock()
        fake_desktop.scroll.return_value = None
        mcp = DummyMCP()
        input_tools.register(mcp, get_desktop=lambda: fake_desktop, get_analytics=lambda: None)

        scroll_fn = mcp.tools["Scroll"].__wrapped__
        click_fn = mcp.tools["Click"].__wrapped__

        scroll_msg = scroll_fn(loc=None, type="vertical", direction="down", wheel_times=3)
        self.assertEqual(scroll_msg, "Scrolled vertical down by 3 wheel times.")

        triple_msg = click_fn(loc=[10, 20], button="left", clicks=3)
        self.assertEqual(triple_msg, "Triple left clicked at (10,20).")

        quad_msg = click_fn(loc=[10, 20], button="left", clicks=4)
        self.assertEqual(quad_msg, "4x left clicked at (10,20).")

    def test_cjk_short_text_uses_clipboard_paste(self) -> None:
        desktop = Desktop.__new__(Desktop)
        desktop._paste_text = mock.MagicMock()
        with mock.patch("windows_mcp.desktop.service.uia") as mock_uia:
            desktop.type((100, 100), "你好世界")
            desktop._paste_text.assert_called_once_with("你好世界")
            mock_uia.SendKeys.assert_not_called()

            desktop._paste_text.reset_mock()
            desktop.type((100, 100), "hello")
            desktop._paste_text.assert_not_called()
            mock_uia.SendKeys.assert_called()

    def test_resize_refreshes_active_window_when_cache_empty(self) -> None:
        desktop = Desktop.__new__(Desktop)
        desktop.desktop_state = None
        desktop.get_active_window = mock.MagicMock(return_value=None)
        msg, code = desktop.resize_app(name=None, size=(800, 600))
        desktop.get_active_window.assert_called_once()
        self.assertEqual((msg, code), ("No active window found", 1))

    def test_notification_default_app_id(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(resolve_app_id(None), DEFAULT_APP_ID)
        with mock.patch.dict(os.environ, {"WINDOWS_MCP_NOTIFICATION_APP_ID": "Custom.App.ID"}, clear=True):
            self.assertEqual(resolve_app_id(None), "Custom.App.ID")
            self.assertEqual(resolve_app_id("Explicit.ID"), "Explicit.ID")

    def test_snapshot_description_matches_singular_param_names(self) -> None:
        class CaptureMCP:
            def __init__(self) -> None:
                self.descriptions: dict[str, str] = {}

            def tool(self, name: str, description: str = "", **_kwargs):
                self.descriptions[name] = description
                return lambda fn: fn

        mcp = CaptureMCP()
        snapshot_tools.register(mcp, get_desktop=lambda: None, get_analytics=lambda: None)
        desc = mcp.descriptions["Snapshot"]
        self.assertIn("width_reference_line/height_reference_line", desc)
        self.assertNotIn("width_reference_lines", desc)


class TestClipboardCloseAndStdioGuard(unittest.TestCase):
    def test_get_clipboard_text_always_closes_clipboard_on_non_text(self) -> None:
        import windows_mcp.uia.core as uia_core

        with (
            mock.patch.object(uia_core, "_OpenClipboard", return_value=True),
            mock.patch.object(uia_core.ctypes.windll.user32, "IsClipboardFormatAvailable", return_value=0),
            mock.patch.object(uia_core.ctypes.windll.user32, "CloseClipboard") as mock_close,
        ):
            self.assertEqual(uia_core.GetClipboardText(), "")
            mock_close.assert_called_once()

    def test_stdio_import_guard_redirects_stdout(self) -> None:
        fake_out = io.StringIO()
        fake_err = io.StringIO()
        with mock.patch.object(sys, "stdout", fake_out), mock.patch.object(sys, "stderr", fake_err):
            with stdio_import_guard(enabled=True):
                print("noisy library banner")
        self.assertEqual(fake_out.getvalue(), "")
        self.assertIn("noisy library banner", fake_err.getvalue())


class TestPluginManifest(unittest.TestCase):
    def test_plugin_manifest_schema_and_assets(self) -> None:
        allowed_keys = {
            "name",
            "displayName",
            "version",
            "description",
            "logo",
            "suggestedPrompts",
            "author",
            "homepage",
            "repository",
            "disabled",
        }
        manifest_path = ROOT / "plugin" / "plugin.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertTrue(set(manifest.keys()).issubset(allowed_keys))
        self.assertEqual(manifest["name"], "windows-mcp")
        self.assertTrue((ROOT / "plugin" / manifest["logo"]).is_file())
        self.assertEqual(len(manifest["suggestedPrompts"]), 3)
        self.assertTrue((ROOT / "plugin" / "rules" / "AGENTS.md").is_file())
        self.assertTrue((ROOT / "plugin" / "skills" / "windows-desktop-automation" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
