"""Single source of truth for the badge circuit: parts, footprints and nets.
Both gen_schematic.py and gen_pcb.py read this file, so schematic and PCB always match."""

import os, sys

# KiCad's own libraries. The scripts run with KiCad's bundled python (<kicad>/bin/python.exe), so by default
# the libraries are found next to it. Set the KICAD_SHARE environment variable to override.
KICAD_SHARE = os.environ.get('KICAD_SHARE') or os.path.join(os.path.dirname(os.path.dirname(sys.executable)), 'share', 'kicad')

PROJECT = 'PCB-Badge'
HANDLE = 'Jason-Omondi'
DISPLAY_NAME = 'JASON HOUDINI'   # gold name plate on the front
URL = 'https://github.com/Jason-Omondi'

# ref: (lib_id, value, footprint, extra fields)
PARTS = {
    'U1': ('MCU_Microchip_ATtiny:ATtiny85-20S', 'ATtiny85-20SU', 'Package_SO:SOIC-8_5.3x5.3mm_P1.27mm',
           {'MPN': 'ATTINY85-20SU', 'Description': 'Microcontroller - plays the Morse message'}),
    'U2': ('badge:NT3H2111W0FTT', 'NT3H2111W0FTTJ', 'Package_SO:TSSOP-8_4.4x3mm_P0.65mm',
           {'MPN': 'NT3H2111W0FTTJ', 'Description': 'NFC Forum Type 2 tag (NTAG I2C plus 1k) - passive, phone powered'}),
    'AE1': ('Device:Antenna_Loop', 'NFC coil ~2.6uH', 'badge:NFC_Coil', {'Description': 'PCB loop antenna, tuned with U2 Ci=50pF to 13.56 MHz'}),
    'C3': ('Device:C', 'DNP (tune)', 'Capacitor_SMD:C_0402_1005Metric', {'Description': 'Optional antenna tuning cap - leave empty'}),
    'BT1': ('Device:Battery_Cell', 'CR2032', 'Battery:BatteryHolder_Keystone_3034_1x20mm', {'MPN': 'Keystone 3034'}),
    'SW2': ('Switch:SW_Push', 'Replay', 'Button_Switch_SMD:SW_Push_1P1T_NO_CK_KMR2', {'MPN': 'C&K KMR221GLFS', 'Description': 'Resets the MCU = wakes it and replays the message'}),
    'C1': ('Device:C', '100nF', 'Capacitor_SMD:C_0805_2012Metric', {}),
    'C2': ('Device:C', '10uF', 'Capacitor_SMD:C_0805_2012Metric', {'Description': 'Bulk cap - smooths coin-cell pulses'}),
    'R6': ('Device:R', '10k', 'Resistor_SMD:R_0805_2012Metric', {'Description': 'Reset pull-up'}),
}
# No power switch: the firmware puts the ATtiny85 into power-down sleep (<1 uA) after the message.
# No ISP header: program U1 with a SOIC-8 test clip (e.g. Pomona 5250) - no holes, nothing to solder.
for i in range(1, 6):
    PARTS[f'R{i}'] = ('Device:R', '330', 'Resistor_SMD:R_0805_2012Metric', {'Description': 'LED current limit (~3 mA)'})
    PARTS[f'D{i}'] = ('Device:LED', 'Red', 'LED_SMD:LED_0805_2012Metric', {'Description': 'Red 0805 LED (Vf~1.9V, works down to a flat CR2032)'})
TP_NETS = []   # NFC I2C side unused: the tag works purely from the phone's field

# LED Dn (left to right on the card) is driven from this MCU port pin - chosen so no traces cross.
# The firmware uses the same table.
LED_PORT = {1: 'PB3', 2: 'PB4', 3: 'PB0', 4: 'PB1', 5: 'PB2'}
U1_PIN = {'PB0': '5', 'PB1': '6', 'PB2': '7', 'PB3': '2', 'PB4': '3'}

NETS = {
    'VCC': [('BT1', '1'), ('U1', '8'), ('C1', '1'), ('C2', '1'), ('R6', '1')],
    'GND': [('BT1', '2'), ('U1', '4'), ('C1', '2'), ('C2', '2'), ('SW2', '2'), ('U2', '2')] + [(f'D{i}', '1') for i in range(1, 6)],
    'RESET': [('U1', '1'), ('R6', '2'), ('SW2', '1')],
    'ANT_A': [('U2', '1'), ('AE1', '1'), ('C3', '1')],
    'ANT_B': [('U2', '8'), ('AE1', '2'), ('C3', '2')],
}
for i, port in LED_PORT.items():
    NETS.setdefault(port, []).extend([('U1', U1_PIN[port]), (f'R{i}', '1')])
    NETS[f'LED{i}'] = [(f'R{i}', '2'), (f'D{i}', '2')]
NO_CONNECT = [('U2', '3'), ('U2', '4'), ('U2', '5'), ('U2', '6'), ('U2', '7')]   # SCL FD SDA VCC VOUT
POWER_FLAGS = ['VCC', 'GND']


def pin_net():
    m = {}
    for net, pins in NETS.items():
        for rp in pins:
            assert rp not in m, f'pin {rp} on two nets'
            m[rp] = net
    return m
