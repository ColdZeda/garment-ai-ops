@echo off
chcp 936 >nul
setlocal
title 2 - 启动客服知识库工作台
cd /d "%~dp0.."

set "PY=..\.venv-embed\Scripts\python.exe"
if not exist "%PY%" set "PY=E:\c\conda3\python.exe"

echo ============================================================
echo    启动客服知识库工作台
echo ============================================================
echo.

echo [1/4] 检查 Docker...
docker info >nul 2>&1
if errorlevel 1 (
  echo.
  echo [停] Docker Desktop 没开。
  echo      先打开 Docker Desktop，等右下角图标不再转圈，再双击本文件。
  echo.
  pause
  exit /b 1
)
echo       在跑。

echo [2/4] 本地向量服务（8088）...
netstat -an | findstr ":8088" | findstr LISTENING >nul 2>&1
if errorlevel 1 (
  pushd "cs-kb\serve"
  start "向量服务 8088" /min "%PY%" embed_server.py --port 8088
  popd
  echo       正在启动，加载模型约 3-4 秒...
  timeout /t 7 /nobreak >nul
) else (
  echo       已经在跑了，跳过。
)

echo [3/4] 数据库与接口（8081）...
pushd "cs-kb\deploy"
docker compose up -d
popd
timeout /t 6 /nobreak >nul

echo [4/4] 打开工作台（8501）...
pushd "cs-kb"
start "工作台 8501" "%PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
popd
echo       等它起来，大约 8 秒...
timeout /t 9 /nobreak >nul
start "" http://127.0.0.1:8501

echo.
echo ============================================================
echo    完成
echo    浏览器应该已经打开了。没打开就手动输入：
echo        http://127.0.0.1:8501
echo.
echo    注意：新开的那个小窗口别关，关了工作台就停了。
echo ============================================================
echo.
pause
exit /b 0
