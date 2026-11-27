"""Checks the firmware against independent references:
 - every Morse code in firmware/main.c and the Wokwi sketch matches the ITU-R M.1677 table below
 - the LED pin order in the firmware matches the PCB design (design.py)
 - the message on the board art and in the firmware is the GitHub handle
and prints the resulting light pattern and how long one playback takes."""
import os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import design

ITU = {'A': '.-', 'B': '-...', 'C': '-.-.', 'D': '-..', 'E': '.', 'F': '..-.', 'G': '--.', 'H': '....', 'I': '..',
       'J': '.---', 'K': '-.-', 'L': '.-..', 'M': '--', 'N': '-.', 'O': '---', 'P': '.--.', 'Q': '--.-', 'R': '.-.',
       'S': '...', 'T': '-', 'U': '..-', 'V': '...-', 'W': '.--', 'X': '-..-', 'Y': '-.--', 'Z': '--..',
       '0': '-----', '1': '.----', '2': '..---', '3': '...--', '4': '....-', '5': '.....', '6': '-....',
       '7': '--...', '8': '---..', '9': '----.', '-': '-....-'}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []

src = open(os.path.join(ROOT, 'firmware', 'main.c')).read()
table = ''.join(re.findall(r'"([^"]*)"', re.search(r'MORSE\[\] PROGMEM =(.*?);', src, re.S).group(1)))
fw = {rec[0]: rec[1:] for rec in table.split('|') if rec}
for ch, code in ITU.items():
    if fw.get(ch) != code:
        fails.append(f'main.c: {ch!r} is {fw.get(ch)!r}, ITU says {code!r}')

ino = open(os.path.join(ROOT, 'firmware', 'wokwi', 'sketch.ino')).read()
letters = re.findall(r'"([.-]+)"', re.search(r'table\[\] = \{(.*?)\};', ino, re.S).group(1))
for i, code in enumerate(letters):
    if ITU[chr(65 + i)] != code:
        fails.append(f'sketch.ino: {chr(65 + i)} is {code}, ITU says {ITU[chr(65 + i)]}')
if len(letters) != 26:
    fails.append(f'sketch.ino letter table has {len(letters)} entries')

order = re.search(r'LED_ORDER\[5\] = \{ ([^}]*) \}', src).group(1).replace(' ', '').split(',')
want = [design.LED_PORT[i] for i in range(1, 6)]
if order != want:
    fails.append(f'main.c LED order {order} != PCB {want}')
ino_order = ['PB' + x for x in re.search(r'LED_ORDER\[5\] = \{([^}]*)\}', ino).group(1).replace(' ', '').split(',')]
if ino_order != want:
    fails.append(f'sketch.ino LED order {ino_order} != PCB {want}')

import ast
art = ast.literal_eval(re.search(r'MORSE = (\{.*?\})\n', open(os.path.join(ROOT, 'tools', 'gen_pcb.py')).read(), re.S).group(1))
for ch, code in ITU.items():
    if art.get(ch) != code:
        fails.append(f'board art (gen_pcb.py): {ch!r} is {art.get(ch)!r}, ITU says {code!r}')

msg = re.search(r'MESSAGE\[\] PROGMEM = "([^"]+)"', src).group(1)
if msg.upper() != design.HANDLE.upper():
    fails.append(f'firmware message {msg!r} != handle {design.HANDLE!r}')

unit = int(re.search(r'#define UNIT_MS\s+(\d+)', src).group(1))
units = 0
pattern = []
for ch in msg.upper():
    code = ITU[ch]
    pattern.append(f'{ch} {code}')
    units += sum(1 if s == '.' else 3 for s in code) + len(code) + 2   # elements + intra gaps + letter gap
units += 4
print('message :', msg)
print('pattern :', '  '.join(pattern))
print(f'one play: {units} units x {unit} ms = {units * unit / 1000:.1f} s  (played twice, ~{2 * units * unit / 1000 + 1.6:.0f} s with sweeps)')
print('LED order:', ' '.join(f'D{i}={p}' for i, p in zip(range(1, 6), want)))
if fails:
    print('FAIL'); [print('  ' + f) for f in fails]; sys.exit(1)
print('PASS: all', len(ITU), 'Morse codes match ITU-R M.1677; pin order and message match the PCB')
