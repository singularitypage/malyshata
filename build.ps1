$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
& python -m PyInstaller --noconfirm --clean --windowed --onedir --name Zaykotiki `
    --icon "$root\zaykotiki\assets\app_icon.ico" `
    --add-data "$root\zaykotiki\assets;zaykotiki\assets" `
    --distpath "$root\dist" --workpath "$root\build" --specpath "$root\build" main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$releaseParent = Join-Path $root 'release'
$release = Join-Path $releaseParent 'Zaykotiki'
New-Item -ItemType Directory -Force -Path $releaseParent | Out-Null
if (Test-Path $release) { Remove-Item $release -Recurse -Force }
Copy-Item (Join-Path $root 'dist\Zaykotiki') $release -Recurse
Copy-Item (Join-Path $root 'README.md') (Join-Path $release 'README.md') -Force
Copy-Item (Join-Path $root 'CHANGELOG.md') (Join-Path $release 'CHANGELOG.md') -Force
Get-ChildItem $root -Filter '*.bat' -File | Copy-Item -Destination $release -Force
if (Test-Path (Join-Path $release 'screenshots')) { Remove-Item (Join-Path $release 'screenshots') -Recurse -Force }
Copy-Item (Join-Path $root 'screenshots') (Join-Path $release 'screenshots') -Recurse
$zip = Join-Path $releaseParent 'Zaykotiki-1.1.0-win64.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $release -DestinationPath $zip -CompressionLevel Optimal -Force
Write-Output ('Built: ' + (Join-Path $release 'Zaykotiki.exe'))
Write-Output ('Archive: ' + $zip)
