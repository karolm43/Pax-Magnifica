#Requires -Version 5.1
<#
.SYNOPSIS
    Put the built game online: public mode behind Tailscale Funnel. Guide: docs/ONLINE_HOSTING.md

.DESCRIPTION
    Builds frontend/dist if it is stale, starts the backend on 127.0.0.1 in --public mode, proves that
    a request without a token is refused, and only then runs a foreground "tailscale funnel".
    Ctrl+C, an error or closing the window ends both. Nothing that already runs is ever stopped, and a
    funnel that is already open is never touched: the script names it and refuses to start.

    The backend and the funnel share this console on purpose: Windows ends every process of a console
    when its window closes (tested in the classic console only), and Tailscale drops a foreground funnel
    when its command ends.

    CLI syntax: https://tailscale.com/docs/reference/tailscale-cli/funnel

.PARAMETER Port
    Local port of the backend. 8000 is refused: start.cmd kills whatever holds 8000 and puts the
    non-public server there, which must never end up behind an open funnel.

.PARAMETER DryRun
    Checks only: no build, no Tailscale, and a temporary folder instead of saves/.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\serve_public.ps1
#>
param(
    [ValidateRange(1024, 65535)][int]$Port = 8200,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$RepoRoot = Split-Path $PSScriptRoot -Parent
$Dist = Join-Path $RepoRoot 'frontend\dist'

# Runs through "python -c" (no double quotes allowed inside). The bots' worker processes are spawned
# from this program; with -c there is no main file for them to run a second time.
$ServerCode = @'
import contextlib, io, os, sys
from pathlib import Path
import uvicorn
from src.api.__main__ import build_parser, build_server_app
from src.api.bundle import BundleApp

port = int(sys.argv[1])
args = build_parser().parse_args(['--public', '--save', 'saves/online/lobby.db'])
startup = io.StringIO()
with contextlib.redirect_stdout(startup):
    api = build_server_app(args, public_port=port, release=True)
# The host link in the startup text is a secret: the admin account replaces it.
print('\n'.join(line for line in startup.getvalue().splitlines() if 'token=' not in line), flush=True)
app = BundleApp(api, Path(os.environ['CUSTODIAN_ROOT'], 'frontend', 'dist'))
uvicorn.run(app, host='127.0.0.1', port=port, access_log=False, log_level='warning', proxy_headers=False)
'@

$MissingImagesCode = @'
from src import config
from src.audit.assets_manifest import MANIFEST_PATH, load_manifest_paths
print(sum(not (config.ASSETS_DIR / p).is_file() for p in load_manifest_paths(MANIFEST_PATH)))
'@

function Get-PortPid([int]$LocalPort) {
    Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty OwningProcess
}

function Get-PortOwner([int]$LocalPort) {
    $id = Get-PortPid $LocalPort
    if (-not $id) { return $null }
    return "$((Get-Process -Id $id -ErrorAction SilentlyContinue).ProcessName) (PID $id)"
}

function Test-OwnsPort($Process, [int]$LocalPort) {
    # True only if every listener on the port is our process or a descendant (uv -> python -> python).
    $owners = @(Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    foreach ($id in $owners) {
        for ($i = 0; $i -lt 6 -and $id -and $id -ne $Process.Id; $i++) {
            $id = (Get-CimInstance Win32_Process -Filter "ProcessId=$id").ParentProcessId
        }
        if ($id -ne $Process.Id) { return $false }
    }
    return ($owners.Count -gt 0 -and -not $Process.HasExited)
}

function Get-PublicAddress {
    # The JSON is Tailscale's ServeConfig (ipn/serve.go): AllowFunnel marks what is public, at the top
    # level and inside each Foreground session. Entries without it are visible in the tailnet only.
    # Anything unknown throws: a status we do not understand must not count as "nothing is public".
    $text = (& $tailscale funnel status --json) -join "`n"
    if ($LASTEXITCODE -ne 0) { throw 'REFUSED: "tailscale funnel status" failed (see above).' }
    if ($text.Trim() -eq 'null') { return }
    try { $config = $text | ConvertFrom-Json } catch { $config = $null }
    if ($config -isnot [pscustomobject]) { throw 'REFUSED: the output of "tailscale funnel status --json" is not understood.' }
    $parts = @($config)
    if ($config.Foreground) { $parts += @($config.Foreground.PSObject.Properties | ForEach-Object { $_.Value }) }
    foreach ($part in $parts) {
        foreach ($entry in $part.PSObject.Properties) {
            if ($entry.Name -cnotin 'TCP', 'Web', 'Services', 'AllowFunnel', 'Foreground') {
                throw "REFUSED: unknown entry '$($entry.Name)' in the Tailscale status."
            }
        }
        if ($part.AllowFunnel) {
            $part.AllowFunnel.PSObject.Properties | Where-Object { $_.Value -ne $false } | ForEach-Object { $_.Name }
        }
    }
}

function Assert-NothingPublic {
    $public = @(Get-PublicAddress)
    if ($public) {
        throw "REFUSED: this PC already has an open funnel: $($public -join ', '). Close it where it was started, then retry (docs/ONLINE_HOSTING.md, Stop)."
    }
}

function Get-Reply([string]$Path) {
    # Status 0 = no answer at all.
    try {
        $reply = Invoke-WebRequest "http://127.0.0.1:$Port$Path" -UseBasicParsing -TimeoutSec 5
        return @{ Status = [int]$reply.StatusCode; Body = [string]$reply.Content }
    } catch {
        $status = 0
        if ($_.Exception.PSObject.Properties['Response'] -and $_.Exception.Response) {
            $status = [int]$_.Exception.Response.StatusCode
        }
        return @{ Status = $status; Body = '' }
    }
}

function Stop-Tree($Process) {
    if ($Process -and -not $Process.HasExited) {
        taskkill.exe /PID $Process.Id /T /F | Out-Null
    }
}

$backend = $null
$funnel = $null
$tempDir = $null
$exitCode = 0
$saved = @{ CUSTODIAN_ROOT = $env:CUSTODIAN_ROOT; PYTHONPATH = $env:PYTHONPATH }

try {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'uv is not on PATH.' }

    $tailscale = 'C:\Program Files\Tailscale\tailscale.exe'
    $onPath = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($onPath) { $tailscale = $onPath.Source }
    if (-not $DryRun) {
        if (-not (Test-Path $tailscale)) {
            throw 'Tailscale is not installed. Run the wizard in Git Bash: bash scripts/setup_online_wizard.sh'
        }
        & $tailscale status | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Tailscale is not connected. Log in from its tray icon or run the wizard.' }
        Assert-NothingPublic
    }

    # --- ports: say who is there, never stop them -----------------------------------------------
    while ($true) {
        if ($Port -eq 8000) { throw 'Port 8000 is refused: start.cmd kills its holder and starts the non-public server there.' }
        $owner = Get-PortOwner $Port
        if (-not $owner) { break }
        Write-Warning "Port $Port is in use by $owner. It may be a running game; this script will not stop it."
        $answer = Read-Host 'Type another port (1024-65535, not 8000), or press Enter to give up'
        if ($answer -notmatch '^\d{4,5}$' -or [int]$answer -lt 1024 -or [int]$answer -gt 65535) {
            throw "Port $Port is busy and no other port was chosen."
        }
        $Port = [int]$answer
    }
    if (-not $DryRun -and ($owner = Get-PortOwner 8000)) {
        Write-Warning "Port 8000 is in use by $owner. If that is this game (start.cmd), both would write to the same saves folder."
        if ((Read-Host 'Close it first, or type YES to go on anyway') -cne 'YES') { throw 'Stopped: port 8000 is in use.' }
    }

    # --- images and frontend build --------------------------------------------------------------
    $env:CUSTODIAN_ROOT = $RepoRoot
    $env:PYTHONPATH = $RepoRoot
    # On a clean clone this first "uv run" also installs the Python packages, before any time limit.
    $missing = uv run --project $RepoRoot python -c $MissingImagesCode
    if ($LASTEXITCODE -ne 0) { throw 'The image check failed (see above).' }
    if ([int]$missing -gt 0) {
        Write-Warning "$missing game images are missing. Copy them: uv run python -m src.audit.sync_assets --from <your images folder>"
    }

    $index = Join-Path $Dist 'index.html'
    $newest = 'src', 'public', 'index.html', 'package.json', 'package-lock.json', 'vite.config.ts' |
        ForEach-Object { Join-Path $RepoRoot "frontend\$_" } | Where-Object { Test-Path $_ } |
        Get-ChildItem -Recurse -File | Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not (Test-Path $index) -or $newest.LastWriteTime -gt (Get-Item $index).LastWriteTime) {
        if ($DryRun) {
            Write-Warning 'frontend/dist is missing or stale; a real start would build it now.'
        } else {
            Write-Host 'Building the frontend...'
            Push-Location (Join-Path $RepoRoot 'frontend')
            try {
                if (-not (Test-Path 'node_modules')) {
                    npm.cmd install
                    if ($LASTEXITCODE -ne 0) { throw 'npm install failed (see above).' }
                }
                npm.cmd run build
                if ($LASTEXITCODE -ne 0) { throw 'The frontend build failed (see above).' }
            } finally { Pop-Location }
        }
    }

    # --- backend, loopback only -----------------------------------------------------------------
    $workDir = $RepoRoot
    if ($DryRun) {
        $tempDir = Join-Path $env:TEMP "pax-dry-run-$([guid]::NewGuid().ToString('N'))"
        $workDir = (New-Item -ItemType Directory $tempDir).FullName
    }
    Write-Host "Starting the game on 127.0.0.1:$Port (public mode)..."
    $backend = Start-Process uv -NoNewWindow -PassThru -WorkingDirectory $workDir `
        -ArgumentList "run --project `"$RepoRoot`" python -c `"$ServerCode`" $Port"
    $deadline = (Get-Date).AddSeconds(180)
    while ((Get-Reply '/bot/network/me').Status -eq 0) {
        if ($backend.HasExited) { throw 'The backend stopped during startup (see above).' }
        if ((Get-Date) -gt $deadline) { throw 'The backend did not answer within 180 seconds.' }
        Start-Sleep -Milliseconds 500
    }

    # --- fail closed: every check must pass before the funnel opens ------------------------------
    $me = Get-Reply '/bot/network/me'
    if ($me.Status -ne 200 -or ($me.Body | ConvertFrom-Json).public -ne $true) {
        throw 'REFUSED: the backend does not report public mode.'
    }
    $state = (Get-Reply '/bot/state').Status
    if ($state -ne 401 -and $state -ne 403) {
        throw "REFUSED: a request without a token got HTTP $state instead of 401/403."
    }
    if ((Get-Reply '/').Status -ne 200) { throw 'REFUSED: the built frontend is not served.' }
    if (-not (Test-OwnsPort $backend $Port)) { throw 'REFUSED: something else answered on the port, not our backend.' }
    Write-Host "Checks passed: public mode is on, a request without a token gets HTTP $state." -ForegroundColor Green

    if ($DryRun) {
        Write-Host 'Dry run finished: no funnel was opened.'
    } else {
        Assert-NothingPublic
        $listener = Get-PortPid $Port
        if (-not (Test-OwnsPort $backend $Port)) { throw 'REFUSED: the port no longer belongs to our backend.' }
        Write-Host ''
        Write-Host 'THIS PC IS NOW REACHABLE FROM THE INTERNET until you press Ctrl+C or close this window.' -ForegroundColor Yellow
        Write-Host 'Your address is the https://....ts.net line below. Use that address yourself too, not localhost.'
        Write-Host ''
        $funnel = Start-Process $tailscale -NoNewWindow -PassThru -ArgumentList "funnel $Port"
        # Accepted gap: another program could take the port for less than a second before this notices.
        # An empty reading can be a hiccup of Windows, so only three in a row count as "nobody is there".
        $empty = 0
        while (-not $funnel.HasExited) {
            $now = Get-PortPid $Port
            $empty = if ($now) { 0 } else { $empty + 1 }
            if ($backend.HasExited -or $empty -ge 3 -or ($now -and $now -ne $listener)) {
                throw 'The port no longer belongs to our backend, so the funnel is being closed.'
            }
            Start-Sleep -Milliseconds 500
        }
        throw 'The funnel stopped (see above).'
    }
} catch {
    $exitCode = 1
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
} finally {
    # The funnel goes first, so the port is never public without the checked backend behind it.
    Stop-Tree $funnel
    Stop-Tree $backend
    $env:CUSTODIAN_ROOT = $saved.CUSTODIAN_ROOT
    $env:PYTHONPATH = $saved.PYTHONPATH
    if ($backend) {
        for ($i = 0; $i -lt 20 -and (Get-PortOwner $Port); $i++) { Start-Sleep -Milliseconds 250 }
        $left = Get-PortOwner $Port
        if ($left) { Write-Warning "Port $Port is still held by $left." } else { Write-Host 'The game is stopped.' }
    }
    if ($funnel) {
        # Tailscale needs a moment to drop the funnel after its command ended.
        try {
            for ($i = 0; $i -lt 10 -and ($public = @(Get-PublicAddress)); $i++) { Start-Sleep -Milliseconds 500 }
            $problem = if ($public) { "STILL PUBLIC: $($public -join ', ')" }
        } catch { $problem = "COULD NOT CHECK whether this PC is still public. $($_.Exception.Message)" }
        if ($problem) {
            Write-Host "$problem" -ForegroundColor Red
            Write-Host 'See: tailscale funnel status. Switch off: tailscale funnel reset (removes EVERY funnel and serve setting).' -ForegroundColor Red
        } else { Write-Host 'The funnel is closed: nothing on this PC is public through Tailscale.' }
    }
    if ($tempDir) { Remove-Item $tempDir -Recurse -Force -ErrorAction SilentlyContinue }
}
exit $exitCode
