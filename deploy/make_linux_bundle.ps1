# Make one file to copy to the Oracle Linux 7.9 server (run on Windows, needs internet once):
#
#   powershell -ExecutionPolicy Bypass -File deploy\make_linux_bundle.ps1
#
# Result: dist\mini_docauto.tar.gz = the project + wheels-linux\ (every package as a Linux wheel
# for Python 3.11 and glibc 2.17), so the server needs no internet for pip.
# NOT included: .venv, storage, logs, backup, dist and your Windows .env (it holds secrets).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$python = ".\.venv\Scripts\python.exe"

Write-Host "== 1. Download the Linux wheels"
Remove-Item -Recurse -Force dist -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force dist\mini_docauto\wheels-linux | Out-Null
& $python -m pip download --only-binary=:all: `
    --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 --platform manylinux1_x86_64 --platform linux_x86_64 `
    --python-version 3.11 --implementation cp --abi cp311 --abi abi3 --abi none `
    -r requirements-dev.txt -c constraints.txt -d dist\mini_docauto\wheels-linux
if ($LASTEXITCODE -ne 0) { throw "pip download failed" }

Write-Host "== 2. Copy the project"
$items = "app", "deploy", "models", "scripts", "tests", "main.py", "pytest.ini", "README.md",
         "requirements.txt", "requirements-dev.txt", "constraints.txt", ".env.example"
foreach ($item in $items) {
    Copy-Item -Recurse $item dist\mini_docauto\
}
Get-ChildItem -Recurse -Directory -Filter __pycache__ dist\mini_docauto | Remove-Item -Recurse -Force

Write-Host "== 3. Linux line endings for shell scripts, the service and .env.example"
$textFiles = Get-ChildItem -Recurse dist\mini_docauto\deploy -Include *.sh, *.service, *.ora
$textFiles += Get-Item dist\mini_docauto\.env.example
foreach ($file in $textFiles) {
    $text = [IO.File]::ReadAllText($file.FullName) -replace "`r`n", "`n"
    [IO.File]::WriteAllText($file.FullName, $text, (New-Object Text.UTF8Encoding $false))
}

Write-Host "== 4. Pack"
tar -czf dist\mini_docauto.tar.gz -C dist mini_docauto
if ($LASTEXITCODE -ne 0) { throw "tar failed" }
Remove-Item -Recurse -Force dist\mini_docauto
$size = [math]::Round((Get-Item dist\mini_docauto.tar.gz).Length / 1MB)
Write-Host "Done: dist\mini_docauto.tar.gz ($size MB). Copy it to the server (WinSCP / scp) and follow README."
