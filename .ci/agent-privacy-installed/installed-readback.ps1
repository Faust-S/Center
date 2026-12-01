# Exact installed bytes and real disposable HTTPS proxy GUI. Original Setup Core witness.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$ProgramRoot,
    [Parameter(Mandatory=$true)][string]$DataRoot,
    [Parameter(Mandatory=$true)][string]$SandboxRoot,
    [Parameter(Mandatory=$true)][string]$ResultPath
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath($SandboxRoot)
if($env:GITHUB_ACTIONS -cne 'true' -or $env:GITHUB_REPOSITORY -cne 'Faust-S/Center' -or
   $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or
   $env:GITHUB_REF -cnotmatch '^refs/heads/ci/once/agent067-protected-history/[0-9a-f]{40}$' -or
   $env:GITHUB_EVENT_NAME -cne 'push' -or
   $env:GITHUB_WORKFLOW_REF -cne ('Faust-S/Center/.github/workflows/agent-privacy-installed.yml@'+$env:GITHUB_REF) -or
   $env:QUALIFICATION_GROUP -cne 'privacy-installed' -or
   $env:IWXA_AGENT06_QUALIFICATION_SCOPE -cne 'PERSONAL_RELEASE' -or
   $env:IWXA_PRIVACY_BUILD_SHA256 -cnotmatch '^[0-9a-f]{64}$' -or
   $env:IWXA_PRIVACY_BUILD_PIN -cnotmatch '^[0-9a-f]{40}$' -or
   $env:IWXA_PRIVACY_BUILD_TREE -cnotmatch '^[0-9a-f]{40}$' -or
   $env:IWXA_PRIVACY_ACTIVATION_RECEIPT_SHA256 -cnotmatch '^[0-9a-f]{64}$' -or
   $env:IWXA_PRIVACY_ACTIVATION_GATE_SHA256 -cnotmatch '^[0-9a-f]{64}$' -or
   $env:IWXA_PRIVACY_ACTIVATION_FILE_SHA256 -cnotmatch '^[0-9a-f]{64}$' -or
   [IO.Path]::GetFullPath($ProgramRoot) -ine (Join-Path $root 'application') -or
   [IO.Path]::GetFullPath($DataRoot) -ine (Join-Path $root 'data') -or
   [IO.Path]::GetFullPath($ResultPath) -ine (Join-Path $root 'installed-witness.json') -or
   (Test-Path -LiteralPath $ResultPath)){
    throw 'PRIVACY_INSTALLED_READBACK_SCOPE'
}
function Hash([string]$path){
    $stream=[IO.File]::OpenRead($path)
    $sha=[Security.Cryptography.SHA256]::Create()
    try{return ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-','').ToLowerInvariant()}
    finally{$sha.Dispose();$stream.Dispose()}
}
$manifest=Get-Content -LiteralPath (Join-Path $ProgramRoot 'package-manifest.json') -Raw -Encoding UTF8|ConvertFrom-Json
if($manifest.source_commit -cne $env:IWXA_PRIVACY_BUILD_PIN -or
   $manifest.source_tree -cne $env:IWXA_PRIVACY_BUILD_TREE -or
   $manifest.desktop_native_included -ne $true -or $manifest.browser_mcp_included -ne $true -or
   $manifest.t3_original_one_dist_included -ne $true -or $manifest.t3_original_signer_included -ne $true){
    throw 'PRIVACY_INSTALLED_MANIFEST'
}
foreach($name in @('IWXA Personal Agent.exe','desktop/bin/IWXA Personal.exe')){
    $rows=@($manifest.files|Where-Object {$_.path -ceq $name})
    $path=Join-Path $ProgramRoot $name
    if($rows.Count -ne 1 -or $rows[0].sha256 -cne $env:IWXA_PRIVACY_BUILD_SHA256 -or
       !(Test-Path -LiteralPath $path -PathType Leaf) -or
       ((Get-Item -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
       (Hash $path) -cne $env:IWXA_PRIVACY_BUILD_SHA256){
        throw 'PRIVACY_INSTALLED_BINARY'
    }
}
foreach($name in @('tools/iwxa_browser_host.py','runtime/browser_native_bridge.py','runtime/browser_proxy_gateway.py',
    't3-one-dist/_iwxa/protected-project-process-activation.json','t3-one-dist/_iwxa/runtime/0.3.6/runtime.js',
    't3-one-core/one-dist-receipt.json','t3-original-owner/access-control/original-personal-workspace-owner.mjs')){
    $rows=@($manifest.files|Where-Object {$_.path -ceq $name})
    $path=Join-Path $ProgramRoot $name
    if($rows.Count -ne 1 -or !(Test-Path -LiteralPath $path -PathType Leaf) -or (Hash $path) -cne $rows[0].sha256){
        throw 'PRIVACY_INSTALLED_COMPONENT'
    }
}
$bound=Get-Content -LiteralPath (Join-Path $ProgramRoot 't3-one-core/one-dist-receipt.json') -Raw -Encoding UTF8|ConvertFrom-Json
if($bound.original_qualified_artifact -cne 'iwxa-kernel-k036-protected-history-20261129-candidate.1' -or
   $bound.original_protected_history_read_registered -isnot [bool] -or $bound.original_protected_history_read_registered -ne $true -or
   $bound.original_protected_history_write_activated -isnot [bool] -or $bound.original_protected_history_write_activated -ne $true -or
   $bound.original_protected_activation_receipt_sha256 -cne $env:IWXA_PRIVACY_ACTIVATION_RECEIPT_SHA256 -or
   $bound.original_protected_activation_gate_sha256 -cne $env:IWXA_PRIVACY_ACTIVATION_GATE_SHA256 -or
   $bound.original_protected_activation_file_sha256 -cne $env:IWXA_PRIVACY_ACTIVATION_FILE_SHA256 -or
   (Hash (Join-Path $ProgramRoot 't3-one-dist/_iwxa/protected-project-process-activation.json')) -cne $env:IWXA_PRIVACY_ACTIVATION_FILE_SHA256 -or
   $bound.original_runtime_sha256 -cne '3753c891d7712f7c47dda79696dccb427b0ec8245b034bf77f0e62ebc58bbbaa' -or
   (Hash (Join-Path $ProgramRoot 't3-one-dist/_iwxa/runtime/0.3.6/runtime.js')) -cne $bound.original_runtime_sha256){
    throw 'PRIVACY_INSTALLED_BOUND_T3'
}
$result=[ordered]@{
    schema='IWXA_PRIVACY_INSTALLED_BYTES/1'
    status='PASS'
    source_commit=$env:IWXA_PRIVACY_BUILD_PIN
    source_tree=$env:IWXA_PRIVACY_BUILD_TREE
    native_sha256=$env:IWXA_PRIVACY_BUILD_SHA256
    both_launchers_verified=$true
    browser_mcp_included=$true
    original_one_dist_included=$true
    original_protected_activation_verified=$true
    activation_receipt_sha256=$env:IWXA_PRIVACY_ACTIVATION_RECEIPT_SHA256
    native_gui='NOT_RUN'
    proxy_gui='NOT_RUN'
}
# Preserve the exact binary readback even if the GUI fails.
[IO.File]::WriteAllText((Join-Path $root 'installed-bytes.json'),($result|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
$isolate=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\agent-privacy-native\isolate.ps1'))
$expectedSource=Join-Path (Split-Path -Parent (Split-Path -Parent $root)) 'source'
if([IO.Path]::GetFullPath($env:IWXA_PRIVACY_FIXTURE_SOURCE) -ine $expectedSource -or
   !(Test-Path -LiteralPath $isolate -PathType Leaf) -or
   !(Test-Path -LiteralPath $env:IWXA_PRIVACY_FIXTURE_PYTHON -PathType Leaf)){
    throw 'PRIVACY_INSTALLED_GUI_SCOPE'
}
$ps=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$exe=Join-Path $ProgramRoot 'desktop\bin\IWXA Personal.exe'
$scheme=$env:IWXA_PRIVACY_FIXTURE_SCHEME
if($scheme -cnotin @('http','socks5') -or
   (Split-Path -Leaf $root) -cne ('installed-fixture-'+$scheme)){
    throw 'PRIVACY_INSTALLED_PROTOCOL_SCOPE'
}
# Observe only counts and the expected length of the disposable guest data
# directory. No raw paths, process IDs, command lines or DevTools port values
# are written. Do not terminate browser processes or change the fixture.
$qualificationRoot=Split-Path -Parent (Split-Path -Parent $root)
$local=Join-Path $qualificationRoot ('p-'+$scheme+'\l\IWXA\b')
$expectedLength=(Join-Path $local ('browser-webview-'+('a'*64))).Length
$before=@(Get-Process -Name msedgewebview2 -ErrorAction SilentlyContinue).Count
try{
    $resultFile=Join-Path $root ('proxy-gui-'+$scheme+'-result.json')
    $stageFile=Join-Path $root ('proxy-gui-'+$scheme+'-stage.txt')
    $statusFile=Join-Path $root ('proxy-isolation-'+$scheme+'-status.txt')
    $stderrFile=Join-Path $root ('proxy-isolation-'+$scheme+'-private.stderr')
    $prior=$ErrorActionPreference
    try{
        $ErrorActionPreference='Continue'
        & $ps -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $isolate -Installed -SandboxRoot $root -FixtureScheme $scheme -Exe $exe -Python $env:IWXA_PRIVACY_FIXTURE_PYTHON -Source $env:IWXA_PRIVACY_FIXTURE_SOURCE -Pem $env:IWXA_PRIVACY_FIXTURE_PEM -Key $env:IWXA_PRIVACY_FIXTURE_KEY -Der $env:IWXA_PRIVACY_FIXTURE_DER -Thumb $env:IWXA_PRIVACY_FIXTURE_THUMB -Receipt $resultFile -StageFile $stageFile > $statusFile 2> $stderrFile
        $code=$LASTEXITCODE
    }finally{$ErrorActionPreference=$prior}
    if($code -ne 0){throw 'PRIVACY_INSTALLED_GUI_FAILED'}
    $proxyResult=Get-Content -LiteralPath $resultFile -Raw -Encoding UTF8|ConvertFrom-Json
    if($proxyResult.schema -cne 'IWXA_INSTALLED_PROXY_GUI/2' -or $proxyResult.scheme -cne $scheme -or
       $proxyResult.status -cne 'PASS' -or $proxyResult.app_closed -ne $true -or $proxyResult.core_stopped -ne $true){
        throw 'PRIVACY_INSTALLED_GUI_RECEIPT_INVALID'
    }
    # Never proceed to the second protocol if isolation or cleanup failed.
    $lines=@(Get-Content -LiteralPath $statusFile)
    if(@($lines|Where-Object {$_ -ceq 'IWXA_PREP_RESULT=READY'}).Count -ne 1 -or
       @($lines|Where-Object {$_ -ceq 'IWXA_PREP_CLEANUP=PASS'}).Count -ne 1){
        throw 'PRIVACY_INSTALLED_GUI_ISOLATION_UNVERIFIED'
    }
}finally{
    # Diagnostic observations are not a substitute for GUI proof.
    try{
        $guests=@(Get-ChildItem -LiteralPath $local -Directory -ErrorAction SilentlyContinue |
            Where-Object {$_.Name -cmatch '^browser-webview-[0-9a-f]{64}$' -and
                          !(($_.Attributes -band [IO.FileAttributes]::ReparsePoint))})
        $endpointCount=@($guests|Where-Object {
            Test-Path -LiteralPath (Join-Path $_.FullName 'EBWebView\DevToolsActivePort') -PathType Leaf
        }).Count
        $data=[ordered]@{
            schema='IWXA_WEBVIEW_OBSERVATION/1'
            expected_profile_chars=$expectedLength
            before_processes=$before
            after_processes=@(Get-Process -Name msedgewebview2 -ErrorAction SilentlyContinue).Count
            guest_directories=$guests.Count
            endpoint_files=$endpointCount
        }
        [IO.File]::WriteAllText((Join-Path $root 'webview-observation.json'),
            ($data|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
        # The error was written at the native failure boundary, before
        # close/abort. Read at most one regular bounded file from an owned
        # disposable guest directory. Never print its contents here.
        $observed=@($guests|ForEach-Object {
            $candidate=Join-Path $_.FullName 'iwxa-native-open-failure.json'
            if(Test-Path -LiteralPath $candidate -PathType Leaf){
                Get-Item -LiteralPath $candidate -ErrorAction Stop
            }
        })
        if($observed.Count -eq 1 -and
           !(($observed[0].Attributes -band [IO.FileAttributes]::ReparsePoint)) -and
           $observed[0].Length -gt 0 -and $observed[0].Length -le 1024){
            $raw=[IO.File]::ReadAllBytes($observed[0].FullName)
            if($raw.Length -le 1024){
                [IO.File]::WriteAllBytes((Join-Path $root 'native-open-observation.json'),$raw)
            }
        }
    }catch{}
}
$result.native_gui='PASS'
$result.proxy_gui='PASS'
$result['scheme']=$scheme
[IO.File]::WriteAllText($ResultPath,($result|ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
