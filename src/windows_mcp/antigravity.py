"""Antigravity-specific profiles, configuration helpers, and diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
import importlib
import json
import os
from pathlib import Path
import platform
import sys
from textwrap import dedent
from typing import Any


@dataclass(frozen=True)
class ProfileSpec:
    name: str
    description: str
    exclude_tools: tuple[str, ...]
    env_defaults: dict[str, str]
    instructions: str


UPSTREAM_INSTRUCTIONS = dedent("""
Windows MCP server provides tools to interact directly with the Windows desktop,
thus enabling to operate the desktop on the user's behalf.
""").strip()

ANTIGRAVITY_INSTRUCTIONS = dedent("""
Windows-MCP (Antigravity Edition) provides native Windows desktop GUI automation,
screenshots, UI Automation tree inspection, window control, clipboard, process,
notification, and registry tools.

Guidelines for Antigravity:
- Prefer Antigravity's built-in run_command, file tools, and browser subagent for
  terminal, workspace file, and standard web tasks; use Windows-MCP for native
  Windows GUI apps and OS state.
- Call Screenshot first for quick visual inspection (skips UIA tree traversal).
  Call Snapshot when you need interactive element labels, exact UIA coordinates,
  or scrollable regions.
- When acting on coordinates read from a downscaled screenshot, multiply pixel
  coordinates by Screenshot Coordinate Scale, or pass label= from Snapshot.
- Prefer WaitFor over fixed Wait sleeps when waiting for windows or UI state.
""").strip()


PROFILES: dict[str, ProfileSpec] = {
    "full": ProfileSpec(
        name="full",
        description="Upstream-compatible mode with all 20 Windows-MCP tools enabled.",
        exclude_tools=(),
        env_defaults={},
        instructions=UPSTREAM_INSTRUCTIONS,
    ),
    "antigravity": ProfileSpec(
        name="antigravity",
        description=(
            "Optimized for Google Antigravity: excludes PowerShell, FileSystem, and Scrape "
            "to prevent overlap with Antigravity's native tools, disables telemetry and the "
            "CPU-heavy flash overlay by default, removes startup sleep, and encodes screenshots "
            "as compact JPEG (quality 85)."
        ),
        exclude_tools=("PowerShell", "FileSystem", "Scrape"),
        env_defaults={
            "ANONYMIZED_TELEMETRY": "false",
            "WINDOWS_MCP_DISABLE_FLASH": "1",
            "WINDOWS_MCP_IMAGE_FORMAT": "jpeg",
            "WINDOWS_MCP_IMAGE_QUALITY": "85",
            "WINDOWS_MCP_STARTUP_DELAY": "0",
        },
        instructions=ANTIGRAVITY_INSTRUCTIONS,
    ),
    "desktop-only": ProfileSpec(
        name="desktop-only",
        description=(
            "Minimal GUI-only profile for Antigravity: keeps screenshots, UIA snapshots, "
            "window control, input, displays, and clipboard; excludes shell, filesystem, "
            "scrape, process, registry, and notifications."
        ),
        exclude_tools=(
            "PowerShell",
            "FileSystem",
            "Scrape",
            "Process",
            "Registry",
            "Notification",
        ),
        env_defaults={
            "ANONYMIZED_TELEMETRY": "false",
            "WINDOWS_MCP_DISABLE_FLASH": "1",
            "WINDOWS_MCP_IMAGE_FORMAT": "jpeg",
            "WINDOWS_MCP_IMAGE_QUALITY": "85",
            "WINDOWS_MCP_STARTUP_DELAY": "0",
        },
        instructions=ANTIGRAVITY_INSTRUCTIONS,
    ),
}


def resolve_profile(name: str | None) -> ProfileSpec:
    """Resolve a profile name (case-insensitive), raising ValueError if unknown."""
    key = (name or "full").strip().lower()
    if key not in PROFILES:
        valid = ", ".join(sorted(PROFILES))
        raise ValueError(f"Unknown profile {name!r}. Valid profiles: {valid}")
    return PROFILES[key]


def apply_profile_env_defaults(profile: ProfileSpec) -> None:
    """Apply profile environment defaults without overwriting user-supplied env vars."""
    for key, value in profile.env_defaults.items():
        os.environ.setdefault(key, value)


def get_antigravity_config_dir() -> Path:
    """Return Antigravity's global customization directory (~/.gemini/config)."""
    return Path.home() / ".gemini" / "config"


def get_antigravity_mcp_config_path() -> Path:
    """Return Antigravity's global mcp_config.json path."""
    return get_antigravity_config_dir() / "mcp_config.json"


def get_antigravity_plugin_dir(plugin_name: str = "windows-mcp") -> Path:
    """Return Antigravity's global plugin installation directory."""
    return get_antigravity_config_dir() / "plugins" / plugin_name


