@echo off
REM One-click release build: newest PaxMagnifica.exe with the date in the folder/zip name.
REM Double-click, or run: build.cmd [--skip-frontend] [--no-zip] [--out DIR]
REM Output: release\PaxMagnifica-<YYYY-MM-DD>\PaxMagnifica.exe + release\PaxMagnifica-<YYYY-MM-DD>.zip
setlocal
cd /d "%~dp0"

uv run python packaging/build_release.py --dated %*
if errorlevel 1 (
    echo.
    echo Build failed - see the errors above.
    pause
    exit /b 1
)

echo.
echo Build finished - the release folder now holds PaxMagnifica with today's date.
if "%~1"=="" pause
exit /b 0
