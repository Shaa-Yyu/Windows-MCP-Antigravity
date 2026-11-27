# Windows-MCP Operating Guidelines for Antigravity

## Tool Selection Boundaries

- **Shell commands**: Use Antigravity's built-in `run_command` instead of Windows-MCP shell tools.
- **Workspace files**: Use Antigravity's built-in `read_file`, `write_file`, and `edit_file` for files inside the workspace.
- **Web browsing**: Use Antigravity's `browser` subagent or `search_web` for web pages rather than driving a browser via desktop coordinates unless you specifically need native OS/browser-chrome interaction.
- **Windows desktop & OS tasks**: Use `windows-mcp` tools (`Screenshot`, `Snapshot`, `App`, `Click`, `Type`, `Scroll`, `Move`, `Shortcut`, `WaitFor`, `DisplayInventory`, `MultiSelect`, `MultiEdit`, `Clipboard`, `Process`, `Notification`, `Registry`) for native desktop applications, visual verification, window management, and OS state.

## Fast, Accurate GUI Interaction

1. Start with `Screenshot` when you only need visual confirmation (it skips UIA tree traversal and is much faster).
2. Call `Snapshot` when you need interactive element labels, exact UIA coordinates, or scrollable regions; pass `use_vision=True` only when both the image and tree are needed.
3. When clicking coordinates read from a downscaled screenshot, always multiply image pixel coordinates by `Screenshot Coordinate Scale` from the response metadata—or prefer passing `label=` from a fresh `Snapshot`.
4. Prefer `WaitFor` (`text_exists`, `active_window`, `element_exists`, `focused_element`) over fixed `Wait` delays when waiting for dialogs or app state changes.
5. On non-English Windows (such as Chinese Windows), prefer `App(mode="launch_executable", executable=...)` when the exact `.exe` path is known instead of fuzzy Start Menu matching.

## Safety

- Confirm with the user before terminating processes (`Process(mode="kill")`), writing/deleting Registry keys (`Registry(mode="set"|"delete")`), or clicking irreversible actions (Send, Delete, Purchase, Format) in desktop apps unless the user explicitly instructed it.
