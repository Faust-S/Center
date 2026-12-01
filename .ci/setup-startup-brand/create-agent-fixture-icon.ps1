# Generate only a synthetic green test ICO from the original Setup mark.
param([Parameter(Mandatory=$true)][string]$Stub,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class SetupBrandFixtureNative {
    [DllImport("user32.dll")] public static extern bool DestroyIcon(IntPtr handle);
}
'@
$assembly=[Reflection.Assembly]::LoadFrom([IO.Path]::GetFullPath($Stub))
$type=$assembly.GetType('IwxaSetup.SetupForm',$true)
$method=$type.GetMethod('BrandMark',[Reflection.BindingFlags]'Static,NonPublic')
$bitmap=$method.Invoke($null,[object[]]@([Drawing.Color]::FromArgb(182,242,75)))
$handle=[IntPtr]::Zero
try{
    $handle=$bitmap.GetHicon()
    $ico=[Drawing.Icon]::FromHandle($handle)
    try{
        $stream=[IO.File]::Open($Output,[IO.FileMode]::CreateNew)
        try{$ico.Save($stream)}finally{$stream.Dispose()}
    }finally{$ico.Dispose()}
}finally{
    if($handle -ne [IntPtr]::Zero){[void][SetupBrandFixtureNative]::DestroyIcon($handle)}
    $bitmap.Dispose()
}
