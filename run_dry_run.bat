@echo off
cd /d "%~dp0"
setlocal
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import symspellpy" >nul 2>&1
if errorlevel 1 goto setup
goto run
:setup
echo Setting up the local environment...
call install.bat
if errorlevel 1 exit /b 1
:run
if "%~1"=="" goto gui
".venv\Scripts\python.exe" main.py --dry-run %*
set "result=%errorlevel%"
if not "%result%"=="0" pause
exit /b %result%
:gui
start "" ".venv\Scripts\pythonw.exe" gui.py --dry-run
if errorlevel 1 pause
exit /b %errorlevel%
