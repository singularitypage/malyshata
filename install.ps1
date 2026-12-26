param(
    [switch]$NoLaunch,
    [string]$InstallDir = ''
)
$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$exeName = 'Malyshata.exe'
if (-not (Test-Path (Join-Path $source $exeName))) {
    Write-Host 'Не найден Malyshata.exe рядом с установщиком. Распакуй архив целиком и запусти Установить Малышат.bat из папки Malyshata.' -ForegroundColor Red
    exit 1
}
if ([string]::IsNullOrWhiteSpace($InstallDir)) {
    $InstallDir = Join-Path $env:LOCALAPPDATA 'Programs\Malyshata'
}
$InstallDir = [IO.Path]::GetFullPath($InstallDir)
$srcFull = [IO.Path]::GetFullPath($source).TrimEnd('\')
$dstFull = $InstallDir.TrimEnd('\')
if ($srcFull -ne $dstFull) {
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    & robocopy $srcFull $dstFull /E /IS /IT /R:3 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Не удалось скопировать файлы (robocopy $LASTEXITCODE)." }
}
$exe = Join-Path $InstallDir $exeName
$shell = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
if ([string]::IsNullOrWhiteSpace($desktop)) { $desktop = Join-Path $env:USERPROFILE 'Desktop' }
$startPrograms = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'
if (-not (Test-Path $startPrograms)) { New-Item -ItemType Directory -Force -Path $startPrograms | Out-Null }
$links = @((Join-Path $desktop 'Малышата.lnk'), (Join-Path $startPrograms 'Малышата.lnk'))
foreach ($lnkPath in $links) {
    $lnk = $shell.CreateShortcut($lnkPath)
    $lnk.TargetPath = $exe
    $lnk.WorkingDirectory = $InstallDir
    $lnk.IconLocation = "$exe,0"
    $lnk.Description = 'Малышата — пушистые котики от Artisha Studio'
    $lnk.Save()
}
Write-Host "Готово! Малышата установлены в $InstallDir" -ForegroundColor Green
Write-Host "Ярлык «Малышата» создан на рабочем столе и в меню «Пуск»."
if (-not $NoLaunch) {
    Start-Process -FilePath $exe -WorkingDirectory $InstallDir
}