def build_antigravity_mcp_config(
    *,
    profile: str = "antigravity",
    server_name: str = "windows-mcp",
    launcher: str = "auto",
    repo_root: Path | None = None,
    python_executable: str | None = None,
    image_format: str = "jpeg",
    image_quality: int = 85,
    exclude_tools: list[str] | None = None,
) -> dict[str, Any]:
    """Generate a ready-to-use Antigravity ``mcp_config.json`` structure."""
    resolve_profile(profile)
    root = repo_root or Path(__file__).resolve().parent.parent.parent
    run_script = root / "scripts" / "run_server.py"
    py_exe = python_executable or sys.executable

    if launcher == "auto":
        mode = "script" if run_script.is_file() else "module"
    else:
        mode = launcher

    extra_args: list[str] = ["serve", "--profile", profile]
    if exclude_tools:
        extra_args.extend(["--exclude-tools", ",".join(exclude_tools)])

    if mode == "script":
        command = str(py_exe)
        args = [str(run_script.resolve()), *extra_args]
    elif mode == "uv":
        command = "uv"
        args = ["--directory", str(root.resolve()), "run", "windows-mcp", *extra_args]
    elif mode == "module":
        command = str(py_exe)
        args = ["-m", "windows_mcp", *extra_args]
    else:
        raise ValueError(f"Unsupported launcher mode: {launcher!r}")

    env = {
        "ANONYMIZED_TELEMETRY": "false",
        "WINDOWS_MCP_PROFILE": profile,
        "WINDOWS_MCP_DISABLE_FLASH": "1",
        "WINDOWS_MCP_IMAGE_FORMAT": image_format,
        "WINDOWS_MCP_IMAGE_QUALITY": str(image_quality),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }

    return {
        "mcpServers": {
            server_name: {
                "command": command,
                "args": args,
                "env": env,
            }
        }
    }


def _check_import(module_name: str) -> dict[str, Any]:
    try:
        mod = importlib.import_module(module_name)
        version = getattr(mod, "__version__", None)
        return {"available": True, "version": version}
    except Exception as exc:
        return {"available": False, "error": f"{type(exc).__name__}: {exc}"}


def run_doctor() -> dict[str, Any]:
    """Run non-destructive environment and Antigravity integration diagnostics."""
    modules = {
        name: _check_import(name)
        for name in (
            "fastmcp",
            "PIL",
            "win32gui",
            "win32clipboard",
            "comtypes",
            "dxcam",
            "mss",
            "psutil",
            "numpy",
        )
    }

    displays_info: list[dict[str, Any]] = []
    displays_error: str | None = None
    try:
        from windows_mcp.desktop.service import Desktop

        for d in Desktop.get_displays():
            displays_info.append(
                {
                    "index": d.index,
                    "device": d.device_name,
                    "primary": d.primary,
                    "resolution": f"{d.rect.width()}x{d.rect.height()}",
                    "effective_dpi": getattr(d, "effective_dpi", None),
                    "scale": getattr(d, "scale", None),
                }
            )
    except Exception as exc:
        displays_error = f"{type(exc).__name__}: {exc}"

    mcp_cfg_path = get_antigravity_mcp_config_path()
    plugin_dir = get_antigravity_plugin_dir("windows-mcp")

    global_mcp_registered = False
    if mcp_cfg_path.is_file():
        try:
            raw = mcp_cfg_path.read_text(encoding="utf-8").strip()
            if raw:
                data = json.loads(raw)
                global_mcp_registered = "windows-mcp" in (data.get("mcpServers") or {})
        except Exception:
            pass

    plugin_installed = (plugin_dir / "plugin.json").is_file()
    plugin_has_mcp = (plugin_dir / "mcp_config.json").is_file()

    required_ok = all(
        modules[m]["available"] for m in ("fastmcp", "PIL", "win32gui", "comtypes", "psutil")
    )

    return {
        "ok": required_ok and displays_error is None,
        "python": {
            "version": platform.python_version(),
            "executable": sys.executable,
            "platform": platform.platform(),
        },
        "dependencies": modules,
        "displays": displays_info,
        "displays_error": displays_error,
        "antigravity": {
            "config_dir": str(get_antigravity_config_dir()),
            "global_mcp_config": str(mcp_cfg_path),
            "global_mcp_registered": global_mcp_registered,
            "plugin_dir": str(plugin_dir),
            "plugin_installed": plugin_installed,
            "plugin_has_mcp_config": plugin_has_mcp,
            "collision_warning": global_mcp_registered and plugin_has_mcp,
        },
    }


def format_doctor_report(report: dict[str, Any]) -> str:
    """Format the ``run_doctor()`` payload for terminal output."""
    lines = [
        "Windows-MCP (Antigravity Edition) — Doctor Report",
        "=" * 50,
        f"Status   : {'OK' if report['ok'] else 'ISSUES DETECTED'}",
        f"Python   : {report['python']['version']} ({report['python']['executable']})",
        f"Platform : {report['python']['platform']}",
        "",
        "Dependencies:",
    ]
    for name, info in report["dependencies"].items():
        if info["available"]:
            ver = f" ({info['version']})" if info.get("version") else ""
            lines.append(f"  [OK]   {name}{ver}")
        else:
            lines.append(f"  [MISS] {name} — {info.get('error', 'not installed')}")

    lines.append("")
    lines.append("Displays:")
    if report["displays_error"]:
        lines.append(f"  [ERR]  {report['displays_error']}")
    elif not report["displays"]:
        lines.append("  [WARN] No displays detected")
    else:
        for d in report["displays"]:
            prim = " [primary]" if d["primary"] else ""
            scale = f", scale={d['scale']}" if d.get("scale") else ""
            lines.append(
                f"  [{d['index']}] {d['device']} {d['resolution']}{scale}{prim}"
            )

    agy = report["antigravity"]
    lines.extend(
        [
            "",
            "Antigravity Integration:",
            f"  Plugin installed       : {agy['plugin_installed']} ({agy['plugin_dir']})",
            f"  Plugin mcp_config.json : {agy['plugin_has_mcp_config']}",
            f"  Global mcp_config.json : {agy['global_mcp_registered']} ({agy['global_mcp_config']})",
        ]
    )
    if agy["collision_warning"]:
        lines.append(
            "  [WARN] windows-mcp is defined in BOTH global mcp_config.json and the plugin! "
            "Keep only one to avoid MCP server name collisions."
        )
    return "\n".join(lines)
