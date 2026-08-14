<#
.SYNOPSIS
    Installs and registers the 1337CSI MCP server on Windows.

.DESCRIPTION
    Builds the server and registers it with Claude Desktop
    (claude_desktop_config.json) and, if the Claude Code CLI is present,
    with Claude Code too. Always uses an absolute path to dist/index.js,
    since Claude Desktop spawns MCP servers from an arbitrary working
    directory and ignores any "cwd" field (see CLAUDE.md).

.PARAMETER SkipBuild
    Skip "npm install" / "npm run build" and just (re)register the
    already-built server.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/install-windows.ps1
#>

[CmdletBinding()]
param(
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$DistEntry = Join-Path $RepoRoot "dist\index.js"

Write-Host "1337CSI MCP server install (Windows)" -ForegroundColor Cyan
Write-Host "Repo root: $RepoRoot"

if (-not $SkipBuild) {
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        throw "Node.js was not found on PATH. Install Node >= 18 first: https://nodejs.org/"
    }
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw "npm was not found on PATH. Install Node.js (which bundles npm) first."
    }

    Push-Location $RepoRoot
    try {
        Write-Host "`nRunning npm install..." -ForegroundColor Cyan
        npm install
        if ($LASTEXITCODE -ne 0) { throw "npm install failed with exit code $LASTEXITCODE" }

        Write-Host "`nRunning npm run build..." -ForegroundColor Cyan
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "npm run build failed with exit code $LASTEXITCODE" }
    }
    finally {
        Pop-Location
    }
}

if (-not (Test-Path $DistEntry)) {
    throw "Build did not produce $DistEntry. Run without -SkipBuild first."
}

$NodeCmd = (Get-Command node -ErrorAction SilentlyContinue)
$NodePath = if ($NodeCmd) { $NodeCmd.Source } else { "node" }

# --- Register with Claude Desktop -----------------------------------------
$ClaudeConfigDir = Join-Path $env:APPDATA "Claude"
$ClaudeConfigPath = Join-Path $ClaudeConfigDir "claude_desktop_config.json"

New-Item -ItemType Directory -Path $ClaudeConfigDir -Force | Out-Null

if (Test-Path $ClaudeConfigPath) {
    $raw = Get-Content -Path $ClaudeConfigPath -Raw
    $config = if ([string]::IsNullOrWhiteSpace($raw)) { [ordered]@{} } else { $raw | ConvertFrom-Json -AsHashtable }
} else {
    $config = [ordered]@{}
}

if (-not $config.ContainsKey("mcpServers")) {
    $config["mcpServers"] = [ordered]@{}
}

$config["mcpServers"]["1337csi"] = [ordered]@{
    command = $NodePath
    args    = @($DistEntry)
}

($config | ConvertTo-Json -Depth 10) | Set-Content -Path $ClaudeConfigPath -Encoding UTF8

Write-Host "`nRegistered 1337csi in $ClaudeConfigPath" -ForegroundColor Green

# --- Register with Claude Code CLI, if available ---------------------------
$ClaudeCli = Get-Command claude -ErrorAction SilentlyContinue
if ($ClaudeCli) {
    Write-Host "`nRegistering with Claude Code CLI..." -ForegroundColor Cyan
    & claude mcp remove 1337csi 2>$null | Out-Null
    & claude mcp add 1337csi -- $NodePath $DistEntry
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "claude mcp add exited with code $LASTEXITCODE. You can re-run: claude mcp add 1337csi -- $NodePath $DistEntry"
    } else {
        Write-Host "Registered 1337csi with Claude Code." -ForegroundColor Green
    }
} else {
    Write-Host "`nClaude Code CLI not found on PATH; skipped CLI registration." -ForegroundColor Yellow
}

Write-Host "`nDone. Fully restart Claude Desktop (quit from the system tray, not just close the window) for the server to load." -ForegroundColor Cyan
