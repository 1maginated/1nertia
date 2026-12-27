@echo off
setlocal EnableDelayedExpansion

:: ── Version comes from branding.json. Change it there.
set MFLOW_VERSION=
for /f "delims=" %%v in ('python release_info.py version') do set MFLOW_VERSION=%%v
if "%MFLOW_VERSION%"=="" (
    echo [ERROR] Could not read the version. Is Python in PATH, and are you in packaging\?
    pause & exit /b 1
)
set MFLOW_ARCH=x64
set MFLOW_TAG=v%MFLOW_VERSION%
set MFLOW_ZIP=1nertia-%MFLOW_TAG%-%MFLOW_ARCH%-standalone.zip

title Build 1nertia %MFLOW_TAG%

echo.
echo  ============================================
echo   1nertia %MFLOW_TAG% ^| Build with PyInstaller
echo  ============================================
echo.
:: ── 0. Verify we're in the right folder ────────────────────────────────────
:: This .bat lives in packaging/, one level below the project root
:: (where main.py, app.ico, requirements.txt, core/, ui/, etc. are).
if not exist "..\main.py" (
    echo [ERROR] ..\main.py not found.
    echo         Run this .bat from packaging\ inside the 1nertia project
    echo         ^(main.py should be one level up^).
    pause & exit /b 1
)
if not exist "1nertia.spec" (
    echo [ERROR] 1nertia.spec not found in this folder.
    pause & exit /b 1
)
if not exist "..\app.ico" (
    echo [ERROR] ..\app.ico not found.
    echo         It should be in the project root, next to main.py.
    pause & exit /b 1
)
if not exist "..\requirements.txt" (
    echo [ERROR] ..\requirements.txt not found.
    pause & exit /b 1
)

:: ── 1. Check Python ─────────────────────────────────────────────────────────
echo [1/6] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found in PATH.
    echo         Install Python 3.10+ and check "Add to PATH" during setup.
    pause & exit /b 1
)
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo        Python !PYVER! found.

:: ── 2. Install / update dependencies ────────────────────────────────────────
echo.
echo [2/6] Installing dependencies (pip)...
python -m pip install --quiet --upgrade pip
if errorlevel 1 (
    echo [ERROR] Failed to upgrade pip.
    pause & exit /b 1
)
python -m pip install --quiet -r ..\requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies from requirements.txt.
    echo         ^(PySide6^) — PyInstaller needs it importable to resolve
    echo         hiddenimports correctly.
    pause & exit /b 1
)
python -m pip install --quiet pyinstaller
if errorlevel 1 (
    echo [ERROR] Failed to install PyInstaller.
    pause & exit /b 1
)
echo        Dependencies OK.

:: ── 3. Clean previous build ──────────────────────────────────────────────────
echo.
echo [3/6] Cleaning previous build...
if exist "dist\1nertia" (
    rmdir /s /q "dist\1nertia"
    echo        dist\1nertia removed.
)
if exist "build\1nertia" (
    rmdir /s /q "build\1nertia"
    echo        build\1nertia removed.
)
if exist "release\%MFLOW_ZIP%" (
    del /q "release\%MFLOW_ZIP%"
    echo        previous zip removed.
)

:: ── 4. Build with PyInstaller ────────────────────────────────────────────────
echo.
echo [4/6] Building with PyInstaller...
echo.

python -m PyInstaller 1nertia.spec --clean --noconfirm
if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller finished with errors.
    echo         Check the output above. Common causes:
    echo           - PySide6 not installed: pip install PySide6
    echo           - 1nertia.spec missing or malformed
    pause & exit /b 1
)

if not exist "dist\1nertia\1nertia.exe" (
    echo [ERROR] Build finished but dist\1nertia\1nertia.exe was not found.
    pause & exit /b 1
)

:: ── 5. Package dist\1nertia into a versioned .zip for the release ──────────────────────
echo.
echo [5/6] Packaging dist\1nertia -^> release\%MFLOW_ZIP%
if not exist "release" mkdir "release"

powershell -NoProfile -Command ^
    "Compress-Archive -Path 'dist\1nertia\*' -DestinationPath 'release\%MFLOW_ZIP%' -Force"
if errorlevel 1 (
    echo [ERROR] Failed to compress dist\1nertia.
    pause & exit /b 1
)

:: ── 6. Generate version.iss (size + SHA-256 for Inno Setup) ─────────────────
echo.
echo [6/6] Generating version.iss...

for /f "usebackq delims=" %%s in (`powershell -NoProfile -Command ^
    "(Get-ChildItem -Recurse -File 'dist\1nertia').Length | Measure-Object -Sum | Select-Object -ExpandProperty Sum"`) do set STANDALONE_SIZE=%%s

if "%STANDALONE_SIZE%"=="" (
    echo [ERROR] Could not calculate the size of dist\1nertia.
    pause & exit /b 1
)

for /f "usebackq delims=" %%h in (`powershell -NoProfile -Command ^
    "(Get-FileHash -Algorithm SHA256 -Path 'release\%MFLOW_ZIP%').Hash.ToLower()"`) do set STANDALONE_SHA256=%%h

if "%STANDALONE_SHA256%"=="" (
    echo [ERROR] Could not calculate the SHA-256 of release\%MFLOW_ZIP%.
    pause & exit /b 1
)

python release_info.py iss "release\%MFLOW_ZIP%" "dist\1nertia"
if errorlevel 1 (
    echo [ERROR] Could not write version.iss.
    pause & exit /b 1
)
> "release\%MFLOW_TAG%-build-summary.txt" (
    echo 1nertia %MFLOW_TAG% - build summary
    echo.
    echo Zip file:     %MFLOW_ZIP%
    echo Size:         %STANDALONE_SIZE% bytes
    echo SHA-256:      %STANDALONE_SHA256%
    echo.
    echo Paste the SHA-256 above into this version's changelog/release notes.
)

echo        version.iss generated.

echo.
echo  ============================================
echo   BUILD SUMMARY
echo  ============================================
echo   Version   : %MFLOW_TAG%  ^(%MFLOW_ARCH%^)
echo   Zip       : release\%MFLOW_ZIP%
echo   Size      : %STANDALONE_SIZE% bytes
echo   SHA-256   : %STANDALONE_SHA256%
echo   Summary   : release\%MFLOW_TAG%-build-summary.txt
echo  ============================================
echo.
echo  ============================================
echo   NEXT STEPS
echo  ============================================
echo   1. Make a GitHub release named %MFLOW_TAG% and attach release\%MFLOW_ZIP%
echo   2. Attach or link the source code of exactly this version ^(AGPL^)
echo   3. Publish the SHA-256 above in this version's changelog
echo   4. Open 1nertia.iss with Inno Setup 6 (6.4+) and compile the installer
echo   5. Run sign_release.bat to produce SHA256SUMS.txt + GPG signature
echo  ============================================
echo.
pause
