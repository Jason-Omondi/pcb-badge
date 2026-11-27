import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from sexpr import lib_symbol, symbol_pins, first, find
import design

LIB = os.path.join(design.KICAD_SHARE, 'symbols')
for lib, name in [('MCU_Microchip_ATtiny', 'ATtiny85-20S'), ('Device', 'LED'), ('Device', 'R'), ('Device', 'C'),
                  ('Device', 'Battery_Cell'), ('Device', 'Antenna_Loop'), ('Switch', 'SW_SPDT'), ('Switch', 'SW_Push'),
                  ('Connector', 'AVR-ISP-6'), ('Connector', 'TestPoint'), ('power', 'PWR_FLAG'), ('power', 'GND')]:
    try:
        s = lib_symbol(os.path.join(LIB, lib + '.kicad_sym'), name)
    except KeyError:
        print(f'{lib}:{name}  MISSING'); continue
    ext = first(s, 'extends')
    fp = [p for p in find(s, 'property') if p[1] == 'Footprint']
    print(f'{lib}:{name}  extends={ext[1] if ext else "-"}  footprint={fp[0][2] if fp else "-"}')
    for p in symbol_pins(s):
        print('   pin %-3s %-12s %-14s at (%g, %g) angle %g' % p)
