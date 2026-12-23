@echo off
REM Starts ServiceHub on port 29880 (syncs .venv with uv on each run), or deploys it to the server.
REM LABEL: ServiceHub
REM DESCRIPTION: One admin page for every model and tool service.
cd /d "%~dp0"
if /i "%~1"=="run" goto run
if /i "%~1"=="deploy" goto deploy
if /i "%~1"=="reset-password" goto reset_password

:menu
echo.
echo ServiceHub
echo.
echo   1  Run the hub
echo   2  Deploy ^(publish to live, release^)
echo   3  Reset admin password
echo   Q  Quit
echo.
choice /c 123Q /n /m "What do you want to do? "
if errorlevel 4 exit /b 0
if errorlevel 3 goto reset_password
if errorlevel 2 goto deploy

:run
uv sync
if errorlevel 1 (
    echo uv sync failed. Install uv: winget install astral-sh.uv
    pause
    exit /b 1
)
uv run python src/app.py
if errorlevel 1 (
    echo.
    echo ServiceHub stopped with an error. Port 29880 busy? Is uv missing? ^(winget install astral-sh.uv^)
    pause
)
exit /b 0

:reset_password
uv run python src/app.py reset-password
exit /b %errorlevel%

rem ---- Deploy: publish code. Set optional startup overrides directly on the deployment device.
rem Override the target: set DEPLOY_HOST / DEPLOY_DIR / DEPLOY_WEB_PORT before running, or put KEY=VALUE lines in the
rem git-ignored tools\deploy.local.ini (copy tools\deploy.local.example.ini) so the address stays out of the repository.
:deploy
setlocal enabledelayedexpansion
if exist "%~dp0tools\deploy.local.ini" for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%~dp0tools\deploy.local.ini") do set "%%A=%%B"
if not defined DEPLOY_HOST set "DEPLOY_HOST=lex@scutiserver1.local"
if not defined DEPLOY_DIR set "DEPLOY_DIR=/media/ZimaOS-HD/Apps/Applications/ServiceHub"
if not defined DEPLOY_WEB_PORT set "DEPLOY_WEB_PORT=7681"
for %%I in ("%~dp0.") do set "ROOT=%%~fI"

:d_menu
echo.
echo Target: %DEPLOY_HOST%:%DEPLOY_DIR%
echo.
echo   1  Publish code to the live branch
echo   2  Preview publish ^(dry run^)
echo   3  Fix server folder permissions ^(chown helper^)
echo   R  Release ^(publish to live, then tag VERSION^)
echo   Q  Quit
echo.
choice /c 123RQ /n /m "What do you want to do? "
set "PICK=%errorlevel%"
if %PICK%==5 exit /b 0
if %PICK%==1 call :d_publish
if %PICK%==2 call :d_publish --dry-run
if %PICK%==3 call :d_fixperms
if %PICK%==4 call :d_publish --release
goto d_menu

rem :d_publish [--dry-run | --release]
:d_publish
py "%ROOT%\tools\publish_live.py" %*
if errorlevel 1 (echo Publish failed. & exit /b 1)
if /i not "%~1"=="--dry-run" call :d_reminder "Code is on the live branch. On the server:" "git pull"
exit /b 0

rem The server's ssh user cannot chown by itself; root only exists in the web terminal.
rem Copies the command to the clipboard and opens that terminal: paste, Enter.
:d_fixperms
for /f "tokens=1,2 delims=@" %%U in ("%DEPLOY_HOST%") do (set "SVUSER=%%U" & set "SVHOST=%%V")
set "FIXCMD=chown -R %SVUSER% %DEPLOY_DIR%"
echo %FIXCMD%| clip
echo.
echo Copied to the clipboard:
echo   %FIXCMD%
echo Opening http://%SVHOST%:%DEPLOY_WEB_PORT%/ ^(root shell^). Paste the command there and press Enter.
start "" "http://%SVHOST%:%DEPLOY_WEB_PORT%/"
exit /b 0

rem :d_reminder <heading> <command> [note]
:d_reminder
echo.
echo ---- NEXT ON THE SERVER ----
echo %~1
echo   cd %DEPLOY_DIR%
set "SHOWCMD=%~2"
echo   !SHOWCMD!
if not "%~3"=="" echo   %~3
echo ----------------------------
exit /b 0
