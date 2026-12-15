@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo  Vedananya Typing Master - Windows Builder
echo ==========================================

where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 is required on the BUILD computer.
  echo This is only for building the installer; students do not need Python.
  echo Install Python from https://www.python.org/downloads/windows/ and rerun.
  pause
  exit /b 1
)

py -3.11 -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --clean --windowed --onedir --name VedananyaTypingMaster --icon assets\vedananya_app_icon.ico --add-data "assets;assets" main.py
if errorlevel 1 goto failed

where ISCC.exe >nul 2>nul
if errorlevel 1 (
  echo Inno Setup is not installed. Trying winget...
  where winget >nul 2>nul
  if errorlevel 1 (
    echo Install Inno Setup 6 or build through the included GitHub Actions workflow.
    goto failed
  )
  winget install --id JRSoftware.InnoSetup --exact --silent --accept-package-agreements --accept-source-agreements
)

if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
  "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" installer.iss
) else if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
  "%ProgramFiles%\Inno Setup 6\ISCC.exe" installer.iss
) else (
  echo Could not locate Inno Setup compiler. Use GitHub Actions workflow.
  goto failed
)
if errorlevel 1 goto failed
echo.
echo SUCCESS: Output\VedananyaTypingMaster_Setup.exe
echo This installer bundles the Python runtime and app dependencies.
pause
exit /b 0

:failed
echo.
echo BUILD FAILED. Read the error above.
pause
exit /b 1
