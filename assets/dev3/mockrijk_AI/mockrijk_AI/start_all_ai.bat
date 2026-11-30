@echo off
REM MockRijk v7 - start alles in 1 keer:
REM   Engine (poort 8888), Vosk-spraak (poort 5555) en de webpagina (poort 9000).
REM   Ollama start je zelf (draait meestal al vanzelf na het installeren).
REM   Uitleg: README.md
setlocal

REM waar staan de bestanden? werkt vanuit de projectmap (dan pakt hij mockrijk_AI)
REM en ook vanuit mockrijk_AI zelf.
set "APPDIR=%~dp0"
if exist "%~dp0mockrijk_AI\engine.py" set "APPDIR=%~dp0mockrijk_AI"
if "%APPDIR:~-1%"=="\" set "APPDIR=%APPDIR:~0,-1%"

REM welke python? een .venv naast of boven deze map gaat voor, anders de gewone python.
set "PY=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"
if exist "%APPDIR%\..\.venv\Scripts\python.exe" set "PY=%APPDIR%\..\.venv\Scripts\python.exe"
echo   Python: %PY%
REM missende pakketten installeren. let op: sentence-transformers (de STM) zit hier NIET bij,
REM die doe je met: pip install -r requirements_ai.txt (anders alleen trefwoorden).
"%PY%" -c "import vosk, flask_cors, requests" >nul 2>nul || (
  echo   Pakketten voor spraak installeren: vosk flask flask-cors requests ...
  "%PY%" -m pip install vosk flask flask-cors requests
)

echo.
echo ============================================
echo   MockRijk v7 - Engine + Spraak + Web
echo ============================================
echo   Map: %APPDIR%
echo.

if not exist "%APPDIR%\engine.py" (
  echo FOUT: engine.py niet gevonden in %APPDIR%
  pause
  exit /b 1
)

REM draait er nog een oude? eerst stoppen, anders is de poort bezet.
echo Oude processen op poort 8888 / 5555 / 9000 stoppen...
for %%P in (8888 5555 9000) do (
  for /f "tokens=5" %%A in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do taskkill /F /PID %%A >nul 2>nul
)
echo.

REM elk onderdeel een eigen venster, dan kun je per ding de meldingen lezen.
echo [1/3] AI Engine starten (poort 8888)...
start "Engine" /D "%APPDIR%" cmd /k ""%PY%" engine.py"

echo [2/3] Vosk spraakserver starten (poort 5555)...
start "Vosk" /D "%APPDIR%" cmd /k ""%PY%" vosk_server.py"

echo [3/3] Webserver starten (poort 9000)...
start "Web" /D "%APPDIR%" cmd /k ""%PY%" -m http.server 9000"

echo.
echo Wachten tot de Engine klaar is (STM laadt daarna op de achtergrond verder)...
REM elke 2 sec kijken of de engine antwoordt, max 90 keer (3 min).
set /a tries=0
:waitengine
set /a tries+=1
"%PY%" -c "import requests,sys; sys.exit(0 if requests.get('http://localhost:8888/api/health',timeout=2).ok else 1)" >nul 2>nul
if %errorlevel%==0 goto engineok
if %tries% GEQ 90 goto enginefail
timeout /t 2 /nobreak >nul
goto waitengine

:enginefail
echo.
echo   Engine niet bereikbaar na 3 minuten. Kijk in het venster "Engine" voor de foutmelding.
goto status

:engineok
echo   Engine: ONLINE

:status
echo.
echo ============================================
echo   Status
echo ============================================
"%PY%" -c "import requests; print('   Engine 8888:  ' + str(requests.get('http://localhost:8888/api/health',timeout=3).json()))" 2>nul || echo    Engine 8888:  OFFLINE
"%PY%" -c "import requests; print('   Vosk   5555:  ' + str(requests.get('http://localhost:5555/api/health',timeout=3).json()))" 2>nul || echo    Vosk   5555:  OFFLINE
"%PY%" -c "import requests; r=requests.get('http://localhost:9000/',timeout=3); print('   Web    9000:  ONLINE')" 2>nul || echo    Web    9000:  OFFLINE
"%PY%" -c "import requests; r=requests.get('http://localhost:11434/api/tags',timeout=2); print('   Ollama 11434: ONLINE')" 2>nul || echo    Ollama 11434: OFFLINE

echo.
echo Browser openen...
start http://localhost:9000/MockRijk_Pet_Only_Light.html

echo.
echo   - Typ een vraag, of gebruik de mic / Ctrl+Enter
echo   - Linksboven rechts: knop met loep = AI + debug log
echo   - Linksonder: shortcuts
echo.
pause
