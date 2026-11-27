# Finds KiCad and avr-gcc. Dot-sourced by check.ps1 and build_all.ps1.
# Order: environment variables KICAD_BIN / AVR_BIN, then tools\local-paths.ps1 (not committed, for your own PC),
# then whatever is on PATH, then the standard KiCad 10 install folder.
$KicadBin = $env:KICAD_BIN
$AvrBin   = $env:AVR_BIN
$local = Join-Path $PSScriptRoot 'local-paths.ps1'
if (Test-Path $local) { . $local }   # may set $KicadBin / $AvrBin
if (-not $KicadBin) {
    $c = Get-Command kicad-cli -ErrorAction SilentlyContinue
    $KicadBin = if ($c) { Split-Path $c.Source } else { 'C:\Program Files\KiCad\10.0\bin' }
}
if (-not $AvrBin) {
    $c = Get-Command avr-gcc -ErrorAction SilentlyContinue
    if ($c) { $AvrBin = Split-Path $c.Source }
}
if (-not (Test-Path "$KicadBin\kicad-cli.exe")) { throw "kicad-cli.exe not found in '$KicadBin'. Set KICAD_BIN." }
