@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if errorlevel 1 goto failed
if not exist "Files\AIO\System\bootstrap.py" (
    echo Djinn Bin is missing its system files. Extract the entire ZIP first.
    goto failed
)
set "PROBE=import sys, tkinter, venv, ensurepip; assert sys.version_info[:2] == (3, 12); ensurepip.version()"
call :find_python
if not errorlevel 1 goto launch

where winget.exe >nul 2>&1
if errorlevel 1 goto manual
echo Djinn Bin needs Python 3.12, Tkinter, pip and venv.
echo Windows Package Manager can install Python for your account.
echo Internet access and possibly administrator permission are required.
choice /C YN /N /M "Install the required Python runtime now? [Y/N] "
if not "%errorlevel%"=="1" goto cancelled
winget install --id Python.Python.3.12 --exact --source winget --scope user
if errorlevel 1 goto manual
rem The installer can update PATH after this command window was opened.
rem Search standard installation locations and the Python launcher again.
call :find_python
if errorlevel 1 goto manual

:launch
if defined USE_PY goto launch_py
"%PYTHON_EXE%" "%~dp0Files\AIO\System\bootstrap.py" %*
if errorlevel 1 goto failed
exit /b 0

:launch_py
"%PY_LAUNCHER%" -3.12 "%~dp0Files\AIO\System\bootstrap.py" %*
if errorlevel 1 goto failed
exit /b 0

:cancelled
echo Setup cancelled. No Python installation was performed by Djinn Bin.
goto failed

:manual
echo Automatic setup is unavailable or Python is missing required components.
echo Install or repair Python 3.12 with pip, Tcl/Tk and the Python launcher enabled.

:failed
echo Djinn Bin could not start or setup did not complete.
echo Read the error above and see START HERE.txt for instructions.
pause
exit /b 1

:find_python
set "USE_PY="
set "PY_LAUNCHER="
set "PYTHON_EXE="
rem Standard paths also work immediately after a fresh user installation.
if defined LOCALAPPDATA call :probe_exe "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if defined ProgramFiles call :probe_exe "%ProgramFiles%\Python312\python.exe"
if defined ProgramW6432 call :probe_exe "%ProgramW6432%\Python312\python.exe"
if defined PYTHON_EXE exit /b 0
rem Listing the installed interpreters avoids triggering an install by py.
if defined LOCALAPPDATA call :probe_launcher "%LOCALAPPDATA%\Programs\Python\Launcher\py.exe"
if defined SystemRoot call :probe_launcher "%SystemRoot%\py.exe"
for /f "delims=" %%P in ('where py.exe 2^>nul') do call :probe_launcher "%%P"
if defined USE_PY exit /b 0

for /f "delims=" %%P in ('where python3.12.exe 2^>nul') do call :probe_exe "%%P"
for /f "delims=" %%P in ('where python.exe 2^>nul') do call :probe_exe "%%P"
if defined PYTHON_EXE exit /b 0
exit /b 1

:probe_exe
if defined PYTHON_EXE exit /b 0
if not exist "%~1" exit /b 1
rem Do not launch Microsoft Store alias stubs in an attempt to find Python.
if /I "%~1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" exit /b 1
if /I "%~1"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python3.12.exe" exit /b 1
"%~1" -c "%PROBE%" >nul 2>&1
if errorlevel 1 exit /b 1
set "PYTHON_EXE=%~1"
exit /b 0

:probe_launcher
if defined USE_PY exit /b 0
if not exist "%~1" exit /b 1
"%~1" -0p 2>nul | findstr /L /C:"3.12" >nul
if errorlevel 1 exit /b 1
"%~1" -3.12 -c "%PROBE%" >nul 2>&1
if errorlevel 1 exit /b 1
set "PY_LAUNCHER=%~1"
set "USE_PY=1"
exit /b 0
