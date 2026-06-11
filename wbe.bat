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

python -m pip --version >nul 2>nul
if not errorlevel 1 goto pip_ok

echo [setup] Python package manager 'pip' is not installed
echo [setup] This tool needs 'pip' to install 'wandb'.
echo.
set /p install_pip="Type Y to install/restore pip now. Anything else stops: "
if /i not "%install_pip%"=="Y" (
  echo [stop] pip was not installed.
  pause
  exit /b 1
)
echo [setup] installing/restoring pip...
python -m ensurepip --default-pip
if errorlevel 1 (
  echo [error] Failed to install pip automatically.
  echo [help] Please install pip manually (https://pip.pypa.io/en/stable/installation/).
  pause
  exit /b 1
)
echo [setup] pip installed successfully.

:pip_ok


python -c "import wandb" >nul 2>nul
if not errorlevel 1 goto wandb_installed 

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

:wandb_installed  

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
echo [setup] Initializing Wandb Project Settings (Saved locally to wbe_config.bat)
if "%WANDB_ENTITY%"=="" set /p WANDB_ENTITY="Enter Wandb Entity (e.g. your username or org): "
if "%WANDB_PROJECT%"=="" set /p WANDB_PROJECT="Enter Wandb Project (e.g. my-project): "
echo set WANDB_ENTITY=%WANDB_ENTITY%> wbe_config.bat
echo set WANDB_PROJECT=%WANDB_PROJECT%>> wbe_config.bat
echo [setup] Configuration saved.

:end_setup_config
:menu
echo.
echo ================================================================
echo   Main Menu
echo ----------------------------------------------------------------
echo   Target Project : %WANDB_ENTITY% / %WANDB_PROJECT%
echo ================================================================
echo   1. List recent runs
echo   2. Search runs by name
echo.
echo   3. Export ALL scalar metrics from a run
echo   4. Export train/* and val/* metrics from a run
echo   5. Export selected metrics from a run
echo.
echo   6. Re-login to W^&B
echo   7. Change W^&B Project Settings (Entity / Project)
echo   8. Help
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
if "%choice%"=="7" goto change_config
if "%choice%"=="8" goto help
if "%choice%"=="0" goto end

echo [warn] Unknown choice.
goto menu

:list
python wbe.py list-runs
if not errorlevel 1 goto list_ok
echo.
echo ================================================================
echo   [Error] Failed to fetch Wandb data. Please check the following:
echo   1. Are the Entity and Project settings correct? (Check with Option 7)
echo   2. Is your internet connection active?
echo   3. Are your Wandb login credentials valid? (Try Option 6 to re-login)
echo ================================================================
:list_ok
pause
goto menu

:search
echo.
echo ------------------------------------------------
echo   Search runs by display name
echo ------------------------------------------------
set /p q="Run name search text, e.g. oi150k: "
python wbe.py list-runs --name "%q%"
if not errorlevel 1 goto search_ok
echo.
echo ================================================================
echo   [Error] Search failed. (Please check project settings/network)
echo ================================================================
:search_ok
pause
goto menu

:export_all
echo.
echo ------------------------------------------------
echo   Export ALL scalar metrics
echo ------------------------------------------------
set /p run="Run ID, name, 'all', or comma-separated list: "
python wbe.py export --run "%run%" --mode all
if not errorlevel 1 goto export_all_ok
echo.
echo ================================================================
echo   [Error] Data export failed.
echo   - Please verify if the Run ID exists.
echo   - Check if your Entity and Project settings are correct (Option 7).
echo ================================================================
:export_all_ok
pause
goto menu

:export_train_val
echo.
echo ------------------------------------------------
echo   Export train/* and val/* metrics
echo ------------------------------------------------
set /p run="Run ID, name, 'all', or comma-separated list: "
python wbe.py export --run "%run%" --mode metrics --metrics "train/*" "val/*"
if not errorlevel 1 goto export_train_val_ok
echo.
echo ================================================================
echo   [Error] Data export failed.
echo   - Please verify if the Run ID exists.
echo   - Check if your Entity and Project settings are correct (Option 7).
echo ================================================================
:export_train_val_ok
pause
goto menu

:export_selected
echo.
echo ------------------------------------------------
echo   Export selected metrics
echo ------------------------------------------------
set /p run="Run ID, name, 'all', or comma-separated list: "
echo Enter metric names or patterns separated by spaces.
echo Example: train/lr train/loss val/competition_I2T_text_R@10
set /p metrics="Metrics: "
python wbe.py export --run "%run%" --mode metrics --metrics %metrics%
if not errorlevel 1 goto export_selected_ok
echo.
echo ================================================================
echo   [Error] Data export failed.
echo   - Please verify if the Run ID exists.
echo   - Check if your Entity and Project settings are correct (Option 7).
echo ================================================================
:export_selected_ok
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

:change_config
set WANDB_ENTITY=
set WANDB_PROJECT=
echo [setup] Resetting project configuration...
goto setup_config

:end
endlocal
