param([string]$Exe,[string]$Python,[string]$Source,[string]$Pem,[string]$Key,[string]$Der,[string]$Thumb,[string]$Receipt)
$ErrorActionPreference='Stop'
$rules=@()
$imported=$false
$canRemoveCert=$false
$code=1
try {
    if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or -not [Environment]::UserInteractive) { throw 'fixture_environment' }
    if ((Get-Process -Id $PID).SessionId -eq 0) { throw 'no_desktop' }
    if ((Get-NetFirewallProfile -PolicyStore ActiveStore | Where-Object { $_.Enabled -ne 'True' } | Measure-Object).Count) { throw 'firewall_disabled' }
    if ($Thumb -notmatch '^[A-F0-9]{40}$' -or (Test-Path "Cert:\CurrentUser\Root\$Thumb")) { throw 'fixture_certificate' }
    $runtimeRoots=@((Join-Path ${env:ProgramFiles(x86)} 'Microsoft\EdgeWebView\Application'), (Join-Path $env:ProgramFiles 'Microsoft\EdgeWebView\Application'), (Join-Path $env:LOCALAPPDATA 'Microsoft\EdgeWebView\Application'))
    $runtime=@($runtimeRoots | Where-Object {Test-Path -LiteralPath $_} | ForEach-Object {Get-ChildItem -LiteralPath $_ -Filter 'msedgewebview2.exe' -File -Recurse} | Select-Object -ExpandProperty FullName -Unique)
    if ($runtime.Count -eq 0 -or -not (Test-Path -LiteralPath $Exe -PathType Leaf)) { throw 'runtime_missing' }
    foreach ($process in @(Get-Process msedgewebview2 -ErrorAction SilentlyContinue)) {
        if (-not $process.Path -or $runtime -notcontains $process.Path) { throw 'unknown_runtime' }
    }
    $apps=@($Exe)+$runtime
    foreach ($app in $apps) {
        $name='IWXA-fixture-'+[guid]::NewGuid().ToString('N')
        $rules+= $name
        $null=New-NetFirewallRule -Name $name -DisplayName $name -Direction Outbound -Action Block -Program $app -Profile Any -RemoteAddress @('0.0.0.0-126.255.255.255','128.0.0.0-255.255.255.255','::/0')
        $active=Get-NetFirewallRule -PolicyStore ActiveStore -Name $name
        if ($active.Enabled -ne 'True' -or $active.Action -ne 'Block' -or $active.Direction -ne 'Outbound') {throw 'isolation_unverified'}
    }
    $canRemoveCert=$true
    $cert=Import-Certificate -FilePath $Der -CertStoreLocation 'Cert:\CurrentUser\Root'
    if ($cert.Thumbprint -ne $Thumb) {throw 'certificate_unverified'}
    $imported=$true
    $runner=Join-Path $Source 'tools\qualify_browser_proxy_native.py'
    & $Python $runner --exe $Exe --cert $Pem --key $Key --disposable-windows-user | Out-File -FilePath $Receipt -Encoding utf8
    $code=$LASTEXITCODE
} catch {
    $code=1
} finally {
    if ($canRemoveCert -and (Test-Path "Cert:\CurrentUser\Root\$Thumb")) {
        try {Remove-Item -LiteralPath "Cert:\CurrentUser\Root\$Thumb" -Force -ErrorAction Stop} catch {$code=1}
    }
    foreach ($name in $rules) {
        try {Remove-NetFirewallRule -Name $name -ErrorAction Stop} catch {$code=1}
    }
    if ($imported -and (Test-Path "Cert:\CurrentUser\Root\$Thumb")) {$code=1}
}
exit $code
