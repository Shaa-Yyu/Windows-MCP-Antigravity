"""Runtime environment bootstrap for Windows-MCP (Antigravity Edition).

Handles two Windows-specific edge cases cleanly:
1. Optional local ``vendor/`` directory (pip ``--target`` style installs) where
   pywin32's ``.pth`` file is not processed automatically.
2. UTF-8 stdio encoding and import-time stdout shielding so third-party
   packages never corrupt the MCP JSON-RPC stdio stream.
"""

from __future__ import annotations

from contextlib import contextmanager
import io
import os
from pathlib import Path
import sys
from typing import Iterator

_DLL_HANDLES: list[object] = []


def _add_sys_path_once(path: Path) -> None:
    if not path.is_dir():
        return
    resolved = str(path.resolve())
    if resolved not in sys.path:
        sys.path.insert(0, resolved)


def _configure_vendor_dir(vendor_dir: Path) -> bool:
    if not vendor_dir.is_dir():
        return False

    # Add pywin32 helper subdirectories first, then vendor_dir itself at index 0
    for sub in ("Pythonwin", os.path.join("win32", "lib"), "win32"):
        _add_sys_path_once(vendor_dir / sub)
    _add_sys_path_once(vendor_dir)

    pywin32_dll_dir = vendor_dir / "pywin32_system32"
    if pywin32_dll_dir.is_dir():
        dll_str = str(pywin32_dll_dir.resolve())
        add_dll_directory = getattr(os, "add_dll_directory", None)
        if callable(add_dll_directory):
            try:
                _DLL_HANDLES.append(add_dll_directory(dll_str))
            except OSError:
                pass
        current_path = os.environ.get("PATH", "")
        path_parts = [p.lower().rstrip("\\") for p in current_path.split(";") if p]
        if dll_str.lower().rstrip("\\") not in path_parts:
            os.environ["PATH"] = f"{dll_str};{current_path}" if current_path else dll_str

    return True


def configure_utf8_stdio() -> None:
    """Force UTF-8 on stdio streams so non-ASCII Windows UI text never fails."""
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for stream_name in ("stdin", "stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError, io.UnsupportedOperation):
                pass


def configure_runtime_environment(repo_root: Path | None = None) -> Path | None:
    """Configure UTF-8 stdio and optional vendored dependencies.

    Returns the resolved vendor directory if one was activated, else ``None``.
    """
    configure_utf8_stdio()

    env_vendor = os.environ.get("WINDOWS_MCP_VENDOR_DIR", "").strip()
    candidates: list[Path] = []
    if env_vendor:
        candidates.append(Path(env_vendor).expanduser())
    if repo_root is not None:
        candidates.append(repo_root / "vendor")
    else:
        # Derive repo root from src/windows_mcp/_bootstrap.py -> <repo>/vendor
        inferred_root = Path(__file__).resolve().parent.parent.parent
        candidates.append(inferred_root / "vendor")

    for candidate in candidates:
        if _configure_vendor_dir(candidate):
            return candidate.resolve()
    return None


@contextmanager
def stdio_import_guard(enabled: bool = True) -> Iterator[None]:
    """Redirect accidental ``print()`` output from stdout to stderr during imports."""
    if not enabled:
        yield
        return
    original_stdout = sys.stdout
    sys.stdout = sys.stderr
    try:
        yield
    finally:
        sys.stdout = original_stdout
