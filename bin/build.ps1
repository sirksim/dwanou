# PowerShell equivalent of bin/build, for contributors on native
# Windows shells (not Git Bash / WSL, where bin/build already works).
# `build` only needs Python + lxml/PyYAML, so it runs locally whenever
# those are available, falling back to the same Docker image as
# parsepdf.ps1 for contributors who set up nothing but Docker.

$Root = Split-Path -Parent $PSScriptRoot
$Image = "dwanou-pipeline"

function Write-Err($msg) { [Console]::Error.WriteLine($msg) }

$pythonOk = $false
if (Get-Command python -ErrorAction SilentlyContinue) {
    python -c "import lxml, yaml" *> $null
    if ($LASTEXITCODE -eq 0) { $pythonOk = $true }
}

if ($pythonOk) {
    $env:PYTHONPATH = $Root
    python -m src.cli build @args
    exit $LASTEXITCODE
}

if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker image inspect $Image *> $null
    if ($LASTEXITCODE -eq 0) {
        docker run --rm -v "${Root}:/work" $Image build @args
        exit $LASTEXITCODE
    }
}

Write-Err "build: python is missing the 'lxml' and/or 'pyyaml' packages, and no"
Write-Err "  '$Image' Docker image was found either."
Write-Err ""
Write-Err "Install locally:"
Write-Err "  pip install lxml PyYAML"
Write-Err "...or build the Docker image:"
Write-Err "  docker build -t $Image -f docker/Dockerfile ."
exit 1
