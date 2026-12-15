# U05: observe the same on-disk Atlas Desktop owner project from an actual
# separately installed Center GUI, without copying or rewriting its store.
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class U05Window {
  [DllImport("user32.dll", SetLastError=true)]
  public static extern bool PostMessage(IntPtr hwnd,uint msg,IntPtr wParam,IntPtr lParam);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd,out uint pid);
  [DllImport("user32.dll")] public static extern void mouse_event(uint flags,uint dx,uint dy,uint data,UIntPtr extraInfo);
}
'@
$atlasExe=$env:ATLAS_INSTALLED_EXE
if(!$atlasExe -or !(Test-Path -LiteralPath $atlasExe -PathType Leaf)){
  throw 'U04_RELEASED_ATLAS_SETUP_CORE_BINARY_MISSING'
}
$atlas=Join-Path $env:LOCALAPPDATA 'ru.iwxa.atlas/atlas-store-v1'
$center=Join-Path $env:LOCALAPPDATA 'Programs/IWXA Admin Center/iwxa-admin-center.exe'
$centerDraft=Join-Path $env:LOCALAPPDATA 'ru.iwxa.admin-center/atlas-store-v1/preparation/draft.json'
$artifact=Join-Path $env:GITHUB_WORKSPACE 'artifacts/u05-two-installed-result.json'
$manifest=Join-Path $atlas 'head.json'
if(!(Test-Path -LiteralPath $manifest)){throw 'U05_REAL_ATLAS_DESKTOP_STORE_NOT_FOUND'}
if(!(Test-Path -LiteralPath $center)){throw 'U05_INSTALLED_CENTER_NOT_FOUND'}
$head=Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json -Depth 100
if(@($head.projects).Count -lt 1 -or [long]$head.revision -lt 2){
  throw 'U05_ATLAS_INSTALLED_GUI_DID_NOT_CREATE_PROJECT_WORK'
}
$projectBlock=$null
foreach($b in @($head.projects)){
  if([string]$b.sha256 -notmatch '^[a-f0-9]{64}$'){throw 'U05_ATLAS_BLOCK_REF_INVALID'}
  $candidate=Join-Path (Join-Path $atlas 'blocks') ("$($b.sha256).json")
  $source=Get-Content -LiteralPath $candidate -Raw|ConvertFrom-Json -Depth 100
  if([string]$source.id -ne [string]$b.id){throw 'U05_CANONICAL_BLOCK_ID_MISMATCH'}
  if(@($source.items).Count -gt 0){$projectBlock=$source;break}
}
if(!$projectBlock){throw 'U05_ATLAS_GUI_WORK_NOT_PERSISTED'}
$projectId=[string]$projectBlock.id
$projectTitle=[string]$projectBlock.name
$workId=[string]$projectBlock.items[0].id
$workTitle=[string]$projectBlock.items[0].title
if(@($projectBlock.items).Count -ne 2){throw 'U04_WORK_REF_SWITCH_NEEDS_TWO_CANONICAL_WORKS'}
$secondWorkId=[string]$projectBlock.items[1].id
$secondWorkTitle=[string]$projectBlock.items[1].title
$revision=[string]$head.revision
$generation=[string]$head.generation
$beforeBytes=[System.IO.File]::ReadAllBytes($manifest)
$beforeHash=[Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($beforeBytes))
$proc=$null

