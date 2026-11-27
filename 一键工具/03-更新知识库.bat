@echo off
chcp 936 >nul
setlocal
title 3 - 更新知识库
cd /d "%~dp0.."

set "PY=E:\c\conda3\python.exe"
if not exist "%PY%" set "PY=..\.venv-embed\Scripts\python.exe"

echo ============================================================
echo    更新知识库（把 4 份语料灌进去）
echo ============================================================
echo.

echo [1/2] 检查接口（8081）...
curl.exe -s -m 3 -o nul http://localhost:8081/health 2>nul
if errorlevel 1 (
  echo.
  echo [停] 接口没起来。
  echo      先双击「02-启动客服工作台.bat」，等浏览器打开了，再回来双击本文件。
  echo.
  pause
  exit /b 1
)
echo       在跑。

echo [2/2] 开始灌...
echo.

call :one "catalog\faq.md"
call :one "catalog\policy.md"
call :one "cs-kb\corpus\kb-size-chart.md"
call :one "cs-kb\corpus\kb-products.md"

echo.
echo ------------------------------------------------------------
echo  现在库里有什么：
echo ------------------------------------------------------------
"%PY%" "cs-kb\tools\ingest.py" --list

echo.
echo ============================================================
echo    基数对照：4 份 = 90 块（FAQ 41 + 政策 11 + 尺码表 7 + 商品 31）
echo.
echo    对得上 -> 可以了。
echo    多了   -> 多半是「改了语料又灌了一遍」，旧的那份还在。
echo              去工作台「知识库管理」页把旧文档删掉，再重跑本文件。
echo    少了   -> 上面 4 个文件有一个没灌进去，往上翻看是哪一行报错。
echo ============================================================
echo.
pause
exit /b 0

:one
echo --- %~1
"%PY%" "cs-kb\tools\ingest.py" --file "%~1"
if errorlevel 1 echo     [这一份失败了] 把上面的字发给技术同事
exit /b 0
