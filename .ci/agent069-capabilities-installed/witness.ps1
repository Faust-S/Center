[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$ProgramRoot,[Parameter(Mandatory=$true)][string]$DataRoot,[Parameter(Mandatory=$true)][string]$SandboxRoot,[Parameter(Mandatory=$true)][string]$ResultPath)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
if($env:GITHUB_ACTIONS -cne 'true' -or $env:GITHUB_REPOSITORY -cne 'Faust-S/Center' -or $env:RUNNER_ENVIRONMENT -cne 'github-hosted'){throw 'CAPABILITIES_DISPOSABLE_RUNNER_REQUIRED'}
if([IO.Path]::GetFullPath($DataRoot) -ine (Join-Path ([IO.Path]::GetFullPath($SandboxRoot)) 'data')){throw 'CAPABILITIES_DATA_SCOPE'}
$python=$env:IWXA_CAPABILITIES_QA_PYTHON
if(!(Test-Path -LiteralPath $python -PathType Leaf)){throw 'CAPABILITIES_QA_PYTHON_MISSING'}
& $python -B (Join-Path $PSScriptRoot 'witness.py') --program-root $ProgramRoot --sandbox-root $SandboxRoot --result-path $ResultPath
if($LASTEXITCODE -ne 0){throw 'CAPABILITIES_NATIVE_WITNESS_FAILED'}
