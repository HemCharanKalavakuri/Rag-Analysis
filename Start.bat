@echo off
setlocal
cd /d "%~dp0"
if /I not "%~d0"=="D:" (
 echo Please extract the project on D: before starting.
 pause
 exit /b 1
)
if not exist ".runtime" mkdir ".runtime"
set "TEMP=%CD%\.runtime"
set "TMP=%TEMP%"
set "HOME=%TEMP%"
set "USERPROFILE=%TEMP%"
set "PIP_NO_CACHE_DIR=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
if not exist ".venv\Scripts\python.exe" (
 py -3.12 -m venv .venv || goto failed
)
if not exist ".runtime\installed" (
 .venv\Scripts\python.exe -m pip install -r requirements.txt || goto failed
 echo ready>.runtime\installed
)
echo Open http://127.0.0.1:8501 in your browser
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.12, internet access and the error above.
pause
exit /b 1
