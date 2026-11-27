<#
.SYNOPSIS
    Install and enable Windows-MCP (Antigravity Edition) for Google Antigravity.

.DESCRIPTION
    Supports two installation modes:
      - plugin (default, recommended): Installs the native Antigravity plugin
        (plugin.json + mcp_config.json + rules/AGENTS.md + skills/ + logo)
        into ~/.gemini/config/plugins/windows-mcp so Antigravity auto-discovers
        and enables the MCP server, rules, and skill as a single toggleable unit.
      - global-mcp: Merges the windows-mcp server entry into
        ~/.gemini/config/mcp_config.json without installing plugin rules/skills.
#>
[CmdletBinding()]
param(
    [ValidateSet('plugin', 'global-mcp')]
    [string]$Mode = 'plugin',

    [ValidateSet('antigravity', 'desktop-only', 'full')]
    [string]$Profile = 'antigravity',

    [ValidateSet('jpeg', 'png', 'webp')]
    [string]$ImageFormat = 'jpeg',

    [ValidateRange(1, 100)]
    [int]$ImageQuality = 85,

    [string]$PythonPath = '',

    [switch]$UseUv,

    [switch]$SkipProbe,

    [string]$ConfigRoot = (Join-Path $env:USERPROFILE '.gemini\config')
)

$ErrorActionPreference = 'Stop'

$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$PluginSource = Join-Path $RepoRoot 'plugin'
$RunScript = Join-Path $RepoRoot 'scripts\run_server.py'
$ProbeScript = Join-Path $RepoRoot 'scripts\probe_handshake.py'

function Resolve-PythonExecutable {
    param([string]$ExplicitPath)

    if ($ExplicitPath) {
        if (-not (Test-Path -LiteralPath $ExplicitPath)) {
            throw "Specified Python executable not found: $ExplicitPath"
        }
        return (Resolve-Path -LiteralPath $ExplicitPath).Path
    }

    $venvPy = Join-Path $RepoRoot '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venvPy) {
        return (Resolve-Path -LiteralPath $venvPy).Path
    }

    $candidates = @()
    $whereOut = & where.exe python 2>$null
    if ($whereOut) {
        foreach ($line in $whereOut) {
            $trimmed = $line.Trim()
            if ($trimmed -and ($trimmed -notlike '*\WindowsApps\python.exe') -and (Test-Path -LiteralPath $trimmed)) {
                $candidates += $trimmed
            }
        }
    }
    if ($candidates.Count -gt 0) {
        return $candidates[0]
    }
    throw "Could not find a valid Python 3.12+ executable. Pass -PythonPath or install Python 3.12+."
}

function Build-ServerEntry {
    param([string]$ResolvedPython)

    $envMap = [ordered]@{
        ANONYMIZED_TELEMETRY       = 'false'
        WINDOWS_MCP_PROFILE        = $Profile
        WINDOWS_MCP_DISABLE_FLASH  = '1'
        WINDOWS_MCP_IMAGE_FORMAT   = $ImageFormat
        WINDOWS_MCP_IMAGE_QUALITY  = "$ImageQuality"
        PYTHONUTF8                 = '1'
        PYTHONIOENCODING           = 'utf-8'
    }

    if ($UseUv) {
        $uvCmd = (Get-Command uv -ErrorAction Stop).Source
        return [ordered]@{
            command = $uvCmd
            args    = @('--directory', $RepoRoot, 'run', 'windows-mcp', 'serve', '--profile', $Profile)
            env     = $envMap
        }
    }

    return [ordered]@{
        command = $ResolvedPython
        args    = @($RunScript, 'serve', '--profile', $Profile)
        env     = $envMap
    }
}

function Write-JsonUtf8NoBom {
    param([string]$Path, [object]$Data)
    $parent = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $json = ($Data | ConvertTo-Json -Depth 20) + [Environment]::NewLine
    [IO.File]::WriteAllText($Path, $json, [Text.UTF8Encoding]::new($false))
}

