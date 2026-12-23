#!/usr/bin/env bash
#
# One-time setup for hosting the game online behind Tailscale Funnel (docs/ONLINE_HOSTING.md).
# Run it in Git Bash:  bash scripts/setup_online_wizard.sh
#
# It stores nothing: the admin password goes into the accounts CLI's own hidden prompt.
# Steps follow https://tailscale.com/docs/features/tailscale-funnel
# and https://tailscale.com/docs/how-to/set-up-https-certificates

set -euo pipefail

if [[ -t 1 ]]; then
  BOLD=$'\033[1m'; BLUE=$'\033[34m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'; RESET=$'\033[0m'
else
  BOLD=""; BLUE=""; GREEN=""; YELLOW=""; RESET=""
fi

TOTAL_STAGES=5
STAGE_INDEX=0
TODO=()   # what was skipped or failed

stage() {
  [[ ! -t 1 ]] || printf '\033[2J\033[H'
  STAGE_INDEX=$((STAGE_INDEX + 1))
  printf '\n%sStage %s/%s: %s%s\n' "$BOLD$BLUE" "$STAGE_INDEX" "$TOTAL_STAGES" "$1" "$RESET"
}
say()  { printf '  %s\n' "$1"; }
step() { printf '  %s*%s %s\n' "$BLUE" "$RESET" "$1"; }
warn() { printf '  %s! %s%s\n' "$YELLOW" "$1" "$RESET"; }
# explorer.exe reports failure even when it worked, so the address is always printed.
open_url() { step "Opening $1"; explorer.exe "$1" >/dev/null 2>&1 || true; }
# Both stop the wizard when the input ends, so no loop can spin.
pause() { printf '  %s ' "$1"; read -r _; }
confirm() {
  local reply
  printf '  %s? %s [y/N]%s ' "$YELLOW" "$1" "$RESET"
  read -r reply
  [[ "$reply" =~ ^[Yy] ]]
}

# Runs a command in a new PowerShell window at the repo root: hidden password prompts and Ctrl+C
# do not work reliably inside the Git Bash window.
in_powershell() {
  powershell.exe -NoProfile -Command \
    "Start-Process powershell.exe -WorkingDirectory (Get-Location).Path -ArgumentList '-NoExit -ExecutionPolicy Bypass $1'"
}

# Succeeds when an admin who can log in exists. Prints nothing about the accounts.
has_admin() {
  [[ -f saves/accounts.sqlite ]] || return 1
  uv run python -c '
import sys, time
from src.api.accounts import DEFAULT_ACCOUNTS_PATH, AccountStore
store = AccountStore(DEFAULT_ACCOUNTS_PATH, now=time.time)
found = any(account.is_admin and not account.blocked for account in store.list_accounts())
store.close()
sys.exit(0 if found else 1)
'
}

# One function, so bash reads the whole file before the first prompt.
run_wizard() {
  cd "$(dirname "${BASH_SOURCE[0]}")/.."
  local ts="/c/Program Files/Tailscale/tailscale.exe" admin=no tool

  for tool in uv npm; do
    command -v "$tool" >/dev/null || { warn "$tool is missing. Install it first (docs/ONLINE_HOSTING.md)."; exit 1; }
  done
  printf '\n%sPlay online from this PC (Tailscale Funnel, free)%s\n' "$BOLD" "$RESET"
  say "$TOTAL_STAGES stages. Stop any time with Ctrl+C and run it again later."
  pause "Press Enter to start"

  stage "Install Tailscale"
  while [[ ! -f "$ts" ]]; do
    open_url "https://tailscale.com/download/windows"
    step "Download the installer and run it with the default options."
    pause "Press Enter when it is installed"
  done
  say "Tailscale is installed."

  stage "Log in to Tailscale"
  while ! "$ts" status >/dev/null 2>&1; do
    step "A browser page opens: log in or create a free Personal account, then connect this PC."
    "$ts" up || warn "Not connected yet. You can also log in from the Tailscale tray icon."
    pause "Press Enter when the browser says you are connected"
  done
  say "This PC is connected."

  stage "Turn on HTTPS and Funnel"
  warn "This PC's name becomes part of the public address and stays in a public certificate list for good."
  open_url "https://console.tailscale.com/admin/machines"
  pause "Rename the PC there if its name says too much, then press Enter"
  open_url "https://console.tailscale.com/admin/dns"
  step "MagicDNS must be on. Under 'HTTPS Certificates' choose 'Enable HTTPS'."
  pause "Press Enter for the next page"
  open_url "https://console.tailscale.com/admin/acls"
  step "Expand the Funnel section and choose 'Add Funnel to policy'."
  confirm "Are HTTPS and Funnel both on" || TODO+=("Turn on HTTPS and Funnel (stage 3)")

  stage "Create your admin account"
  if has_admin; then
    admin=yes
    say "An admin account already exists."
  else
    say "This is your login in the game. The password needs at least 8 characters."
    while [[ "$admin" == no ]] && confirm "Create the account now"; do
      in_powershell "-Command uv run python -m src.api.accounts create-admin (Read-Host Nick)"
      step "In the new window: type your nick, then the password twice (it stays invisible)."
      pause "Press Enter here when that window is done"
      if has_admin; then admin=yes; say "The admin account exists."; else warn "No admin account found yet."; fi
    done
  fi

  stage "First start"
  if [[ "$admin" == no ]]; then
    warn "Skipped: without an admin account nobody could log in."
    TODO+=("Create the admin account (stage 4)" "First start (stage 5)")
  else
    say "The game starts in its own PowerShell window. From then on this PC is reachable from the"
    say "internet, until you press Ctrl+C in that window or close it."
    if confirm "Start it now"; then
      in_powershell '-File scripts\serve_public.ps1'
      step "Wait for the https://....ts.net address (the first build takes a few minutes)."
      step "Open it here and log in, then on a phone with Wi-Fi off. A new address can need 10 minutes."
      confirm "Did the login page open on the phone" || TODO+=("Check the address on a phone (stage 5)")
    else
      TODO+=("First start (stage 5)")
    fi
  fi

  if (( ${#TODO[@]} )); then
    printf '\n%s  Setup is NOT finished:%s\n' "$BOLD$YELLOW" "$RESET"
    for tool in "${TODO[@]}"; do say "- $tool"; done
    say "Run this wizard again to go on."
    exit 1
  fi
  printf '\n%s  Setup complete%s\n' "$BOLD$GREEN" "$RESET"
  say "Next time, in PowerShell:  powershell -ExecutionPolicy Bypass -File scripts\\serve_public.ps1"
}

run_wizard; exit
