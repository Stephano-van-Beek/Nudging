@echo off
REM MockRijk v7 - alleen de AI-engine (poort 8888), zonder spraak en zonder webpagina.
REM handig om de engine te testen met curl of Invoke-RestMethod. uitleg: README.md
setlocal
cd /d "%~dp0"

REM welke python? een .venv naast of boven deze map gaat voor.
set "PY=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"
if exist "%~dp0..\.venv\Scripts\python.exe" set "PY=%~dp0..\.venv\Scripts\python.exe"
echo   Python: %PY%

echo Oud proces op poort 8888 stoppen...
for /f "tokens=5" %%A in ('netstat -ano ^| findstr /R /C:":8888 .*LISTENING"') do taskkill /F /PID %%A >nul 2>nul

echo AI Engine starten op http://localhost:8888 ...
echo (STM en het Ollama-model laden daarna op de achtergrond)
echo.
"%PY%" engine.py
pause
