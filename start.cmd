@echo off
REM Custodian Engine — kliknij dwukrotnie, by uruchomic backend + frontend.
REM Argumenty sa przekazywane do backendu, np. start.cmd --bot greedy
REM (start.ps1 przyjmuje te same flagi co `python -m src.api`).
REM Omija polityke wykonywania PowerShella dla tego jednego skryptu.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
