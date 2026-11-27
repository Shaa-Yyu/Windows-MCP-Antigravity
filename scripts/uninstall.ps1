<#
.SYNOPSIS
    Uninstall Windows-MCP (Antigravity Edition) from Google Antigravity.
#>
[CmdletBinding()]
param(
    [string]$ConfigRoot = (Join-Path $env:USERPROFILE '.gemini\config')
)

$ErrorActionPreference = 'Stop'

$pluginDest = Join-Path $ConfigRoot 'plugins\windows-mcp'
$globalMcpPath = Join-Path $ConfigRoot 'mcp_config.json'
$removedAnything = $false

if (Test-Path -LiteralPath $pluginDest) {
    Remove-Item -LiteralPath $pluginDest -Recurse -Force
    Write-Host "[OK] Removed Antigravity plugin: $pluginDest" -ForegroundColor Green
    $removedAnything = $true
}

if (Test-Path -LiteralPath $globalMcpPath) {
    $raw = Get-Content -LiteralPath $globalMcpPath -Raw -Encoding UTF8
    if ($raw -and $raw.Trim().Length -gt 0) {
        $parsed = $raw | ConvertFrom-Json
        if ($parsed.mcpServers -and $parsed.mcpServers.PSObject.Properties['windows-mcp']) {
            $parsed.mcpServers.PSObject.Properties.Remove('windows-mcp')
            $json = ($parsed | ConvertTo-Json -Depth 20) + [Environment]::NewLine
            [IO.File]::WriteAllText($globalMcpPath, $json, [Text.UTF8Encoding]::new($false))
            Write-Host "[OK] Removed 'windows-mcp' entry from: $globalMcpPath" -ForegroundColor Green
            $removedAnything = $true
        }
    }
}

if (-not $removedAnything) {
    Write-Host "Nothing to remove: Windows-MCP was not registered in $ConfigRoot." -ForegroundColor Yellow
}
