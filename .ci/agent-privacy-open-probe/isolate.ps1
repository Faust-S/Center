param([Parameter(Mandatory=$true)][string]$Exe,[Parameter(Mandatory=$true)][string]$Python,
      [Parameter(Mandatory=$true)][string]$Root)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$rules=@()
$code=1
$cleanupOk=$true
$result='ENVIRONMENT'
$stage='ENVIRONMENT'
function Set-Stage([string]$Name){$script:stage=$Name}
function Wait-WebViewIdle {
    $deadline=[DateTime]::UtcNow.AddSeconds(25)
    do {
        if(@(Get-Process msedgewebview2 -ErrorAction SilentlyContinue).Count -eq 0){return $true}
        Start-Sleep -Milliseconds 250
    } while([DateTime]::UtcNow -lt $deadline)
    return $false
}
try {
    $temp=[IO.Path]::GetFullPath($env:RUNNER_TEMP).TrimEnd('\')+'\'
    $Root=[IO.Path]::GetFullPath($Root)
    $Exe=[IO.Path]::GetFullPath($Exe)
    if($env:GITHUB_ACTIONS -cne 'true' -or $env:RUNNER_OS -cne 'Windows' -or
       $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:GITHUB_REPOSITORY -cne 'Faust-S/Center' -or
       $env:GITHUB_EVENT_NAME -cne 'push' -or
       $env:GITHUB_REF -cnotmatch '^refs/heads/ci/once/agent-privacy-open-probe/[a-f0-9]{40}$' -or
       $env:GITHUB_WORKFLOW_REF -cne ('Faust-S/Center/.github/workflows/agent-privacy-open-probe.yml@'+$env:GITHUB_REF) -or
       -not [Environment]::UserInteractive -or
       !$Root.StartsWith($temp,[StringComparison]::OrdinalIgnoreCase) -or
       !$Exe.StartsWith($temp,[StringComparison]::OrdinalIgnoreCase) -or
       [IO.Path]::GetFileName($Exe) -cne 'privacy_webview_open_probe.exe' -or
       !(Test-Path -LiteralPath $Root -PathType Container) -or
       @(Get-ChildItem -LiteralPath $Root -Force).Count -ne 0 -or
       @(Get-ChildItem Env: | Where-Object {$_.Name -like 'WEBVIEW2_*'}).Count -ne 0){
        throw 'fixture_environment'
    }
    Set-Stage 'DESKTOP_SESSION'
    if((Get-Process -Id $PID).SessionId -eq 0){throw 'no_desktop'}
    Set-Stage 'FIREWALL_PROFILES'
    $profiles=@(Get-NetFirewallProfile -PolicyStore ActiveStore)
    if($profiles.Count -ne 3 -or @($profiles|Where-Object {$_.Enabled -ne 'True'}).Count -ne 0){throw 'firewall_disabled'}
    Set-Stage ('RUNTIME_DISCOVERY')
    $runtimeRoots=@((Join-Path ${env:ProgramFiles(x86)} 'Microsoft\EdgeWebView\Application'), (Join-Path $env:ProgramFiles 'Microsoft\EdgeWebView\Application'), (Join-Path $env:LOCALAPPDATA 'Microsoft\EdgeWebView\Application'))
    $runtime=@($runtimeRoots | Where-Object {Test-Path -LiteralPath $_} | ForEach-Object {Get-ChildItem -LiteralPath $_ -Filter 'msedgewebview2.exe' -File -Recurse} | Select-Object -ExpandProperty FullName -Unique)
    if ($runtime.Count -eq 0 -or -not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw 'runtime_missing' }
    Set-Stage ('RUNTIME_PROCESSES')
    foreach ($process in @(Get-Process msedgewebview2 -ErrorAction SilentlyContinue)) {
        if (-not $process.Path -or $runtime -notcontains $process.Path) { throw 'unknown_runtime' }
    }
    Set-Stage ('FIREWALL_ADMIN')
    $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {throw 'firewall_admin_required'}
    Set-Stage ('FIREWALL_POLICY')
    if (@($profiles | Where-Object { $_.AllowLocalFirewallRules -eq 'False' }).Count) {throw 'local_rules_not_applied'}
    $apps=@($Exe)+$runtime
    $Receipt=Join-Path $Root 'unused-scope-receipt.json'
    # Separate address families; exactly the original non-loopback IPv4
    # complement and all IPv6, without a mixed range and zero-length prefix.
    $scopes=@{
        IPV4=@('0.0.0.0/2','64.0.0.0/3','96.0.0.0/4','112.0.0.0/5','120.0.0.0/6','124.0.0.0/7','126.0.0.0/8','128.0.0.0/1')
        IPV6=@('::/1','8000::/1')
    }
    $scopeVerifier=Join-Path $PSScriptRoot '../agent-privacy-native/firewall_scope.py'
    foreach ($app in $apps) {
        foreach ($family in @('IPV4','IPV6')) {
            Set-Stage ('FIREWALL_CREATE_'+$family)
            $name='IWXA-fixture-'+[guid]::NewGuid().ToString('N')
            $rules+= $name
            $null=New-NetFirewallRule -PolicyStore PersistentStore -Name $name -DisplayName $name -Enabled True -Direction Outbound -Action Block -Program $app -Profile Any -Protocol Any -LocalAddress Any -RemoteAddress $scopes[$family]
            Set-Stage ('FIREWALL_ACTIVE_'+$family)
            $active=@(Get-NetFirewallRule -PolicyStore ActiveStore -Name $name)
            if ($active.Count -ne 1 -or $active[0].Enabled -ne 'True' -or $active[0].Action -ne 'Block' -or $active[0].Direction -ne 'Outbound') {throw 'isolation_unverified'}
            Set-Stage ('FIREWALL_APPLICATION_QUERY_'+$family)
            $application=@(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $active[0] -PolicyStore ActiveStore)
            if ($application.Count -ne 1) {throw 'application_filter_count'}
            Set-Stage ('FIREWALL_APPLICATION_PATH_'+$family)
            $actualProgram=[Environment]::ExpandEnvironmentVariables([string]$application[0].Program)
            if (-not [IO.Path]::IsPathRooted($actualProgram) -or $actualProgram.Contains('%')) {throw 'application_filter_path'}
            if (-not [string]::Equals([IO.Path]::GetFullPath($actualProgram),[IO.Path]::GetFullPath($app),[StringComparison]::OrdinalIgnoreCase)) {throw 'application_filter_unverified'}
            Set-Stage ('FIREWALL_ADDRESS_QUERY_'+$family)
            $addresses=@(Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $active[0] -PolicyStore ActiveStore)
            if ($addresses.Count -ne 1) {throw 'address_filter_count'}
            # Read both address properties as arrays before indexing or serialization.
            # The provider may normalize an unrestricted local scope to numeric ranges.
            Set-Stage ('FIREWALL_ADDRESS_SERIALIZE_'+$family)
            $local=[string[]]@($addresses[0].LocalAddress)
            $remote=[string[]]@($addresses[0].RemoteAddress)
            $scopeFile=Join-Path (Split-Path -Parent $Receipt) ('scope-'+[guid]::NewGuid().ToString('N')+'.json')
            try {
                foreach ($side in @('LOCAL','REMOTE')) {
                    if ($side -eq 'LOCAL') {
                        $values=$local
                        $check='LOCAL_'+$family
                    } else {
                        $values=$remote
                        $check=$family
                    }
                    Set-Stage ('FIREWALL_'+$side+'_SERIALIZE_'+$family)
                    if ($values.Count -lt 1 -or $values.Count -gt 128) {throw 'address_filter_count'}
                    $json=ConvertTo-Json -InputObject ([string[]]$values) -Compress
                    [IO.File]::WriteAllText($scopeFile,$json,[Text.UTF8Encoding]::new($false))
                    Set-Stage ('FIREWALL_'+$side+'_VERIFY_'+$family)
                    $null=& $Python $scopeVerifier $check --file $scopeFile
                    switch ($LASTEXITCODE) {
                        0 {}
                        2 {Set-Stage ('FIREWALL_'+$side+'_FORMAT_'+$family);throw 'address_format'}
                        3 {Set-Stage ('FIREWALL_'+$side+'_COVERAGE_'+$family);throw 'address_coverage'}
                        4 {Set-Stage ('FIREWALL_'+$side+'_INPUT_'+$family);throw 'address_input'}
                        default {throw 'address_scope_unverified'}
                    }
                }
            } finally {
                if (Test-Path -LiteralPath $scopeFile) {Remove-Item -LiteralPath $scopeFile -Force -ErrorAction Stop}
            }
        }
    }
    Set-Stage 'RUNNER'
    # Each case starts with no WebView2 processes. Do not stop unrelated
    # processes or continue a contaminated comparison.
    foreach($case in @('long-proxy','short-proxy','long-direct','short-direct')){
        if(!(Wait-WebViewIdle)){throw 'probe_residual_webview'}
        $caseRoot=Join-Path $Root $case
        $null=New-Item -ItemType Directory -Path $caseRoot
        $stdout=Join-Path $Root ($case+'.stdout')
        $stderr=Join-Path $Root ($case+'.stderr')
        $proc=Start-Process -FilePath $Exe -ArgumentList $case -WorkingDirectory $caseRoot -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
        try{
            # Keep the real Windows process handle even for a fast exit.
            $null=$proc.Handle
            if(!$proc.WaitForExit(90000)){
                & taskkill.exe /PID $proc.Id /T /F *> $null
                if(!$proc.WaitForExit(15000)){throw 'probe_timeout_cleanup'}
                throw 'probe_timeout'
            }
            $proc.WaitForExit()
            if($null -eq $proc.ExitCode){throw 'probe_exit_code_unavailable'}
            [IO.File]::WriteAllText((Join-Path $Root ($case+'.exit')),[string]$proc.ExitCode)
        }finally{$proc.Dispose()}
        if(!(Wait-WebViewIdle)){throw 'probe_residual_webview'}
        [IO.File]::WriteAllText((Join-Path $Root ($case+'.idle')),'PASS')
    }
    $result='READY'
    $code=0
}catch{
    $result=$stage
    $code=1
}finally{
    foreach ($name in $rules) {
        try {
            $existing=@(Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue)
            if ($existing.Count) {Remove-NetFirewallRule -Name $name -ErrorAction Stop}
            if (@(Get-NetFirewallRule -PolicyStore ActiveStore -Name $name -ErrorAction SilentlyContinue).Count) {throw 'rule_cleanup'}
        } catch {$code=1;$cleanupOk=$false}
    }
    Write-Output ('IWXA_OPEN_PROBE_ISOLATION='+$result)
    if($cleanupOk){Write-Output 'IWXA_OPEN_PROBE_FIREWALL_CLEANUP=PASS'}else{Write-Output 'IWXA_OPEN_PROBE_FIREWALL_CLEANUP=FAIL'}
}
exit $code
