"""Generate PCB-Badge.kicad_sch from design.py. Every pin gets a short wire stub and a net label."""
import os, sys, uuid, copy, datetime
sys.path.insert(0, os.path.dirname(__file__))
from sexpr import Q, parse, dump, find, first, lib_symbol, symbol_pins
import design

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KLIB = os.path.join(design.KICAD_SHARE, 'symbols')
U = lambda: Q(str(uuid.uuid4()))
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, 'pcb-badge-root'))


def sym_uuid(ref):  # stable so the PCB can link footprints to symbols
    return str(uuid.uuid5(uuid.NAMESPACE_URL, 'pcb-badge-' + ref))


def load_lib_symbol(lib_id):
    lib, name = lib_id.split(':')
    path = os.path.join(ROOT, 'lib', 'badge.kicad_sym') if lib == 'badge' else os.path.join(KLIB, lib + '.kicad_sym')
    s = copy.deepcopy(lib_symbol(path, name))
    ext = first(s, 'extends')
    if ext:  # flatten derived symbol: parent graphics + pins, child properties
        parent = copy.deepcopy(lib_symbol(path, str(ext[1])))
        child_props = {p[1]: p for p in find(s, 'property')}
        flat = [x for x in parent if not (isinstance(x, list) and x[0] == 'property')]
        props = [child_props.get(p[1], p) for p in find(parent, 'property')]
        props += [p for k, p in child_props.items() if k not in {q[1] for q in props}]
        flat = flat[:2] + [x for x in flat[2:] if isinstance(x, list) and x[0] in ('exclude_from_sim', 'in_bom', 'on_board', 'in_pos_files', 'duplicate_pin_numbers_are_jumpers', 'pin_numbers', 'pin_names')] \
            + props + [x for x in flat[2:] if isinstance(x, list) and x[0] in ('symbol', 'embedded_fonts')]
        for sub in find(flat, 'symbol'):
            sub[1] = Q(str(sub[1]).replace(str(ext[1]), name))
        s = flat
    s[1] = Q(lib_id)
    return s


# ---- placement on an A4 sheet (mm, multiples of 2.54) ----
G = 2.54
PLACE = {
    'BT1': (12, 14), 'SW1': (20, 12), 'C2': (34, 16), 'C1': (40, 16),
    'U1': (60, 28), 'R6': (34, 30), 'SW2': (40, 36), 'J1': (58, 56),
    'U2': (30, 60), 'AE1': (14, 58), 'C3': (20, 66),
}
for i in range(1, 6):
    PLACE[f'R{i}'] = (86, 8 + 7 * i)
    PLACE[f'D{i}'] = (100, 8 + 7 * i)
for i in range(1, 6):
    PLACE[f'TP{i}'] = (46 + 6 * i, 78)
PLACE = {k: (x * G, y * G) for k, (x, y) in PLACE.items()}


def effects(hide=False, justify=None):
    e = ['effects', ['font', ['size', 1.27, 1.27]]]
    if justify:
        e.append(['justify'] + justify)
    if hide:
        e.append(['hide', 'yes'])
    return e


