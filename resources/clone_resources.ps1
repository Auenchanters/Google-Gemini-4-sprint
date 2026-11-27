# Shallow-clone the reference libraries listed in ground-truth/docs/RESOURCES.md into resources/vendor/.
# They are NOT used by the web build; this is for reading the source or a later 3D version.
# Usage: ./resources/clone_resources.ps1 [-IncludeHeavy]
param([switch]$IncludeHeavy)

$repos = @(
    "jrouwe/JoltPhysics",
    "godot-jolt/godot-jolt",
    "TokisanGames/Terrain3D",
    "effekseer/Effekseer",
    "effekseer/EffekseerForGodot4",
    "effekseer/EffekseerForWebGL",
    "Zylann/godot_voxel",
    "recastnavigation/recastnavigation",
    "guillaumeblanc/ozz-animation",
    "zeux/meshoptimizer",
    "Auburn/FastNoise2"
)
$heavy = @("RodZill4/material-maker", "ConfettiFX/The-Forge")  # 0.8 GB and 2.4 GB
if ($IncludeHeavy) { $repos += $heavy }

$vendor = Join-Path $PSScriptRoot "vendor"
New-Item -ItemType Directory -Force $vendor | Out-Null
foreach ($repo in $repos) {
    $dest = Join-Path $vendor ($repo.Split("/")[1])
    if (Test-Path $dest) { Write-Host "skip  $repo (already cloned)"; continue }
    Write-Host "clone $repo"
    git clone --depth 1 "https://github.com/$repo.git" $dest
}