function Wait-AtlasWork([uint32]$ownerPid,[string]$expectedTitle) {
  for($attempt=0;$attempt -lt 50;$attempt++){
    try{
      $atlasProcess=Get-Process -Id $ownerPid -ErrorAction Stop
      $atlasProcess.Refresh()
      if($atlasProcess.MainWindowHandle -ne [IntPtr]::Zero -and
         $atlasProcess.MainWindowTitle.Contains($projectTitle)){
        $atlasRoot=[System.Windows.Automation.AutomationElement]::FromHandle($atlasProcess.MainWindowHandle)
        $elements=$atlasRoot.FindAll([System.Windows.Automation.TreeScope]::Descendants,
          [System.Windows.Automation.Condition]::TrueCondition)
        foreach($element in $elements){
          try{
            if(([string]$element.Current.Name).Contains("Открыта сохранённая работа: $expectedTitle")){return}
          }catch{}
        }
      }
    }catch{}
    Start-Sleep -Milliseconds 300
  }
  throw "U04_ATLAS_EXACT_WORK_NAVIGATION_NOT_CONFIRMED pid=$ownerPid work=$expectedTitle"
}
function Root {
  $proc.Refresh()
  if($proc.HasExited){throw 'U05_CENTER_EXITED_UNEXPECTEDLY'}
  if($proc.MainWindowHandle -eq [IntPtr]::Zero){throw 'U05_CENTER_WINDOW_NOT_READY'}
  return [System.Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
}
function Find-UI([string]$name,[string]$type='Button',[bool]$contains=$false,
    [int]$attempts=75,[bool]$visibleOnly=$false,[bool]$optional=$false) {
  $transientUnavailable=0
  for($i=0;$i -lt $attempts;$i++){
    $element=Root
    try {
      $items=$element.FindAll([System.Windows.Automation.TreeScope]::Descendants,
         [System.Windows.Automation.Condition]::TrueCondition)
    } catch {
      # WebView2 may rotate its accessibility process while a native file
      # dialog closes. The resulting token / detached-element errors are
      # transient; never count a failed enumeration as a successful lookup.
      # Never count a failed enumeration as evidence that a control exists.
      # WebView2 may also replace its UIA subtree during navigation. The old
      # AutomationElement becomes unavailable before the next enumeration;
      # retry the freshly obtained root, never treat it as a successful read.
      if($_.Exception.ToString() -notmatch
          'Could not open the process token|target element corresponds to UI that is no longer'){throw}
      $transientUnavailable++
      Start-Sleep -Milliseconds 300
      continue
    }
    foreach($c in $items){
      try{
        $n=[string]$c.Current.Name
        $kind=$c.Current.ControlType.ProgrammaticName
        if($kind -ne "ControlType.$type" -or ($visibleOnly -and $c.Current.IsOffscreen)){continue}
        if(($contains -and $n.Contains($name)) -or (!$contains -and $n -eq $name)){return $c}
      }catch{}
    }
    Start-Sleep -Milliseconds 300
  }
  if($optional){return $null}
  if($transientUnavailable -eq $attempts){throw "U05_CENTER_UIA_TRANSIENT_UNAVAILABLE $type $name"}
  throw "U05_CENTER_UI_CONTROL_MISSING $type $name"
}
function Find-UI-Text([string]$needle) {
  $transientUnavailable=0
  for($attempt=0;$attempt -lt 75;$attempt++){
    $root=Root
    try {
      $controls=$root.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
    } catch {
      # WebView2 may also replace its UIA subtree during navigation. The old
      # AutomationElement becomes unavailable before the next enumeration;
      # retry the freshly obtained root, never treat it as a successful read.
      if($_.Exception.ToString() -notmatch
          'Could not open the process token|target element corresponds to UI that is no longer'){throw}
      $transientUnavailable++
      Start-Sleep -Milliseconds 300
      continue
    }
    foreach($control in $controls){
      try{
        if(([string]$control.Current.Name).Contains($needle)){return $control}
      }catch{}
    }
    Start-Sleep -Milliseconds 300
  }
  if($transientUnavailable -eq 75){throw "U05_CENTER_UIA_TRANSIENT_UNAVAILABLE Text $needle"}
  throw "U05_UI_TEXT_NOT_FOUND $needle"
}
function Click([string]$name,[bool]$contains=$false) {
  $button=Find-UI $name 'Button' $contains
  try{$button.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()}
  catch{$button.SetFocus();[System.Windows.Forms.SendKeys]::SendWait('{ENTER}')}
  Start-Sleep -Milliseconds 350
}
# A genuine pointer event is necessary for foreground activation on Windows.
# UIA InvokePattern triggers a button programmatically but does not establish
# recent user input for the Center process. Do not call SetForegroundWindow
# from the acceptance script: the original U04 must actually do the focus.
# Native product status as observed through the installed WebView2 UIA tree.
# Never infer success from InvokePattern or from the existence of the Atlas PID.
# The same draft file is reused across both paths. Wait for the new record,
# not file existence or copy in the save notification.
function Wait-CenterDraftAssignment([string]$draftPath,[string]$title,[string]$missingCode) {
  for($attempt=0;$attempt -lt 75;$attempt++){
    $savedDraft=$null
    try {
      $savedDraft=Get-Content -LiteralPath $draftPath -Raw -ErrorAction Stop |
        ConvertFrom-Json -Depth 100 -ErrorAction Stop
    } catch {
      # The draft may not exist or be readable while the save is in flight.
    }
    if($null -ne $savedDraft){
      $found=@($savedDraft.organizations | ForEach-Object {$_.assignments} |
        Where-Object { $_.title -ceq $title })
      if($found.Count -gt 1){throw "U05_CENTER_DRAFT_ASSIGNMENT_DUPLICATE found=$($found.Count)"}
      if($found.Count -eq 1){return $found[0]}
    }
    Start-Sleep -Milliseconds 250
  }
  throw $missingCode
}

function Find-VisibleOrganizationPicker {
  $picker=Find-UI 'Организация' 'ComboBox' $false 4 $true $true
  if($null -ne $picker){return $picker}
  $bounds=(Root).Current.BoundingRectangle
  Write-Host ("U05_CENTER_ORG_PICKER_INITIAL_WINDOW width={0:N0} height={1:N0}" -f $bounds.Width,$bounds.Height)
  # In compact Center the preview can suppress the full navigation. Close
  # the visible preview via its own control before toggling the sections.
  if($null -ne (Find-UI 'Закрыть панель' 'Button' $false 3 $true $true)){
    Click 'Закрыть панель'
    $picker=Find-UI 'Организация' 'ComboBox' $false 5 $true $true
    if($null -ne $picker){return $picker}
  }
  Click 'Разделы'
  return (Find-UI 'Организация' 'ComboBox' $false 35 $true $false)
}
function Read-SelectedOrganization([System.Windows.Automation.AutomationElement]$picker) {
  try {
    $selection=$picker.GetCurrentPattern([System.Windows.Automation.SelectionPattern]::Pattern)
    $chosen=@($selection.Current.GetSelection())
    if($chosen.Count -eq 1){return [string]$chosen[0].Current.Name}
  } catch {}
  try {
    $value=$picker.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
    return [string]$value.Current.Value
  } catch {return ''}
}
function Switch-CenterOrganization([string]$movement,[string]$expected) {
  $picker=Find-VisibleOrganizationPicker
  if((Read-SelectedOrganization $picker) -eq $expected){throw 'U05_CENTER_ORG_ALREADY_SELECTED'}
  $picker.SetFocus()
  Start-Sleep -Milliseconds 150
  if([U05Window]::GetForegroundWindow() -ne $proc.MainWindowHandle){
    throw 'U05_CENTER_ORG_SWITCH_NO_FOREGROUND'
  }
  [System.Windows.Forms.SendKeys]::SendWait($movement)
  [System.Windows.Forms.SendKeys]::SendWait('{TAB}')
  for($i=0;$i -lt 30;$i++){
    $current=Find-UI 'Организация' 'ComboBox' $false 1 $true $true
    if($null -ne $current -and (Read-SelectedOrganization $current) -ceq $expected){
      Write-Host 'U05_CENTER_ORG_SELECTION_READBACK_PASS'
      return
    }
    Start-Sleep -Milliseconds 150
  }
  throw 'U05_CENTER_ORG_SELECTION_READBACK_MISSING'
}

function Read-U04FocusDiagnostic {
  try {
    $nodes=(Root).FindAll([System.Windows.Automation.TreeScope]::Descendants,
      [System.Windows.Automation.Condition]::TrueCondition)
    foreach($node in $nodes){
      try {
        $value=[string]$node.Current.Name
        if($value -match '(WINDOW_FOCUS_DENIED|WINDOW_NOT_FOUND|PROCESS_IDENTITY_CHANGED|CEN05_BINDING_CONTEXT_CHANGED|BINDING_NOT_FOUND|PRESENTATION_ACTIVATION_UNCONFIRMED)'){
          return [string]$matches[1]
        }
        if($value.Contains('Окно Atlas получило фокус')){return 'UI_WINDOW_FOCUSED'}
        if($value.Contains('Окно Atlas открыто')){return 'UI_ATLAS_WINDOW_OBSERVED'}
      }catch{}
    }
  }catch{}
  return 'UI_NO_ACTIVATION_STATUS'
}
function Click-Physical([string]$name) {
  $button=Find-UI $name 'Button'
  if(-not $button.Current.IsEnabled){
    throw "U04_NATIVE_ACTIVATE_BUTTON_DISABLED $name"
  }
  # A programmatic UIA Invoke is not a physical click. First move the
  # button into the visible scroll viewport using only accessibility APIs,
  # then send genuine mouse input to the verified button rectangle.
  try {
    $button.GetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern).ScrollIntoView()
  }catch {
    try{$button.SetFocus()}catch{}
  }
  Start-Sleep -Milliseconds 250
  $button=Find-UI $name 'Button'
  if(-not $button.Current.IsEnabled){throw "U04_NATIVE_ACTIVATE_BUTTON_BECAME_DISABLED $name"}
  $bounds=$button.Current.BoundingRectangle
  if($bounds.IsEmpty -or $bounds.Width -lt 6 -or $bounds.Height -lt 6 -or
     $button.Current.IsOffscreen){
    throw "U04_NATIVE_ACTIVATE_BUTTON_NOT_ONSCREEN $name"
  }
  $window=(Root).Current.BoundingRectangle
  $x=[int]($bounds.Left + $bounds.Width / 2)
  $y=[int]($bounds.Top + $bounds.Height / 2)
  if($x -lt $window.Left -or $y -lt $window.Top -or
     $x -ge $window.Right -or $y -ge $window.Bottom){
    throw "U04_NATIVE_ACTIVATE_BUTTON_OUTSIDE_CENTER_VIEWPORT $name"
  }
  Write-Host 'U04_NATIVE_ACTIVATE_VISIBLE_PHYSICAL_BUTTON_READY'
  [System.Windows.Forms.Cursor]::Position=[System.Drawing.Point]::new($x,$y)
  Start-Sleep -Milliseconds 100
  [U05Window]::mouse_event([uint32]0x0002,0,0,0,[UIntPtr]::Zero)
  [U05Window]::mouse_event([uint32]0x0004,0,0,0,[UIntPtr]::Zero)
  Start-Sleep -Milliseconds 350
}
function Text([string]$name,[string]$value) {
  # A physical keyboard event is NOT proof that WebView2 committed the
  # controlled React value. Read the native ValuePattern before submitting.
  for($attempt=0;$attempt -lt 3;$attempt++){
    $field=Find-UI $name 'Edit'
    $field.SetFocus()
    Start-Sleep -Milliseconds 140
    [System.Windows.Forms.SendKeys]::SendWait('^a')
    [System.Windows.Forms.SendKeys]::SendWait($value)
    for($poll=0;$poll -lt 16;$poll++){
      try{
        $pattern=$null
        if($field.TryGetCurrentPattern(
            [System.Windows.Automation.ValuePattern]::Pattern,[ref]$pattern) -and
          [string]$pattern.Current.Value -ceq $value){
          Write-Host 'U05_NATIVE_EDITOR_VALUE_READBACK_PASS'
          return
        }
      }catch{
        # React may replace its UIA element; reacquire on the next attempt.
      }
      Start-Sleep -Milliseconds 180
    }
  }
  throw 'U05_NATIVE_EDITOR_VALUE_NOT_ACKNOWLEDGED'
}
function Shutdown {
  if($null -eq $proc){return}
  $proc.Refresh()
  if($proc.HasExited){return}
  if(![U05Window]::PostMessage($proc.MainWindowHandle,0x0010,[IntPtr]::Zero,[IntPtr]::Zero)){
    throw 'U05_CENTER_GRACEFUL_CLOSE_FAILED'
  }
  if(!$proc.WaitForExit(9000)){throw 'U05_CENTER_CLOSE_TIMEOUT'}
  if($proc.ExitCode -ne 0){throw 'U05_CENTER_CLOSE_NONZERO'}
}
function Start-Center {
  $script:proc=Start-Process -FilePath $center -WorkingDirectory (Split-Path $center) -PassThru
  for($i=0;$i -lt 90;$i++){
    Start-Sleep -Milliseconds 350
    $script:proc.Refresh()
    if($script:proc.HasExited){throw 'U05_CENTER_LAUNCH_FAILED'}
    if($script:proc.MainWindowHandle -ne [IntPtr]::Zero){return}
  }
  throw 'U05_CENTER_MAIN_WINDOW_MISSING'
}
try {
  if($env:U05_VERIFY_STALE_AFTER_OWNER_CHANGE -eq '1') {
    if(!(Test-Path -LiteralPath $artifact)){throw 'U05_PREVIOUS_INSTALLED_LINK_RECEIPT_MISSING'}
    $initial=Get-Content -LiteralPath $artifact -Raw | ConvertFrom-Json -Depth 100
    if($initial.status -ne 'U05_TWO_INSTALLED_SAME_CANONICAL_SOURCE_PASS'){
      throw 'U05_PREVIOUS_INSTALLED_LINK_NOT_QUALIFIED'
    }
    if([string]$head.revision -le [long]$initial.sourceRevision -or
       [string]$head.generation -eq [string]$initial.sourceGeneration){
      throw 'U05_ATLAS_OWNER_REVISION_NOT_ADVANCED'
    }
    $originalId=[string]$initial.projectId
    $originalWorkId=[string]$initial.workId
    $originalRevision=[string]$initial.refRevision
    $originalProjectFound=$false
    foreach($entry in @($head.projects)){
      $block=Join-Path (Join-Path $atlas 'blocks') ("$($entry.sha256).json")
      $record=Get-Content -LiteralPath $block -Raw | ConvertFrom-Json -Depth 100
      if([string]$record.id -eq $originalId) {
        if(@($record.items | Where-Object { [string]$_.id -eq $originalWorkId }).Count -ne 1){
          throw 'U05_ORIGINAL_WORK_ID_DISAPPEARED_AFTER_ATLAS_EDIT'
        }
        $originalProjectFound=$true
      }
    }
    if(!$originalProjectFound){throw 'U05_ORIGINAL_PROJECT_DISAPPEARED_AFTER_ATLAS_EDIT'}
    $persisted=Get-Content -LiteralPath $centerDraft -Raw | ConvertFrom-Json -Depth 100
    $links=@($persisted.organizations | ForEach-Object {$_.assignments} |
       Where-Object { $_.title -eq 'U05PublicAtlasLinked' })
    if($links.Count -ne 1 -or
       [string]$links[0].atlasRef.projectId -ne $originalId -or
       [string]$links[0].atlasRef.workId -ne $originalWorkId -or
       [string]$links[0].atlasRef.revision -ne $originalRevision) {
      throw 'U05_CENTER_SILENTLY_REWROTE_OLD_WORK_REFERENCE'
    }
    $newManifestHash=[Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData([System.IO.File]::ReadAllBytes($manifest)))
    if($newManifestHash -eq [string]$initial.atlasStoreManifestSha256){
      throw 'U05_ATLAS_GUI_NEW_REVISION_MANIFEST_NOT_CHANGED'
    }
    Start-Center
    Click 'Планы Atlas'
    Click 'Открыть Atlas Desktop'
    [void](Find-UI "U05AfterCenterLink" 'Button' $true)
    [void](Find-UI $projectTitle 'Button' $true)
    Click 'Поручения' $true
    Click 'U05PublicAtlasLinked' $true
    [void](Find-UI-Text 'План Atlas изменился')
    Click 'Закрыть редактор'
    Shutdown
    $still=Get-Content -LiteralPath $centerDraft -Raw | ConvertFrom-Json -Depth 100
    $post=@($still.organizations | ForEach-Object {$_.assignments} |
       Where-Object { $_.title -eq 'U05PublicAtlasLinked' })
    if($post.Count -ne 1 -or
       [string]$post[0].atlasRef.revision -ne $originalRevision -or
       [string]$post[0].atlasRef.workId -ne $originalWorkId) {
      throw 'U05_STALE_PREVIEW_MODIFIED_SAVED_LINK'
    }
    $afterReadHash=[Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData([System.IO.File]::ReadAllBytes($manifest)))
    if($afterReadHash -ne $newManifestHash){throw 'U05_CENTER_READ_MODIFIED_NEW_OWNER_MANIFEST'}
    # Convert the persisted JSON receipt into a mutable hashtable; ordinary
    # PSCustomObject property assignment cannot add arbitrary new keys.
    $requalified=@{}
    foreach($property in $initial.PSObject.Properties){
      $requalified[$property.Name]=$property.Value
    }
    $requalified['ownerRevisionAfterChange']=[string]$head.revision
    $requalified['ownerGenerationAfterChange']=[string]$head.generation
    $requalified['ownerManifestSha256AfterChange']=$afterReadHash
    $requalified['staleAfterOwnerGUIEdit']='VERIFIED_IN_INSTALLED_CENTER'
    $requalified['status']='U05_TWO_INSTALLED_OWNER_CHANGED_STALE_PASS'
    $requalified | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $artifact
    Write-Host "U05_TWO_INSTALLED_OWNER_CHANGED_STALE_PASS old=$originalRevision new=$($head.revision) project=$originalId work=$originalWorkId"
    return
  }
  Start-Center
  Click 'Планы Atlas'
  # Import a real IWXA carrier from the installed Atlas owner through the
  # installed Center's ordinary Windows file-picker. Not an IPC shortcut.
  $archive=Join-Path $env:RUNNER_TEMP 'atlas05-center-installed.iwxa'
  if(!(Test-Path -LiteralPath $archive -PathType Leaf)){
    throw 'U05_INSTALLED_ATLAS_IWXA_ARCHIVE_NOT_FOUND'
  }
  $archiveHash=(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
  Click 'Открыть портфель Atlas'
  $dialogFound=$false
  for($attempt=0;$attempt -lt 75;$attempt++){
    $hwnd=[U05Window]::GetForegroundWindow()
    if($hwnd -ne [IntPtr]::Zero -and $hwnd -ne $proc.MainWindowHandle){
      $element=[System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
      if($element.Current.ClassName -eq '#32770'){
        $dialogFound=$true
        break
      }
    }
    Start-Sleep -Milliseconds 250
  }
  if(!$dialogFound){throw 'U05_IWXA_NATIVE_FILE_DIALOG_NOT_OBSERVED'}
  # Verify the native Windows file-name control before accepting. This is
  # the same genuine RFD picker; no direct native import or synthetic data.
  $fileNameElement=$null
  for($fileFieldAttempt=0;$fileFieldAttempt -lt 12;$fileFieldAttempt++){
    try {
      $dialogItems=$element.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
      foreach($candidate in $dialogItems){
        try {
          $kind=$candidate.Current.ControlType.ProgrammaticName
          $aid=[string]$candidate.Current.AutomationId
          $name=[string]$candidate.Current.Name
          if(($aid -eq '1148' -or $name -match '^(File name|Имя файла):?$') -and
             $kind -in @('ControlType.Edit','ControlType.ComboBox')){
            $fileNameElement=$candidate;break
          }
        }catch{}
      }
    }catch{
      if($_.Exception.ToString() -notmatch 'Could not open the process token|target element corresponds to UI that is no longer'){throw}
    }
    if($null -ne $fileNameElement){break}
    Start-Sleep -Milliseconds 150
  }
  $nameSetWithUia=$false
  if($null -ne $fileNameElement){
    try {
      if($fileNameElement.Current.ControlType.ProgrammaticName -eq 'ControlType.ComboBox'){
        $edit=$fileNameElement.FindFirst([System.Windows.Automation.TreeScope]::Descendants,
          [System.Windows.Automation.PropertyCondition]::new(
            [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
            [System.Windows.Automation.ControlType]::Edit))
        if($null -ne $edit){$fileNameElement=$edit}
      }
      $pattern=$fileNameElement.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
      if(!$pattern.Current.IsReadOnly){
        $pattern.SetValue($archive)
        $nameSetWithUia=[string]$pattern.Current.Value -eq $archive
      }
    }catch{
      Write-Host 'U05_NATIVE_FILENAME_UIA_NOT_AVAILABLE'
    }
  }
  if(!$nameSetWithUia){
    if($archive -match '[+^%~{}()]'){throw 'U05_IWXA_TEST_PATH_UNSUPPORTED_BY_SENDKEYS'}
    [System.Windows.Forms.SendKeys]::SendWait('%n')
    Start-Sleep -Milliseconds 150
    [System.Windows.Forms.SendKeys]::SendWait('^a')
    [System.Windows.Forms.SendKeys]::SendWait($archive)
    Start-Sleep -Milliseconds 200
    if($null -ne $fileNameElement){
      try{
        $pattern=$fileNameElement.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
        if([string]$pattern.Current.Value -ne $archive){
          throw 'U05_IWXA_NATIVE_FILENAME_READBACK_MISMATCH'
        }
        Write-Host 'U05_NATIVE_FILENAME_KEYBOARD_READBACK_PASS'
      }catch{
        if($_.Exception.Message -eq 'U05_IWXA_NATIVE_FILENAME_READBACK_MISMATCH'){throw}
        Write-Host 'U05_NATIVE_FILENAME_READBACK_UNAVAILABLE'
      }
    }
  }else{
    Write-Host 'U05_NATIVE_FILENAME_UIA_READBACK_PASS'
  }
  [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
  try{
    [void](Find-UI-Text 'Архив .iwxa открыт для просмотра')
  }catch{
    # Distinguish a native dialog still open from a Center import failure.
    # Both remain FAIL; do not bypass actual UI status or exact WorkRef checks.
    $frontHwnd=[U05Window]::GetForegroundWindow()
    $nativeDialogStillOpen=$false
    if($frontHwnd -ne [IntPtr]::Zero -and $frontHwnd -ne $proc.MainWindowHandle){
      try{
        $front=[System.Windows.Automation.AutomationElement]::FromHandle($frontHwnd)
        $nativeDialogStillOpen=$front.Current.ClassName -eq '#32770'
      }catch{}
    }
    if($nativeDialogStillOpen){throw 'U05_IWXA_NATIVE_DIALOG_DID_NOT_CLOSE'}
    $importErrorVisible=$false
    try{
      $remaining=(Root).FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
      foreach($control in $remaining){
        try{
          if(([string]$control.Current.Name).Contains('Не удалось прочитать выбранный файл Atlas')){
            $importErrorVisible=$true;break
          }
        }catch{}
      }
    }catch{}
    if($importErrorVisible){throw 'U05_IWXA_CENTER_PARSER_REPORTED_ERROR'}
    throw 'U05_IWXA_CENTER_IMPORT_ACK_NOT_DISPLAYED'
  }
  [void](Find-UI $projectTitle 'Button' $true)
  Click $projectTitle $true
  # The file route, like the native route, requires an actual workspace choice.
  $fileWorkspacePicker=Find-UI 'Рабочая область для файла Atlas' 'ComboBox'
  $fileWorkspacePicker.SetFocus()
  [System.Windows.Forms.SendKeys]::SendWait('{HOME}')
  [System.Windows.Forms.SendKeys]::SendWait('{DOWN}')
  [System.Windows.Forms.SendKeys]::SendWait('{TAB}')
  Start-Sleep -Milliseconds 400
  Click 'Связать с планом'
  [void](Find-UI-Text 'Связь с редакцией файла подтверждена в черновике')
  Click "Подготовить поручение: $workTitle" $true
  Text 'Что нужно сделать' 'U05FileIwxaBinding'
  Text 'Критерии приёмки' 'Exact installed Atlas archive work reference'
  Click 'Сохранить черновик'
  # Confirm the actual existing assignment row has been committed to the
  # React draft before telling the native owner to persist the draft file.
  [void](Find-UI 'U05FileIwxaBinding' 'Button' $true)
  Write-Host 'U05_NATIVE_ASSIGNMENT_ROW_READBACK_PASS'
  Click 'Сохранить на компьютере'
  $fileAssignment=Wait-CenterDraftAssignment $centerDraft 'U05FileIwxaBinding' 'U05_CENTER_IWXA_WORK_REF_NOT_SAVED'
  if([string]::IsNullOrWhiteSpace([string]$fileAssignment.workspaceId)){
    throw 'U05_CENTER_IWXA_WORKSPACE_REF_MISSING'
  }
  $fileRef=$fileAssignment.atlasRef
  if([string]$fileRef.projectId -ne $projectId -or
     [string]$fileRef.workId -ne $workId -or
     [string]$fileRef.revision -ne $revision){
    throw 'U05_CENTER_IWXA_WORK_REF_MISMATCH'
  }
  if((Get-FileHash -LiteralPath $manifest -Algorithm SHA256).Hash -ne $beforeHash){
    throw 'U05_CENTER_IWXA_IMPORT_MODIFIED_ATLAS_OWNER'
  }
  Shutdown
  Start-Center
  Click 'Поручения' $true
  Click 'U05FileIwxaBinding' $true
  [void](Find-UI-Text 'Источник Atlas не открыт')
  Click 'Закрыть редактор'
  $receipt=[ordered]@{status='U05_CENTER_INSTALLED_IWXA_PICKER_PASS';
    archiveSha256=$archiveHash;sourceRevision=$revision;
    projectId=$projectId;workId=$workId;centerDraftReadback=$true;
    previewNotPromotedToAuthority=$true;ownerStoreUnmodified=$true}
  $receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (
    Join-Path $env:GITHUB_WORKSPACE 'artifacts/atlas05-center-iwxa-result.json')
  Write-Host "U05_CENTER_INSTALLED_IWXA_PICKER_PASS project=$projectId work=$workId revision=$revision"
  Click 'Планы Atlas'
  Click 'Открыть Atlas Desktop'
  # The Windows WebView2 UIA tree can split a <p> across anonymous nodes.
  # Matching its exact prose cannot prove a revision. The owner revision is
  # instead asserted below against the saved Center work ref (and manifest).
  $title=Find-UI $projectTitle 'Button' $true
  if(!$title){throw 'U05_CANONICAL_PROJECT_NOT_RENDERED'}
  Write-Host "U05_CANONICAL_PROJECT_VISIBLE_IN_CENTER project=$projectId ownerRevision=$revision"
  Click $projectTitle $true
  # Real installed Center -> registered Atlas -> original native U04
  # Windows port -> independent installed Atlas window -> return to Center.
  # This is an actual WebView2 control route, not direct test IPC.

  Click 'Открыть окно Atlas'
  # Both original U04 states are valid: WINDOW_OBSERVED and
  # LAUNCHED_NO_WINDOW. Verify the honest UI status, then separately verify
  # the real installed process/HWND and native Windows foreground PID below.
  [void](Find-UI-Text 'Ссылка на работу передана')
  $atlasProcesses=@(Get-CimInstance Win32_Process -Filter "name = 'iwxa-atlas-desktop.exe'" |
      Where-Object { $_.ExecutablePath -eq $atlasExe })
  if($atlasProcesses.Count -ne 1){throw 'U04_EXPECTED_ONE_ORIGINAL_ATLAS_PROCESS'}
  # GUI focus is an OS fact, not a text marker in the now-background
  # Center WebView2 accessibility tree. Wait for the independent installed
  # Atlas HWND, retry actual UI clicks if Windows denies foreground focus,
  # and independently verify the foreground owner PID.
  $atlasPids=@($atlasProcesses | ForEach-Object { [uint32]$_.ProcessId })
  $atlasWindowReady=$false
  for($windowAttempt=0;$windowAttempt -lt 45;$windowAttempt++){
    foreach($pidValue in $atlasPids){
      $targetProcess=Get-Process -Id $pidValue -ErrorAction SilentlyContinue
      if($null -ne $targetProcess -and $targetProcess.MainWindowHandle -ne [IntPtr]::Zero){
        $atlasWindowReady=$true;break
      }
    }
    if($atlasWindowReady){break}
    Start-Sleep -Milliseconds 300
  }
  if(!$atlasWindowReady){throw 'U04_INSTALLED_ATLAS_VISIBLE_WINDOW_NOT_OBSERVED'}
  $atlasFocused=$false
  [uint32]$foregroundPid=0
  for($focusAttempt=1;$focusAttempt -le 4;$focusAttempt++){
    Click-Physical 'Фокус Atlas'
    for($foregroundAttempt=0;$foregroundAttempt -lt 12;$foregroundAttempt++){
      Start-Sleep -Milliseconds 250
      $foreground=[U05Window]::GetForegroundWindow()
      [uint32]$foregroundPid=0
      [void][U05Window]::GetWindowThreadProcessId($foreground,[ref]$foregroundPid)
      if($foregroundPid -in $atlasPids){$atlasFocused=$true;break}
    }
    if($atlasFocused){break}
    $nativeState=Read-U04FocusDiagnostic
    Write-Host "U04_FOCUS_RETRY_REQUIRED attempt=$focusAttempt foreground_pid=$foregroundPid native_ui=$nativeState"
  }
  if(!$atlasFocused){
    $nativeState=Read-U04FocusDiagnostic
    $targetHwnd=0
    foreach($candidate in $atlasPids){
      $target=Get-Process -Id $candidate -ErrorAction SilentlyContinue
      if($target -and $target.MainWindowHandle -ne [IntPtr]::Zero){
        $targetHwnd=[long]$target.MainWindowHandle;break
      }
    }
    Write-Host "U04_ORIGINAL_NATIVE_FOCUS_FAILURE_DIAG UI=$nativeState target_hwnd=$targetHwnd"
    throw "U04_ATLAS_FOREGROUND_NOT_CONFIRMED foreground_pid=$foregroundPid atlas_pids=$($atlasPids -join ',')"
  }
  Write-Host "U04_NATIVE_ATLAS_FOREGROUND_PASS foreground_pid=$foregroundPid"
  # Confirm the actual independent Atlas UI, not Center's dispatch status.
  Wait-AtlasWork $foregroundPid $workTitle
  Write-Host "U04_ATLAS_SAVED_WORK_NAVIGATION_PASS project=$projectId work=$workId revision=$revision"
  Click 'Вернуться в Center и проверить'
  [void](Find-UI-Text 'Возврат в Center: редакция Atlas перепроверена')
  $foreground=[U05Window]::GetForegroundWindow()
  [uint32]$foregroundPid=0
  [void][U05Window]::GetWindowThreadProcessId($foreground,[ref]$foregroundPid)
  if($foregroundPid -ne [uint32]$proc.Id){throw "U04_CENTER_RETURN_FOCUS_MISMATCH pid=$foregroundPid"}
  # WebView navigation unmounts NativeAtlasPanel, but the original U04 native
  # binding is owned by Tauri. Reopen the same exact WorkRef without a second
  # external process or silent new window binding.
  $originalAtlasPids=@($atlasPids | Sort-Object)
  Click 'Поручения' $true
  Click 'Планы Atlas'
  Click 'Открыть Atlas Desktop'
  Click $projectTitle $true
  Click 'Открыть окно Atlas'
  [void](Find-UI-Text 'Прежняя связь с Atlas восстановлена без повторного запуска')
  $afterReattachPids=@(Get-CimInstance Win32_Process -Filter "name = 'iwxa-atlas-desktop.exe'" |
    Where-Object { $_.ExecutablePath -eq $atlasExe } |
    ForEach-Object { [uint32]$_.ProcessId } | Sort-Object)
  if(($afterReattachPids -join ',') -ne ($originalAtlasPids -join ',')){
    throw "U04_REATTACH_SPAWNED_NEW_ATLAS_PROCESS before=$($originalAtlasPids -join ',') after=$($afterReattachPids -join ',')"
  }
  [void](Find-UI-Text 'Ссылка на работу передана в открытое окно')
  Wait-AtlasWork $originalAtlasPids[0] $workTitle
  Click 'Вернуться в Center и проверить'
  [void](Find-UI-Text 'Возврат в Center: редакция Atlas перепроверена')
  Write-Host "U04_NAVIGATION_REATTACH_SAME_PROCESS_PASS atlasPids=$($originalAtlasPids -join ',')"
  # A different exact WorkRef must select the second work in the SAME
  # installed Atlas, not just update Center's opaque U04 binding.
  $workPicker=Find-UI 'Выбранная работа Atlas' 'ComboBox'
  $workPicker.SetFocus()
  [System.Windows.Forms.SendKeys]::SendWait('{END}')
  [System.Windows.Forms.SendKeys]::SendWait('{TAB}')
  Start-Sleep -Milliseconds 350
  [void](Find-UI-Text 'Выбрана другая работа или редакция Atlas')
  Click 'Открыть окно Atlas'
  [void](Find-UI-Text 'Прежняя связь с Atlas восстановлена без повторного запуска')
  $afterWorkPids=@(Get-CimInstance Win32_Process -Filter "name = 'iwxa-atlas-desktop.exe'" |
    Where-Object { $_.ExecutablePath -eq $atlasExe } |
    ForEach-Object { [uint32]$_.ProcessId } | Sort-Object)
  if(($afterWorkPids -join ',') -ne ($originalAtlasPids -join ',')){
    throw 'U04_WORK_REF_SWITCH_SPAWNED_SECOND_ATLAS'
  }
  [void](Find-UI-Text 'Ссылка на работу передана в открытое окно')
  Wait-AtlasWork $originalAtlasPids[0] $secondWorkTitle
  Click 'Вернуться в Center и проверить'
  [void](Find-UI-Text 'Возврат в Center: редакция Atlas перепроверена')
  Write-Host "U04_WORK_REF_REBIND_SAME_PROCESS_PASS atlasPids=$($originalAtlasPids -join ',') work=$secondWorkId"
  # The installed Center already has two real organizations from its GUI test.
  # Change only Center's context. The original U04 verified reattach must
  # preserve the external PID without leaking the previous organization's ref.
  Switch-CenterOrganization '{END}' 'CenterGUISecondOrganization'
  Click 'Планы Atlas'
  Click 'Открыть Atlas Desktop'
  Click $projectTitle $true
  Click 'Открыть окно Atlas'
  # Depending on timing, original U04 may observe the HWND immediately or
  # report the verified process with its window still appearing.
  [void](Find-UI-Text 'без повторного запуска')
  $afterOrgPids=@(Get-CimInstance Win32_Process -Filter "name = 'iwxa-atlas-desktop.exe'" |
    Where-Object { $_.ExecutablePath -eq $atlasExe } |
    ForEach-Object { [uint32]$_.ProcessId } | Sort-Object)
  if(($afterOrgPids -join ',') -ne ($originalAtlasPids -join ',')){
    throw 'U04_ORGANIZATION_SWITCH_SPAWNED_SECOND_ATLAS'
  }
  [void](Find-UI-Text 'Ссылка на работу передана в открытое окно')
  Wait-AtlasWork $originalAtlasPids[0] $workTitle
  Click 'Вернуться в Center и проверить'
  [void](Find-UI-Text 'Возврат в Center: редакция Atlas перепроверена')
  Write-Host "U04_ORGANIZATION_REATTACH_SAME_PROCESS_PASS atlasPids=$($originalAtlasPids -join ',')"
  Click 'Отсоединить окно'
  [void](Find-UI-Text 'Atlas продолжает работать')
  Switch-CenterOrganization '{HOME}' 'CenterGUIOrganization'
  Click 'Планы Atlas'
  Click 'Открыть Atlas Desktop'
  Click $projectTitle $true
  if(@(Get-Process -Name 'iwxa-atlas-desktop' -ErrorAction SilentlyContinue).Count -lt 1){
    throw 'U04_DETACH_TERMINATED_ATLAS'
  }
  # No U04 binding exists after detach. Discover the independently running
  # registered Atlas and navigate it, rather than spawning another process.
  Click 'Открыть окно Atlas'
  [void](Find-UI-Text 'Существующее окно Atlas подключено без повторного запуска')
  [void](Find-UI-Text 'Ссылка на работу передана в открытое окно')
  Wait-AtlasWork $originalAtlasPids[0] $workTitle
  $rediscovered=@(Get-CimInstance Win32_Process -Filter "name = 'iwxa-atlas-desktop.exe'" |
    Where-Object { $_.ExecutablePath -eq $atlasExe } |
    ForEach-Object { [uint32]$_.ProcessId } | Sort-Object)
  if(($rediscovered -join ',') -ne ($originalAtlasPids -join ',')){
    throw 'U04_INDEPENDENT_ATLAS_DISCOVERY_SPAWNED_PROCESS'
  }
  Click 'Вернуться в Center и проверить'
  [void](Find-UI-Text 'Возврат в Center: редакция Atlas перепроверена')
  Click 'Отсоединить окно'
  Write-Host "U04_INDEPENDENT_ATLAS_DISCOVERY_PASS atlasPids=$($rediscovered -join ',')"
  Write-Host "U04_CROSS_INSTALLED_OPEN_FOCUS_RETURN_PASS atlasPid=$($atlasProcesses[0].ProcessId) revision=$revision"
  # The earlier file route already bound a workspace to this exact revision.
  # Native Atlas may restore that unique binding. Select the same fixture
  # workspace explicitly, then require actual UI readback, not a second link.
  $nativeWorkspacePicker=Find-UI 'Целевая рабочая область Atlas' 'ComboBox'
  $nativeWorkspacePicker.SetFocus()
  [System.Windows.Forms.SendKeys]::SendWait('{HOME}')
  [System.Windows.Forms.SendKeys]::SendWait('{DOWN}')
  [System.Windows.Forms.SendKeys]::SendWait('{TAB}')
  Start-Sleep -Milliseconds 400
  $linkButton=Find-UI 'Связать с рабочей областью' 'Button'
  if($linkButton.Current.IsEnabled){Click 'Связать с рабочей областью'}
  [void](Find-UI-Text 'Связь с выбранной редакцией подтверждена в черновике')
  Click 'Подготовить поручение по работе'
  Text 'Что нужно сделать' 'U05PublicAtlasLinked'
  Text 'Критерии приёмки' 'Exact canonical work reference'
  Click 'Сохранить черновик'
  Click 'Сохранить на компьютере'
  $linked=Wait-CenterDraftAssignment $centerDraft 'U05PublicAtlasLinked' 'U05_CENTER_DRAFT_LINK_MISSING'
  if([string]$linked.workspaceId -ne [string]$fileAssignment.workspaceId){
    throw 'U05_NATIVE_AND_FILE_WORKSPACE_MISMATCH'
  }
  $ref=$linked.atlasRef
  if([string]$ref.projectId -ne $projectId -or
     [string]$ref.workId -ne $workId -or
     [string]$ref.revision -ne $revision){throw 'U05_EXACT_CANONICAL_REF_MISMATCH'}
  Shutdown
  $afterHash=[Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData([System.IO.File]::ReadAllBytes($manifest)))
  if($beforeHash -ne $afterHash){throw 'U05_CENTER_ALTERED_ATLAS_OWNER_STORE'}
  Start-Center
  Click 'Поручения' $true
  Click 'U05PublicAtlasLinked' $true
  $status=Find-UI 'Источник Atlas не открыт' 'Text' $true
  if(!$status){throw 'U05_RESTART_LINK_STATUS_MISSING'}
  Click 'Закрыть редактор'
  Click 'Планы Atlas'
  Click 'Открыть Atlas Desktop'
  [void](Find-UI $projectTitle 'Button' $true)
  Click 'Поручения' $true
  Click 'U05PublicAtlasLinked' $true
  # The reopened editor must resolve the exact previously saved link against
  # an independently reread canonical Atlas snapshot.
  [void](Find-UI-Text 'Работа и редакция совпадают с открытым Atlas')
  Click 'Закрыть редактор'
  Write-Host "U05_RESTART_CANONICAL_REF_MATCH_PASS project=$projectId work=$workId revision=$revision"
  Shutdown
  $result=[ordered]@{status='U05_TWO_INSTALLED_SAME_CANONICAL_SOURCE_PASS';
    atlasInstalledExe=$env:ATLAS_INSTALLED_EXE;centerInstalledExe=$center;
    sourceGeneration=$generation;sourceRevision=$revision;
    projectId=$projectId;workId=$workId;refRevision=[string]$ref.revision;
    atlasStoreManifestSha256=$beforeHash;centerReadOnly=$true;
    centerDraftSurvivedRestart=$true;agentHostAuthorized=$false;
    note='Same-user installed binaries: source readback, exact work link, close/reopen; a later owner revision and T3 Apply not qualified'}
  $result|ConvertTo-Json|Set-Content -LiteralPath $artifact
  Write-Host "U05_TWO_INSTALLED_SAME_CANONICAL_SOURCE_PASS project=$projectId work=$workId revision=$revision"
} finally {
  if($null -ne $proc) {
    $proc.Refresh()
    if(!$proc.HasExited){Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue}
  }
}
