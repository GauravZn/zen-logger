@echo off
color 0A
echo ===================================================
echo             ZEN LOGGER - AUTO INSTALLER
echo ===================================================
echo.

:: 1. Create a dedicated hidden folder in the User's directory
set INSTALL_DIR=%USERPROFILE%\.zenlogger
echo Creating directory at %INSTALL_DIR%...
mkdir "%INSTALL_DIR%" 2>nul

:: Copy the standalone exe into the hidden folder
copy logger.exe "%INSTALL_DIR%\logger.exe" /Y >nul

:: 2. Create the 'zlog' command wrapper
echo @echo off > "%INSTALL_DIR%\zlog.bat"
echo "%INSTALL_DIR%\logger.exe" %%* >> "%INSTALL_DIR%\zlog.bat"

:: 3. Safely add to Windows PATH using PowerShell
echo Adding Zen Logger to your System PATH...
powershell -Command "$p = [Environment]::GetEnvironmentVariable('Path', 'User'); if (-not ($p -split ';' -contains '%INSTALL_DIR%')) { [Environment]::SetEnvironmentVariable('Path', $p + ';%INSTALL_DIR%', 'User') }"

:: 4. Configure the invisible background daemon
echo Configuring background daemon to start on boot...
set STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set VBS_STARTUP="%STARTUP_DIR%\ZenLoggerDaemon.vbs"

:: This VBScript forces the .exe to run completely hidden (WindowStyle 0)
echo Set WshShell = CreateObject("WScript.Shell") > %VBS_STARTUP%
echo WshShell.Run chr(34) ^& "%INSTALL_DIR%\logger.exe" ^& chr(34) ^& " daemon", 0 >> %VBS_STARTUP%
echo Set WshShell = Nothing >> %VBS_STARTUP%

:: 5. Snipe any old running daemons and start the new one
echo Starting the Zen Logger background process...
taskkill /F /IM logger.exe /T 2>nul
cscript /nologo %VBS_STARTUP%

echo.
echo ===================================================
echo INSTALLATION COMPLETE!
echo ===================================================
echo Close this window, open a fresh terminal, and type: zlog
echo.
pause