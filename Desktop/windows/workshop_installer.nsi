; Workshop CMS — NSIS Windows Installer Script (.exe)
!define APP_NAME "Workshop CMS"
!define APP_VERSION "6.9.0"
!define OUT_EXE "Workshop-CMS-Setup-6.9.0-x64.exe"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "${OUT_EXE}"
InstallDir "$LOCALAPPDATA\WorkshopCMS"
RequestExecutionLevel user

Section "Install Workshop CMS"
  SetOutPath "$INSTDIR"
  File /r "dist\WorkshopCMS\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Workshop CMS"
  CreateShortCut "$SMPROGRAMS\Workshop CMS\Workshop CMS.lnk" "$INSTDIR\WorkshopCMS.exe"
  CreateShortCut "$DESKTOP\Workshop CMS.lnk" "$INSTDIR\WorkshopCMS.exe"
SectionEnd

Section "Uninstall"
  Delete "$DESKTOP\Workshop CMS.lnk"
  RMDir /r "$SMPROGRAMS\Workshop CMS"
  RMDir /r "$INSTDIR"
SectionEnd
