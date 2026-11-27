# Changelog

## 0.8.5-antigravity.1 (2026-11-27)

Derived from upstream `CursorTouch/Windows-MCP` v0.8.5 (MIT License), with the following Antigravity-specific optimizations and fixes:

### Added
- **Antigravity Tool Profiles (`--profile` / `WINDOWS_MCP_PROFILE`)**: `antigravity` (17 tools; excludes `PowerShell`, `FileSystem`, `Scrape`), `desktop-only` (14 GUI-only tools), and `full` (all 20 upstream tools).
- **Native Antigravity Plugin (`plugin/`)**: Includes `plugin.json`, `mcp_config.json`, `assets/logo.svg`, `rules/AGENTS.md`, and `skills/windows-desktop-automation/SKILL.md`.
- **CLI Utilities**: `windows-mcp doctor` (non-destructive environment & Antigravity integration diagnostics) and `windows-mcp antigravity-config` (ready-to-paste `mcp_config.json` generator).
- **Compact Screenshot Controls**: `WINDOWS_MCP_IMAGE_FORMAT` (`jpeg` | `png` | `webp`), `WINDOWS_MCP_IMAGE_QUALITY` (1–100), `WINDOWS_MCP_MAX_IMAGE_WIDTH`, and `WINDOWS_MCP_MAX_IMAGE_HEIGHT`.
- **Zero-Config Launcher & Scripts**: `scripts/run_server.py`, `scripts/probe_handshake.py`, `scripts/install.ps1`, `scripts/uninstall.ps1`, `install.bat`, `uninstall.bat`.
- **Unit Test Suite**: `tests/test_antigravity_optimizations.py` verifying profiles, encoding, vectorization, CJK typing, clipboard close safety, stdio shielding, and plugin schema compliance.

### Changed
- Removed hardcoded 1-second startup sleep (`await asyncio.sleep(1)`) in server `lifespan`; replaced with `WINDOWS_MCP_STARTUP_DELAY` (default `0`).
- Vectorized `flash_overlay._premultiplied_bgra` using NumPy with pure-Python fallback.
- Enhanced `Desktop.type()` to route non-ASCII / CJK plain text through clipboard paste with prior-text restore to avoid IME garbling.
- Made `Notification` `app_id` optional with a registered Windows PowerShell AUMID default (`WINDOWS_MCP_NOTIFICATION_APP_ID` overrideable).
- Hardened Windows stdio framing with UTF-8 reconfiguration and import-time `stdout -> stderr` shielding.
- Enabled lazy analytics resolver support in `with_analytics()`.

### Fixed
- **Critical**: Fixed `uia.core.GetClipboardText()` leaking an open Windows clipboard handle when the clipboard contained non-text formats (e.g. images/files).
- Fixed `tools/input.py` `scroll_tool` operator-precedence bug returning `""` when `loc=None`.
- Fixed `tools/input.py` `click_tool` returning `"None left clicked..."` for `clicks >= 3`.
- Fixed `tools/snapshot.py` tool description typo (`width_reference_lines`/`height_reference_lines` -> `width_reference_line`/`height_reference_line`).
- Fixed `desktop/service.py` thread-safety issue sharing a single `PIL.ImageDraw` object across a `ThreadPoolExecutor` in `get_annotated_screenshot()`.
- Fixed `desktop/service.py` `resize_app(name=None)` failing before the first `Snapshot` by auto-querying `get_active_window()`.
- Added retry backoff around `win32clipboard.OpenClipboard()` in `tools/clipboard.py` to handle transient clipboard contention.
