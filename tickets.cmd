@echo off
REM Custodian Engine — Ticket & Queue Board (http://127.0.0.1:8765/)
cd /d "%~dp0"
uv run python -m scripts.ticket_board %*
