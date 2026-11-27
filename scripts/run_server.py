"""Zero-config stdio launcher for Windows-MCP (Antigravity Edition).

Automatically wires up:
1. Local ``src/`` checkout (so editable / source runs work without pip install).
2. Optional local ``vendor/`` directory (or ``WINDOWS_MCP_VENDOR_DIR``) including
   pywin32 subdirectories and ``pywin32_system32`` DLL search paths.
3. UTF-8 stdio encoding on Windows to protect MCP JSON-RPC framing.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if SRC_DIR.is_dir() and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from windows_mcp._bootstrap import configure_runtime_environment  # noqa: E402

configure_runtime_environment(repo_root=ROOT)

from windows_mcp.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
