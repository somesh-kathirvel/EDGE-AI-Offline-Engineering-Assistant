
@echo off
title EDGE AI Launcher

cd /d "%~dp0"

echo.
echo ==========================================
echo       EDGE AI - OFFLINE ASSISTANT
echo ==========================================
echo.

if exist ".venv_ai\Scripts\python.exe" (
    set "PYTHON=.venv_ai\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    echo Python virtual environment not found.
    echo Please create a virtual environment and install requirements.
    pause
    exit /b 1
)

echo Starting local engineering assistant...
echo Please wait...

start "EDGE AI Server" /min cmd /c ""%CD%\%PYTHON%" -m streamlit run "%CD%\app.py" --server.port 8501 --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false"

echo Waiting for EDGE AI to become ready...

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ready=$false; for($i=0;$i -lt 90;$i++){try{$r=Invoke-WebRequest 'http://127.0.0.1:8501/_stcore/health' -TimeoutSec 2 -UseBasicParsing; if($r.StatusCode -eq 200){$ready=$true;break}}catch{}; Start-Sleep -Seconds 2}; if($ready){Start-Process 'http://127.0.0.1:8501'; Write-Host 'EDGE AI is ready!'}else{Write-Host 'EDGE AI did not start within 3 minutes. Check the EDGE AI Server window.'; pause}"
