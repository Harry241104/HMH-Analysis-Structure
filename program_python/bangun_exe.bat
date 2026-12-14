@echo off
rem Membangun ulang HMH_Analysis_Structure.exe (versi 2) dari kode Python di folder ini.
rem Hasil exe disalin ke folder di atasnya. Exe versi lama ada di ..\backup_v1.0
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed ^
    --name HMH_Analysis_Structure --icon "%~dp0ikon.ico" ^
    --add-data "%~dp0ikon.png;." --add-data "%~dp0ikon_28.png;." --collect-data sv_ttk ^
    --exclude-module pypdfium2 ^
    --distpath dist --workpath build --specpath build ^
    morison_app.py
if errorlevel 1 (
    echo.
    echo GAGAL membangun exe.
    pause
    exit /b 1
)
copy /y "dist\HMH_Analysis_Structure.exe" "..\HMH_Analysis_Structure.exe" >nul
echo.
echo Selesai: ..\HMH_Analysis_Structure.exe
pause
