[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Stub)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'RUN_ONLY_IN_DISPOSABLE_CI' }
$assembly=[Reflection.Assembly]::LoadFrom([IO.Path]::GetFullPath($Stub))
$engine=$assembly.GetType('IwxaSetup.SetupInstallation',$true)
$bundle=$assembly.GetType('IwxaSetup.BundleInfo',$true)
$flags=[Reflection.BindingFlags]'Static,Public,NonPublic'
$instanceFlags=[Reflection.BindingFlags]'Instance,Public,NonPublic'
function SetField($value,[string]$name,$fieldValue) {
    $value=$value.PSObject.BaseObject
    $field=$value.GetType().GetField($name,$instanceFlags)
    if ($field.FieldType -eq [string]) {
        $field.SetValue($value,[string]$fieldValue)
    } else {
        $field.SetValue($value,$fieldValue.PSObject.BaseObject)
    }
}
function Field($value,[string]$name) {
    $value=$value.PSObject.BaseObject
    return $value.GetType().GetField($name,$instanceFlags).GetValue($value)
}
function InvokeEngine([string]$method,[object[]]$arguments) {
    $target=$engine.GetMethod($method,$flags)
    $parameters=$target.GetParameters()
    $raw=New-Object 'object[]' $arguments.Length
    for ($i=0;$i -lt $arguments.Length;$i++) {
        if ($parameters[$i].ParameterType -eq [string]) {
            $raw[$i]=[string]$arguments[$i]
        } else {
            $raw[$i]=$arguments[$i].PSObject.BaseObject
        }
    }
    return $target.Invoke($null,$raw)
}
function AssertEqual($actual,$expected,[string]$code) {
    if ($actual -cne $expected) { throw $code }
}
$agent=[Activator]::CreateInstance($bundle,$true)
SetField $agent 'Id' 'iwxa.personal-agent'
SetField $agent 'InstallDir' 'IWXA Personal'
SetField $agent 'DataNamespace' 'ru.iwxa.personal'
$other=[Activator]::CreateInstance($bundle,$true)
SetField $other 'Id' 'iwxa.fixture.other'
SetField $other 'InstallDir' 'Other fixture'
SetField $other 'DataNamespace' 'ru.iwxa.fixture.other'
$base=Join-Path $env:LOCALAPPDATA ('iwxa-defaults-fixture-'+[Guid]::NewGuid().ToString('N'))
$key='HKCU:\Software\IWXA\SetupCore\Products\iwxa.personal-agent'
if (Test-Path -LiteralPath $key) { throw 'EXISTING_AGENT_REGISTRATION' }
$createdKey=$false
try {
    $locations=InvokeEngine 'AgentLocationsAt' @($base)
    AssertEqual (Field $locations 'ProgramRoot') (Join-Path $base 'Agent') 'PROGRAM'
    foreach ($item in @(@('DataRoot','Data'),@('SoftwareRoot','Software'),@('ModelsRoot','Models'),@('CacheRoot','Cache'))) {
        AssertEqual (Field $locations $item[0]) (Join-Path (Join-Path $base 'Personal data Agent') $item[1]) $item[0]
    }
    if (Test-Path -LiteralPath $base) { throw 'PREVIEW_CREATED_FILES' }
    Write-Host 'LAYOUT_READ_ONLY=PASS'
    $null=InvokeEngine 'PrepareAgentPersonalStorage' @($agent,$locations)
    $personal=Join-Path $base 'Personal data Agent'
    if (!(Test-Path -LiteralPath $personal -PathType Container)) { throw 'PERSONAL_CONTAINER_MISSING' }
    $acl=Get-Acl -LiteralPath $personal
    if (!$acl.AreAccessRulesProtected) { throw 'PERSONAL_CONTAINER_INHERITS' }
    $me=[Security.Principal.WindowsIdentity]::GetCurrent().User
    AssertEqual ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value) $me.Value 'PERSONAL_OWNER'
    $before=$acl.Sddl
    $file=Join-Path $personal 'user.txt'
    Set-Content -LiteralPath $file -Value 'owner data'
    $null=InvokeEngine 'PrepareAgentPersonalStorage' @($agent,$locations)
    AssertEqual (Get-Acl -LiteralPath $personal).Sddl $before 'EXISTING_ACL_CHANGED'
    AssertEqual (Get-Content -LiteralPath $file -Raw).Trim() 'owner data' 'EXISTING_DATA_CHANGED'
    Write-Host 'NEW_PERSONAL_CONTAINER_AND_EXISTING_DATA=PASS'
    $custom=InvokeEngine 'AgentLocationsAt' @((Join-Path $base 'custom'))
    SetField $custom 'ModelsRoot' (Join-Path $base 'custom-models')
    $null=InvokeEngine 'PrepareAgentPersonalStorage' @($agent,$custom)
    if (!(Test-Path -LiteralPath (Join-Path $base 'custom\Personal data Agent'))) { throw 'CUSTOM_PERSONAL_CONTAINER_MISSING' }
    if (Test-Path -LiteralPath (Join-Path $base 'custom-models')) { throw 'CUSTOM_MODELS_CREATED' }
    $otherDefaults=InvokeEngine 'DefaultLocations' @($other)
    AssertEqual (Field $otherDefaults 'ProgramRoot') (Join-Path (Join-Path $env:LOCALAPPDATA 'Programs') 'Other fixture') 'OTHER_PROGRAM'
    AssertEqual (Field $otherDefaults 'DataRoot') (Join-Path $env:LOCALAPPDATA 'ru.iwxa.fixture.other') 'OTHER_DATA'
    Write-Host 'OTHER_PRODUCTS_AND_CUSTOM_LAYOUT=PASS'
    $fresh=InvokeEngine 'DefaultLocations' @($agent)
    $freshProgram=Field $fresh 'ProgramRoot'
    $legacy=Join-Path (Join-Path $env:LOCALAPPDATA 'Programs') 'IWXA Personal'
    $legacyData=Join-Path $env:LOCALAPPDATA 'ru.iwxa.personal'
    if (!(Test-Path -LiteralPath $legacy) -and !(Test-Path -LiteralPath ($legacy+'.iwxa-previous')) -and !(Test-Path -LiteralPath $legacyData)) {
        AssertEqual ([IO.Path]::GetFileName($freshProgram)) 'Agent' 'FIRST_INSTALL_PROGRAM'
        AssertEqual (Field $fresh 'DataRoot') (Join-Path (Join-Path ([IO.Path]::GetDirectoryName($freshProgram)) 'Personal data Agent') 'Data') 'FIRST_INSTALL_DATA'
    } else { throw 'RUNNER_NOT_CLEAN' }
    Write-Host 'FIRST_INSTALL_DEFAULTS=PASS'
    $null=New-Item -Path $key -Force
    $createdKey=$true
    $registered=Join-Path $base 'old application'
    $null=New-ItemProperty -Path $key -Name InstallLocation -Value $registered -PropertyType String
    $old=InvokeEngine 'InstalledLocations' @($agent)
    AssertEqual (Field $old 'ProgramRoot') $registered 'LEGACY_PROGRAM'
    AssertEqual (Field $old 'DataRoot') $legacyData 'LEGACY_DATA'
    AssertEqual (Field $old 'SoftwareRoot') (Join-Path (Join-Path $env:LOCALAPPDATA 'IWXA') 'Software') 'LEGACY_SOFTWARE'
    foreach ($item in @(@('DataLocation','DataRoot'),@('SoftwareLocation','SoftwareRoot'),@('ModelsLocation','ModelsRoot'),@('CacheLocation','CacheRoot'))) {
        $chosen=Join-Path $base $item[0]
        $null=New-ItemProperty -Path $key -Name $item[0] -Value $chosen -PropertyType String
    }
    $actual=InvokeEngine 'InstalledLocations' @($agent)
    AssertEqual (Field $actual 'ProgramRoot') $registered 'REGISTERED_PROGRAM'
    foreach ($item in @(@('DataLocation','DataRoot'),@('SoftwareLocation','SoftwareRoot'),@('ModelsLocation','ModelsRoot'),@('CacheLocation','CacheRoot'))) {
        AssertEqual (Field $actual $item[1]) (Join-Path $base $item[0]) 'REGISTERED_ROOT'
    }
    Write-Host 'REGISTERED_LEGACY_AND_CUSTOM_PATHS=PASS'
    Write-Host 'SETUP_CORE_AGENT_DEFAULT_LOCATIONS=PASS'
} finally {
    if ($createdKey) { Remove-Item -LiteralPath $key -Recurse -Force }
    if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Recurse -Force }
}
