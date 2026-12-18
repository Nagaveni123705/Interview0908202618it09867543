@echo off
cd /d "%~dp0"
echo Starting Interview Success Hub...
rem Skip Streamlit's first-run email prompt
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
  mkdir "%USERPROFILE%\.streamlit" 2>nul
  (echo [general]& echo email = "") > "%USERPROFILE%\.streamlit\credentials.toml"
)
rem Prefer standard Python 3.12 / 3.11, else default
set PYCMD=py
py -3.12 --version >nul 2>&1 && set PYCMD=py -3.12
if "%PYCMD%"=="py" py -3.11 --version >nul 2>&1 && set PYCMD=py -3.11
if not exist .venv\Scripts\python.exe %PYCMD% -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo INSTALL FAILED. Install standard Python 3.12 from python.org, tick "Add Python to PATH", then run this file again.
  pause
  exit /b 1
)
if not exist data\stories.json .venv\Scripts\python.exe scripts\seed_samples.py
.venv\Scripts\python.exe -m streamlit run app.py
pause
