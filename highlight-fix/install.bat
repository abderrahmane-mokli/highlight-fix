@echo off
cd /d "%~dp0"
setlocal
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>&1
if errorlevel 1 goto python
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))"
if errorlevel 1 goto python
py -3 -m venv .venv
if errorlevel 1 goto fail
goto install
:python
python -c "import sys; sys.exit(sys.version_info < (3,10))"
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "import symspellpy, pynput, pyperclip"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" main.py --validate-config
if errorlevel 1 goto fail
echo Setup complete. Double-click run.bat to start.
exit /b 0
:fail
echo Setup failed. See the error above. Python 3.10+ is required.
pause
exit /b 1
