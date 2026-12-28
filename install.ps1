# Install Knowledge Rinser globally for OpenCode V2 (Windows PowerShell)
# Usage: pwsh -File .\install.ps1
$ErrorActionPreference = "Stop"

$RepoDir = (Resolve-Path $PSScriptRoot).Path.Replace('\', '/')
$SkillDst = Join-Path $HOME ".config\opencode\skills\knowledge-rinser"
$AgentDst = Join-Path $HOME ".config\opencode\agents"
$ConfigPath = Join-Path $HOME ".config\opencode\opencode.jsonc"
$DbPath = "$RepoDir/data/knowledge_rinser.db"

Write-Host "1/3 Installing global skill ($SkillDst) & Sol + Neon subagents ($AgentDst) ..."
New-Item -ItemType Directory -Force -Path $SkillDst | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot "skill\*") -Destination $SkillDst -Recurse -Force
New-Item -ItemType Directory -Force -Path $AgentDst | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot ".opencode\agents\*.md") -Destination $AgentDst -Force

Write-Host "2/3 Ensuring uv environment & running tests ..."
Push-Location $PSScriptRoot
uv run --project . pytest -q
Pop-Location

Write-Host "3/3 Printing OpenCode V2 global MCP snippet for $ConfigPath ..."
Write-Host @"

Add this under "mcp": { "servers": { ... } } in $ConfigPath (or run OpenCode directly inside $RepoDir):

  "knowledge-rinser": {
    "type": "local",
    "protocol": "legacy",
    "command": [
      "uv",
      "run",
      "--project",
      "$RepoDir",
      "python",
      "-m",
      "knowledge_rinser.mcp_server",
      "--seed-paging"
    ],
    "cwd": "$RepoDir",
    "environment": {
      "KNOWLEDGE_RINSER_DB": "$DbPath",
      "PYTHONUNBUFFERED": "1"
    }
  }

Then run `opencode mcp list` to verify: ✓ knowledge-rinser connected
"@
