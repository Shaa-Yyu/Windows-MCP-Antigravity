---
name: windows-desktop-automation
description: >-
  Best-practice workflow for automating native Windows desktop applications with
  the Antigravity-optimized Windows-MCP server. Use when driving Windows GUIs,
  taking multi-monitor screenshots, inspecting UI Automation trees, handling
  Chinese/CJK input, managing windows, or troubleshooting UIA/DPI behavior.
---

# Windows Desktop Automation (Windows-MCP for Antigravity)

Follow this workflow whenever operating the Windows desktop through the `windows-mcp` MCP server.

## 1. Observe First — Pick the Right Capture Tool

| Need | Tool | Why |
|---|---|---|
| Quick visual check / layout verification | `Screenshot` | Skips UIA tree walk; lowest latency and token cost |
| Click/type targets, element labels, scroll containers | `Snapshot` | Extracts UIA semantic tree + clickable labels |
| Monitor layout, resolutions, DPI scaling | `DisplayInventory` | Instant read-only metadata, zero image payload |
| Web page elements in an already-open native browser | `Snapshot(use_dom=True)` | Filters out browser chrome (use Antigravity's `browser` subagent first when appropriate) |

### Multi-Monitor & Scaling Tips

- Call `DisplayInventory` first on multi-monitor setups, then scope captures with `display=[0]` or `display=[1]` to avoid huge stitched screenshots and keep coordinates crisp.
- If `Screenshot` or `Snapshot` reports `Screenshot Coordinate Scale: <factor>`, multiply pixel coordinates read visually from the image by `<factor>` before passing `loc=[x, y]`.
- Coordinates returned directly in the `Snapshot` UI Tree and `label=<id>` arguments are already in virtual desktop screen coordinates—do **not** rescale them.

## 2. Act Deterministically

- **Launching apps**:
  - Prefer `App(mode="launch_executable", executable="C:\\path\\to\\app.exe", args=[...])` when the path is known (works identically on Chinese/English Windows without Start Menu localization mismatches).
  - Use `App(mode="launch", name="...")` for Start Menu / UWP apps, and `App(mode="switch", name="...")` or `App(mode="resize", ...)` to focus/position windows.
- **Clicking & Typing**:
  - Prefer `Click(label=...)` / `Type(label=..., text=...)` immediately after `Snapshot`.
  - Non-ASCII / CJK text (e.g. Chinese) is automatically pasted via the clipboard and the previous clipboard text is restored, preventing IME composition garbling.
  - Use `MultiEdit` and `MultiSelect` to fill multiple form fields or select multiple items in a single round trip.
- **Synchronization**:
  - Use `WaitFor(condition="active_window", window_name="...")`, `WaitFor(condition="text_exists", text="...")`, or `WaitFor(condition="element_exists", text="...")` instead of blind `Wait` calls.

## 3. Troubleshooting Common Windows Edge Cases

- **Elevated (Administrator) windows**: If UIA clicks or window focus fail silently on an elevated app (e.g., Task Manager, Registry Editor, admin installers), Windows UIPI blocks lower-privilege input. Inform the user instead of retrying indefinitely.
- **Slow or blank screenshots**: Switch backend via `WINDOWS_MCP_SCREENSHOT_BACKEND=mss` or `pillow` if GPU/DXGI (`dxcam`) returns black frames in RDP or hybrid-GPU laptops.
- **Huge UI trees (Excel, large file lists)**: Narrow by `display=[0]` or raise `WINDOWS_MCP_MAX_TREE_ELEMENTS` (default `500`).
- **Long-uptime UIA stalls (after sleep/resume)**: Set `WINDOWS_MCP_WATCHDOG=off` in the server `env`; on-demand tree refreshes still work normally.
