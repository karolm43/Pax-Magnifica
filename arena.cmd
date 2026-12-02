@echo off
rem Bot arena launcher (T-0010). Arguments are forwarded to `python -m src.arena`.
rem Without arguments: a short demo (2 base seeds x 3 rotations) that keeps the window open,
rem so a double click works.
setlocal
cd /d "%~dp0"
if "%~1"=="" goto demo
uv run python -m src.arena %*
exit /b %errorlevel%

:demo
uv run python -m src.arena --bots random,first --games 2
set "code=%errorlevel%"
echo.
pause
exit /b %code%
