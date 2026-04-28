@echo off
setlocal
cd /d "%~dp0"

echo.
echo ================================================================
echo   W^&B Metric Export Tool
echo ================================================================
echo.

python --version >nul 2>nul
if errorlevel 1 (
  echo [error] Python was not found.
  echo [help] Install Python or add it to PATH, then run this again.
  pause
  exit /b 1
)

python -c "import wandb" >nul 2>nul
if errorlevel 1 (
  echo [setup] Python package 'wandb' is not installed.
  echo [setup] This tool needs to run:
  echo         python -m pip install wandb
  echo.
  set /p install_wandb="Type Y to install wandb now. Anything else stops: "
  if /i not "%install_wandb%"=="Y" (
    echo [stop] wandb was not installed.
    pause
    exit /b 1
  )
  python -m pip install wandb
  if errorlevel 1 (
    echo [error] Failed to install wandb.
    pause
    exit /b 1
  )
)

echo [check] Checking local W^&B credentials...
set WANDB_LOGIN_STATE=missing
for /f "usebackq delims=" %%s in (`python -c "import os,pathlib; home=pathlib.Path.home(); files=[home/'.netrc',home/'_netrc']; ok=bool(os.environ.get('WANDB_API_KEY')); ok=ok or any(f.exists() and 'api.wandb.ai' in f.read_text(errors='ignore') for f in files); print('ok' if ok else 'missing')" 2^>nul`) do set WANDB_LOGIN_STATE=%%s

if /i "%WANDB_LOGIN_STATE%"=="ok" (
  echo [login] Local W^&B credentials found.
) else (
  echo [login] W^&B login is required.
  python wbe.py login
  if errorlevel 1 (
    echo [error] W^&B login failed.
    pause
    exit /b 1
  )
)

if exist wbe_config.bat call wbe_config.bat

if "%WANDB_ENTITY%"=="" goto setup_config
if "%WANDB_PROJECT%"=="" goto setup_config
goto end_setup_config

:setup_config
echo.
echo [setup] Initializing W^&B Project Settings (Saved locally to wbe_config.bat)
if "%WANDB_ENTITY%"=="" set /p WANDB_ENTITY="Enter W^&B Entity (e.g. your username or org): "
if "%WANDB_PROJECT%"=="" set /p WANDB_PROJECT="Enter W^&B Project (e.g. my-project): "
echo set WANDB_ENTITY=%WANDB_ENTITY%> wbe_config.bat
echo set WANDB_PROJECT=%WANDB_PROJECT%>> wbe_config.bat
echo [setup] Configuration saved.

:end_setup_config
:menu
echo.
echo ================================================================
echo   Main Menu
echo ================================================================
echo   1. List recent runs
echo   2. Search runs by name
echo.
echo   3. Export ALL scalar metrics from a run
echo   4. Export train/* and val/* metrics from a run
echo   5. Export selected metrics from a run
echo.
echo   6. Re-login to W^&B
echo   7. Help
echo   0. Exit
echo ================================================================
echo.
set /p choice="Enter number: "

if "%choice%"=="1" goto list
if "%choice%"=="2" goto search
if "%choice%"=="3" goto export_all
if "%choice%"=="4" goto export_train_val
if "%choice%"=="5" goto export_selected
if "%choice%"=="6" goto relogin
if "%choice%"=="7" goto help
if "%choice%"=="0" goto end

echo [warn] Unknown choice.
goto menu

:list
python wbe.py list-runs
pause
goto menu

:search
echo.
echo ------------------------------------------------
echo   Search runs by display name
echo ------------------------------------------------
set /p q="Run name search text, e.g. oi150k: "
python wbe.py list-runs --name "%q%"
pause
goto menu

:export_all
echo.
echo ------------------------------------------------
echo   Export ALL scalar metrics
echo ------------------------------------------------
set /p run="Run id or exact run name: "
python wbe.py export --run "%run%" --mode all
pause
goto menu

:export_train_val
echo.
echo ------------------------------------------------
echo   Export train/* and val/* metrics
echo ------------------------------------------------
set /p run="Run id or exact run name: "
python wbe.py export --run "%run%" --mode metrics --metrics "train/*" "val/*"
pause
goto menu

:export_selected
echo.
echo ------------------------------------------------
echo   Export selected metrics
echo ------------------------------------------------
set /p run="Run id or exact run name: "
echo Enter metric names or patterns separated by spaces.
echo Example: train/lr train/loss val/competition_I2T_text_R@10
set /p metrics="Metrics: "
python wbe.py export --run "%run%" --mode metrics --metrics %metrics%
pause
goto menu

:relogin
python wbe.py login --relogin
pause
goto menu

:help
python wbe.py --help
echo.
python wbe.py export --help
pause
goto menu

:end
endlocal
