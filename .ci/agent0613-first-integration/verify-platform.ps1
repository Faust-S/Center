param([string]$Agent,[string]$Platform,[string]$Core,[string]$Stage)
$ErrorActionPreference='Stop'
$scriptPath=Join-Path $Agent 'tools/build_setup_core_windows_candidate.ps1'
$tokens=$null
$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($scriptPath,[ref]$tokens,[ref]$errors)
if($errors.Count -ne 0){throw 'PLATFORM_OWNER_PS_PARSE'}
$wanted=@('Get-IwxaFileSha256','Get-IwxaStableT3KernelArchive')
foreach($name in $wanted){
    $defs=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -ceq $name},$true))
    if($defs.Count -ne 1){throw 'PLATFORM_OWNER_FUNCTION_IDENTITY'}
    . ([scriptblock]::Create($defs[0].Extent.Text))
}
$pin=@((Get-Content -LiteralPath (Join-Path $Agent 'config/public-module-sources.json') -Raw -Encoding UTF8 | ConvertFrom-Json).modules | Where-Object {$_.id -ceq 't3'})
if($pin.Count -ne 1 -or
   $pin[0].revision -cne '7e8a0e76172fba63f8079390da5b52897be06116' -or
   $pin[0].nativeComposition.revision -cne '7e8a0e76172fba63f8079390da5b52897be06116' -or
   $pin[0].nativeComposition.repositoryGitTree -cne '7abcb779001742afdc370e6eb6f6c29c64c7df17' -or
   $pin[0].nativeComposition.sourcePackageGitTree -cne '7702fdb1a9bde17397bc10d2642c26c585510960' -or
   $pin[0].nativeComposition.sourceTree -cne '324571439433cfb7ffe20877dbec78c56eae1d15' -or
   $pin[0].nativeComposition.compositionReceiptBlob -cne '6900b4744f4a0bb7b3615e2bff701740195c9132' -or
   $pin[0].platformRelease.sourceCommit -cne '100dcb40bfb95fbdd495a6b91c92dbc379e6e035' -or
   $pin[0].platformRelease.repositoryGitTree -cne '6e6ab36a94bfe71fe4104573b7034e85127cc76d' -or
   $pin[0].platformRelease.version -cne '0.4.4'){throw 'PLATFORM_OWNER_PIN'}
Write-Host PLATFORM_OWNER_PIN=PASS
if(Test-Path -LiteralPath $Stage){throw 'PLATFORM_OWNER_STAGE_EXISTS'}
New-Item -ItemType Directory -Path $Stage | Out-Null
# Check actual refusal of a changed archive before staging any usable host.
$bad=Join-Path $Stage 'bad.zip'
Copy-Item -LiteralPath $Platform -Destination $bad
$stream=[IO.File]::Open($bad,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite)
try{$value=$stream.ReadByte();$stream.Position=0;$stream.WriteByte([byte]($value -bxor 1))}finally{$stream.Dispose()}
$reject=Join-Path $Stage 'rejected'
New-Item -ItemType Directory -Path $reject | Out-Null
$refused=$false
try{$null=Get-IwxaStableT3KernelArchive $pin[0].platformRelease $bad $reject $Core}
catch{if($_.Exception.Message -ceq 'original_t3_044_platform_archive_hash_changed'){$refused=$true}else{throw}}
if(!$refused -or @(Get-ChildItem -LiteralPath $reject -Force).Count -ne 0){throw 'PLATFORM_OWNER_BAD_ARCHIVE_NOT_REFUSED'}
Remove-Item -LiteralPath $bad,$reject -Force
$kernel=Get-IwxaStableT3KernelArchive $pin[0].platformRelease $Platform $Stage $Core
if((Get-IwxaFileSha256 $kernel) -cne $pin[0].platformRelease.kernelArchiveSha256){throw 'PLATFORM_OWNER_KERNEL_IDENTITY'}
$dist=Join-Path $Stage 't3-platform-dist'
if(@(Get-ChildItem -LiteralPath $dist -File -Recurse).Count -ne 61){throw 'PLATFORM_OWNER_DIST_COUNT'}
$kernelRoot=Join-Path $Stage 'kernel'
New-Item -ItemType Directory -Path $kernelRoot | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory($kernel,$kernelRoot)
Write-Host PLATFORM_OWNER_IMPORT=PASS
Write-Host PLATFORM_OWNER_TAMPER_REFUSAL=PASS
