# PowerShell equivalent of bin/parsepdf, for contributors on native
# Windows shells (not Git Bash / WSL, where bin/parsepdf already works).
# Uses the Docker image when available, falling back to local binaries
# and saying exactly what's missing if neither is set up.

$Root = Split-Path -Parent $PSScriptRoot
$Image = "dwanou-pipeline"

function Write-Err($msg) { [Console]::Error.WriteLine($msg) }

$dockerAvailable = $false
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker image inspect $Image *> $null
    if ($LASTEXITCODE -eq 0) { $dockerAvailable = $true }
}

if ($dockerAvailable) {
    docker run --rm -v "${Root}:/work" $Image parsepdf @args
    exit $LASTEXITCODE
}

$missing = @()
foreach ($tool in @("ocrmypdf", "tesseract", "gs", "python")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { $missing += $tool }
}

if ($missing.Count -gt 0) {
    Write-Err "parsepdf: no '$Image' Docker image found, and these local tools are missing:"
    foreach ($tool in $missing) { Write-Err "  - $tool" }
    Write-Err ""
    Write-Err "Build the image instead (recommended, especially on Windows):"
    Write-Err "  docker build -t $Image -f docker/Dockerfile ."
    exit 1
}

$env:PYTHONPATH = $Root
python -m src.cli parsepdf @args
exit $LASTEXITCODE
