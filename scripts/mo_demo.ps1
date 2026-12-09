param([switch]$KhongMoCuaSo)

# Launcher demo: chi khoi dong ban da chuan bi, khong build/pull/cai thu vien.
$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$deployDirectory = Join-Path $projectRoot 'deploy'
$demoUrl = 'http://127.0.0.1:8080'

function Find-DockerCli {
    $command = Get-Command docker -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'),
        (Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\docker.exe')
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    throw 'Khong tim thay Docker Desktop. Can cai dat va chuan bi may demo truoc.'
}

try {
    $dockerCli = Find-DockerCli
    Write-Host 'ViGuard: mo ban demo da chuan bi san (khong build, khong tai image).'
    & $dockerCli info --format '{{.ServerVersion}}' *> $null
    if ($LASTEXITCODE -ne 0) {
        $desktopCandidates = @(
            (Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe'),
            (Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe')
        )
        $desktop = $desktopCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if (-not $desktop) { throw 'Hay mo Docker Desktop, doi san sang roi mo lai ViGuard.' }
        Start-Process -FilePath $desktop -WindowStyle Hidden
        Write-Host 'Dang cho Docker Desktop san sang...'
        $deadline = [DateTime]::UtcNow.AddSeconds(150)
        do {
            Start-Sleep -Seconds 2
            & $dockerCli info --format '{{.ServerVersion}}' *> $null
            if ($LASTEXITCODE -eq 0) { break }
        } while ([DateTime]::UtcNow -lt $deadline)
        if ($LASTEXITCODE -ne 0) { throw 'Docker chua san sang. Kiem tra Docker Desktop va thu lai.' }
    }
    foreach ($image in @('viguard-api:vl18', 'viguard-web:vl18', 'postgres:16')) {
        & $dockerCli image inspect $image --format '{{.Id}}' *> $null
        if ($LASTEXITCODE -ne 0) {
            throw "Chua co image $image tren may nay. Can chuan bi ban demo truoc; launcher khong tu tai/build."
        }
    }
    Push-Location $deployDirectory
    try {
        & $dockerCli compose -f docker-compose.yml -f docker-compose.ocr.yml up -d --no-build --no-recreate --pull never --wait --wait-timeout 180
        if ($LASTEXITCODE -ne 0) { throw 'Khong khoi dong duoc dich vu; xem thong bao Docker o tren.' }
    } finally {
        Pop-Location
    }
    $health = Invoke-RestMethod -Uri "$demoUrl/health" -TimeoutSec 15
    if ($health.status -ne 'ok' -or $health.db -ne 'ok' -or $health.model -eq 'off') {
        throw 'API, co so du lieu hoac model chua san sang. Khong tu dong build lai.'
    }
    if (-not $KhongMoCuaSo) {
        $edgeCandidates = @(
            (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
            (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe')
        )
        $edge = $edgeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if ($edge) {
            Start-Process -FilePath $edge -ArgumentList "--app=$demoUrl", '--new-window'
        } else {
            Start-Process -FilePath $demoUrl
        }
    }
    Write-Host "Da san sang: $demoUrl. Dang nhap bang tai khoan cu."
} catch {
    Write-Host "Khong mo duoc ViGuard: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