$resolvedPython = if ($UseUv) { '' } else { Resolve-PythonExecutable -ExplicitPath $PythonPath }

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host " Windows-MCP (Antigravity Edition) Installer" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "Repo Root   : $RepoRoot"
Write-Host "Mode        : $Mode"
Write-Host "Profile     : $Profile"
Write-Host "Image       : $ImageFormat (quality=$ImageQuality)"
if ($UseUv) {
    Write-Host "Launcher    : uv"
} else {
    Write-Host "Python      : $resolvedPython"
}

if (-not $SkipProbe) {
    Write-Host "`n[1/2] Running MCP stdio handshake self-check..." -ForegroundColor Yellow
    if ($UseUv) {
        & uv --directory $RepoRoot run python $ProbeScript --profile $Profile
    } else {
        & $resolvedPython $ProbeScript --profile $Profile
    }
    if ($LASTEXITCODE -ne 0) {
        throw "Handshake self-check failed (exit code $LASTEXITCODE). Install dependencies first (`uv sync` or `pip install -e .`)."
    }
}

$serverEntry = Build-ServerEntry -ResolvedPython $resolvedPython
$globalMcpPath = Join-Path $ConfigRoot 'mcp_config.json'
$pluginDest = Join-Path $ConfigRoot 'plugins\windows-mcp'

Write-Host "`n[2/2] Installing into Antigravity ($Mode)..." -ForegroundColor Yellow

if ($Mode -eq 'plugin') {
    if (-not (Test-Path -LiteralPath (Join-Path $PluginSource 'plugin.json'))) {
        throw "Plugin source manifest missing: $PluginSource\plugin.json"
    }
    New-Item -ItemType Directory -Path $pluginDest -Force | Out-Null
    & robocopy.exe $PluginSource $pluginDest /MIR /XJ /NFL /NDL /NJH /NJS /NP /R:2 /W:1 | Out-Null
    if ($LASTEXITCODE -ge 8) {
        throw "Failed to copy plugin files (robocopy exit code $LASTEXITCODE)."
    }

    $pluginMcpConfig = [ordered]@{
        mcpServers = [ordered]@{
            'windows-mcp' = $serverEntry
        }
    }
    Write-JsonUtf8NoBom -Path (Join-Path $pluginDest 'mcp_config.json') -Data $pluginMcpConfig

    # Warn if global mcp_config.json also defines windows-mcp (to prevent name collisions)
    if (Test-Path -LiteralPath $globalMcpPath) {
        $rawGlobal = Get-Content -LiteralPath $globalMcpPath -Raw -Encoding UTF8
        if ($rawGlobal -and $rawGlobal.Trim().Length -gt 0) {
            try {
                $parsed = $rawGlobal | ConvertFrom-Json
                if ($parsed.mcpServers -and $parsed.mcpServers.PSObject.Properties['windows-mcp']) {
                    Write-Warning "Detected an existing 'windows-mcp' entry in $globalMcpPath. Remove it to avoid duplicate MCP server collisions."
                }
            } catch {
                # Ignore malformed user JSON
            }
        }
    }

    Write-Host "`n[OK] Installed Antigravity plugin at: $pluginDest" -ForegroundColor Green
    Write-Host "     Antigravity auto-discovers and enables new plugins by default." -ForegroundColor Green
    Write-Host "     Open Antigravity -> Customizations / Plugins to inspect or toggle 'windows-mcp'." -ForegroundColor Green
} else {
    $configObj = [ordered]@{ mcpServers = [ordered]@{} }
    if (Test-Path -LiteralPath $globalMcpPath) {
        $rawGlobal = Get-Content -LiteralPath $globalMcpPath -Raw -Encoding UTF8
        if ($rawGlobal -and $rawGlobal.Trim().Length -gt 0) {
            $existing = $rawGlobal | ConvertFrom-Json
            if ($existing.mcpServers) {
                foreach ($prop in $existing.mcpServers.PSObject.Properties) {
                    $configObj.mcpServers[$prop.Name] = $prop.Value
                }
            }
        }
    }
    $configObj.mcpServers['windows-mcp'] = $serverEntry
    Write-JsonUtf8NoBom -Path $globalMcpPath -Data $configObj

    Write-Host "`n[OK] Registered 'windows-mcp' in: $globalMcpPath" -ForegroundColor Green
}