def main():
    pin_net = design.pin_net()
    lib_syms, used = [], {}
    items = []
    for ref, (lib_id, value, fp, extra) in design.PARTS.items():
        if lib_id not in used:
            used[lib_id] = load_lib_symbol(lib_id)
            lib_syms.append(used[lib_id])
        sym = used[lib_id]
        x, y = PLACE[ref]
        pins = symbol_pins(sym)
        node = ['symbol', ['lib_id', Q(lib_id)], ['at', x, y, 0], ['unit', 1],
                ['exclude_from_sim', 'no'], ['in_bom', 'no' if ref.startswith('TP') or ref == 'AE1' else 'yes'], ['on_board', 'yes'],
                ['dnp', 'yes' if 'DNP' in value else 'no'], ['uuid', Q(sym_uuid(ref))],
                ['property', Q('Reference'), Q(ref), ['at', x + 3.81, y - 6.35, 0], effects(justify=['left'])],
                ['property', Q('Value'), Q(value), ['at', x + 3.81, y + 6.35, 0], effects(justify=['left'])],
                ['property', Q('Footprint'), Q(fp), ['at', x, y, 0], effects(hide=True)],
                ['property', Q('Datasheet'), Q(''), ['at', x, y, 0], effects(hide=True)]]
        for k, v in extra.items():
            node.append(['property', Q(k), Q(v), ['at', x, y, 0], effects(hide=True)])
        for num, name, ptype, px, py, ang in pins:
            node.append(['pin', Q(num), ['uuid', U()]])
        node.append(['instances', ['project', Q(design.PROJECT), ['path', Q('/' + ROOT_UUID), ['reference', Q(ref)], ['unit', 1]]]])
        items.append(node)

        for num, name, ptype, px, py, ang in pins:
            sx, sy = round(x + px, 3), round(y - py, 3)
            out = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[int(ang) % 360]
            ex, ey = round(sx + out[0] * G, 3), round(sy + out[1] * G, 3)
            net = pin_net.get((ref, num))
            if net is None:
                if (ref, num) in design.NO_CONNECT:
                    items.append(['no_connect', ['at', sx, sy], ['uuid', U()]])
                    continue
                raise SystemExit(f'unassigned pin {ref}.{num} ({name})')
            items.append(['wire', ['pts', ['xy', sx, sy], ['xy', ex, ey]], ['stroke', ['width', 0], ['type', 'default']], ['uuid', U()]])
            lang = {(-1, 0): 180, (1, 0): 0, (0, 1): 270, (0, -1): 90}[out]
            just = ['right' if lang == 180 else 'left', 'bottom'] if lang in (0, 180) else (['right'] if lang == 270 else ['left'])
            items.append(['label', Q(net), ['at', ex, ey, lang], effects(justify=just), ['uuid', U()]])

    # power flags so ERC knows the battery drives VBAT/VCC/GND
    flag = load_lib_symbol('power:PWR_FLAG'); lib_syms.append(flag)
    for i, net in enumerate(design.POWER_FLAGS, 1):
        x, y = (12 + 8 * i) * G, 4 * G
        ref = f'#FLG0{i}'
        items.append(['symbol', ['lib_id', Q('power:PWR_FLAG')], ['at', x, y, 0], ['unit', 1], ['exclude_from_sim', 'no'],
                      ['in_bom', 'yes'], ['on_board', 'yes'], ['dnp', 'no'], ['uuid', Q(sym_uuid(ref))],
                      ['property', Q('Reference'), Q(ref), ['at', x, y - 3.81, 0], effects(hide=True)],
                      ['property', Q('Value'), Q('PWR_FLAG'), ['at', x, y - 3.81, 0], effects()],
                      ['property', Q('Footprint'), Q(''), ['at', x, y, 0], effects(hide=True)],
                      ['property', Q('Datasheet'), Q(''), ['at', x, y, 0], effects(hide=True)],
                      ['pin', Q('1'), ['uuid', U()]],
                      ['instances', ['project', Q(design.PROJECT), ['path', Q('/' + ROOT_UUID), ['reference', Q(ref)], ['unit', 1]]]]])
        items.append(['wire', ['pts', ['xy', x, y], ['xy', x, y + G]], ['stroke', ['width', 0], ['type', 'default']], ['uuid', U()]])
        items.append(['label', Q(net), ['at', x, y + G, 270], effects(justify=['right']), ['uuid', U()]])

    notes = [
        (12 * G, 90 * G, 'Morse message: "%s"  (standard ITU timing, unit = 120 ms). All five LEDs flash together; reset button replays.' % design.HANDLE),
        (12 * G, 92 * G, 'NFC: U2 is passive and phone-powered. Write the URL %s to it once with the free NXP TagWriter app.' % design.URL),
        (12 * G, 94 * G, 'Antenna: PCB loop AE1 resonates with U2 input capacitance (50 pF) near 13.56 MHz. C3 is an optional trim, not fitted.'),
    ]
    for x, y, t in notes:
        items.append(['text', Q(t), ['exclude_from_sim', 'no'], ['at', x, y, 0], effects(justify=['left', 'bottom']), ['uuid', U()]])

    doc = ['kicad_sch', ['version', 20250114], ['generator', Q('eeschema')], ['generator_version', Q('9.0')],
           ['uuid', Q(ROOT_UUID)], ['paper', Q('A4')],
           ['title_block', ['title', Q('PCB Business Card - ' + design.HANDLE)], ['date', Q(datetime.date.today().isoformat())],
            ['rev', Q('1.0')], ['comment', 1, Q('ATtiny85 Morse beacon + NTAG I2C plus NFC tag, CR2032 powered')]],
           ['lib_symbols'] + lib_syms] + items + [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
    out = os.path.join(ROOT, design.PROJECT + '.kicad_sch')
    open(out, 'w', encoding='utf-8', newline='\n').write(dump(doc) + '\n')
    print('wrote', out, '|', len(design.PARTS), 'parts |', len(design.NETS), 'nets')


if __name__ == '__main__':
    main()
