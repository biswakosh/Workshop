$ErrorActionPreference = "Stop"
$WinDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = (Resolve-Path (Join-Path $WinDir "..\..")).Path
$LauncherExe = Join-Path $WinDir "WorkshopCMS.exe"
$LaunchBat = Join-Path $WinDir "Workshop-CMS-Launch.bat"
$Target = if (Test-Path $LauncherExe) { $LauncherExe } else { $LaunchBat }

$DesktopPath = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopPath "Workshop CMS.lnk"
$WScriptShell = New-Object -ComObject WScript.Shell
$Shortcut = $WScriptShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $Target
$Shortcut.WorkingDirectory = $RootDir
$Shortcut.Description = "Workshop CMS Desktop & Worldwide Hosting"
$IcoPath = Join-Path $WinDir "workshop.ico"
if (Test-Path $IcoPath) { $Shortcut.IconLocation = $IcoPath }
$Shortcut.Save()

Write-Host "Shortcut created on Desktop: $ShortcutPath"
Start-Process -FilePath $Target -WorkingDirectory $RootDir
