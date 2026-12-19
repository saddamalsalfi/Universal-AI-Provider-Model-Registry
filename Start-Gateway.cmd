@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run: uv sync --locked --extra server --no-install-project
  pause
  exit /b 1
)
echo Run Start-UAIREG.cmd first to register apps in the workspace profile.
echo UAIREG runtime API: http://127.0.0.1:8787/docs
echo Use application keys from Integration Center. No admin token required here.
".venv\Scripts\python.exe" -m uaireg gateway --profile workspace --port 8787
if errorlevel 1 pause
endlocal
