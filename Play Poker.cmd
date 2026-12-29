@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "interpreter=python"
if exist "%USERPROFILE%\anaconda3\python.exe" set "interpreter=%USERPROFILE%\anaconda3\python.exe"
if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\python.exe" set "interpreter=%CONDA_PREFIX%\python.exe"
if exist ".venv\Scripts\python.exe" set "interpreter=.venv\Scripts\python.exe"
"%interpreter%" -m poker
if errorlevel 1 (
    echo See the setup instructions in README.md if the game did not start.
    pause
)
