param(
    [string]$Version = "v0.2.0"
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot  = Resolve-Path (Join-Path $scriptDir "..\..")
$distDir   = Join-Path $repoRoot "desktop\dist"
$stageDir  = Join-Path $distDir "Luuke42-Play-$Version-Windows-x64"
$zipPath   = Join-Path $distDir "Luuke42-Play-$Version-Windows-x64.zip"
$cscPath   = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"

if (-not (Test-Path $cscPath)) {
    throw "Windows C# compiler not found at $cscPath"
}

New-Item -ItemType Directory -Force -Path $distDir | Out-Null
if (Test-Path $stageDir) { Remove-Item -Recurse -Force $stageDir }
if (Test-Path $zipPath)  { Remove-Item -Force $zipPath }
New-Item -ItemType Directory -Force -Path $stageDir | Out-Null

$exeOut = Join-Path $stageDir "Luuke42Play.exe"
Write-Host "Compiling native Windows launcher: $exeOut"
& $cscPath /nologo /target:winexe /optimize+ /platform:anycpu `
    /r:System.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll `
    "/out:$exeOut" (Join-Path $scriptDir "Program.cs")
if ($LASTEXITCODE -ne 0) {
    throw "csc.exe compilation failed with exit code $LASTEXITCODE"
}

# Copy play/ and version.json
Copy-Item -Recurse -Force (Join-Path $repoRoot "play") (Join-Path $stageDir "play")
Copy-Item -Force (Join-Path $repoRoot "version.json") (Join-Path $stageDir "version.json")
Copy-Item -Force (Join-Path $scriptDir "README.md") (Join-Path $stageDir "README.md")

function Copy-RelFile([string]$relPath) {
    $src = Join-Path $repoRoot $relPath
    if (-not (Test-Path $src)) {
        Write-Warning "Skipping missing asset: $relPath"
        return
    }
    $dst = Join-Path $stageDir $relPath
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
    Copy-Item -Force $src $dst
}

function Copy-RelDirFiltered([string]$relDir, [string[]]$patterns) {
    $srcDir = Join-Path $repoRoot $relDir
    if (-not (Test-Path $srcDir)) { return }
    $dstDir = Join-Path $stageDir $relDir
    New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
    Get-ChildItem -Path $srcDir -File | Where-Object {
        $name = $_.Name
        if ($name -match '_orig_backup') { return $false }
        foreach ($pat in $patterns) {
            if ($name -like $pat) { return $true }
        }
        return $false
    } | ForEach-Object {
        Copy-Item -Force $_.FullName (Join-Path $dstDir $_.Name)
    }
}

# 1) Real high-poly BMX parts used in play/src/bmxBike.js
@(
    "mods/stolen-etrain-frame/output/stolen_etrain_frame.glb",
    "mods/stolen-etrain-frame/output/stolen_etrain_frame_v2.glb",
    "mods/khe-mac2-tires/output/khe_mac2_tire.glb",
    "mods/khe-mac2-tires/output/khe_mac2_albedo_tanwall.png",
    "mods/khe-mac2-tires/output/khe_mac2_albedo_blackwall.png",
    "mods/khe-mac2-tires/output/khe_mac2_ao.png",
    "mods/khe-mac2-tires/output/khe_mac2_normal.png",
    "mods/odyssey-aitken-seat/output/odyssey_aitken_pivotal_seat.glb",
    "mods/odyssey-aitken-seat/output/aitken_albedo_black.png",
    "mods/odyssey-aitken-seat/output/aitken_albedo_brown.png",
    "mods/odyssey-aitken-seat/output/aitken_normal.png"
) | ForEach-Object { Copy-RelFile $_ }

# 2) All 6 Skateparks (GLB + grind splines + 1024px PBR textures + foliage)
$parks = @(
    @{ dir = "bockenem-skatepark";   glb = "bockenem_skatepark.glb" },
    @{ dir = "silberhoehe-skatepark"; glb = "silberhoehe_skatepark.glb" },
    @{ dir = "ochtersum-skatepark";  glb = "ochtersum_skatepark.glb" },
    @{ dir = "troyes-bowl-2014";     glb = "troyes_bowl_2014.glb" },
    @{ dir = "harzroll-bmx-halle";   glb = "harzroll_bmx_halle.glb" },
    @{ dir = "garden-miniramp";      glb = "garden_miniramp.glb" }
)

foreach ($p in $parks) {
    $outRel = "mods/$($p.dir)/output"
    Copy-RelFile "$outRel/$($p.glb)"
    Copy-RelFile "$outRel/grind_splines.json"
    Copy-RelDirFiltered "$outRel/textures" @("*_albedo.png", "*_normal.png")
}

Copy-RelFile "mods/garden-miniramp/output/foliage_placements.json"
Copy-RelDirFiltered "mods/bockenem-skatepark/output/foliage" @("*.obj", "*_albedo.png")

Write-Host "Packaging portable Windows x64 archive: $zipPath"
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($stageDir, $zipPath, [System.IO.Compression.CompressionLevel]::Optimal, $true)

$zipSizeMb = (Get-Item $zipPath).Length / 1MB
Write-Host ("DONE! Built {0} ({1:N2} MB)" -f $zipPath, $zipSizeMb)
