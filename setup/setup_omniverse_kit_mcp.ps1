# setup_omniverse_kit_mcp.ps1 — Clone omniverse-kit-mcp repo, uv sync, register MCP server
# Run via: setup-omniverse-kit-mcp.bat (same directory)

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'

$RepoUrl    = "https://github.com/KappyDays/omniverse-kit-mcp.git"
$RepoDir    = Join-Path $env:USERPROFILE "workspace\omniverse-kit-mcp"

Write-Host ""
Write-Host "======================================================" -ForegroundColor Cyan
Write-Host "   Omniverse Kit MCP Server Setup                          " -ForegroundColor Cyan
Write-Host "======================================================" -ForegroundColor Cyan

# ── Step 1: Check prerequisites ─────────────────────────────────────────────

Write-Host ""
Write-Host "[ 1/4 ] Checking prerequisites..." -ForegroundColor Yellow

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "  [FAIL] git not found. Please install Git and try again." -ForegroundColor Red
    exit 1
}
Write-Host "  [OK]   git: $(git --version)" -ForegroundColor Green

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "  [FAIL] uv not found. Install: 'pip install uv' or 'winget install astral-sh.uv'" -ForegroundColor Red
    exit 1
}
Write-Host "  [OK]   uv: $(uv --version)" -ForegroundColor Green

# ── Step 2: Clone or verify repo ────────────────────────────────────────────

Write-Host ""
Write-Host "[ 2/4 ] Checking repo at $RepoDir ..." -ForegroundColor Yellow

$PyprojectFile = Join-Path $RepoDir "pyproject.toml"

if (Test-Path $PyprojectFile) {
    Write-Host "  [OK]   Already exists: $RepoDir" -ForegroundColor Green
    Write-Host "         Running uv sync to ensure deps are up to date..." -ForegroundColor DarkGray
    Push-Location $RepoDir
    try {
        uv sync --locked --quiet
        if ($LASTEXITCODE -ne 0) { throw "uv sync failed." }
    } finally {
        Pop-Location
    }
    Write-Host "  [OK]   uv sync done." -ForegroundColor Green
} else {
    # Create parent directory if needed
    $ParentDir = Split-Path -Parent $RepoDir
    if (-not (Test-Path $ParentDir)) {
        New-Item -ItemType Directory -Path $ParentDir -Force | Out-Null
    }

    if (Test-Path $RepoDir) {
        throw "Existing directory has no project manifest. Check the checkout at $RepoDir."
    }

    Write-Host "  Cloning from $RepoUrl ..." -ForegroundColor DarkGray
    git clone $RepoUrl $RepoDir
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [FAIL] git clone failed." -ForegroundColor Red
        exit 1
    }
    Write-Host "  [OK]   Clone complete." -ForegroundColor Green

    Write-Host "  Running uv sync..." -ForegroundColor DarkGray
    Push-Location $RepoDir
    uv sync --locked
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [FAIL] uv sync failed." -ForegroundColor Red
        Pop-Location
        exit 1
    }
    Pop-Location
    Write-Host "  [OK]   uv sync done." -ForegroundColor Green
}

# ── Step 3: Create .env if missing ──────────────────────────────────────────

Write-Host ""
Write-Host "[ 3/4 ] Checking .env configuration..." -ForegroundColor Yellow

$EnvFile    = Join-Path $RepoDir ".env"
$EnvExample = Join-Path $RepoDir ".env.example"
$LauncherSourceDir = Join-Path $RepoDir "setup\launchers"

if (Test-Path $EnvFile) {
    Write-Host "  [OK]   .env already exists." -ForegroundColor Green
} elseif (Test-Path $EnvExample) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "  [OK]   Created .env from .env.example (default: 127.0.0.1:8111)" -ForegroundColor Green
} else {
    # Create minimal .env
    @"
ISAAC_SIM_TIMEOUT=30.0
MCP_SERVER_NAME=isaacsim-validation-mcp
MCP_SERVER_PORT=8080
SCENARIOS_DIR=scenarios
"@ | Set-Content -Path $EnvFile -Encoding UTF8
    Write-Host "  [OK]   Created minimal .env." -ForegroundColor Green
}

# ── Launcher install helper ────────────────────────────────────────────────

