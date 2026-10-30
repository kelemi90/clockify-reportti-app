@echo off
REM Rakentaa ClockifyRaportti.exe -tiedoston. Vaatii Pythonin (python.org) Windowsissa.
python -m pip install -r requirements.txt
python -m PyInstaller --onefile --console --name ClockifyRaportti clockify_app.py
echo.
echo Valmis! Tiedosto: dist\ClockifyRaportti.exe
pause
