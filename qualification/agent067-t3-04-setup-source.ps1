param([Parameter(Mandatory=$true)][string]$AgentRoot,[Parameter(Mandatory=$true)][string]$Archive,[Parameter(Mandatory=$true)][string]$Scratch)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$tokens=$null;$errors=$null
$builder=Join-Path $AgentRoot 'tools\build_setup_core_windows_candidate.ps1'
$ast=[System.Management.Automation.Language.Parser]::ParseFile($builder,[ref]$tokens,[ref]$errors)
if(@($errors).Count -ne 0){throw 'T3_SETUP_POWERSHELL_PARSE_FAILED'}
foreach($name in @('Get-IwxaFileSha256','Get-IwxaStableT3KernelArchive')){
    $matches=@($ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name},$true))
    if($matches.Count -ne 1){throw 'T3_SETUP_EXACT_FUNCTION_MISSING'}
    . ([scriptblock]::Create($matches[0].Extent.Text))
}
$lock=Get-Content -LiteralPath (Join-Path $AgentRoot 'config\public-module-sources.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$entry=@($lock.modules|Where-Object {$_.id -ceq 't3'})
if($entry.Count -ne 1 -or $entry[0].revision -cne 'b214ed6b7d3fc21479b6513d0598bb1e72e9f8ab'){throw 'T3_SETUP_EXACT_PIN_REQUIRED'}
New-Item -ItemType Directory -Path $Scratch -ErrorAction Stop|Out-Null
$input=$entry[0].platformRelease
$kernel=Get-IwxaStableT3KernelArchive $input $Archive $Scratch
if((Get-IwxaFileSha256 $kernel) -cne $input.kernelArchiveSha256){throw 'T3_SETUP_KERNEL_CHANGED'}
$bad=Join-Path $Scratch 'invalid-platform.zip'
[IO.File]::WriteAllText($bad,'wrong input')
$badScratch=Join-Path $Scratch 'rejected'
New-Item -ItemType Directory -Path $badScratch|Out-Null
$rejected=$false
try{[void](Get-IwxaStableT3KernelArchive $input $bad $badScratch)}
catch{if($_.Exception.Message -cne 'original_t3_04_platform_archive_hash_changed'){throw};$rejected=$true}
if(!$rejected -or @(Get-ChildItem -LiteralPath $badScratch -Force).Count -ne 0){throw 'T3_SETUP_INVALID_ARCHIVE_ACCEPTED'}
$dest=Join-Path $Scratch 'qualified-kernel'
New-Item -ItemType Directory -Path $dest|Out-Null
[IO.Compression.ZipFile]::ExtractToDirectory($kernel,$dest)
Write-Output 'EXACT_WINDOWS_SETUP_RELEASE_EXTRACTION_PASS'
Write-Output 'CHANGED_PLATFORM_ARCHIVE_REJECTED_PASS'
