"""Read-only MCP stdio handshake probe for Windows-MCP (Antigravity Edition).

Spawns the server over stdio, performs ``initialize`` -> ``notifications/initialized``
-> ``tools/list``, prints server metadata and exposed tools, and exits cleanly
without executing any desktop tool.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "scripts" / "run_server.py"


def run_probe(profile: str, timeout: int, extra_args: list[str]) -> int:
    env = dict(os.environ)
    env["ANONYMIZED_TELEMETRY"] = "false"
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    cmd = [sys.executable, str(LAUNCHER), "serve", "--profile", profile, *extra_args]
    t0 = time.perf_counter()

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    out_q: queue.Queue[str] = queue.Queue()
    err_lines: list[str] = []
    non_json_lines: list[str] = []

    def pump_stdout() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            out_q.put(line)

    def pump_stderr() -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            err_lines.append(line.rstrip())

    threading.Thread(target=pump_stdout, daemon=True).start()
    threading.Thread(target=pump_stderr, daemon=True).start()

    def send(obj: dict) -> None:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(obj) + "\n")
        proc.stdin.flush()

    def wait_for(msg_id: int, max_wait: int) -> dict | None:
        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            remaining = max(0.1, min(2.0, deadline - time.monotonic()))
            try:
                line = out_q.get(timeout=remaining)
            except queue.Empty:
                if proc.poll() is not None:
                    return None
                continue
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                non_json_lines.append(line[:300])
                continue
            if msg.get("id") == msg_id:
                return msg
        return None

    try:
        send(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "antigravity-probe", "version": "1.0.0"},
                },
            }
        )
        init = wait_for(1, timeout)
        if init is None:
            print("FAIL: no initialize response")
            if non_json_lines:
                print("NON-JSON STDOUT:", *non_json_lines[:10], sep="\n  ")
            if err_lines:
                print("STDERR TAIL:", *err_lines[-25:], sep="\n  ")
            return 1

        init_ms = (time.perf_counter() - t0) * 1000
        result = init.get("result") or {}
        print(f"OK: initialize ({init_ms:.0f} ms)")
        print("  serverInfo:", json.dumps(result.get("serverInfo"), ensure_ascii=False))
        print("  protocolVersion:", result.get("protocolVersion"))
        if non_json_lines:
            print("WARNING: non-JSON lines leaked to stdout:", len(non_json_lines))
            for item in non_json_lines[:5]:
                print("  ", item)
            return 2

        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})

        listed = wait_for(2, timeout)
        if listed is None:
            print("FAIL: no tools/list response")
            if err_lines:
                print("STDERR TAIL:", *err_lines[-25:], sep="\n  ")
            return 1

        tools = (listed.get("result") or {}).get("tools") or []
        total_ms = (time.perf_counter() - t0) * 1000
        print(f"OK: tools/list ({len(tools)} tools, total {total_ms:.0f} ms, profile={profile})")
        for tool in tools:
            print(f"  - {tool.get('name')}")
        return 0
    finally:
        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:
            pass
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            proc.kill()


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Windows-MCP stdio handshake.")
    parser.add_argument(
        "--profile",
        choices=["antigravity", "desktop-only", "full"],
        default="antigravity",
        help="Tool profile to test (default: antigravity).",
    )
    parser.add_argument("--timeout", type=int, default=60, help="Handshake timeout in seconds.")
    args, extra = parser.parse_known_args()
    raise SystemExit(run_probe(profile=args.profile, timeout=args.timeout, extra_args=extra))


if __name__ == "__main__":
    main()
