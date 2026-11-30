param([Parameter(Mandatory=$true)][string]$CoreRoot,[Parameter(Mandatory=$true)][string]$HarnessRoot,[Parameter(Mandatory=$true)][string]$AgentRoot)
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
 // Independent OS keyboard path, only for synthetic probe fields.
 [StructLayout(LayoutKind.Sequential)] struct Mouse {public int dx,dy;public uint data,flags,time;public UIntPtr extra;}
 [StructLayout(LayoutKind.Sequential)] struct Key {public ushort vk,scan;public uint flags,time;public UIntPtr extra;}
 [StructLayout(LayoutKind.Sequential)] struct Hardware {public uint message;public ushort low,high;}
 [StructLayout(LayoutKind.Explicit)] struct Union {
  [FieldOffset(0)] public Mouse mouse;
  [FieldOffset(0)] public Key key;
  [FieldOffset(0)] public Hardware hardware;
 }
 [StructLayout(LayoutKind.Sequential)] struct Input {public uint type;public Union data;}
 [DllImport("user32.dll",SetLastError=true)] static extern uint SendInput(uint count,Input[] data,int size);
 static Input Event(ushort vk,ushort scan,uint flags) {
  var i=new Input();i.type=1;i.data.key.vk=vk;i.data.key.scan=scan;i.data.key.flags=flags;return i;
 }
 static void Send(params Input[] data) {
  if(SendInput((uint)data.Length,data,Marshal.SizeOf(typeof(Input)))!=(uint)data.Length)
   throw new InvalidOperationException("FIXTURE_SENDINPUT_REJECTED");
 }
 public static void ClearSelection() {
  Send(Event(0x11,0,0),Event(0x41,0,0),Event(0x41,0,2),Event(0x11,0,2),Event(0x08,0,0),Event(0x08,0,2));
 }
 public static void TypeLiteral(string value) {
  foreach(char ch in value) {
   if(ch=='\n') Send(Event(0x0D,0,0),Event(0x0D,0,2));
   else Send(Event(0,(ushort)ch,4),Event(0,(ushort)ch,6));
   System.Threading.Thread.Sleep(12);
  }
 }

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
# Use only the named function definitions from the exact existing Agent
# witness. No top-level Agent script is run, no private source printed.
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class AgentNativeGuiPointer {
 [DllImport("user32.dll",SetLastError=true)] public static extern void mouse_event(uint flags,uint dx,uint dy,uint data,UIntPtr extraInfo);
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr handle);
}
'@
$exact=Join-Path $AgentRoot 'tools/qualify_setup_core_native_gui.ps1'
$tokens=$null;$parseErrors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($exact,[ref]$tokens,[ref]$parseErrors)
if($parseErrors.Count -ne 0){throw 'EXACT_AGENT_WITNESS_PARSE_FAIL'}
$functions=@('Get-EditorText','Focus-Editor','Click-GuiButton','Find-ActionButton','Find-HarnessCombo',
 'Find-PersonalNamed','Find-PersonalEditor','Focus-PersonalInput','Set-PersonalMethodField','Test-PersonalMethodPreviewModel','Confirm-PersonalMethodPreviewModel','Check-PersonalMethodPreview')
