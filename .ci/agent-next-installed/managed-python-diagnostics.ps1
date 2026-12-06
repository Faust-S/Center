[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Bootstrap,
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$ManifestPath,
    [Parameter(Mandatory=$true)][string]$CacheRoot,
    [Parameter(Mandatory=$true)][string]$RuntimeWheelManifest
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$tokens=$null
$errors=$null
$null=[System.Management.Automation.Language.Parser]::ParseFile($Bootstrap,[ref]$tokens,[ref]$errors)
[Console]::WriteLine('MANAGED_PYTHON_NATIVE_PARSE_ERRORS='+@($errors).Count)
if(@($errors).Count -gt 0){
    foreach($err in $errors){
        [Console]::WriteLine('MANAGED_PYTHON_NATIVE_PARSE_LINE='+$err.Extent.StartLineNumber)
        if([string]$err.ErrorId -cmatch '^[A-Za-z]{1,70}$'){
            [Console]::WriteLine('MANAGED_PYTHON_NATIVE_PARSE_KIND='+$err.ErrorId)
        }
    }
    exit 21
}
[Console]::WriteLine('MANAGED_PYTHON_NATIVE_PHASE=START')
try{
    & $Bootstrap -RuntimeRoot $RuntimeRoot -ManifestPath $ManifestPath -CacheRoot $CacheRoot -RuntimeWheelManifest $RuntimeWheelManifest
    $exitCode=$LASTEXITCODE
    [Console]::WriteLine('MANAGED_PYTHON_NATIVE_PHASE=RETURNED')
    if($null -eq $exitCode){$exitCode=0}
    exit $exitCode
}catch{
    $err=$_
    [Console]::WriteLine('MANAGED_PYTHON_NATIVE_PHASE=CAUGHT')
    $scope='OTHER'
    if($err.InvocationInfo.ScriptName -eq $Bootstrap){$scope='BOOTSTRAP'}
    elseif($err.InvocationInfo.ScriptName -eq $PSCommandPath){$scope='WRAPPER'}
    [Console]::WriteLine('MANAGED_PYTHON_NATIVE_SCOPE='+$scope)
    [Console]::WriteLine('MANAGED_PYTHON_NATIVE_LINE='+[int]$err.InvocationInfo.ScriptLineNumber)
    [Console]::WriteLine('MANAGED_PYTHON_NATIVE_CATEGORY='+[string]$err.CategoryInfo.Category)
    $type=$err.Exception.GetType().Name
    if($type -cmatch '^[A-Za-z]{1,100}$'){[Console]::WriteLine('MANAGED_PYTHON_NATIVE_TYPE='+$type)}
    $exception=$err.Exception
    for($depth=0; $null -ne $exception -and $depth -lt 6; $depth++){
        $name=$exception.GetType().Name
        if($name -cmatch '^[A-Za-z]{1,100}$'){[Console]::WriteLine('MANAGED_PYTHON_INNER_TYPE='+$name)}
        $exception=$exception.InnerException
    }
    $allowed=@('windows_python_release_manifest_missing','windows_python_release_manifest_invalid','windows_python_release_manifest_schema_invalid','windows_python_release_manifest_authority_invalid','windows_runtime_wheel_manifest_missing','windows_runtime_wheel_manifest_invalid','windows_runtime_wheel_platform_or_python_mismatch','windows_runtime_requirements_missing','windows_runtime_requirement_not_pinned','windows_runtime_requirement_duplicate','windows_runtime_wheel_requirements_mismatch','windows_runtime_wheel_identity_invalid','windows_runtime_wheel_url_identity_invalid','windows_runtime_wheel_byte_limit_invalid','windows_runtime_wheel_fetch_failed','windows_release_pinned_download_failed','windows_release_pinned_file_oversize','windows_python_release_digest_mismatch','windows_python_release_post_provision_verification_failed','CommandNotFoundException','CouldNotAutoloadMatchingModule','NativeCommandError','Expand-Archive','Invoke-WebRequest')
    $msg=[string]$err.Exception.Message
    foreach($marker in $allowed){
        if($msg.Contains($marker) -or ([string]$err.FullyQualifiedErrorId).Contains($marker)){
            [Console]::WriteLine('MANAGED_PYTHON_KNOWN_REASON='+$marker)
        }
    }
    foreach($name in @('attrs','jsonschema','jsonschema-specifications','pillow','pypdf','pypdfium2','referencing','rpds-py')){
        foreach($prefix in @('windows_runtime_wheel_fetch_failed','windows_runtime_wheel_identity_invalid','windows_runtime_wheel_url_identity_invalid')){
            if($msg.Contains($prefix+':'+$name)){[Console]::WriteLine('MANAGED_PYTHON_KNOWN_REASON='+$prefix+':'+$name)}
        }
    }
    exit 22
}
