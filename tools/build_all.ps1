# One-shot build: generate schematic + PCB, check everything, build firmware, export factory files,
# renders, 3D models and the README animations.
# Usage (PowerShell, from anywhere):  .\tools\build_all.ps1
# KiCad / avr-gcc are found by tools\paths.ps1 (set KICAD_BIN / AVR_BIN if they are not on PATH).
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\paths.ps1"
$p   = Split-Path $PSScriptRoot -Parent
$kc  = "$KicadBin\kicad-cli.exe"
$pcb = "$p\PCB-Badge.kicad_pcb"; $sch = "$p\PCB-Badge.kicad_sch"

"== 1. generate + ERC/DRC"
& "$PSScriptRoot\check.ps1"

"== 2. firmware tests"
& py -I "$PSScriptRoot\test_morse.py"
if ($LASTEXITCODE -ne 0) { throw 'firmware test failed' }

"== 3. compile firmware"
if ($AvrBin) {
    & "$AvrBin\avr-gcc.exe" -mmcu=attiny85 -DF_CPU=1000000UL -Os -Wall -Wextra -std=c11 -flto -o "$p\firmware\badge.elf" "$p\firmware\main.c"
    if ($LASTEXITCODE -ne 0) { throw 'compile failed' }
    & "$AvrBin\avr-objcopy.exe" -O ihex -R .eeprom "$p\firmware\badge.elf" "$p\firmware\badge.hex"
    & "$AvrBin\avr-size.exe" "$p\firmware\badge.elf"
} else { 'avr-gcc not found (set AVR_BIN) - keeping the committed firmware\badge.hex' }

"== 4. factory files"
$g = "$p\fab\gerbers"; New-Item -ItemType Directory -Force $g | Out-Null; Get-ChildItem $g | Remove-Item -Force
& $kc pcb export gerbers --output "$g\" --layers 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts' --subtract-soldermask --no-x2 --use-drill-file-origin $pcb | Out-Null
& $kc pcb export drill --output "$g\" --format excellon --excellon-units mm --drill-origin plot $pcb | Out-Null
# drop the creation timestamps (they change every build and record the local time zone)
Get-ChildItem $g -File | ForEach-Object {
    $lines = Get-Content $_.FullName | Where-Object { $_ -notmatch 'TF\.CreationDate' } |
        ForEach-Object { $_ -replace '^(; DRILL file KiCad [\d.]+) date \S+', '$1' -replace '("CreationDate": "[^"+]*?)[+-]\d\d:\d\d"', '$1"' }
    [IO.File]::WriteAllLines($_.FullName, $lines)
}
& $kc pcb export pos --output "$p\fab\PCB-Badge-positions.csv" --format csv --units mm --side both --exclude-dnp --use-drill-file-origin $pcb | Out-Null
& $kc sch export bom --output "$p\fab\PCB-Badge-BOM.csv" --fields 'Reference,Value,Footprint,MPN,Description,${QUANTITY},${DNP}' --labels 'Designator,Value,Footprint,MPN,Description,Qty,DNP' --group-by 'Value,Footprint' $sch | Out-Null
& $kc sch export pdf --output "$p\renders\PCB-Badge-schematic.pdf" $sch | Out-Null
Compress-Archive -Path "$g\*" -DestinationPath "$p\fab\PCB-Badge-gerbers.zip" -Force

"== 5. 3D models"
$m = "$p\media"; New-Item -ItemType Directory -Force $m | Out-Null
& $kc pcb export step --output "$p\renders\PCB-Badge.step" --subst-models --force $pcb | Out-Null
& $kc pcb export stl  --output "$m\PCB-Badge.stl" --subst-models --force $pcb | Out-Null      # GitHub shows this in 3D
& $kc pcb export glb  --output "$m\PCB-Badge.glb" --subst-models --force --include-tracks --include-pads --include-silkscreen --include-soldermask $pcb | Out-Null

"== 6. renders"
foreach ($s in @(@('top', 'badge_front'), @('bottom', 'badge_back'))) {
    & $kc pcb render --side $s[0] --quality high --use-board-stackup-colors --width 2000 --height 1300 --zoom 1.15 --background opaque -o "$p\renders\$($s[1]).png" $pcb | Out-Null
}
& $kc pcb render --side top --quality high --use-board-stackup-colors --perspective --floor --rotate '-35,0,-20' --zoom 0.95 --width 2000 --height 1300 -o "$p\renders\badge_hero.png" $pcb | Out-Null
Remove-Item "$p\renders\dbg_*.png", "$p\renders\drc_refill.rpt", "$p\renders\drc_fill.rpt" -ErrorAction SilentlyContinue

"== 7. README animations"
& py "$PSScriptRoot\make_media.py" $kc
if ($LASTEXITCODE -ne 0) { throw 'animation build failed (needs: py -m pip install Pillow)' }
"done -> $p"
