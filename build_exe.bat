@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Pythonia ei loytynyt. Asenna Python 3 ja valitse "Add Python to PATH".
    exit /b 1
)

echo Paivitetaan riippuvuudet...
python -m pip install --upgrade pip
if errorlevel 1 exit /b 1
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo Rakennetaan sovellus...
if exist "dist" rmdir /s /q "dist"
if exist "build\ClockifyRaportti" rmdir /s /q "build\ClockifyRaportti"
python -m PyInstaller --noconfirm --clean ClockifyRaportti.spec
if errorlevel 1 exit /b 1

set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" (
    echo Luodaan asennuspaketti...
    "%ISCC%" "ClockifyRaportti.iss"
    if errorlevel 1 exit /b 1
    if exist "dist\ClockifyRaportti" rmdir /s /q "dist\ClockifyRaportti"
    if exist "build" rmdir /s /q "build"
    if exist "__pycache__" rmdir /s /q "__pycache__"
    echo.
    echo Valmis!
    echo Asennuspaketti: dist\ClockifyRaportti-Setup.exe
) else (
    echo.
    echo Sovellus on valmis: dist\ClockifyRaportti\ClockifyRaportti.exe
    echo Inno Setup 6 ei loytynyt, joten asennuspaketti jai luomatta.
)

endlocal
