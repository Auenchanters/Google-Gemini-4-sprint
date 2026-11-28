<#
.SYNOPSIS
    Mixes recorded ElevenLabs voiceover clips (vo_01..vo_15) into the Ground Truth demo film.
.DESCRIPTION
    Reads vo_01.mp3..vo_15.mp3 (or .wav/.m4a) from pitch/demo/vo/, places each clip at its exact
    cue timestamp from VO_SCRIPT.md, smoothly ducks the music/SFX bed underneath speech, and
    masters the final mix to -14 LUFS / -1.0 dBTP into pitch/demo/ground-truth-demo-final.mp4.
.EXAMPLE
    powershell -File pitch/demo/add_voice.ps1
#>
[CmdletBinding()]
param(
    [string]$VideoIn = "",
    [string]$VoDir = "",
    [string]$VideoOut = "",
    [double]$BedDuckDb = -5.5,
    [double]$VoGainDb = 1.5
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $VideoIn)  { $VideoIn  = Join-Path $ScriptDir "ground-truth-demo.mp4" }
if (-not $VoDir)    { $VoDir    = Join-Path $ScriptDir "vo" }
if (-not $VideoOut) { $VideoOut = Join-Path $ScriptDir "ground-truth-demo-final.mp4" }

# Locate ffmpeg
$Ffmpeg = $null
$cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
if ($cmd) {
    $Ffmpeg = $cmd.Source
} elseif (Test-Path "C:\ffmpeg\bin\ffmpeg.exe") {
    $Ffmpeg = "C:\ffmpeg\bin\ffmpeg.exe"
} else {
    throw "ffmpeg not found on PATH or at C:\ffmpeg\bin\ffmpeg.exe"
}

if (-not (Test-Path $VideoIn)) {
    throw "Base demo video not found: $VideoIn"
}
if (-not (Test-Path $VoDir)) {
    throw "Voiceover folder not found: $VoDir. Place vo_01.mp3..vo_15.mp3 there first."
}

# Exact cue table synchronized with studio/projects/ground_truth/timeline.py (30 fps)
$Cues = @(
    @{ Id = "vo_01"; StartMs = 500;    EndMs = 5667 },
    @{ Id = "vo_02"; StartMs = 6500;   EndMs = 11500 },
    @{ Id = "vo_03"; StartMs = 12500;  EndMs = 17500 },
    @{ Id = "vo_04"; StartMs = 19500;  EndMs = 23000 },
    @{ Id = "vo_05"; StartMs = 25000;  EndMs = 31500 },
    @{ Id = "vo_06"; StartMs = 33000;  EndMs = 39500 },
    @{ Id = "vo_07"; StartMs = 41000;  EndMs = 47500 },
    @{ Id = "vo_08"; StartMs = 49000;  EndMs = 55500 },
    @{ Id = "vo_09"; StartMs = 60500;  EndMs = 66500 },
    @{ Id = "vo_10"; StartMs = 69000;  EndMs = 75500 },
    @{ Id = "vo_11"; StartMs = 77500;  EndMs = 84000 },
    @{ Id = "vo_12"; StartMs = 89500;  EndMs = 97500 },
    @{ Id = "vo_13"; StartMs = 105000; EndMs = 112500 },
    @{ Id = "vo_14"; StartMs = 113500; EndMs = 121500 },
    @{ Id = "vo_15"; StartMs = 124500; EndMs = 131000 }
)

$Found = @()
$Missing = @()
foreach ($c in $Cues) {
    $hit = $null
    foreach ($ext in @(".mp3", ".wav", ".m4a", ".flac", ".ogg")) {
        $cand = Join-Path $VoDir ($c.Id + $ext)
        if (Test-Path $cand) {
            $hit = $cand
            break
        }
    }
    if ($hit) {
        $Found += @{ Id = $c.Id; Path = $hit; StartMs = $c.StartMs; EndMs = $c.EndMs }
    } else {
        $Missing += $c.Id
    }
}

if ($Found.Count -eq 0) {
    throw "No voiceover clips (vo_01..vo_15) found in $VoDir"
}
if ($Missing.Count -gt 0) {
    Write-Warning ("Missing VO clips (skipping those cues): " + ($Missing -join ", "))
}
Write-Host ("Mixing {0} voiceover clip(s) into {1} -> {2}" -f $Found.Count, $VideoIn, $VideoOut)

# Build ffmpeg filter_complex:
# - Input 0: base video + pre-ducked music/SFX bed
# - Inputs 1..K: each VO clip resampled to 48 kHz stereo, lightly cleaned (HPF 75Hz + gentle compression), delayed to StartMs
# - Voice bus summed -> split into [vo_mix] and [vo_sc]
# - Bed additionally ducked smoothly via sidechaincompress + timed envelope when VO is active
# - Mixed and mastered to EBU R128 -14.0 LUFS / -1.0 dBTP
$InputArgs = @("-y", "-i", $VideoIn)
$FilterParts = @()
$VoLabels = @()
$DuckExprs = @()

$idx = 1
foreach ($item in $Found) {
    $InputArgs += @("-i", $item.Path)
    $lbl = "v$idx"
    $delay = [int]$item.StartMs
    $FilterParts += "[${idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=75,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=140,volume=${VoGainDb}dB,adelay=${delay}|${delay}[$lbl]"
    $VoLabels += "[$lbl]"
    $t0 = [math]::Round(($item.StartMs - 140) / 1000.0, 3)
    if ($t0 -lt 0) { $t0 = 0 }
    $t1 = [math]::Round(($item.EndMs + 180) / 1000.0, 3)
    $DuckExprs += "between(t,$t0,$t1)"
    $idx++
}

$voCount = $VoLabels.Count
if ($voCount -eq 1) {
    $FilterParts += ($VoLabels[0] + "asplit=2[vo_mix][vo_sc]")
} else {
    $FilterParts += (($VoLabels -join "") + "amix=inputs=${voCount}:duration=longest:normalize=0,asplit=2[vo_mix][vo_sc]")
}

$duckLin = [math]::Round([math]::Pow(10.0, $BedDuckDb / 20.0), 4)
$duckCond = ($DuckExprs -join "+")
$FilterParts += "[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume='if(gt(${duckCond},0),${duckLin},1.0)':eval=frame[bed_env]"
$FilterParts += "[bed_env][vo_sc]sidechaincompress=threshold=0.025:ratio=3.5:attack=25:release=280:makeup=1[bed_duck]"
$FilterParts += "[bed_duck][vo_mix]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14.0:TP=-1.8:LRA=11:print_format=summary,alimiter=limit=-1.5dB:attack=1:release=35:level=false[aout]"

$FilterGraph = $FilterParts -join ";"

$TmpGraph = Join-Path ([System.IO.Path]::GetTempPath()) ("gt_add_voice_" + [guid]::NewGuid().ToString("N") + ".txt")
[System.IO.File]::WriteAllText($TmpGraph, $FilterGraph, (New-Object System.Text.UTF8Encoding($false)))

try {
    $FfmpegArgs = @("-hide_banner", "-loglevel", "warning")
    $FfmpegArgs += $InputArgs
    $FfmpegArgs += @(
        "-/filter_complex", $TmpGraph,
        "-map", "0:v:0",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-movflags", "+faststart",
        $VideoOut
    )
    & $Ffmpeg @FfmpegArgs
    if ($LASTEXITCODE -ne 0) {
        throw "ffmpeg failed with exit code $LASTEXITCODE"
    }
    Write-Host "Created: $VideoOut"
} finally {
    Remove-Item -Force $TmpGraph -ErrorAction SilentlyContinue
}
