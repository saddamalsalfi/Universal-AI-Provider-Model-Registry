@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run: uv sync --locked --extra server --no-install-project
  pause
  exit /b 1
)
echo UAIREG ^| http://127.0.0.1:8788/
echo Enter a temporary admin password here, then open the address above in your browser.
echo This is NOT your API key. Leave this window open while using the panel.
".venv\Scripts\python.exe" -m uaireg panel --profile workspace --port 8788
if errorlevel 1 pause
endlocal
