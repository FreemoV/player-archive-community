@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
python.exe -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto try_launcher
python.exe "%~dp0desktop_collector\collect_all.py" %*
goto end_run
:try_launcher
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto missing
py -3 "%~dp0desktop_collector\collect_all.py" %*
:end_run
set "COLLECT_RESULT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %COLLECT_RESULT%
:missing
echo Для сборщика нужен Python 3.10 или новее. Для импорта Hydra дополнительно нужен Node.js 18+ x64.
if "%~1"=="" pause
exit /b 1
