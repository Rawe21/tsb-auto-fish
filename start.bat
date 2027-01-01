@echo off
setlocal
cd /d "%~dp0app" || exit /b 1

rem Uses Python the normal way. Installs nothing: if something is missing, it says what.
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY (
    where python >nul 2>&1 && set "PY=python"
)
if not defined PY goto :nopython
%PY% -c "import sys" >nul 2>&1 || goto :nopython

%PY% -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo Python is installed, but tkinter is missing.
    echo Re-run the Python installer from https://www.python.org/downloads/ and keep "tcl/tk and IDLE" ticked.
    pause
    exit /b 1
)

%PY% -c "import numpy" >nul 2>&1
if errorlevel 1 (
    echo TSB Auto Fish needs numpy. Nothing was installed automatically.
    echo Run this line yourself in Command Prompt, then run start.bat again:
    echo     %PY% -m pip install numpy
    pause
    exit /b 1
)

if /i "%~1"=="--check" (
    %PY% -B check.py
    echo.
    pause
    exit /b %errorlevel%
)

rem pythonw runs the windowed app without a black console box.
set "PYW="
where pyw >nul 2>&1 && set "PYW=pyw -3"
if not defined PYW (
    where pythonw >nul 2>&1 && set "PYW=pythonw"
)
if not defined PYW set "PYW=%PY%"
start "" %PYW% fish_app.pyw
exit /b 0

:nopython
echo Python 3 was not found.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
echo Then run start.bat again.
pause
exit /b 1
