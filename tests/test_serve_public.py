"""``scripts/serve_public.ps1``: every check comes first, the funnel comes last (T-0842).

The real script runs unchanged from a temporary "repo" that holds a tiny fake backend.
``tailscale`` and ``npm`` are stubs placed first on the PATH; stubs and backend append to one log,
so its lines give the order of events. Nothing touches the network, the real frontend or ``saves/``.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or shutil.which("uv") is None, reason="Windows script, needs uv"
)

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "serve_public.ps1"
STATUS = "tailscale funnel status --json"
PUBLIC = {"AllowFunnel": {"old-pc.example.ts.net:443": True}}
TAILNET_ONLY = {"TCP": {"443": {"HTTPS": True}}, "Web": {"old-pc.example.ts.net:443": {}}}

TAILSCALE_STUB = r"""@echo off
>>"%PAX_LOG%" echo tailscale %*
if "%*"=="status" exit /b 0
if "%*"=="funnel status --json" goto status
if exist "%PAX_DIR%\after.json" copy /y "%PAX_DIR%\after.json" "%PAX_DIR%\status.json" >nul
if defined PAX_FUNNEL_DONE goto wait_done
ping -n 3 127.0.0.1 >nul
exit /b 1
:wait_done
if exist "%PAX_FUNNEL_DONE%" exit /b 1
ping -n 2 127.0.0.1 >nul
goto wait_done
:status
type "%PAX_DIR%\status.json"
"""

NPM_STUB = r"""@echo off
>>"%PAX_LOG%" echo npm %*
if "%1"=="install" mkdir node_modules
if "%1"=="run" mkdir dist & echo built>dist\index.html
exit /b 0
"""

# Defined by the caller, this function shadows the real one inside the unchanged script. Once the
# funnel is open it plays the given port readings (and logs them), then uses the real one again.
# The module is imported first: loading it later would replace this function.
FAKE_READINGS = r"""
Import-Module NetTCPIP
$global:readings = [System.Collections.Queue]@('{readings}' -split ' ')
function Get-NetTCPConnection {{
    if ($readings.Count -and (Select-String $env:PAX_LOG -Pattern 'funnel \d+' -Quiet)) {{
        $reading = $readings.Dequeue()
        Add-Content $env:PAX_LOG "port $reading"
        if ($readings.Count -eq 0) {{
            [IO.File]::WriteAllText($env:PAX_FUNNEL_DONE, 'done')
        }}
        if ($reading -eq 'empty') {{ return }}
        if ($reading -eq 'foreign') {{ return [pscustomobject]@{{ OwningProcess = 4 }} }}
        # Only ``foreign`` covers a changed listener; ``real`` is our listener before the funnel.
        if ($reading -eq 'real') {{
            return [pscustomobject]@{{ OwningProcess = $global:paxListener }}
        }}
    }}
    $found = @(NetTCPIP\Get-NetTCPConnection @args)
    if ($found.Count) {{ $global:paxListener = $found[0].OwningProcess }}
    $found
}}
& '{script}' -Port {port}
exit $LASTEXITCODE
"""

FAKE_MAIN = """
import argparse, os

def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument('--public', action='store_true')
    parser.add_argument('--save')
    return parser

def build_server_app(args, public_port, release):
    if public_port == 8000:
        raise SystemExit('never bind 8000, even if the script stops refusing it')
    print('[public] Host link: http://localhost/?token=HOST-SECRET')
    mode = os.environ['PAX_MODE']
    return {'public': args.public and mode != 'not-public', 'state': 200 if mode == 'open' else 401}
"""

FAKE_BUNDLE = """
import json, os, threading, time

def die_when_the_funnel_is_open():
    while True:
        with open(os.environ['PAX_LOG']) as log:
            if any(line.split()[-1].isdigit() for line in log if 'funnel' in line):
                os._exit(1)
        time.sleep(0.2)

class BundleApp:
    def __init__(self, api, dist):
        self.api = api

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return
        path = scope['path']
        with open(os.environ['PAX_LOG'], 'a') as log:
            log.write('GET ' + path + chr(10))
        if os.environ['PAX_MODE'] == 'dies' and path == '/':
            threading.Thread(target=die_when_the_funnel_is_open).start()
        status = self.api['state'] if path == '/bot/state' else 200
        body = json.dumps({'public': self.api['public']}).encode()
        headers = [(b'content-type', b'application/json')]
        await send({'type': 'http.response.start', 'status': status, 'headers': headers})
        await send({'type': 'http.response.body', 'body': body})
