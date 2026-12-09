# Music arc v3 (docs/trailer/SCENARIUSZ.md, approved 2026-12-09): four tracks cut on the measured hits.
# Each segment is gain-matched to -16 LUFS; the breath (C) to -23 LUFS. Usage: .\music-arc.ps1 -Out <file.wav>
param([string]$Out)
# assets/music relative to this script (frontend/trailer/).
$m = Join-Path $PSScriptRoot "..\..\assets\music"
$bear = Join-Path $m "Bear McCreary - Admiral & Commander - Suite.mp3"
$inter = Join-Path $m "Interstellar OST 22 No Time For Caution(Docking scene) by Hans Zimmer.mp3"
$utopia = Join-Path $m "Stellaris Utopia OST - Main Title.mp3"
$apoc = Join-Path $m "Stellaris Apocalypse OST -For as Long as I Shall Live -.mp3"

# name, file, from, to, trailer position (s), fade in, fade out
$segs = @(
  @("A", $bear, 0.0, 49.5, 0.0, 0.0, 1.5),
  @("B", $inter, 26.3, 119.8, 46.5, 1.5, 0.03),
  @("C", $utopia, 104.0, 124.5, 140.0, 0.3, 1.0),
  @("D1", $apoc, 0.0, 56.49, 160.0, 0.0, 0.02),
  @("D2", $apoc, 72.93, 110.0, 216.49, 0.02, 6.0)
)

function Lufs($file, $from, $to) {
  $txt = ffmpeg -hide_banner -nostats -ss $from -to $to -i $file -af ebur128 -f null - 2>&1 | Out-String
  $mt = [regex]::Matches($txt, "I:\s+(-?[\d.]+) LUFS")
  return [double]$mt[$mt.Count - 1].Groups[1].Value
}

$inputs = @(); $filters = @(); $labels = @()
$i = 0
foreach ($s in $segs) {
  $name, $file, $from, $to, $at, $fin, $fout = $s
  $target = if ($name -eq "C") { -23.0 } else { -16.0 }; $gain = $target - (Lufs $file $from $to)
  $len = $to - $from
  $inputs += @("-ss", "$from", "-to", "$to", "-i", $file)
  $ms = [int]($at * 1000)
  $filters += "[$i]aformat=sample_rates=48000:channel_layouts=stereo,volume=${gain}dB,afade=t=in:d=${fin},afade=t=out:st=$($len - $fout):d=${fout},adelay=${ms}|${ms}[s$i]"
  $labels += "[s$i]"
  "{0,-3} {1:N1} dB gain, trailer {2:N1}-{3:N1} s" -f $name, $gain, $at, ($at + $len)
  $i++
}
$graph = ($filters -join ";") + ";" + ($labels -join "") + "amix=inputs=$($segs.Count):normalize=0,alimiter=limit=0.95[out]"
ffmpeg -hide_banner -loglevel error -y @inputs -filter_complex $graph -map "[out]" -c:a pcm_s24le $Out

