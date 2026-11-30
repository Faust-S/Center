param([Parameter(Mandatory=$true)][string]$CoreRoot,[Parameter(Mandatory=$true)][string]$HarnessRoot)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ProbeWindow {
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
'@
$python=(Get-Command python.exe -ErrorAction Stop).Source
$scratch=Join-Path $env:RUNNER_TEMP ('iwxa-editor-probe-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch | Out-Null
$server1=$null;$server2=$null;$app=$null
function Wait-Http([string]$url){
 for($i=0;$i -lt 60;$i++){
  try{if((Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200){return}}catch{}
  Start-Sleep -Milliseconds 250
 }
 throw 'FIXTURE_HTTP_UNAVAILABLE'
}
function Find-Node([string]$name,[switch]$Edit,[int]$attempts=60){
 for($i=0;$i -lt $attempts;$i++){
  $app.Refresh()
  if($app.HasExited){throw 'FIXTURE_WINDOW_EXITED'}
  if($app.MainWindowHandle -ne [IntPtr]::Zero){
   $root=[System.Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
   $filter=[System.Windows.Automation.PropertyCondition]::new([System.Windows.Automation.AutomationElement]::NameProperty,$name)
   foreach($node in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants,$filter)){
    try{
     if(!$Edit -or ($node.Current.ControlType -eq [System.Windows.Automation.ControlType]::Edit -and $node.Current.IsEnabled)){return $node}
    }catch{}
   }
  }
  Start-Sleep -Milliseconds 200
 }
 return $null
}
function Focus-Field($node){
 for($i=0;$i -lt 20;$i++){
  $app.Refresh();if($app.HasExited){throw 'FIXTURE_WINDOW_EXITED'}
  $handle=$app.MainWindowHandle
  [void][ProbeWindow]::SetForegroundWindow($handle)
  try{
   if($node.Current.IsOffscreen){try{$node.GetCurrentPattern([System.Windows.Automation.ScrollItemPattern]::Pattern).ScrollIntoView()}catch{}}
   if(!$node.Current.HasKeyboardFocus){$node.SetFocus()}
   Start-Sleep -Milliseconds 150
   if($node.Current.HasKeyboardFocus -and [ProbeWindow]::GetForegroundWindow() -eq $handle){return}
  }catch{}
 }
 throw 'FIXTURE_FOCUS_UNCONFIRMED'
}
function Classify([string]$actual,[string]$expected){
 if($actual -ceq $expected){return 'EXACT'}
 if($actual.Length -eq 0){return 'EMPTY'}
 if($actual.Replace("`r`n","`n") -ceq $expected){return 'CRLF'}
 if(($actual.EndsWith("`n") -or $actual.EndsWith("`r")) -and $actual.TrimEnd([char[]]@([char]13,[char]10)) -ceq $expected){return 'TERMINAL_EOL'}
 if($expected.StartsWith($actual,[StringComparison]::Ordinal)){return 'PREFIX'}
 return 'OTHER'
}
function Read-Patterns($node,[string]$expected){
 $value='UNAVAILABLE';$text='UNAVAILABLE'
 try{$p=$node.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern);$value=Classify ([string]$p.Current.Value) $expected}catch{}
 try{$p=$node.GetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern);$text=Classify ([string]$p.DocumentRange.GetText(-1)) $expected}catch{}
 return @{value=$value;text=$text}
}
function Read-Controlled([string]$key){
 for($i=0;$i -lt 25;$i++){
  foreach($status in @('EXACT','EMPTY','PREFIX','OTHER')){
   if(Find-Node ("QA_STATE_"+$key+"_"+$status) -attempts 1){
    if($status -eq 'EXACT' -or $i -eq 24){return $status}
   }
  }
 }
 return 'UNAVAILABLE'
}
function Exercise([string]$key,[string]$label,[string]$input,[string]$expected){
 $node=Find-Node $label -Edit
 if(!$node){Write-Host ($key+'_FIELD=NOT_FOUND');return $false}
 Focus-Field $node
 [System.Windows.Forms.SendKeys]::SendWait('^a')
 [System.Windows.Forms.SendKeys]::SendWait($input)
 $state=Read-Controlled $key
 $node=Find-Node $label -Edit
 if(!$node){throw 'FIXTURE_FIELD_DISAPPEARED'}
 $patterns=Read-Patterns $node $expected
 Write-Host ($key+'_REACT='+$state)
 Write-Host ($key+'_VALUE='+$patterns.value)
 Write-Host ($key+'_TEXT='+$patterns.text)
 Focus-Field $node
 [System.Windows.Forms.SendKeys]::SendWait('{TAB}')
 $after=Read-Controlled $key
 $node=Find-Node $label -Edit
 $patterns=Read-Patterns $node $expected
 Write-Host ($key+'_AFTER_BLUR_REACT='+$after)
 Write-Host ($key+'_AFTER_BLUR_VALUE='+$patterns.value)
 Write-Host ($key+'_AFTER_BLUR_TEXT='+$patterns.text)
 return ($state -eq 'EXACT' -and $after -eq 'EXACT')
}
function RU([int[]]$chars){return (-join ([char[]]$chars))}
try{
 $server1=Start-Process -FilePath $python -ArgumentList @('-m','http.server','4173','--bind','127.0.0.1') -WorkingDirectory (Join-Path $CoreRoot 'native-input-probe-dist') -RedirectStandardOutput (Join-Path $scratch 'server1.out') -RedirectStandardError (Join-Path $scratch 'server1.err') -PassThru -WindowStyle Hidden
 $server2=Start-Process -FilePath $python -ArgumentList @('-m','http.server','4174','--bind','127.0.0.1') -WorkingDirectory $HarnessRoot -RedirectStandardOutput (Join-Path $scratch 'server2.out') -RedirectStandardError (Join-Path $scratch 'server2.err') -PassThru -WindowStyle Hidden
 Wait-Http 'http://127.0.0.1:4173/tests/native-input-fixture/index.html'
 Wait-Http 'http://127.0.0.1:4174/outer.html'
 $exe=Join-Path $HarnessRoot 'bin/Release/net8.0-windows/NativeInputProbe.exe'
 $profile=Join-Path $scratch 'profile'
 $app=Start-Process -FilePath $exe -ArgumentList ('"'+$profile+'"') -PassThru
 $name=RU @(0x41d,0x430,0x437,0x432,0x430,0x43d,0x438,0x435,0x20,0x43f,0x440,0x43e,0x435,0x43a,0x442,0x430)
 $goal=RU @(0x426,0x435,0x43b,0x44c,0x20,0x440,0x430,0x431,0x43e,0x442,0x44b)
 $stage=RU @(0x41d,0x430,0x437,0x432,0x430,0x43d,0x438,0x435,0x20,0x44d,0x442,0x430,0x43f,0x430)
 $instruction=RU @(0x427,0x442,0x43e,0x20,0x441,0x434,0x435,0x43b,0x430,0x442,0x44c,0x20,0x438,0x20,0x43f,0x43e,0x43b,0x443,0x447,0x438,0x442,0x44c)
 $first=Exercise 'NAME' $name 'IWXA QA Method' 'IWXA QA Method'
 $second=Exercise 'OBJECTIVE' $goal 'Compare two supplier offers' 'Compare two supplier offers'
 $third=Exercise 'STAGE_NAME' $stage 'Collect offers' 'Collect offers'
 $fourth=Exercise 'INSTRUCTION' $instruction 'Collect two offers' 'Collect two offers'
 $fifth=Exercise 'MULTILINE' $goal 'First line{ENTER}Second line' "First line`nSecond line"
 if($first -and $second -and $third -and $fourth -and $fifth){Write-Host 'CONTROLLED_EDITOR_INPUT=PASS'}else{Write-Host 'CONTROLLED_EDITOR_INPUT=FAIL';throw 'FIXTURE_CONTROLLED_STATE_MISMATCH'}
}finally{
 foreach($proc in @($app,$server1,$server2)){if($null -ne $proc){try{if(!$proc.HasExited){Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue}}catch{}}}
 Start-Sleep -Milliseconds 500
 Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue
}