"""


@dataclass
class Run:
    code: int
    output: str
    log: list[str]
    port: int

    @property
    def opened(self) -> bool:
        return f"tailscale funnel {self.port}" in self.log


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _leftovers(port: int, folder: Path) -> str:
    """Command lines of processes of this run that are still alive."""
    query = (
        "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and"
        f" ($_.CommandLine -like '*{folder}*' -or $_.CommandLine -like '*uvicorn.run*{port}*') }}"
        " | ForEach-Object { $_.CommandLine }"
    )
    done = subprocess.run(
        ["powershell", "-NoProfile", "-Command", query], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def _run(
    folder: Path,
    *,
    status: object = None,
    after: object = None,
    mode: str = "good",
    port: int | None = None,
    readings: str = "",
) -> Run:
    files = {
        "pyproject.toml": '[project]\nname = "stub"\nversion = "0"\nrequires-python = ">=3.12"\n',
        "src/__init__.py": "",
        "src/config.py": "from pathlib import Path\nASSETS_DIR = Path('assets')\n",
        "src/api/__init__.py": "",
        "src/api/__main__.py": FAKE_MAIN,
        "src/api/bundle.py": FAKE_BUNDLE,
        "src/audit/__init__.py": "",
        "src/audit/assets_manifest.py": "MANIFEST_PATH = ''\nload_manifest_paths = list\n",
        "frontend/src/main.ts": "",
        "bin/tailscale.cmd": TAILSCALE_STUB,
        "bin/npm.cmd": NPM_STUB,
        "status.json": status if isinstance(status, str) else json.dumps(status or {}),
        "log.txt": "",
    }
    if after is not None:
        files["after.json"] = json.dumps(after)
    for name, text in files.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="ascii")
    (folder / "scripts").mkdir()
    shutil.copy(SCRIPT, folder / "scripts")

    port = port or _free_port()
    env = os.environ | {
        "PATH": f"{folder / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "PAX_DIR": str(folder),
        "PAX_LOG": str(folder / "log.txt"),
        "PAX_MODE": mode,
        # The project's own environment, used as it is: no install, no download.
        "UV_PROJECT_ENVIRONMENT": sys.prefix,
        "UV_NO_SYNC": "1",
        "UV_OFFLINE": "1",
    }
    if readings or mode == "dies":
        # Readings write this file when none are left; in dies mode nothing writes it, so
        # only the script's finally ends the stub funnel.
        env["PAX_FUNNEL_DONE"] = str(folder / "funnel.done")
    script = str(folder / "scripts" / SCRIPT.name)
    start = ["-File", script, "-Port", str(port)]
    if readings:
        start = ["-Command", FAKE_READINGS.format(readings=readings, script=script, port=port)]
    process = subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", *start],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        env=env,
        # Own hidden console, as the script expects one.
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    output = ""
    timed_out = False
    try:
        # "YES" answers the question the script asks when a dev server holds port 8000.
        output, _ = process.communicate("YES\n", timeout=120)
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        partial = exc.output or ""
        output = partial if isinstance(partial, str) else partial.decode("utf-8", "replace")
    finally:
        if process.poll() is None:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    leftovers = _leftovers(port, folder)
    assert leftovers == "", f"{output}\nleftover processes:\n{leftovers}"
    if timed_out:
        pytest.fail(f"serve_public.ps1 did not finish within 120 s:\n{output}")
    log = [line.strip() for line in (folder / "log.txt").read_text().splitlines()]
    return Run(process.returncode, output, log, port)


def test_all_good_checks_first_funnel_last(tmp_path: Path) -> None:
    run = _run(tmp_path, status=TAILNET_ONLY)  # a tailnet-only "serve" entry is not public
    assert run.opened, run.output
    opened = run.log.index(f"tailscale funnel {run.port}")
    before = run.log[:opened]
    assert before[:4] == ["tailscale status", STATUS, "npm install", "npm run build"]
    assert {"GET /bot/network/me", "GET /bot/state", "GET /"} <= set(before)
    assert before[-1] == STATUS  # asked again right before opening
    assert run.log[opened + 1 :] == [STATUS]
    assert "The funnel is closed" in run.output
    assert "HOST-SECRET" not in run.output


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (PUBLIC, "old-pc.example.ts.net:443"),
        ({"Foreground": {"session": PUBLIC}}, "old-pc.example.ts.net:443"),
        ("", "not understood"),
        ("No serve config", "not understood"),
        ({"NewKind": {}}, "NewKind"),
    ],
    ids=["public", "public-foreground", "empty", "not-json", "unknown-entry"],
)
def test_stops_before_the_build_when_the_status_is_not_clean(
    tmp_path: Path, status: object, message: str
) -> None:
    run = _run(tmp_path, status=status)
    assert run.code == 1
    assert "REFUSED" in run.output and message in run.output
    assert run.log == ["tailscale status", STATUS]


@pytest.mark.parametrize(
    ("mode", "message"),
    [("not-public", "does not report public mode"), ("open", "got HTTP 200 instead of")],
)
def test_failed_check_never_opens_the_funnel(tmp_path: Path, mode: str, message: str) -> None:
    run = _run(tmp_path, mode=mode)
    assert run.code == 1
    assert "REFUSED" in run.output and message in run.output
    assert not run.opened


def test_warns_when_something_is_still_public_at_the_end(tmp_path: Path) -> None:
    # "null" is what Tailscale prints on a PC without any serve config: a normal start.
    run = _run(tmp_path, status="null", after=PUBLIC)
    assert run.opened, run.output
    assert "STILL PUBLIC: old-pc.example.ts.net:443" in run.output
    assert not any(line.endswith(("reset", "off")) for line in run.log)


def test_funnel_closes_when_the_backend_is_gone(tmp_path: Path) -> None:
    run = _run(tmp_path, mode="dies")
    assert run.opened, run.output
    assert "no longer belongs to our backend" in run.output


@pytest.mark.parametrize(
    ("readings", "message"),
    [
        ("empty empty real empty empty real", "The funnel stopped"),  # the stub ended by itself
        ("empty empty empty", "no longer belongs to our backend"),
        ("foreign", "no longer belongs to our backend"),
    ],
    ids=["hiccups", "nobody", "foreign"],
)
def test_port_readings_while_the_funnel_is_open(
    tmp_path: Path, readings: str, message: str
) -> None:
    run = _run(tmp_path, readings=readings)
    assert message in run.output
    after = run.log[run.log.index(f"tailscale funnel {run.port}") + 1 :]
    assert after == [f"port {reading}" for reading in readings.split()] + [STATUS]


def test_port_8000_is_refused(tmp_path: Path) -> None:
    run = _run(tmp_path, port=8000)
    assert run.code == 1
    assert "Port 8000 is refused" in run.output
    assert not run.opened
