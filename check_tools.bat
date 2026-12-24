@echo off
REM DevShelf - read-only tool check. Installs nothing, changes nothing.
cd /d "%~dp0"
set OUT=tools_report.txt
echo DevShelf tool check > %OUT%
echo Date: %DATE% %TIME% >> %OUT%
ver >> %OUT%
echo. >> %OUT%

for %%T in (py python python3 pip node npm npx java javac gcc g++ clang clang++ dotnet go rustc cargo php ruby gem git winget code) do (
  echo ===== %%T ===== >> %OUT%
  where %%T >> %OUT% 2>&1
)

echo. >> %OUT%
echo ===== VERSIONS ===== >> %OUT%
echo --- py -0p >> %OUT%
py -0p >> %OUT% 2>&1
echo --- python >> %OUT%
python --version >> %OUT% 2>&1
echo --- node >> %OUT%
node -v >> %OUT% 2>&1
echo --- npm >> %OUT%
call npm -v >> %OUT% 2>&1
echo --- java >> %OUT%
java -version >> %OUT% 2>&1
echo --- gcc >> %OUT%
gcc --version >> %OUT% 2>&1
echo --- clang >> %OUT%
clang --version >> %OUT% 2>&1
echo --- dotnet >> %OUT%
dotnet --list-sdks >> %OUT% 2>&1
echo --- go >> %OUT%
go version >> %OUT% 2>&1
echo --- rustc >> %OUT%
rustc --version >> %OUT% 2>&1
echo --- php >> %OUT%
php -v >> %OUT% 2>&1
echo --- ruby >> %OUT%
ruby -v >> %OUT% 2>&1
echo --- git >> %OUT%
git --version >> %OUT% 2>&1
echo --- winget >> %OUT%
winget --version >> %OUT% 2>&1
echo --- code >> %OUT%
call code --version >> %OUT% 2>&1

echo.
echo Done. Results saved to %OUT%
echo You can close this window.
pause