$definitions=@()
foreach($name in $functions){
 $matches=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -ceq $name},$true))
 if($matches.Count -ne 1){throw 'EXACT_AGENT_WITNESS_FUNCTION_MISSING'}
 $definitions+=$matches[0].Extent.Text
}
. ([scriptblock]::Create(($definitions -join "`n")))
Write-Host 'EXACT_AGENT_WITNESS_FUNCTIONS=12'
# Test the original validator itself with an exact synthetic positive and negative controls.
if(!(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}')){throw 'PREVIEW_VALIDATOR_POSITIVE_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_POSITIVE=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_MISSING_DEPENDENCY_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_MISSING_DEPENDENCY=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_WRONG_PREDECESSOR_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_WRONG_PREDECESSOR=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Different objective","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_WRONG_OBJECTIVE_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_WRONG_OBJECTIVE=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Different instruction","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_WRONG_INSTRUCTION_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_WRONG_INSTRUCTION=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":true,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_PERSISTED_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_PERSISTED=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:other","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_FOREIGN_WORKSPACE_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_FOREIGN_WORKSPACE=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":false,"sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_DUPLICATE_WORK_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_DUPLICATE_WORK=PASS'
if(Test-PersonalMethodPreviewModel '{"schema":"IWXA_T2_PROJECT_TEMPLATE_PREVIEW_V1","workspaceId":"workspace:synthetic","templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft","persisted":"false","sourceTruth":false,"schemaMutation":false,"projectedProject":{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","name":"IWXA QA Method","status":"planned","domainApplicability":["generic"],"templateRef":{"templateId":"method-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","templateRevision":"draft"}},"projectedWork":[{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","name":"Collect offers","status":"planned","dependencies":[],"schedule":{}},{"workspaceId":"workspace:synthetic","projectId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","name":"Compare offers","status":"planned","dependencies":[{"predecessorWorkId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","relation":"finish-to-start","lagNanoseconds":"0"}],"schedule":{}}],"parameters":{"objective":"Compare two supplier offers","materialRefs":[],"stepIntents":[{"stepId":"step-1","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-1","intendedActor":"human","instruction":"Collect two offers","materialRefs":[]},{"stepId":"step-2","workId":"project-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.step-2","intendedActor":"human","instruction":"Compare cost and lead time","materialRefs":[]}]}}'){throw 'PREVIEW_VALIDATOR_WRONG_TYPE_FAIL'}
Write-Host 'PREVIEW_VALIDATOR_WRONG_TYPE=PASS'
Write-Host 'PREVIEW_VALIDATOR_CONTROLS=9/9'
$script:PersonalStage='NOT_STARTED'
$script:PersonalInputPhase='NOT_STARTED'
try{
 $server1=Start-Process -FilePath $python -ArgumentList @('-m','http.server','4173','--bind','127.0.0.1') -WorkingDirectory (Join-Path $CoreRoot 'native-input-probe-dist') -RedirectStandardOutput (Join-Path $scratch 'server1.out') -RedirectStandardError (Join-Path $scratch 'server1.err') -PassThru -WindowStyle Hidden
 $server2=Start-Process -FilePath $python -ArgumentList @('-m','http.server','4174','--bind','127.0.0.1') -WorkingDirectory $HarnessRoot -RedirectStandardOutput (Join-Path $scratch 'server2.out') -RedirectStandardError (Join-Path $scratch 'server2.err') -PassThru -WindowStyle Hidden
 Wait-Http 'http://127.0.0.1:4173/tests/native-input-fixture/index.html'
 Wait-Http 'http://127.0.0.1:4174/outer.html'
 $exe=Join-Path $HarnessRoot 'bin/Release/net8.0-windows/NativeInputProbe.exe'
 $profile=Join-Path $scratch 'profile'
 $app=Start-Process -FilePath $exe -ArgumentList ('"'+$profile+'"') -PassThru
 $process=$app
 $ok=$false
 try{
  Check-PersonalMethodPreview
  $ok=$true
  Write-Host 'EXACT_AGENT_WITNESS=PASS'
 }catch{
  $safeStages=@('NOT_STARTED','METHOD_EDITOR_OPEN','METHOD_PROJECT_NAME','METHOD_PROJECT_OBJECTIVE','METHOD_FIRST_NAME',
   'METHOD_FIRST_INSTRUCTION','METHOD_SECOND_STAGE','METHOD_SECOND_NAME','METHOD_SECOND_INSTRUCTION','METHOD_DEPENDENCY','METHOD_STRUCTURE')
  $safePhases=@('NOT_STARTED','FIND','FOCUS','TYPE','READBACK','BLUR','COMMITTED_READBACK','COMPLETE')
  if($script:PersonalStage -cin $safeStages){Write-Host ('EXACT_AGENT_STAGE='+$script:PersonalStage)}
  if($script:PersonalInputPhase -cin $safePhases){Write-Host ('EXACT_AGENT_INPUT_PHASE='+$script:PersonalInputPhase)}
  $reason=[string]$_.Exception.Message
  $safeReasons=@('agent_native_gui_process_exited','agent_native_gui_button_not_clickable','agent_native_gui_action_button_unavailable',
   'agent_native_gui_harness_combo_unavailable','agent_native_personal_method_field_missing','agent_native_personal_method_focus_unconfirmed',
   'agent_native_personal_method_field_readback_mismatch','agent_native_personal_method_second_stage_missing',
   'agent_native_personal_method_preview_not_confirmed','agent_native_personal_method_dependency_not_confirmed','agent_native_personal_method_unexpected_write')
  if($reason -cin $safeReasons){Write-Host ('EXACT_AGENT_REASON='+$reason)}else{Write-Host 'EXACT_AGENT_REASON=OTHER'}
  Write-Host 'EXACT_AGENT_WITNESS=FAIL'
 }
 $allExact=$true
 foreach($key in @('NAME','OBJECTIVE','FIRST_NAME','FIRST_INSTRUCTION','SECOND_NAME','SECOND_INSTRUCTION')){
  $state='UNAVAILABLE'
  foreach($candidate in @('EXACT','EMPTY','PREFIX','OTHER')){
   if(Find-Node ("QA_STATE_"+$key+"_"+$candidate) -attempts 1){$state=$candidate;break}
  }
  Write-Host ($key+'_CONTROLLED_STATE='+$state)
  if($state -cne 'EXACT'){$allExact=$false}
 }
 $modelExact=$null -ne (Find-Node 'QA_MODEL_EXACT' -attempts 2)
 Write-Host ('ORIGINAL_MODEL='+$(if($modelExact){'EXACT'}else{'INCOMPLETE'}))
 if(!$ok -or !$allExact -or !$modelExact){throw 'EXACT_AGENT_EDITOR_WITNESS_NOT_QUALIFIED'}
}finally{
 foreach($proc in @($app,$server1,$server2)){if($null -ne $proc){try{if(!$proc.HasExited){Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue}}catch{}}}
 Start-Sleep -Milliseconds 500
 Remove-Item -LiteralPath $scratch -Recurse -Force -ErrorAction SilentlyContinue
}
