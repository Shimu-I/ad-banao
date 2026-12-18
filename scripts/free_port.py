"""Stops AdBanao's own servers on the given TCP ports.

Linux: reads /proc (no lsof needed). Mac: uses lsof. Windows: asks PowerShell (Get-NetTCPConnection, Win32_Process),
whose answers do not depend on the system language the way netstat's text does.
Usage: python scripts/free_port.py 8000 5173.

Anything else on a port (another project, a database tool) is left alone: the script says what it is
and exits with code 2 so the start script can tell you to close it yourself.
"""

import contextlib
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKERS = (
    "app.main:app",
    "serve_frontend.py",
    "multiprocessing.spawn",
)  # our API, our page server, and the API's auto-reload worker


def pids_linux(port: int) -> set[int]:
    """Pids listening on a TCP port, read from /proc (Linux)."""
    inodes: set[str] = set()
    for f in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            for line in Path(f).read_text().splitlines()[1:]:
                p = line.split()
                if p[3] == "0A" and int(p[1].split(":")[1], 16) == port:  # 0A = LISTEN
                    inodes.add(p[9])
        except OSError:
            pass
    found = set()
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            for fd in os.listdir(f"/proc/{pid}/fd"):
                if os.readlink(f"/proc/{pid}/fd/{fd}").strip("socket:[]") in inodes and inodes:
                    found.add(int(pid))
        except OSError:
            pass
    return found


def pids_lsof(port: int) -> set[int]:
    """Pids listening on a TCP port, asked from lsof (Mac)."""
    out = subprocess.run(
        ["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True, text=True, check=False
    ).stdout
    return {int(x) for x in out.split()}


WINDOWS = os.name == "nt"


def powershell(command: str) -> str:
    """Output of one PowerShell command, or "" when PowerShell cannot run it."""
    try:
        return subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def pids_windows(port: int) -> set[int]:
    """Pids listening on a TCP port, asked from PowerShell (Windows)."""
    out = powershell(
        f"Get-NetTCPConnection -State Listen -LocalPort {int(port)} -ErrorAction SilentlyContinue"
        " | Select-Object -ExpandProperty OwningProcess"
    )
    return {int(x) for x in out.split() if x.isdigit() and int(x) > 0}


def windows_process(pid: int) -> tuple[str, int]:
    """(command line, parent pid) of a Windows process, or ("", 0) if it cannot be read."""
    out = powershell(
        f'$p = Get-CimInstance Win32_Process -Filter "ProcessId={int(pid)}"; '
        'if ($p) { "$($p.ParentProcessId)"; $p.CommandLine }'
    )
    lines = out.splitlines()
    if not lines or not lines[0].strip().isdigit():
        return "", 0
    return " ".join(lines[1:]).strip(), int(lines[0])


def describe(pid: int) -> tuple[str, str]:
    """(command line, working folder) of a process, or ("", "") if it cannot be read."""
    if WINDOWS:
        return windows_process(pid)[0], ""
    try:
        if os.path.isdir("/proc"):
            cmd = Path(f"/proc/{pid}/cmdline").read_text().replace("\0", " ").strip()
            try:
                cwd = os.readlink(f"/proc/{pid}/cwd")
            except OSError:
                cwd = ""
            return cmd, cwd
        out = subprocess.run(
            ["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, check=False
        ).stdout.strip()
    except OSError:
        return "", ""
    return out, ""


def is_adbanao(cmd: str, cwd: str = "") -> bool:
    """True only for our own API or page server (so a different project's server is never touched)."""
    if not any(m in cmd for m in MARKERS):
        return False
    if WINDOWS:  # paths there ignore case and may use either slash
        root = os.path.normcase(str(ROOT))
        return root in os.path.normcase(cmd) or root in os.path.normcase(cwd)
    return str(ROOT) in cmd or str(ROOT) in cwd


def stop(pid: int) -> None:
    """Stop a process: politely first, forcibly after three seconds (Windows: at once, with its children)."""
    if WINDOWS:
        # /T also ends the API's auto-reload worker; os.kill(pid, 0) would itself kill a process on Windows.
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False)
        return
    try:
        os.kill(pid, signal.SIGTERM)  # polite first
    except OSError:
        return
    for _ in range(30):
        time.sleep(0.1)
        try:
            os.kill(pid, 0)
        except OSError:
            return
    with contextlib.suppress(OSError):
        os.kill(pid, signal.SIGKILL)


def main(ports: list[int]) -> int:
    """Stop our own servers on the ports.

    Returns:
        0 when every port is free or held by AdBanao; 2 when another program holds one.
    """
    blocked = False
    for port in ports:
        try:
            pids = pids_windows(port) if WINDOWS else pids_linux(port) if os.path.isdir("/proc") else pids_lsof(port)
        except FileNotFoundError:
            pids = set()
        for pid in pids - {os.getpid()}:
            cmd, cwd = describe(pid)
            if WINDOWS and not is_adbanao(cmd, cwd):
                # Windows cannot report a working folder, so the API's reload worker (whose command line
                # names no path) is recognised through its parent, and stopping the parent ends both.
                parent = windows_process(pid)[1]
                if parent and is_adbanao(describe(parent)[0]):
                    target, cmd = parent, describe(parent)[0]
                else:
                    target = pid
            else:
                target = pid
            if is_adbanao(cmd, cwd):
                stop(target)
                print(f"Port {port}: stopped the old AdBanao server (pid {target}).")
            else:
                blocked = True
                print(f"Port {port} is used by another program (pid {pid}: {cmd[:80] or 'unknown'}).")
                print("  I did not touch it. Close that program yourself, then start AdBanao again.")
    return 2 if blocked else 0


if __name__ == "__main__":
    sys.exit(main([int(a) for a in sys.argv[1:]]))
