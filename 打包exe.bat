@echo off
chcp 65001 >nul 2>&1

echo ====================================
echo    BOOM Schedule Builder
echo ====================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    py --version >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python not found
        pause
        exit /b 1
    )
    set PYTHON=py
) else (
    set PYTHON=python
)

%PYTHON% -m pip install --upgrade pyinstaller -q 2>nul

echo Building...
set PYTHONUTF8=1
%PYTHON% -m PyInstaller --noconfirm --onefile --noconsole --clean --name "BOOMSchedule" --add-data "course_data.json;." --add-data "sample_data.json;." main.py

if errorlevel 1 (
    echo [ERROR] Build failed
    pause
    exit /b 1
)

echo.
echo Done! Output: dist\BOOMSchedule.exe
echo.
pause
