@echo off
echo ============================================================
echo   Installing Antigravity Plugin: yt-doc-editor (v3.0.0)
echo ============================================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
    echo.
    echo [ERROR] Installation failed. See message above.
    pause
    exit /b 1
)
echo.
pause
