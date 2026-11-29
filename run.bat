@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
    pause
    exit /b 1
)
.venv\Scripts\python.exe -m streamlit run local_app.py --server.address 127.0.0.1
pause
