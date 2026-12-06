$ErrorActionPreference = 'Stop'
$bkCode = $PSScriptRoot
$target = Join-Path $bkCode '.tools\ollama'
New-Item -ItemType Directory -Path $target -Force | Out-Null
$archive = Join-Path $target 'ollama-windows-amd64.zip'
Invoke-WebRequest -Uri 'https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip' -OutFile $archive
Expand-Archive -LiteralPath $archive -DestinationPath $target -Force
$exe = Join-Path $target 'ollama.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
  throw "Ollama executable was not found after extraction: $exe"
}
Write-Output "Project-local Ollama installed at $exe"
Write-Output "BK Code stores model files under $(Join-Path $bkCode '.models\ollama') when it starts the runtime."
