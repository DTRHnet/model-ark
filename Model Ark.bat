@echo off
cd /d "%~dp0"
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if not errorlevel 1 (
  py -3 model_ark_ui.py
  goto :done
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if not errorlevel 1 (
  python model_ark_ui.py
  goto :done
)
echo.
echo Model Ark needs Python 3.9 or newer, and it was not found.
echo Install it from https://www.python.org/downloads/
echo During setup, tick "Add python.exe to PATH", then double-click
echo this launcher again. Nothing else to install - no dependencies.
echo.
:done
pause
