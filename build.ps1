$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
# История обновлений для окна настроек всегда синхронизируется с CHANGELOG.md.
Copy-Item (Join-Path $root 'CHANGELOG.md') (Join-Path $root 'malyshata\assets\changelog.md') -Force
& python -m PyInstaller --noconfirm --clean --windowed --onedir --name Malyshata `
    --icon "$root\malyshata\assets\app_icon.ico" `
    --add-data "$root\malyshata\assets;malyshata\assets" `
    --exclude-module PySide6.QtMultimedia `
    --exclude-module PySide6.QtMultimediaWidgets `
    --distpath "$root\dist" --workpath "$root\build" --specpath "$root\build" main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$releaseParent = Join-Path $root 'release'
$release = Join-Path $releaseParent 'Malyshata'
New-Item -ItemType Directory -Force -Path $releaseParent | Out-Null
if (Test-Path $release) { Remove-Item $release -Recurse -Force }
Copy-Item (Join-Path $root 'dist\Malyshata') $release -Recurse
Copy-Item (Join-Path $root 'README.md') (Join-Path $release 'README.md') -Force
if (Test-Path (Join-Path $root 'README_LINUX.md')) {
    Copy-Item (Join-Path $root 'README_LINUX.md') (Join-Path $release 'README_LINUX.md') -Force
}
Copy-Item (Join-Path $root 'CHANGELOG.md') (Join-Path $release 'CHANGELOG.md') -Force
Copy-Item (Join-Path $root 'install.ps1') (Join-Path $release 'install.ps1') -Force
Get-ChildItem $root -Filter '*.bat' -File | Copy-Item -Destination $release -Force
if (Test-Path (Join-Path $release 'screenshots')) { Remove-Item (Join-Path $release 'screenshots') -Recurse -Force }
Copy-Item (Join-Path $root 'screenshots') (Join-Path $release 'screenshots') -Recurse
$zip = Join-Path $releaseParent 'Malyshata-1.25.1-win64.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $release -DestinationPath $zip -CompressionLevel Optimal -Force
Write-Output ('Built: ' + (Join-Path $release 'Malyshata.exe'))
Write-Output ('Archive: ' + $zip)
