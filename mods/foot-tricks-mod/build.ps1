[CmdletBinding()]
param(
    [string]$GameBaseDir = 'C:\Program Files (x86)\Steam\steamapps\common\BMX Streets',
    [string]$UnityDotnet = 'C:\Program Files\Unity 2022.3.62f2\Editor\Data\NetCoreRuntime\dotnet.exe',
    [string]$RoslynCsc = 'C:\Program Files\Unity 2022.3.62f2\Editor\Data\DotNetSdkRoslyn\csc.dll',
    [switch]$Install
)

$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$srcDir = Join-Path $scriptDir 'src'
$outDir = Join-Path $scriptDir 'output'
$outDll = Join-Path $outDir 'LuukeFootTricksMod.dll'

if (-not (Test-Path -LiteralPath $UnityDotnet)) {
    throw "Unity dotnet runtime not found: $UnityDotnet"
}
if (-not (Test-Path -LiteralPath $RoslynCsc)) {
    throw "Unity Roslyn csc.dll not found: $RoslynCsc"
}

$mlNetDir = Join-Path $GameBaseDir 'MelonLoader\net6'
if (-not (Test-Path -LiteralPath (Join-Path $mlNetDir 'MelonLoader.dll'))) {
    $mlNetDir = Join-Path $GameBaseDir 'MelonLoader\net6.0'
}
if (-not (Test-Path -LiteralPath (Join-Path $mlNetDir 'MelonLoader.dll'))) {
    throw "MelonLoader.dll not found under $GameBaseDir\MelonLoader\net6(.0)"
}

$il2cppDir = Join-Path $GameBaseDir 'MelonLoader\Il2CppAssemblies'
if (-not (Test-Path -LiteralPath (Join-Path $il2cppDir 'Assembly-CSharp.dll'))) {
    throw "Il2CppAssemblies\Assembly-CSharp.dll not found under $il2cppDir"
}

# Locate .NET 6.0 BCL reference assemblies (portable MelonLoader runtime first, then system dotnet)
$bclDir = $null
$portableShared = Join-Path $GameBaseDir 'MelonLoader\Dependencies\dotnet\shared\Microsoft.NETCore.App'
if (Test-Path -LiteralPath $portableShared) {
    $verDir = Get-ChildItem -LiteralPath $portableShared -Directory | Sort-Object Name -Descending | Select-Object -First 1
    if ($verDir) { $bclDir = $verDir.FullName }
}
if (-not $bclDir) {
    $sysShared = 'C:\Program Files\dotnet\shared\Microsoft.NETCore.App'
    if (Test-Path -LiteralPath $sysShared) {
        $verDir = Get-ChildItem -LiteralPath $sysShared -Directory | Where-Object { $_.Name -like '6.*' } | Sort-Object Name -Descending | Select-Object -First 1
        if (-not $verDir) {
            $verDir = Get-ChildItem -LiteralPath $sysShared -Directory | Sort-Object Name -Descending | Select-Object -First 1
        }
        if ($verDir) { $bclDir = $verDir.FullName }
    }
}
if (-not $bclDir) {
    throw "Could not locate Microsoft.NETCore.App runtime assemblies."
}

New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$bclRefs = @(
    'System.Private.CoreLib.dll',
    'System.Runtime.dll',
    'System.Collections.dll',
    'System.Linq.dll',
    'netstandard.dll'
) | ForEach-Object { Join-Path $bclDir $_ }

$melonRefs = @(
    'MelonLoader.dll',
    '0Harmony.dll',
    'Il2CppInterop.Runtime.dll'
) | ForEach-Object { Join-Path $mlNetDir $_ }

# Strictly NO UnityEngine.IMGUIModule or UI overlay assemblies referenced
$gameRefs = @(
    'Assembly-CSharp.dll',
    'Il2CppMashBox.Core.Runtime.dll',
    'Il2CppMashBoxBridge.dll',
    'Il2CppFusion.Runtime.dll',
    'Il2Cppmscorlib.dll',
    'UnityEngine.dll',
    'UnityEngine.CoreModule.dll',
    'UnityEngine.PhysicsModule.dll',
    'UnityEngine.AnimationModule.dll',
    'Unity.InputSystem.dll'
) | ForEach-Object { Join-Path $il2cppDir $_ }

$allRefs = @()
$allRefs += $bclRefs
$allRefs += $melonRefs
$allRefs += $gameRefs

foreach ($r in $allRefs) {
    if (-not (Test-Path -LiteralPath $r)) {
        throw "Missing reference assembly: $r"
    }
}

$sources = Get-ChildItem -LiteralPath $srcDir -Filter '*.cs' | Sort-Object Name | ForEach-Object { $_.FullName }
if ($sources.Count -eq 0) {
    throw "No C# source files found under $srcDir"
}

$cscArgs = @(
    $RoslynCsc,
    '-nologo',
    '-target:library',
    '-optimize+',
    '-deterministic+',
    '-langversion:latest',
    '-warn:4',
    '-warnaserror+',
    "-out:$outDll"
)
foreach ($r in $allRefs) {
    $cscArgs += "-r:$r"
}
foreach ($s in $sources) {
    $cscArgs += $s
}

Write-Host "Compiling LuukeFootTricksMod.dll ($($sources.Count) source files, BCL=$bclDir)..."
$compilerOutput = & $UnityDotnet @cscArgs 2>&1
$exitCode = $LASTEXITCODE

if ($compilerOutput) {
    $compilerOutput | ForEach-Object { Write-Host $_ }
}
if ($exitCode -ne 0) {
    throw "Compilation failed with exit code $exitCode"
}

$dllInfo = Get-Item -LiteralPath $outDll
$sha = (Get-FileHash -LiteralPath $outDll -Algorithm SHA256).Hash
Write-Host "Build succeeded: 0 errors, 0 warnings -> $($dllInfo.FullName) ($($dllInfo.Length) bytes, SHA256=$sha)"

if ($Install) {
    $modsDir = Join-Path $GameBaseDir 'Mods'
    New-Item -ItemType Directory -Force -Path $modsDir | Out-Null

    $obsoleteDll = Join-Path $modsDir 'LuukeFootjamMod.dll'
    if (Test-Path -LiteralPath $obsoleteDll) {
        Remove-Item -LiteralPath $obsoleteDll -Force
        Write-Host "Removed obsolete DLL -> $obsoleteDll"
    }

    $destDll = Join-Path $modsDir 'LuukeFootTricksMod.dll'
    Copy-Item -LiteralPath $outDll -Destination $destDll -Force
    $destInfo = Get-Item -LiteralPath $destDll
    Write-Host "Installed -> $($destInfo.FullName) ($($destInfo.Length) bytes)"
}
