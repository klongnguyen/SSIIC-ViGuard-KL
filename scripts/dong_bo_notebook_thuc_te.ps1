# Sync embedded source and venv cell of notebook v2 using PowerShell.
# Read allowlisted source files only.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$target = Join-Path $repo 'eval/notebooks/ViGuard_HienPhat_Benchmark.ipynb'
$relative = @('constraints.txt', 'engine/pyproject.toml', 'eval/requirements-benchmark.txt',
    'eval/chinh_sach.json', 'scripts/tai_mo_hinh.py', 'scripts/mo_hinh.sha256')
$relative += Get-ChildItem -LiteralPath (Join-Path $repo 'engine/viguard_engine') -Filter '*.py' |
    Sort-Object Name | ForEach-Object { 'engine/viguard_engine/' + $_.Name }
$relative += @('eval/notebook_worker.py', 'eval/benchmark_session.py', 'eval/benchmark_stats.py',
    'eval/benchmark_plots.py', 'eval/benchmark_drive.py', 'eval/real_input_loader.py',
    'eval/chay_danh_gia.py', 'eval/metrics.py')
$utf8 = New-Object System.Text.UTF8Encoding($false)
[void][Reflection.Assembly]::LoadWithPartialName('System.IO.Compression')
$sha = [System.Security.Cryptography.SHA256]::Create()
function Get-Digest([byte[]] $bytes) {
    return ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant()
}
$manifest = [ordered]@{ schema = 1; scope = 'source only; no documents, labels, predictions or notebooks'; files_sha256 = [ordered]@{} }
$buffer = New-Object System.IO.MemoryStream
$zip = New-Object System.IO.Compression.ZipArchive($buffer, [System.IO.Compression.ZipArchiveMode]::Create, $true)
try {
    foreach ($rel in $relative) {
        $path = Join-Path $repo ($rel.Replace('/', [IO.Path]::DirectorySeparatorChar))
        # Cùng chuẩn LF với generator Python, không phụ thuộc core.autocrlf.
        $bytes = $utf8.GetBytes([IO.File]::ReadAllText($path, $utf8).Replace("`r`n", "`n"))
        $manifest.files_sha256[$rel] = Get-Digest $bytes
        $entry = $zip.CreateEntry($rel, [System.IO.Compression.CompressionLevel]::Optimal)
        $entry.LastWriteTime = [DateTimeOffset]::Parse('2026-12-09T00:00:00+00:00')
        $stream = $entry.Open()
        try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
    }
    $entry = $zip.CreateEntry('embedded_manifest.json', [System.IO.Compression.CompressionLevel]::Optimal)
    $entry.LastWriteTime = [DateTimeOffset]::Parse('2026-12-09T00:00:00+00:00')
    $bytes = $utf8.GetBytes(($manifest | ConvertTo-Json -Depth 10 -Compress))
    $stream = $entry.Open()
    try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
} finally { $zip.Dispose() }
$packed = $buffer.ToArray()
$buffer.Dispose()
$digest = Get-Digest $packed
$b64 = [Convert]::ToBase64String($packed)
$notebook = Get-Content -LiteralPath $target -Raw -Encoding UTF8 | ConvertFrom-Json
$source = $notebook.cells | Where-Object { $_.id -eq 'v2-source' }
if ($null -eq $source) { throw 'Missing v2-source cell.' }
$foundHash = $false
$foundPayload = $false
for ($i=0; $i -lt $source.source.Count; $i++) {
    if ($source.source[$i] -match '^PAYLOAD_SHA256 = ') {
        $source.source[$i] = 'PAYLOAD_SHA256 = "' + $digest + '"' + "`n"
        $foundHash = $true
    }
    if ($source.source[$i] -match '^PAYLOAD_B64 = ') {
        $source.source[$i] = 'PAYLOAD_B64 = "' + $b64 + '"' + "`n"
        $foundPayload = $true
    }
}
if (-not ($foundHash -and $foundPayload)) { throw 'Missing source hash or payload.' }
$envCell = $notebook.cells | Where-Object { $_.id -eq 'v2-env' }
if ($null -eq $envCell) { throw 'Missing v2-env cell.' }
$envSource = -join $envCell.source
$envSource = $envSource.Replace('if not PYTHON.exists():', 'if not PYTHON.exists() or not (ENV_DIR / "pyvenv.cfg").is_file():')
$envSource = $envSource.Replace('venv.EnvBuilder(with_pip=True, system_site_packages=False)', 'venv.EnvBuilder(with_pip=False, system_site_packages=False)')
$needle = 'if not (ENV_DIR / "installed.ok").is_file():'
$bootstrap = @'
# Colab may fail ensurepip. pip --python can manage a venv without pip.
pip_ready = subprocess.run([str(PYTHON), "-I", "-m", "pip", "--version"],
    env=CHILD_ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
if not pip_ready:
    command([sys.executable, "-m", "pip", "--python", ENV_DIR, "install", "pip"],
            "bootstrap_pip.log")
command([PYTHON, "-I", "-m", "pip", "--version"], "verify_pip.log")

'@
if (-not $envSource.Contains($needle)) { throw 'Missing install marker in v2-env.' }
if (-not $envSource.Contains('bootstrap_pip.log')) { $envSource = $envSource.Replace($needle, $bootstrap + $needle) }
$envCell.source = @([regex]::Matches($envSource, '(?:[^\n]*\n|[^\n]+$)') | ForEach-Object { $_.Value })
$note = $notebook.cells | Where-Object { $_.id -eq 'v2-env-note' }
if ($note) {
    $note.source = @('## 3. Create isolated environment' + "`n",
        "`n", 'The venv skips ensurepip; kernel pip bootstraps venv pip with `--python`.' + "`n",
        'Model dependencies are installed only in the venv.' + "`n")
}
$json = $notebook | ConvertTo-Json -Depth 100
[IO.File]::WriteAllText($target, $json + "`n", $utf8)
$check = Get-Content -LiteralPath $target -Raw -Encoding UTF8 | ConvertFrom-Json
$checkSource = $check.cells | Where-Object { $_.id -eq 'v2-source' }
$checkEnv = $check.cells | Where-Object { $_.id -eq 'v2-env' }
if (-not ((-join $checkSource.source).Contains($digest)) -or
    -not ((-join $checkEnv.source).Contains('with_pip=False')) -or
    -not ((-join $checkEnv.source).Contains('bootstrap_pip.log'))) {
    throw 'Notebook validation failed.'
}
Write-Output ('Validated notebook source; existing user outputs preserved; source files: ' + $manifest.files_sha256.Count + '; cells: ' + $check.cells.Count + '; SHA: ' + $digest)
