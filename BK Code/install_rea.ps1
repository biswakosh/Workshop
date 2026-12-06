$ErrorActionPreference = 'Stop'
$bkCode = $PSScriptRoot
$nodeRoot = Join-Path $bkCode '.tools\node'
$nodeArchive = Join-Path $nodeRoot 'node-v24.22.1-win-x64.zip'
$nodeUrl = 'https://nodejs.org/dist/v24.22.1/node-v24.22.1-win-x64.zip'
$expectedSha256 = 'd2046d28c2c3dcd211ac5145c0bf30e2047ef9dfb306693c8c6e2eccd8b95fa5'
$nodeExe = Join-Path $nodeRoot 'node-v24.22.1-win-x64\node.exe'
$npmCmd = Join-Path $nodeRoot 'node-v24.22.1-win-x64\npm.cmd'
$reaRoot = Join-Path $bkCode 'rea'

New-Item -ItemType Directory -Path $nodeRoot,$reaRoot -Force | Out-Null
if (-not (Test-Path -LiteralPath $nodeExe -PathType Leaf)) {
  if (-not (Test-Path -LiteralPath $nodeArchive -PathType Leaf)) {
    Invoke-WebRequest -Uri $nodeUrl -OutFile $nodeArchive
  }
  $actualSha256 = (Get-FileHash -LiteralPath $nodeArchive -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actualSha256 -ne $expectedSha256) { throw 'Node.js archive SHA256 verification failed.' }
  Expand-Archive -LiteralPath $nodeArchive -DestinationPath $nodeRoot -Force
}
if (-not (Test-Path -LiteralPath $npmCmd -PathType Leaf)) { throw "Project-local npm not found: $npmCmd" }

$env:PATH = "$(Split-Path -Parent $nodeExe);$env:PATH"
& $nodeExe --version
& $npmCmd install --prefix $reaRoot --save-exact --ignore-scripts --no-audit --no-fund 'rea-agents@7.0.0'
if ($LASTEXITCODE -ne 0) { throw "REA npm install failed with exit code $LASTEXITCODE" }
Write-Output "REA 7.0.0 installed in $reaRoot"
Write-Output 'No agent-global MCP configuration was changed. Optional analysis engines such as Ghidra remain separately configurable.'