function Install-McpLauncher {
    param(
        [string]$AppName,
        [string]$TargetDir,
        [string[]]$FileNames
    )

    if (-not (Test-Path $LauncherSourceDir)) {
        Write-Host "  [WARN] Launcher source folder missing: $LauncherSourceDir" -ForegroundColor Yellow
        return
    }

    if (-not (Test-Path $TargetDir)) {
        Write-Host "  [WARN] $AppName target folder not found. Skipping launcher install:" -ForegroundColor Yellow
        Write-Host "         $TargetDir" -ForegroundColor DarkGray
        return
    }

    foreach ($fileName in $FileNames) {
        $source = Join-Path $LauncherSourceDir $fileName
        $target = Join-Path $TargetDir $fileName
        if (-not (Test-Path $source)) {
            Write-Host "  [WARN] Missing launcher template: $source" -ForegroundColor Yellow
            continue
        }
        Copy-Item -LiteralPath $source -Destination $target -Force
        Write-Host "  [OK]   Installed $AppName launcher: $target" -ForegroundColor Green
    }
}

# ── Step 4: Install MCP-friendly manual launchers ──────────────────────────

Write-Host ""
Write-Host "[ 4/5 ] Installing MCP-friendly manual launchers..." -ForegroundColor Yellow

$profileRoots = @'
import json
from pathlib import Path
from omniverse_kit_mcp.config import IsaacSimProcessConfig

roots = {}
for profile in ("isaac-sim", "usd-composer"):
    config = IsaacSimProcessConfig(ISAAC_MCP_APP_PROFILE=profile)
    roots[profile] = str(Path(config.effective_kit_exe).absolute().parent.parent)
print(json.dumps(roots))
'@ | uv --directory $RepoDir run --no-sync python -
if ($LASTEXITCODE -ne 0) { throw "Cannot resolve the selected Kit installations." }
$roots = $profileRoots | ConvertFrom-Json
$IsaacSimDir = $roots.'isaac-sim'
$UsdComposerDir = $roots.'usd-composer'

Install-McpLauncher `
    -AppName "Isaac Sim" `
    -TargetDir $IsaacSimDir `
    -FileNames @("isaac-sim_mcp.bat", "isaac-sim_mcp.ps1")

Install-McpLauncher `
    -AppName "USD Composer" `
    -TargetDir $UsdComposerDir `
    -FileNames @("kkr_usd_composer_mcp.kit.bat", "kkr_usd_composer_mcp.kit.ps1")

# ── Step 5: Verify committed Codex workspace entries ─────────────────────────
# Never rewrite user/global agent configuration during project setup.
Write-Host ""
Write-Host "[ 5/5 ] Checking Codex workspace configuration ..." -ForegroundColor Yellow
foreach ($profile in @('isaac', 'usd-composer')) {
    foreach ($instance in @('instance-1', 'instance-2')) {
        $configPath = Join-Path $RepoDir "workspaces\$profile\$instance\.codex\config.toml"
        if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
            throw "Missing committed Codex config: $configPath"
        }
        Write-Host "  [OK]   $profile/$instance/.codex/config.toml" -ForegroundColor Green
    }
}

# ── Done ────────────────────────────────────────────────────────────────────
# Workspace .codex/config.toml files are committed with relative `../../..` to repo root
# (uv --directory resolves relative to Codex working dir = instance folder).

Write-Host ""
Write-Host "======================================================" -ForegroundColor Green
Write-Host "   Omniverse Kit MCP setup complete!                       " -ForegroundColor Green
Write-Host "======================================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor White
Write-Host "  1. Ensure Isaac Sim installed at:" -ForegroundColor Cyan
Write-Host "     $IsaacSimDir" -ForegroundColor DarkGray
Write-Host "  2. Ensure USD Composer built at:" -ForegroundColor Cyan
Write-Host "     $UsdComposerDir" -ForegroundColor DarkGray
Write-Host "  3. Manual MCP-safe launchers:" -ForegroundColor Cyan
Write-Host "     isaac-sim_mcp.bat / kkr_usd_composer_mcp.kit.bat" -ForegroundColor DarkGray
Write-Host "  4. cd into a workspace folder + start Codex:" -ForegroundColor Cyan
Write-Host "     cd workspaces\isaac\instance-1     # Isaac Sim instance 1, port 8111" -ForegroundColor DarkGray
Write-Host "     cd workspaces\usd-composer\instance-1  # USD Composer instance 1, port 8114" -ForegroundColor DarkGray
Write-Host "  5. Tools appear with prefix:" -ForegroundColor Cyan
Write-Host "     mcp__isaacsim-mcp-{1,2}__*       (Isaac instance)" -ForegroundColor DarkGray
Write-Host "     mcp__usdcomposer-mcp-{1,2}__*    (USD Composer instance)" -ForegroundColor DarkGray
Write-Host ""
