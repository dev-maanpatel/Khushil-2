@echo off
rem Starts MySQL if it is not running yet. Keep the MySQL window open while you work.
netstat -an | findstr /r /c:":3306 .*LISTENING" >nul && exit /b 0
set "MYSQL=%USERPROFILE%\ResolveIQ-MySQL"
if not exist "%MYSQL%\my.ini" (
  echo MySQL is not set up. Run setup_mysql.bat first.
  exit /b 1
)
start "ResolveIQ MySQL" /min "%MYSQL%\mysql-8.4.11-winx64\bin\mysqld.exe" "--defaults-file=%MYSQL%\my.ini" --console
exit /b 0
