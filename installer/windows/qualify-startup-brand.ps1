# Native first-frame branding; no product installation or user state.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Stub,
      [Parameter(Mandatory=$true)][ValidateSet('Agent','Center')][string]$Product)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
[System.Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
$assembly=[Reflection.Assembly]::LoadFrom([IO.Path]::GetFullPath($Stub))
$binding=[Reflection.BindingFlags]'Instance,NonPublic,Public'
$type=$assembly.GetType('IwxaSetup.SetupForm',$true)
$infoType=$assembly.GetType('IwxaSetup.BundleInfo',$true)
$apply=$type.GetMethod('ApplyVerifiedProductIdentity',$binding)
if($null -eq $apply){throw 'SETUP_VERIFIED_BRAND_METHOD_MISSING'}
function Assert-Color($image,[string]$expected){
    $bitmap=[Drawing.Bitmap]::new($image)
    try{
        $green=0;$red=0
        for($y=0;$y -lt $bitmap.Height;$y++){
            for($x=0;$x -lt $bitmap.Width;$x++){
                $p=$bitmap.GetPixel($x,$y)
                if($p.A -lt 200){continue}
                if($p.G -gt 185 -and $p.R -gt 100 -and $p.R -lt 220 -and $p.B -lt 150){$green++}
                if($p.R -gt 180 -and $p.G -lt 160 -and $p.B -lt 160){$red++}
            }
        }
        if(($expected -ceq 'Agent' -and ($green -lt 8 -or $red -ne 0)) -or
           ($expected -ceq 'Center' -and ($red -lt 8 -or $green -ne 0))){
            throw 'SETUP_FIRST_FRAME_WRONG_PRODUCT_COLOR'
        }
    }finally{$bitmap.Dispose()}
}
$form=[Activator]::CreateInstance($type,$true)
try{
    $brand=$type.GetField('unifiedBrand',$binding).GetValue($form)
    $title=$type.GetField('productName',$binding).GetValue($form)
    if($form.Visible -or $brand.AccessibleName -match 'Admin Center|Agent' -or
       $title.Text -match 'Admin Center|Agent' -or $form.Text -match 'Admin Center|Agent'){
        throw 'SETUP_FIRST_FRAME_UNVERIFIED_PRODUCT_TEXT'
    }
    Assert-Color $brand.Image $Product
    $before=$brand.Image
    $info=[Activator]::CreateInstance($infoType,$true)
    $name=if($Product -ceq 'Agent'){'IWXA Personal Agent'}else{'IWXA Admin Center'}
    $id=if($Product -ceq 'Agent'){'iwxa.personal-agent'}else{'iwxa.admin-center'}
    $infoType.GetField('Id',$binding).SetValue($info,$id)
    $infoType.GetField('Name',$binding).SetValue($info,$name)
    $null=$apply.Invoke($form,[object[]]@($info))
    if($title.Text -cne $name -or $title.AccessibleName -cne $name -or
       !$brand.AccessibleName.Contains($name) -or !$form.Text.StartsWith($name)){
        throw 'SETUP_VERIFIED_PRODUCT_IDENTITY_NOT_RENDERED'
    }
    Assert-Color $brand.Image $Product
    $verified=$brand.Image
    $null=$apply.Invoke($form,[object[]]@($info))
    if(![Object]::ReferenceEquals($brand.Image,$verified)){
        throw 'SETUP_VERIFIED_BRAND_UNNECESSARY_REPLACEMENT'
    }
    Write-Host ('SETUP_STARTUP_BRAND_'+$Product.ToUpperInvariant()+'_PASS')
}finally{$form.Dispose()}
