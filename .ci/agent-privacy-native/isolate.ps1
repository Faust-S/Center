param([string]$Exe,[string]$Python,[string]$Source,[string]$Pem,[string]$Key,[string]$Der,[string]$Thumb,[string]$Receipt)
$ErrorActionPreference='Stop'
$rules=@()
$imported=$false
$canRemoveCert=$false
$code=1
$cleanupOk=$true
$result='ENVIRONMENT'
$stage='ENVIRONMENT'
try {
    if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or -not [Environment]::UserInteractive) { throw 'fixture_environment' }
    $stage='DESKTOP_SESSION'
    if ((Get-Process -Id $PID).SessionId -eq 0) { throw 'no_desktop' }
    $stage='FIREWALL_PROFILES'
    $profiles=@(Get-NetFirewallProfile -PolicyStore ActiveStore)
    if ($profiles.Count -ne 3 -or @($profiles | Where-Object { $_.Enabled -ne 'True' }).Count -ne 0) { throw 'firewall_disabled' }
    $stage='CERTIFICATE_ABSENT'
    if ($Thumb -notmatch '^[A-F0-9]{40}$' -or (Test-Path "Cert:\CurrentUser\Root\$Thumb")) { throw 'fixture_certificate' }
    $stage='RUNTIME_DISCOVERY'
    $runtimeRoots=@((Join-Path ${env:ProgramFiles(x86)} 'Microsoft\EdgeWebView\Application'), (Join-Path $env:ProgramFiles 'Microsoft\EdgeWebView\Application'), (Join-Path $env:LOCALAPPDATA 'Microsoft\EdgeWebView\Application'))
    $runtime=@($runtimeRoots | Where-Object {Test-Path -LiteralPath $_} | ForEach-Object {Get-ChildItem -LiteralPath $_ -Filter 'msedgewebview2.exe' -File -Recurse} | Select-Object -ExpandProperty FullName -Unique)
    if ($runtime.Count -eq 0 -or -not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw 'runtime_missing' }
    $stage='RUNTIME_PROCESSES'
    foreach ($process in @(Get-Process msedgewebview2 -ErrorAction SilentlyContinue)) {
        if (-not $process.Path -or $runtime -notcontains $process.Path) { throw 'unknown_runtime' }
    }
    $stage='FIREWALL_RULES'
    $apps=@($Exe)+$runtime
    foreach ($app in $apps) {
        $name='IWXA-fixture-'+[guid]::NewGuid().ToString('N')
        $rules+= $name
        $null=New-NetFirewallRule -Name $name -DisplayName $name -Direction Outbound -Action Block -Program $app -Profile Any -RemoteAddress @('0.0.0.0-126.255.255.255','128.0.0.0-255.255.255.255','::/0')
        $active=Get-NetFirewallRule -PolicyStore ActiveStore -Name $name
        if ($active.Enabled -ne 'True' -or $active.Action -ne 'Block' -or $active.Direction -ne 'Outbound') {throw 'isolation_unverified'}
    }
    $stage='CERTIFICATE_IMPORT'
    $canRemoveCert=$true
    $cert=Import-Certificate -FilePath $Der -CertStoreLocation 'Cert:\CurrentUser\Root'
    if ($cert.Thumbprint -ne $Thumb) {throw 'certificate_unverified'}
    $imported=$true
    $stage='RUNNER'
    $runner=Join-Path $Source 'tools\qualify_browser_proxy_native.py'
    & $Python $runner --exe $Exe --cert $Pem --key $Key --disposable-windows-user | Out-File -FilePath $Receipt -Encoding utf8
    $code=$LASTEXITCODE
    $stage='RECEIPT'
    if (-not (Test-Path -LiteralPath $Receipt -PathType Leaf)) { throw 'fixture_receipt_missing' }
    $result='READY'
} catch {
    $result=$stage
    $code=1
} finally {
    try {
        if ($canRemoveCert -and (Test-Path "Cert:\CurrentUser\Root\$Thumb")) {
            Remove-Item -LiteralPath "Cert:\CurrentUser\Root\$Thumb" -Force -ErrorAction Stop
        }
        if ($canRemoveCert -and (Test-Path "Cert:\CurrentUser\Root\$Thumb")) {throw 'certificate_cleanup'}
    } catch {$code=1;$cleanupOk=$false}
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
