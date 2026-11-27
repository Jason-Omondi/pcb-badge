# Regenerate schematic + PCB, run ERC and DRC (with schematic parity) and print a summary.
param([switch]$NoGen)
$p = Split-Path $PSScriptRoot -Parent
. "$PSScriptRoot\paths.ps1"
$kp = $KicadBin
if (-not $NoGen) {
    & "$kp\python.exe" "$p\tools\gen_schematic.py"
    $out = & cmd /c "`"$kp\python.exe`" -u `"$p\tools\gen_pcb.py`" 2>&1"
    "generator exit $LASTEXITCODE"
    $out | Where-Object { $_ -notmatch 'wxWidgets|Debug:|stackup colours' }
    # let KiCad itself refill the hatched pour (removes islands properly) and save the board
    & "$kp\kicad-cli.exe" pcb drc --refill-zones --save-board -o "$p\renders\drc_fill.rpt" "$p\PCB-Badge.kicad_pcb" | Out-Null
}
& "$kp\kicad-cli.exe" sch erc --severity-all --format report -o "$p\renders\erc.rpt" "$p\PCB-Badge.kicad_sch" | Out-Null
"ERC: " + ((Get-Content "$p\renders\erc.rpt" | Select-String 'ERC messages').Line)
& "$kp\kicad-cli.exe" pcb drc --severity-all --schematic-parity --format report -o "$p\renders\drc.rpt" "$p\PCB-Badge.kicad_pcb" | Out-Null
$r = Get-Content "$p\renders\drc.rpt"
$r | Select-String '^\*\* Found' | ForEach-Object { 'DRC: ' + $_.Line }
for ($i = 0; $i -lt $r.Count; $i++) {
    if ($r[$i] -match '^\[') {
        $r[$i]
        for ($j = 1; $j -le 3 -and ($i + $j) -lt $r.Count -and $r[$i + $j] -notmatch '^\['; $j++) {
            if ($r[$i + $j] -match '@\(') { '    ' + $r[$i + $j].Trim() }
        }
    }
}
