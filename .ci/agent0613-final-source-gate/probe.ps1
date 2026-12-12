param([Parameter(Mandatory=$true)][string]$SourceRoot,[Parameter(Mandatory=$true)][string]$Scratch)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted'){
    throw 'PREFLIGHT_HOSTED_SCOPE'
}
$path=Join-Path $SourceRoot 'qualification/agent0613/qualify-native-local.ps1'
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$tokens,[ref]$errors)
if(@($errors).Count -ne 0){
    foreach($errorRecord in $errors){
        [Console]::WriteLine('COORDINATOR_PARSE_LINE='+$errorRecord.Extent.StartLineNumber)
    }
    throw 'COORDINATOR_PARSE_FAILED'
}
Write-Output 'LOCAL_COORDINATOR_PARSE=PASS'
$params=@($ast.ParamBlock.Parameters | ForEach-Object {$_.Name.VariablePath.UserPath})
$expected=@('SourceCommit','SourceTree','CenterRoot','KnowledgeRoot','T3PlatformInputs',
    'OriginalT3OwnerRoot','AtlasRoot','PowerPointBorrowedBundle','PowerPointBorrowedSha256',
    'QualificationPython','OutputRoot','ConfirmedDisposableWindows')
if(($params -join '|') -cne ($expected -join '|')){throw 'COORDINATOR_PARAMETER_CONTRACT'}
Write-Output 'LOCAL_COORDINATOR_PARAMETER_CONTRACT=PASS'
# Attempt entry with deliberately nonexistent paths, even with confirmation.
# The hosted scope must refuse BEFORE any path lookup or build side effect.
$missing=Join-Path $Scratch 'must-not-exist'
if(Test-Path -LiteralPath $missing){throw 'COORDINATOR_NEGATIVE_FIXTURE_EXISTS'}
$argMap=@{SourceCommit=('1'*40);SourceTree=('2'*40);CenterRoot=$missing;
    KnowledgeRoot=$missing;T3PlatformInputs=$missing;OriginalT3OwnerRoot=$missing;
    AtlasRoot=$missing;PowerPointBorrowedBundle=$missing;PowerPointBorrowedSha256=('3'*64);
    QualificationPython=$missing;OutputRoot=$missing;ConfirmedDisposableWindows=$true}
$refused=$false
try{& $path @argMap | Out-Null}catch{
    $refused=$_.Exception.Message -ceq 'agent0613_private_disposable_windows_required'
}
if(!$refused -or (Test-Path -LiteralPath $missing)){throw 'COORDINATOR_HOSTED_REFUSAL'}
Write-Output 'LOCAL_COORDINATOR_HOSTED_REFUSAL=PASS'
