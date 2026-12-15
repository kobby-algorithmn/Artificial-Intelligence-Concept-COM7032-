@echo off
rem JouleTutor - start the tutor on this computer (Windows).
rem First run: unpacks the project if needed, creates a private Python 3.13
rem environment in .venv and installs the packages in requirements.txt.
rem Later runs only start the app. Close this window, or press Ctrl+C, to stop it.
rem The app is served on the first free port from 8502 upwards (8501 is left free).
setlocal
title JouleTutor
cd /d "%~dp0"

set "PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%PY%" (
    echo Python 3.13 was not found at "%PY%".
    echo Install Python 3.13 from python.org, or edit the PY line in this file.
    pause
    exit /b 1
)

if not exist "app.py" if exist "JouleTutor_source_code.zip" (
    echo Unpacking the project ...
    rem -m: do not restore the file times, which can fail on some drives
    tar -xmf "JouleTutor_source_code.zip" --strip-components=1
)
if not exist "app.py" (
    echo app.py was not found. Put this file in the unzipped JouleTutor folder and run it again.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating a private Python environment in .venv ...
    "%PY%" -m venv .venv
    if errorlevel 1 ( echo Could not create the environment. & pause & exit /b 1 )
)

if not exist ".venv\requirements-installed.txt" (
    echo Installing the packages - about 110 MB, first run only. This takes a few minutes ...
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --log setup.log -r requirements.txt
    if errorlevel 1 ( echo Installation failed - see setup.log in this folder. & pause & exit /b 1 )
    copy /y requirements.txt ".venv\requirements-installed.txt" > nul
)

rem the first port from 8502 to 8510 on which nothing is listening
set "PORT="
for /l %%p in (8502,1,8510) do if not defined PORT call :freeport %%p
if not defined PORT (
    echo No free port was found between 8502 and 8510.
    pause
    exit /b 1
)

echo.
echo Starting JouleTutor at http://localhost:%PORT%  (close this window to stop it)
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 8; Start-Process 'http://localhost:%PORT%'"
".venv\Scripts\python.exe" -m streamlit run app.py --server.address localhost --server.port %PORT%
pause
exit /b

:freeport
rem sets PORT to %1 when nothing on this computer is listening on that port
netstat -ano | findstr /r /c:":%1 .*LISTENING" > nul
if errorlevel 1 set "PORT=%1"
exit /b
