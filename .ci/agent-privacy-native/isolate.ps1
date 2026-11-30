param([string]$Exe,[string]$Python,[string]$Source,[string]$Pem,[string]$Key,[string]$Der,[string]$Thumb,[string]$Receipt,[string]$StageFile,[switch]$Installed,[string]$SandboxRoot,[ValidateSet('','http','socks5')][string]$FixtureScheme='')
$ErrorActionPreference='Stop'
$rules=@()
$canRemoveCert=$false
$fixtureCertificate=$null
$certificateStore=$null
$code=1
$cleanupOk=$true
$result='ENVIRONMENT'
$stage='ENVIRONMENT'
function Set-Stage([string]$Name) {
    $script:stage=$Name
    [IO.File]::WriteAllText($StageFile,$Name,[Text.UTF8Encoding]::new($false))
}
try {
    Set-Stage 'ENVIRONMENT'
    if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or
        $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:GITHUB_REPOSITORY -ne 'Faust-S/Center' -or
        $env:GITHUB_EVENT_NAME -ne 'push' -or
        (!$Installed -and $env:GITHUB_REF -notmatch '^refs/heads/ci/once/agent-privacy-native/[a-f0-9]{40}$') -or
        ($Installed -and ($env:GITHUB_REF -cnotmatch '^refs/heads/ci/once/agent067-protected-history/[a-f0-9]{40}$' -or
         $env:GITHUB_WORKFLOW_REF -cne ('Faust-S/Center/.github/workflows/agent-privacy-installed.yml@'+$env:GITHUB_REF) -or
         $env:QUALIFICATION_GROUP -cne 'privacy-installed' -or
         $env:IWXA_AGENT06_QUALIFICATION_SCOPE -cne 'PERSONAL_RELEASE')) -or
        -not [Environment]::UserInteractive) { throw 'fixture_environment' }
    Set-Stage ('DESKTOP_SESSION')
    if ((Get-Process -Id $PID).SessionId -eq 0) { throw 'no_desktop' }
    Set-Stage ('FIREWALL_PROFILES')
    $profiles=@(Get-NetFirewallProfile -PolicyStore ActiveStore)
    if ($profiles.Count -ne 3 -or @($profiles | Where-Object { $_.Enabled -ne 'True' }).Count -ne 0) { throw 'firewall_disabled' }
    Set-Stage ('CERTIFICATE_ABSENT')
    if ($Thumb -notmatch '^[A-F0-9]{40}$' -or (Test-Path "Cert:\CurrentUser\Root\$Thumb") -or
        (Test-Path "Cert:\LocalMachine\Root\$Thumb")) { throw 'fixture_certificate' }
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
    if(!$Installed -and $FixtureScheme){throw 'fixture_scheme_invalid'}
    if($Installed){
        if($FixtureScheme -cnotin @('http','socks5')){throw 'installed_fixture_scheme_invalid'}
        $sandbox=[IO.Path]::GetFullPath($SandboxRoot)
        $temp=[IO.Path]::GetFullPath($env:RUNNER_TEMP).TrimEnd('\')+'\'
        $installedRoot=Join-Path $sandbox 'application'
        $otherExe=Join-Path $installedRoot 'IWXA Personal Agent.exe'
        if(!$sandbox.StartsWith($temp,[StringComparison]::OrdinalIgnoreCase) -or
           [IO.Path]::GetFullPath($Exe) -ine (Join-Path $installedRoot 'desktop\bin\IWXA Personal.exe') -or
           !(Test-Path -LiteralPath $otherExe -PathType Leaf) -or
           [IO.Path]::GetFullPath($Receipt) -ine (Join-Path $sandbox ('proxy-gui-'+$FixtureScheme+'-result.json')) -or
           [IO.Path]::GetFullPath($StageFile) -ine (Join-Path $sandbox ('proxy-gui-'+$FixtureScheme+'-stage.txt'))){
            throw 'installed_fixture_scope'
        }
        $apps+= $otherExe
    }
    # Separate address families; exactly the original non-loopback IPv4
    # complement and all IPv6, without a mixed range and zero-length prefix.
    $scopes=@{
        IPV4=@('0.0.0.0/2','64.0.0.0/3','96.0.0.0/4','112.0.0.0/5','120.0.0.0/6','124.0.0.0/7','126.0.0.0/8','128.0.0.0/1')
        IPV6=@('::/1','8000::/1')
    }
    $scopeVerifier=Join-Path $PSScriptRoot 'firewall_scope.py'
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
    Set-Stage ('CERTIFICATE_LOAD')
    $fixtureCertificate=[Security.Cryptography.X509Certificates.X509Certificate2]::new([IO.File]::ReadAllBytes($Der))
    if ($fixtureCertificate.HasPrivateKey -or $fixtureCertificate.Thumbprint -ne $Thumb -or
        $fixtureCertificate.Subject -ne 'CN=service.example.test' -or
        $fixtureCertificate.Issuer -ne $fixtureCertificate.Subject -or
        $fixtureCertificate.NotBefore -gt [DateTime]::Now -or
        $fixtureCertificate.NotAfter -le [DateTime]::Now) {throw 'certificate_fixture_invalid'}
    Set-Stage ('CERTIFICATE_STORE_OPEN')
    $certificateStore=[Security.Cryptography.X509Certificates.X509Store]::new(
        [Security.Cryptography.X509Certificates.StoreName]::Root,
        [Security.Cryptography.X509Certificates.StoreLocation]::LocalMachine)
    $flags=[Security.Cryptography.X509Certificates.OpenFlags]::ReadWrite -bor
           [Security.Cryptography.X509Certificates.OpenFlags]::OpenExistingOnly
    $certificateStore.Open($flags)
    $findType=[Security.Cryptography.X509Certificates.X509FindType]::FindByThumbprint
    Set-Stage ('CERTIFICATE_STORE_ABSENT')
    if ($certificateStore.Certificates.Find($findType,$Thumb,$false).Count -ne 0) {throw 'certificate_already_present'}
    $canRemoveCert=$true
    Set-Stage ('CERTIFICATE_STORE_ADD')
    $certificateStore.Add($fixtureCertificate)
    $certificateStore.Close()
    Set-Stage ('CERTIFICATE_STORE_READBACK')
    $certificateStore.Open($flags)
    $matched=$certificateStore.Certificates.Find($findType,$Thumb,$false)
    if ($matched.Count -ne 1 -or $matched[0].HasPrivateKey -or
        [Convert]::ToBase64String($matched[0].RawData) -cne [Convert]::ToBase64String($fixtureCertificate.RawData)) {throw 'certificate_readback_unverified'}
    $certificateStore.Close()
    Set-Stage ('CERTIFICATE_USER_READBACK')
    $userStore=[Security.Cryptography.X509Certificates.X509Store]::new(
        [Security.Cryptography.X509Certificates.StoreName]::Root,
        [Security.Cryptography.X509Certificates.StoreLocation]::CurrentUser)
    try {
        $userStore.Open([Security.Cryptography.X509Certificates.OpenFlags]::ReadOnly)
        $visible=$userStore.Certificates.Find($findType,$Thumb,$false)
        if ($visible.Count -ne 1 -or [Convert]::ToBase64String($visible[0].RawData) -cne
            [Convert]::ToBase64String($fixtureCertificate.RawData)) {throw 'certificate_user_readback_unverified'}
    } finally {$userStore.Close()}
    Set-Stage ('RUNNER')
    if($Installed){
        $runner=Join-Path $Source 'tools\qualify_setup_core_proxy_gui.py'
        & $Python $runner --install-root $installedRoot --sandbox $sandbox --cert $Pem --key $Key --scheme $FixtureScheme | Out-File -FilePath $Receipt -Encoding utf8
    }else{
        $runner=Join-Path $Source 'tools\qualify_browser_proxy_native.py'
        & $Python $runner --exe $Exe --cert $Pem --key $Key --disposable-windows-user | Out-File -FilePath $Receipt -Encoding utf8
    }
    $code=$LASTEXITCODE
    Set-Stage ('RECEIPT')
    if (-not (Test-Path -LiteralPath $Receipt -PathType Leaf)) { throw 'fixture_receipt_missing' }
    $result='READY'
} catch {
    $result=$stage
    $code=1
} finally {
    try {Set-Stage 'CLEANUP'} catch {$code=1;$cleanupOk=$false}
    try {
        if ($canRemoveCert) {
            $certificateStore.Close()
            $certificateStore.Open($flags)
            $matched=$certificateStore.Certificates.Find($findType,$Thumb,$false)
            foreach ($certificate in $matched) {
                if ([Convert]::ToBase64String($certificate.RawData) -cne [Convert]::ToBase64String($fixtureCertificate.RawData)) {throw 'certificate_cleanup_mismatch'}
                $certificateStore.Remove($certificate)
            }
            $certificateStore.Close()
            $certificateStore.Open($flags)
            if ($certificateStore.Certificates.Find($findType,$Thumb,$false).Count -ne 0 -or
                (Test-Path "Cert:\CurrentUser\Root\$Thumb")) {throw 'certificate_cleanup'}
        }
    } catch {$code=1;$cleanupOk=$false}
    finally {
        if ($null -ne $certificateStore) {$certificateStore.Close()}
        if ($null -ne $fixtureCertificate) {$fixtureCertificate.Reset()}
    }
    foreach ($name in $rules) {
        try {
            $existing=@(Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue)
            if ($existing.Count) {Remove-NetFirewallRule -Name $name -ErrorAction Stop}
            if (@(Get-NetFirewallRule -PolicyStore ActiveStore -Name $name -ErrorAction SilentlyContinue).Count) {throw 'rule_cleanup'}
        } catch {$code=1;$cleanupOk=$false}
    }
    Write-Output ('IWXA_PREP_RESULT='+$result)
    if ($cleanupOk) { Write-Output 'IWXA_PREP_CLEANUP=PASS' } else { Write-Output 'IWXA_PREP_CLEANUP=FAIL' }
}
exit $code
