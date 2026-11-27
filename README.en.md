<div align="center">
  <h1>Windows-MCP for Antigravity</h1>
  <p><strong>Windows desktop automation MCP server &amp; native plugin optimized for Google Antigravity</strong></p>

  <p>
    <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License"></a>
    <img src="https://img.shields.io/badge/python-3.12%2B-blue" alt="Python 3.12+">
    <img src="https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0078D6" alt="Platform: Windows 10/11">
    <img src="https://img.shields.io/badge/upstream-Windows--MCP%200.8.5-4F46E5" alt="Upstream Windows-MCP 0.8.5">
  </p>

  <p>
    <a href="./README.md">简体中文</a> | English
  </p>
</div>

---

**Windows-MCP for Antigravity** is an Antigravity-focused optimization and native plugin bundle built on top of [CursorTouch/Windows-MCP](https://github.com/CursorTouch/Windows-MCP) (`v0.8.5`, MIT License).

It ships:
- An optimized Windows MCP server with Antigravity-aware tool profiles (`--profile antigravity` / `desktop-only` / `full`), compact JPEG/WebP screenshot encoding, zero startup sleep, UTF-8 stdio hardening, CJK/IME-safe typing, and critical Windows bugfixes.
- A native **Google Antigravity plugin** (`plugin/`) combining `plugin.json`, `mcp_config.json`, always-on boundary guidelines (`rules/AGENTS.md`), and a progressive-disclosure skill (`skills/windows-desktop-automation/SKILL.md`).
- One-click Windows installers, diagnostics (`windows-mcp doctor`), config generator (`windows-mcp antigravity-config`), and a read-only stdio handshake probe.

---

## Key Optimizations Over Upstream 0.8.5

### Antigravity Native Integration
- **Native Plugin Bundle (`plugin/`)**: Installs into `~/.gemini/config/plugins/windows-mcp/` so Antigravity auto-discovers and enables the MCP server, rules, and skill as a single toggleable unit.
- **Anti-Overlap Tool Profiles (`--profile antigravity`)**: Excludes `PowerShell`, `FileSystem`, and `Scrape` by default because Antigravity already provides superior built-in `run_command`, workspace file tools, `search_web`, and the `browser` subagent. Saves context tokens and prevents tool-selection confusion while keeping all 17 native Windows GUI/OS tools.
- **Built-in CLI Utilities**: `windows-mcp doctor` (non-destructive environment & Antigravity integration diagnostics) and `windows-mcp antigravity-config` (ready-to-paste JSON generator).

### Performance & Context Efficiency
- **Zero Artificial Startup Sleep**: Replaces upstream's unconditional `await asyncio.sleep(1)` in `lifespan` with configurable `WINDOWS_MCP_STARTUP_DELAY` (default `0`).
- **Compact Screenshot Encoding**: Supports `WINDOWS_MCP_IMAGE_FORMAT` (`jpeg` by default in `antigravity` profile, plus `png` and `webp`), `WINDOWS_MCP_IMAGE_QUALITY` (default `85`), and configurable max dimensions — cutting screenshot payloads by 5x–10x compared to unoptimized PNG.
- **Vectorized Flash Overlay**: Replaces pure-Python per-pixel loops over 2M+ pixels in `flash_overlay.py` with NumPy vectorization (~100x faster), and defaults `WINDOWS_MCP_DISABLE_FLASH=1` in the Antigravity profile.
- **Telemetry Off by Default**: Defaults `ANONYMIZED_TELEMETRY=false` in Antigravity profiles with defensive analytics initialization.

### Reliability & Bug Fixes
- **Clipboard Lock Leak Fix (Critical)**: Fixed `uia/core.py` `GetClipboardText()` failing to call `CloseClipboard()` whenever the clipboard held non-text data (images/files), which could deadlock the Windows clipboard.
- **CJK / Non-ASCII Typing Reliability**: Automatically routes non-ASCII plain text (Chinese, Japanese, Korean, emoji) in `Desktop.type()` through clipboard paste with prior-text restore, eliminating IME composition mangling.
- **`Scroll` Tool Return Value Fix**: Fixed operator-precedence bug in `tools/input.py` where `Scroll(loc=None)` returned `""`.
- **Triple-Click Reporting Fix**: Fixed `Click(clicks=3)` returning `"None left clicked..."` (`Triple` / `Nx` supported).
- **`Snapshot` Schema Doc Fix**: Fixed `width_reference_lines/height_reference_lines` typo in tool description to match the real parameters `width_reference_line/height_reference_line`.
- **Thread-Safe Annotations**: Replaced unsafe concurrent `PIL.ImageDraw` calls inside `ThreadPoolExecutor` with clean sequential drawing.
- **Auto-Refresh Active Window in `App(mode="resize")`**: Automatically queries the active window when `name` is omitted and no prior snapshot exists.
- **Clipboard Retry & Optional Notification AUMID**: Retries transient `OpenClipboard` contention; gives `Notification.app_id` a working Windows PowerShell AUMID default.
- **Stdio Stream Shielding**: Forces UTF-8 stdio on Windows and redirects import-time `stdout` noise to `stderr` so JSON-RPC framing stays intact.

---

## Quick Start

### 1. Clone & Install Dependencies

```powershell
git clone https://github.com/Shaa-Yyu/Windows-MCP-Antigravity.git
cd Windows-MCP-Antigravity

# Option A: uv (recommended)
uv sync

# Option B: standard venv + pip
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

### 2. Install & Enable in Antigravity

```powershell
# Recommended: install as a native Antigravity plugin
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1

# With uv:
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -UseUv

# Minimal GUI-only profile:
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Profile desktop-only

# Or register only in global ~/.gemini/config/mcp_config.json:
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Mode global-mcp
```

### 3. Verify & Test

```powershell
python scripts\run_server.py doctor
python scripts\probe_handshake.py --profile antigravity
python -m unittest discover -s tests -v
```

### 4. Uninstall

```powershell
.\uninstall.bat
```

---

## License & Attribution

Built upon [CursorTouch/Windows-MCP](https://github.com/CursorTouch/Windows-MCP) (Copyright © 2025 JEOMON GEORGE) under the **MIT License**. See [LICENSE](./LICENSE).
