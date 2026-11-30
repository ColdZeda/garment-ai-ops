@echo off
chcp 936 >nul
setlocal
title 2 - 启动客服知识库工作台

rem %~dp0 是「一键工具\」的末尾带反斜杠的路径；往上两层就是工作区根
set "ROOT=%~dp0..\.."
set "PY=%ROOT%\.venv-embed\Scripts\python.exe"
if not exist "%PY%" set "PY=E:\c\conda3\python.exe"
cd /d "%~dp0.."

echo ============================================================
echo    启动客服知识库工作台
echo ============================================================
echo.

echo [1/5] 检查 Docker...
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

echo [2/5] 本地向量服务（8088）...
netstat -an | findstr ":8088" | findstr LISTENING >nul 2>&1
if errorlevel 1 (
  start "向量服务 8088" /min "%PY%" "%~dp0..\cs-kb\serve\embed_server.py" --port 8088
  echo       正在启动，加载模型约 3-4 秒...
  ping -n 8 127.0.0.1 >nul
) else (
  echo       已经在跑了，跳过。
)

echo [3/5] 本地精排服务（8089）...
netstat -an | findstr ":8089" | findstr LISTENING >nul 2>&1
if errorlevel 1 (
  start "精排服务 8089" /min "%PY%" "%~dp0..\cs-kb\serve\rerank_server.py" --port 8089
  echo       正在启动，加载模型约 6-7 秒...
  ping -n 10 127.0.0.1 >nul
) else (
  echo       已经在跑了，跳过。
)

echo [4/5] 数据库与接口（8081）...
pushd "cs-kb\deploy"
docker compose up -d
popd
ping -n 7 127.0.0.1 >nul

echo [5/5] 打开工作台（8501）...
start "工作台 8501" "%PY%" -m streamlit run "%~dp0..\cs-kb\app.py" --server.address 127.0.0.1 --server.port 8501 --server.headless true
echo       等它起来，大约 10 秒...
ping -n 11 127.0.0.1 >nul
start "" http://127.0.0.1:8501

echo.
echo ============================================================
echo    完成
echo    浏览器应该已经打开了。没打开就手动输入：
echo        http://127.0.0.1:8501
echo.
echo    注意：新开的两个小窗口（8088 / 8089）别关，关了问答就废了。
echo    少一个的话它会降级：没有 8089 就只用向量检索，答得更差。
echo ============================================================
echo.
pause
exit /b 0
