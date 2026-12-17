@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title PartyQuiz - запуск по Wi-Fi

set "ROOT=%~dp0"
set "HELPER=%ROOT%scripts\windows_start_helpers.ps1"
set "NOPAUSE="
if /i "%~1"=="--no-pause" set "NOPAUSE=1"

echo.
echo  ============================================
echo   PartyQuiz - запуск на Windows по Wi-Fi
echo  ============================================
echo.

where docker >nul 2>nul
if errorlevel 1 goto :no_docker

docker info >nul 2>nul
if errorlevel 1 goto :no_docker_engine

if not exist "%ROOT%.env" (
    echo  Файл .env не найден - запускаем мастер настройки...
    call :helper write-env
    if errorlevel 1 goto :env_failed
)

set "LAN_IP="
for /f "usebackq delims=" %%I in (`powershell -NoProfile -ExecutionPolicy Bypass -File "%HELPER%" ip`) do if not defined LAN_IP set "LAN_IP=%%I"
if not defined LAN_IP (
    echo  [ВНИМАНИЕ] Не удалось определить IPv4 по Wi-Fi. Использую localhost.
    set "LAN_IP=localhost"
)

set "HTTP_PORT="
for /f "usebackq delims=" %%P in (`powershell -NoProfile -ExecutionPolicy Bypass -File "%HELPER%" port`) do if not defined HTTP_PORT set "HTTP_PORT=%%P"
if not defined HTTP_PORT set "HTTP_PORT=80"

set "BASE_URL=http://%LAN_IP%:%HTTP_PORT%"
set "FRONTEND_BASE_URL=%BASE_URL%"
call :helper set-frontend "%BASE_URL%" >nul
if errorlevel 1 echo  [ВНИМАНИЕ] Не удалось обновить FRONTEND_BASE_URL в .env.

echo  Адрес в сети: %BASE_URL%
echo  Запускаем контейнеры: docker compose up -d
echo.
docker compose up -d
if errorlevel 1 goto :compose_failed

echo.
echo  Ожидаем готовности сервера...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$url='%BASE_URL%/'; for($i=0;$i -lt 60;$i++){ try { $r=Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2; if($r.StatusCode -ge 200 -and $r.StatusCode -lt 500){ exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 echo  [ВНИМАНИЕ] Сервер ещё запускается - страница может открыться чуть позже.

echo.
echo  ============================================
echo   Готово! Открываю админку в браузере...
echo  ============================================
echo   Админка:       %BASE_URL%/admin
echo   Экран:         %BASE_URL%/
echo   Вход игроков:  %BASE_URL%/play
echo   Веб-анкета:    %BASE_URL%/survey/КОД_КОМНАТЫ
echo.
echo  Телефоны и ноутбуки должны быть в той же Wi-Fi сети.
echo.
start "" "%BASE_URL%/admin"
echo  Можно закрыть это окно - игра продолжит работать.
if not defined NOPAUSE pause >nul
exit /b 0

:helper
powershell -NoProfile -ExecutionPolicy Bypass -File "%HELPER%" %*
exit /b %errorlevel%

:no_docker
echo  [ОШИБКА] Docker не найден.
echo  Установите Docker Desktop для Windows и запустите его, затем повторите start.bat.
echo.
if not defined NOPAUSE pause
exit /b 1

:no_docker_engine
echo  [ОШИБКА] Docker установлен, но движок не запущен.
echo  Откройте Docker Desktop, дождитесь завершения запуска и повторите start.bat.
echo.
if not defined NOPAUSE pause
exit /b 1

:env_failed
echo  [ОШИБКА] Не удалось создать файл .env.
echo.
if not defined NOPAUSE pause
exit /b 1

:compose_failed
echo.
echo  [ОШИБКА] docker compose up -d завершился с ошибкой.
echo  Проверьте, что Docker Desktop запущен, и посмотрите сообщения выше.
echo.
if not defined NOPAUSE pause
exit /b 1
