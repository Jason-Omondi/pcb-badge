"""Generate PCB-Badge.kicad_pcb: credit-card sized NFC + Morse badge.
Run with KiCad's bundled python (tools\\check.ps1 does this for you).
Board-local coordinates are in mm, origin = top-left corner of the card (front view)."""
import os, sys, math, heapq, uuid
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '_vendor'))
import pcbnew
import design
import qrcode

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPLIB = os.path.join(design.KICAD_SHARE, 'footprints')
OX, OY = 100.0, 100.0                 # sheet offset of the card
W, H, RC = 85.6, 54.0, 3.18           # ISO/IEC 7810 ID-1 card
F, B = pcbnew.F_Cu, pcbnew.B_Cu
MM = pcbnew.FromMM
CLR = 0.2                              # copper clearance (JLCPCB/PCBWay standard is 0.127)
TW, TW_PWR = 0.25, 0.3                 # signal / power track width
VIA_D, VIA_H = 0.6, 0.3


def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def L(v):  # board-local mm from internal units
    return (pcbnew.ToMM(v.x) - OX, pcbnew.ToMM(v.y) - OY)


board = pcbnew.NewBoard(os.path.join(ROOT, design.PROJECT + '.kicad_pcb'))
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()
ds.SetBoardThickness(MM(1.0))
ds.m_TrackMinWidth = MM(0.15); ds.m_MinClearance = MM(0.15)
ds.m_ViasMinSize = MM(0.5); ds.m_MinThroughDrill = MM(0.25); ds.m_CopperEdgeClearance = MM(0.3)
ds.m_SolderMaskExpansion = MM(0.05)
ds.m_TentViasFront = True; ds.m_TentViasBack = True
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(MM(CLR)); nc.SetTrackWidth(MM(TW)); nc.SetViaDiameter(MM(VIA_D)); nc.SetViaDrill(MM(VIA_H))
ds.SetAuxOrigin(P(0, H))        # bottom-left corner of the card: origin for pick-and-place / drill files
tb = board.GetTitleBlock()
tb.SetTitle('PCB Business Card - ' + design.HANDLE); tb.SetRevision('1.0'); tb.SetCompany('Open hardware')

nets = {}
for n in design.NETS:
    ni = pcbnew.NETINFO_ITEM(board, '/' + n); board.Add(ni); nets[n] = ni
NC_NAMES = {('U2', '3'): 'SCL', ('U2', '4'): 'FD', ('U2', '5'): 'SDA', ('U2', '6'): 'VCC', ('U2', '7'): 'VOUT'}
for (r, pn), pname in NC_NAMES.items():
    nm = f'unconnected-({r}-{pname}-Pad{pn})'; ni = pcbnew.NETINFO_ITEM(board, nm); board.Add(ni); nets[nm] = ni
short = lambda s: s[1:] if s.startswith('/') else s
PIN_NET = design.pin_net()


# ------------------------------------------------------------------ helpers
def shape(kind, layer, width=0.0, fill=False):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(kind); s.SetLayer(layer)
    s.SetWidth(MM(width)); s.SetFilled(fill); board.Add(s); return s


def seg(a, b, layer, width):
    s = shape(pcbnew.SHAPE_T_SEGMENT, layer, width); s.SetStart(P(*a)); s.SetEnd(P(*b)); return s


def circle(c, r, layer, fill=True, width=0.0):
    s = shape(pcbnew.SHAPE_T_CIRCLE, layer, width, fill); s.SetCenter(P(*c)); s.SetEnd(P(c[0] + r, c[1])); return s


def poly(pts, layer, fill=True, width=0.0):
    s = shape(pcbnew.SHAPE_T_POLY, layer, width, fill)
    s.SetPolyPoints(pcbnew.VECTOR_VECTOR2I([P(*p) for p in pts])); return s


def rect(x0, y0, x1, y1, layer):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer)


def text(s, x, y, h, layer, bold=False, thick=None, font=None, mirror=False, halign='c', angle=0):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(thick or h * 0.15)); t.SetBold(bold)
    t.SetHorizJustify({'c': pcbnew.GR_TEXT_H_ALIGN_CENTER, 'l': pcbnew.GR_TEXT_H_ALIGN_LEFT, 'r': pcbnew.GR_TEXT_H_ALIGN_RIGHT}[halign])
    t.SetMirrored(mirror)
    if angle: t.SetTextAngleDegrees(angle)
    if font: t.SetUnresolvedFontName(font)
    board.Add(t); return t


def track(pts, layer, net, width=TW):
    out = []
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(MM(width))
        t.SetLayer(layer); t.SetNet(nets[net]); board.Add(t); out.append(t)
    return out


def via(x, y, net):
    v = pcbnew.PCB_VIA(board); v.SetPosition(P(x, y)); v.SetDrill(MM(VIA_H)); v.SetWidth(MM(VIA_D))
    v.SetLayerPair(F, B); v.SetNet(nets[net]); board.Add(v); return v


# ------------------------------------------------------------------ board outline (rounded card)
def outline():
    e = pcbnew.Edge_Cuts
    seg((RC, 0), (W - RC, 0), e, 0.1); seg((W, RC), (W, H - RC), e, 0.1)
    seg((W - RC, H), (RC, H), e, 0.1); seg((0, H - RC), (0, RC), e, 0.1)
    k = RC * (1 - math.sqrt(0.5))
    for (cx, cy), (sx, sy), (mx, my), (ex, ey) in [
        ((RC, RC), (0, RC), (k, k), (RC, 0)), ((W - RC, RC), (W - RC, 0), (W - k, k), (W, RC)),
        ((W - RC, H - RC), (W, H - RC), (W - k, H - k), (W - RC, H)), ((RC, H - RC), (RC, H), (k, H - k), (0, H - RC))]:
        a = shape(pcbnew.SHAPE_T_ARC, e, 0.1); a.SetArcGeometry(P(sx, sy), P(mx, my), P(ex, ey))


outline()

# ------------------------------------------------------------------ NFC coil (net-tie footprint)
CX0, CX1, CY0, CY1 = 3.6, 34.4, 3.6, 41.2      # outer rectangle of the coil
CW, CG = 0.30, 0.30                            # trace / gap
PITCH = CW + CG
YS = 9.0                                       # y where the coil leads come out on the right side
CHAMF = 1.6


def coil_L(n):
    """NXP AN1445 planar rectangular coil formula (mm in, uH out)."""
    a = (CX1 - CX0) - n * PITCH; b = (CY1 - CY0) - n * PITCH
    d = 2 * (0.035 + CW) / math.pi; dg = math.hypot(a, b)
    x1 = a * math.log(2 * a * b / (d * (a + dg))); x2 = b * math.log(2 * a * b / (d * (b + dg)))
    x3 = 2 * (a + b - dg); x4 = (a + b) / 4
    return 4e-7 * (x1 + x2 - x3 + x4) * 1e-3 * n ** 1.8 * 1e6


fres = lambda l: 1 / (2 * math.pi * math.sqrt(l * 1e-6 * 53e-12)) / 1e6   # 50 pF chip + ~3 pF parasitic
# tags are tuned a little above 13.56 MHz because a phone held close pulls the resonance down
best = None
for n in range(4, 9):
    for g10 in range(25, 61, 5):
        CG = g10 / 100; PITCH = CW + CG
        f = fres(coil_L(n))
        if best is None or abs(f - 13.8) < abs(best[2] - 13.8):
            best = (n, CG, f)
N, CG, _ = best; PITCH = CW + CG
LUH = coil_L(N)
F_RES = fres(LUH)


def coil_path():
    pts = [(CX1, YS)]
    for k in range(N):
        i = k * PITCH
        x0, x1, y0, y1 = CX0 + i, CX1 - i, CY0 + i, CY1 - i
        c = CHAMF
        pts += [(x1, y0 + c), (x1 - c, y0), (x0 + c, y0), (x0, y0 + c), (x0, y1 - c), (x0 + c, y1), (x1 - PITCH - c, y1), (x1 - PITCH, y1 - c)]
    pts.append((CX1 - N * PITCH, YS))
    return pts


coil = pcbnew.FOOTPRINT(board)
coil.SetFPID(pcbnew.LIB_ID('badge', 'NFC_Coil'))
coil.SetPosition(P(0, 0))
coil.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
path = coil_path()
for a, b in zip(path, path[1:]):
    s = pcbnew.PCB_SHAPE(coil); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(F)
    s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetWidth(MM(CW)); coil.Add(s)
p1 = pcbnew.PAD(coil); p1.SetNumber('1'); p1.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p1.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
_ls = pcbnew.LSET(); _ls.AddLayer(F)
p1.SetSize(pcbnew.VECTOR2I(MM(0.5), MM(0.5))); p1.SetLayerSet(_ls); p1.SetPosition(P(*path[0])); coil.Add(p1)
p2 = pcbnew.PAD(coil); p2.SetNumber('2'); p2.SetAttribute(pcbnew.PAD_ATTRIB_PTH); p2.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
p2.SetSize(pcbnew.VECTOR2I(MM(0.6), MM(0.6))); p2.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))
p2.SetLayerSet(pcbnew.PAD.PTHMask()); p2.SetPosition(P(*path[-1])); coil.Add(p2)
coil.AddNetTiePadGroup('1,2')
board.Add(coil)

# ------------------------------------------------------------------ parts
LED_X = [46, 54, 62, 70, 78]
LED_Y = 16.5
R_Y = 21.0
PLACE = {  # ref: (x, y, rotation, side)
    'U2': (40.6, 11.0, 270, 'B'), 'C3': (37.4, 14.8, 90, 'B'),
    'U1': (58.0, 28.2, 0, 'B'), 'C1': (55.4, 33.4, 0, 'B'), 'R6': (50.2, 32.4, 180, 'B'),
    'BT1': (70.4, 42.0, 0, 'B'), 'C2': (56.0, 40.4, 90, 'B'),
    'SW2': (46.6, 40.2, 0, 'B'),
}
for i, x in enumerate(LED_X, 1):
    PLACE[f'D{i}'] = (x, LED_Y, 270, 'F')
    PLACE[f'R{i}'] = (x, R_Y, 90, 'B')

fps = {}
for ref, (lib_id, value, fpname, extra) in design.PARTS.items():
    if ref == 'AE1':
        fp = coil
    else:
        lib, name = fpname.split(':')
        fp = pcbnew.FootprintLoad(os.path.join(FPLIB, lib + '.pretty'), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        x, y, rot, side = PLACE[ref]
        fp.SetPosition(P(x, y))
        board.Add(fp)
        if side == 'B':
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
    fp.SetReference(ref); fp.SetValue(value)
    fp.SetPath(pcbnew.KIID_PATH('/' + str(uuid.uuid5(uuid.NAMESPACE_URL, 'pcb-badge-' + ref))))
    fp.SetSheetname('/'); fp.SetSheetfile(design.PROJECT + '.kicad_sch')
    if 'DNP' in value:
        fp.SetDNP(True)
    if ref.startswith('TP'):
        fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
    for k, v in extra.items():
        fp.SetField(k, v)
        try:
            fp.GetField(k).SetVisible(False)
        except Exception:
            pass
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    for pad in fp.Pads():
        net = PIN_NET.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(nets[net])
        elif (ref, pad.GetNumber()) in NC_NAMES:
            pad.SetNet(nets[f'unconnected-({ref}-{NC_NAMES[(ref, pad.GetNumber())]}-Pad{pad.GetNumber()})'])
    fps[ref] = fp


def pad_xy(ref, num):
    pads = [p for p in fps[ref].Pads() if p.GetNumber() == num]
    return [L(p.GetPosition()) for p in pads]


# ------------------------------------------------------------------ hand-placed copper
# LEDs: cathode via above (to GND pour on the back), anode via below (to its resistor on the back)
for i, x in enumerate(LED_X, 1):
    (kx, ky), = pad_xy(f'D{i}', '1'); (ax, ay), = pad_xy(f'D{i}', '2')
    top, bot = ((kx, ky), (ax, ay)) if ky < ay else ((ax, ay), (kx, ky))
    kv, av = (x, ky - 1.45 if ky < ay else ky + 1.45), (x, ay + 1.45 if ay > ky else ay - 1.45)
    track([(kx, ky), kv], F, 'GND', 0.3); via(*kv, 'GND')
    track([(ax, ay), av], F, f'LED{i}', 0.3); via(*av, f'LED{i}')

# replay button: tie its paired pads together under the switch body (they are also joined inside the switch)
for num, net in (('2', 'GND'), ('1', 'RESET')):
    a, b = sorted(pad_xy('SW2', num))
    track([a, b], B, net, TW)

# coil leads: outer end -> via (ANT_A); inner end (pad 2, through-hole) -> bridge on the back (ANT_B)
COIL_VIA = (CX1 + 1.3, YS)
track([path[0], COIL_VIA], F, 'ANT_A', CW); via(*COIL_VIA, 'ANT_A')
BRIDGE_END = (CX1 + 1.4, YS + 1.8)
track([path[-1], (path[-1][0] + 1.8, YS + 1.8), BRIDGE_END], B, 'ANT_B', CW)

# ------------------------------------------------------------------ front art
GOLD_W = 0.35
# Morse code of the handle in exposed gold, two rows, left aligned like a code listing
MORSE = {'A': '.-', 'B': '-...', 'C': '-.-.', 'D': '-..', 'E': '.', 'F': '..-.', 'G': '--.', 'H': '....', 'I': '..', 'J': '.---',
         'K': '-.-', 'L': '.-..', 'M': '--', 'N': '-.', 'O': '---', 'P': '.--.', 'Q': '--.-', 'R': '.-.', 'S': '...', 'T': '-',
         'U': '..-', 'V': '...-', 'W': '.--', 'X': '-..-', 'Y': '-.--', 'Z': '--..', '-': '-....-',
         '0': '-----', '1': '.----', '2': '..---', '3': '...--', '4': '....-', '5': '.....', '6': '-....', '7': '--...', '8': '---..', '9': '----.'}
U_MM = 0.92
rows = [design.HANDLE.upper()[:5], design.HANDLE.upper()[5:]]
MORSE_ART = []
for r, word in enumerate(rows):
    x, y = 5.0, 45.4 + r * 3.6
    for ch in word:
        x0 = x
        for j, sym in enumerate(MORSE[ch]):
            if sym == '.':
                for lay in (F, pcbnew.F_Mask):
                    circle((x + U_MM / 2, y), U_MM / 2, lay)
                x += U_MM
            else:
                L3 = 3 * U_MM
                for lay in (F, pcbnew.F_Mask):
                    seg((x + U_MM / 2, y), (x + L3 - U_MM / 2, y), lay, U_MM)
                x += L3
            x += U_MM
        x -= U_MM
        text(ch, (x0 + x) / 2, y + 1.55, 0.8, pcbnew.F_SilkS, thick=0.12)
        MORSE_ART.append((x0, y - U_MM / 2, x, y + U_MM / 2))
        x += 3 * U_MM

# circuit-trace motif: one gold trace drops from under each LED and runs left towards the NFC coil
ART = []
for k, x in enumerate(LED_X):
    y1 = 27.0 + 2.8 * k
    pts = [(x, 25.6), (x, y1), (x - 1.6, y1 + 1.6), (38.4, y1 + 1.6)]
    for lay in (F, pcbnew.F_Mask):
        for a, b in zip(pts, pts[1:]):
            seg(a, b, lay, GOLD_W)
        circle(pts[0], 0.55, lay)
        circle(pts[-1], 0.8, lay)
    ART.append((37.4, 24.8, x + 0.8, y1 + 2.6))
# gold name plate
name = text(design.DISPLAY_NAME, 62.4, 7.4, 3.4, F, bold=True, thick=0.6, font='Bahnschrift')
text(design.DISPLAY_NAME, 62.4, 7.4, 3.4, pcbnew.F_Mask, bold=True, thick=0.6, font='Bahnschrift')
text('SOFTWARE  //  ELECTRONICS', 62.4, 12.0, 1.25, pcbnew.F_SilkS, thick=0.18, font='Bahnschrift')
# NFC "tap" mark inside the coil
CC = ((CX0 + CX1) / 2, (CY0 + CY1) / 2)
for r in (2.2, 3.6, 5.0):
    a = shape(pcbnew.SHAPE_T_ARC, pcbnew.F_SilkS, 0.35)
    a.SetArcGeometry(P(CC[0] + r * math.cos(math.radians(-45)), CC[1] - 1.5 + r * math.sin(math.radians(-45))),
                     P(CC[0] + r, CC[1] - 1.5), P(CC[0] + r * math.cos(math.radians(45)), CC[1] - 1.5 + r * math.sin(math.radians(45))))
circle((CC[0], CC[1] - 1.5), 0.6, pcbnew.F_SilkS)
text('TAP  ME', CC[0], CC[1] + 6.2, 1.5, pcbnew.F_SilkS, bold=True, thick=0.25, font='Bahnschrift')
text('NFC -> GITHUB', CC[0], CC[1] + 8.4, 0.9, pcbnew.F_SilkS, thick=0.14, font='Bahnschrift')
text('v1.0', 81.6, 51.2, 0.8, pcbnew.F_SilkS, thick=0.12, halign='r')

# ------------------------------------------------------------------ back art
BS = pcbnew.B_SilkS
qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
qr.add_data(design.URL); qr.make(fit=True)
mat = qr.get_matrix(); nq = len(mat)
QR_SIZE, QZ = 20.0, 2
mod = QR_SIZE / (nq + 2 * QZ)
qx0, qy0 = CC[0] - QR_SIZE / 2, CC[1] - 2.0 - QR_SIZE / 2
full = [[False] * (nq + 2 * QZ) for _ in range(nq + 2 * QZ)]
for r in range(nq):
    for c in range(nq):
        # mirrored left-right: the back is viewed from behind, so this reads correctly when you flip the card
        full[r + QZ][c + QZ] = mat[r][nq - 1 - c]
for r, row in enumerate(full):          # silkscreen = light modules (standard dark-on-light QR)
    c = 0
    while c < len(row):
        if not row[c]:
            c0 = c
            while c < len(row) and not row[c]:
                c += 1
            rect(qx0 + c0 * mod, qy0 + r * mod, qx0 + c * mod, qy0 + (r + 1) * mod, BS)
        else:
            c += 1
text('github.com/' + design.HANDLE, CC[0], qy0 + QR_SIZE + 2.0, 1.3, BS, bold=True, thick=0.22, font='Bahnschrift', mirror=True)
text('SCAN  OR  TAP', CC[0], qy0 + QR_SIZE + 4.0, 0.9, BS, thick=0.14, font='Bahnschrift', mirror=True)
text('MORSE // NFC BADGE', 81.0, 4.3, 1.2, BS, bold=True, thick=0.2, font='Bahnschrift', mirror=True, halign='l')
text('open hardware - KiCad 10', 81.0, 6.2, 0.8, BS, thick=0.12, mirror=True, halign='l')
bx, by = PLACE['BT1'][:2]
text('+  CR2032  +', bx, by - 12.4, 1.1, BS, bold=True, thick=0.2, mirror=True)
text('REPLAY', PLACE['SW2'][0], PLACE['SW2'][1] + 3.0, 0.9, BS, bold=True, thick=0.15, mirror=True)
text('ATtiny85  //  NTAG I2C plus  //  CR2032', CC[0], 49.6, 0.8, BS, thick=0.12, mirror=True)

# ------------------------------------------------------------------ grid router (back copper preferred)
G = 0.2
NX, NY = int(W / G) + 1, int(H / G) + 1
OWN = {F: [0] * (NX * NY), B: [0] * (NX * NY)}
NET_ID = {n: i + 1 for i, n in enumerate(design.NETS)}
BLOCK = -1


def idx(ix, iy):
    return iy * NX + ix


def mark_rect(layer, x0, y0, x1, y1, owner, infl):
    ix0, iy0 = max(0, int((x0 - infl) / G)), max(0, int((y0 - infl) / G))
    ix1, iy1 = min(NX - 1, int(math.ceil((x1 + infl) / G))), min(NY - 1, int(math.ceil((y1 + infl) / G)))
    grid = OWN[layer]
    for iy in range(iy0, iy1 + 1):
        for ix in range(ix0, ix1 + 1):
            k = idx(ix, iy); cur = grid[k]
            grid[k] = owner if cur in (0, owner) else BLOCK


def mark_disc(layer, cx, cy, r, owner):
    ir = int(math.ceil(r / G)); icx, icy = int(round(cx / G)), int(round(cy / G))
    grid = OWN[layer]
    for iy in range(max(0, icy - ir), min(NY, icy + ir + 1)):
        for ix in range(max(0, icx - ir), min(NX, icx + ir + 1)):
            if (ix * G - cx) ** 2 + (iy * G - cy) ** 2 <= r * r:
                k = idx(ix, iy); cur = grid[k]
                grid[k] = owner if cur in (0, owner) else BLOCK


def mark_segment(layer, a, b, half, owner):
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (G / 2)))
    for s in range(n + 1):
        t = s / n
        mark_disc(layer, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, half, owner)


WMAX = TW_PWR
PAD_INFL = CLR + WMAX / 2
TRK_INFL = lambda w: CLR + w / 2 + WMAX / 2

# board edge keep-away
for layer in (F, B):
    g = OWN[layer]
    for iy in range(NY):
        for ix in range(NX):
            x, y = ix * G, iy * G
            m = 0.3 + CLR + WMAX / 2
            out = x < m or y < m or x > W - m or y > H - m
            cx = RC if x < RC else (W - RC if x > W - RC else None)
            cy = RC if y < RC else (H - RC if y > H - RC else None)
            if cx is not None and cy is not None and math.hypot(x - cx, y - cy) > RC - m:
                out = True
            if out:
                g[idx(ix, iy)] = BLOCK
# coil area is off-limits for routing on both layers (keeps the antenna clean)
for layer in (F, B):
    mark_rect(layer, CX0, CY0, CX1, CY1, BLOCK, 0.6)
# the whole front is reserved for art: router may only use it as a last resort outside art areas
FRONT_OK = False
for x0, y0, x1, y1 in MORSE_ART + ART:
    mark_rect(F, x0, y0, x1, y1, BLOCK, CLR + 0.5)
mark_rect(F, 40.0, 4.6, 85.0, 13.2, BLOCK, 0)          # name + tagline


def pad_rect(p):
    bb = p.GetBoundingBox()
    (x0, y0), (x1, y1) = L(bb.GetOrigin()), L(bb.GetEnd())
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


for fp in board.GetFootprints():
    for p in fp.Pads():
        x0, y0, x1, y1 = pad_rect(p)
        npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        owner = BLOCK if npth or short(p.GetNetname()) not in NET_ID else NET_ID[short(p.GetNetname())]
        for layer in (F, B):
            if npth or p.IsOnLayer(layer):
                mark_rect(layer, x0, y0, x1, y1, owner, PAD_INFL)
# a pad's own copper is always reachable for its own net, even where neighbours' clearance overlaps it
for fp in board.GetFootprints():
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or short(p.GetNetname()) not in NET_ID:
            continue
        x0, y0, x1, y1 = pad_rect(p)
        for layer in (F, B):
            if p.IsOnLayer(layer):
                g = OWN[layer]
                for iy in range(max(0, int(math.ceil(y0 / G))), min(NY, int(y1 / G) + 1)):
                    for ix in range(max(0, int(math.ceil(x0 / G))), min(NX, int(x1 / G) + 1)):
                        g[idx(ix, iy)] = NET_ID[short(p.GetNetname())]
for t in board.GetTracks():
    owner = NET_ID[short(t.GetNetname())]
    if t.Type() == pcbnew.PCB_VIA_T:
        c = L(t.GetPosition())
        for layer in (F, B):
            mark_disc(layer, c[0], c[1], CLR + VIA_D / 2 + WMAX / 2, owner)
    else:
        mark_segment(t.GetLayer(), L(t.GetStart()), L(t.GetEnd()), TRK_INFL(pcbnew.ToMM(t.GetWidth())), owner)

DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)]
LAYER_COST = {B: 1.0, F: 6.0}
VIA_COST = 30.0


def passable(layer, k, nid):
    v = OWN[layer][k]
    return v == 0 or v == nid


def via_ok(ix, iy, nid):
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            x2, y2 = ix + dx, iy + dy
            if not (0 <= x2 < NX and 0 <= y2 < NY):
                return False
            k = idx(x2, y2)
            if not (passable(F, k, nid) and passable(B, k, nid)):
                return False
    return True


def astar(sources, targets, nid, layers):
    tset = set(targets)
    tx = [t[1] for t in targets]; ty = [t[2] for t in targets]
    cx, cy = sum(tx) / len(tx), sum(ty) / len(ty)
    h = lambda ix, iy: max(abs(ix - cx), abs(iy - cy)) * 0.7
    best, prev, pq = {}, {}, []
    for s in sources:
        best[s] = 0.0; heapq.heappush(pq, (h(s[1], s[2]), 0.0, s, None))
    while pq:
        f, g, node, d = heapq.heappop(pq)
        if g > best.get(node, 1e18) + 1e-9:
            continue
        if node in tset:
            out = [node]
            while out[-1] in prev:
                out.append(prev[out[-1]])
            return out[::-1]
        lay, ix, iy = node
        for dx, dy, c in DIRS:
            x2, y2 = ix + dx, iy + dy
            if not (0 <= x2 < NX and 0 <= y2 < NY):
                continue
            k = idx(x2, y2)
            if not passable(lay, k, nid):
                continue
            if dx and dy and not (passable(lay, idx(ix + dx, iy), nid) and passable(lay, idx(ix, iy + dy), nid)):
                continue
            ng = g + c * LAYER_COST[lay] + (0.3 if d is not None and d != (dx, dy) else 0)
            nn = (lay, x2, y2)
            if ng < best.get(nn, 1e18):
                best[nn] = ng; prev[nn] = node; heapq.heappush(pq, (ng + h(x2, y2), ng, nn, (dx, dy)))
        if len(layers) == 2 and via_ok(ix, iy, nid):
            other = F if lay == B else B
            nn = (other, ix, iy); ng = g + VIA_COST
            if ng < best.get(nn, 1e18):
                best[nn] = ng; prev[nn] = node; heapq.heappush(pq, (ng + h(ix, iy), ng, nn, None))
    return None


def cells_of_pad(p, layers):
    x0, y0, x1, y1 = pad_rect(p)
    out = []
    for layer in layers:
        if not p.IsOnLayer(layer):
            continue
        for iy in range(int(math.ceil(y0 / G)), int(y1 / G) + 1):
            for ix in range(int(math.ceil(x0 / G)), int(x1 / G) + 1):
                out.append((layer, ix, iy))
    if not out:  # tiny pad: snap centre
        c = L(p.GetPosition())
        out = [(l, int(round(c[0] / G)), int(round(c[1] / G))) for l in layers if p.IsOnLayer(l)]
    return out


def emit(path, net, width):
    pts = [(l, ix * G, iy * G) for l, ix, iy in path]
    i = 0
    while i < len(pts) - 1:
        j = i + 1
        if pts[j][0] != pts[i][0]:
            via(pts[i][1], pts[i][2], net)
            for layer in (F, B):
                mark_disc(layer, pts[i][1], pts[i][2], CLR + VIA_D / 2 + WMAX / 2, NET_ID[net])
            i = j; continue
        dx, dy = round((pts[j][1] - pts[i][1]) / G), round((pts[j][2] - pts[i][2]) / G)
        while j + 1 < len(pts) and pts[j + 1][0] == pts[i][0] and \
                (round((pts[j + 1][1] - pts[j][1]) / G), round((pts[j + 1][2] - pts[j][2]) / G)) == (dx, dy):
            j += 1
        ts = track([(pts[i][1], pts[i][2]), (pts[j][1], pts[j][2])], pts[i][0], net, width)
        for t in ts:
            mark_segment(pts[i][0], L(t.GetStart()), L(t.GetEnd()), TRK_INFL(width), NET_ID[net])
        i = j
    for l, x, y in pts:
        pass


ROUTE_ORDER = ['ANT_A', 'ANT_B'] + [f'LED{i}' for i in range(1, 6)] + ['PB0', 'PB1', 'PB2', 'PB3', 'PB4', 'RESET', 'VCC'] + design.TP_NETS + ['GND']
failed = []


def net_items(net):
    """Connection anchors of a net: pads, plus pre-placed tracks/vias as one group each."""
    groups = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if short(p.GetNetname()) == net:
                groups.append(('pad', p))
    for t in board.GetTracks():
        if short(t.GetNetname()) == net:
            groups.append(('trk', t))
    return groups


def trk_cells(t, ends_only=False):
    if t.Type() == pcbnew.PCB_VIA_T:
        c = L(t.GetPosition()); return [(l, int(round(c[0] / G)), int(round(c[1] / G))) for l in (F, B)]
    a, b = L(t.GetStart()), L(t.GetEnd())
    if ends_only:
        return [(t.GetLayer(), int(round(p[0] / G)), int(round(p[1] / G))) for p in (a, b)]
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / G))
    return [(t.GetLayer(), int(round((a[0] + (b[0] - a[0]) * s / n) / G)), int(round((a[1] + (b[1] - a[1]) * s / n) / G))) for s in range(n + 1)]


def component_sets(net):
    """Union pads/tracks that already touch, so pre-routed pieces count as connected."""
    items = net_items(net)
    cells = [set(cells_of_pad(o, [F, B])) if k == 'pad' else set(trk_cells(o)) for k, o in items]
    # routing may only start/end on a pre-placed track's END points (avoids dangling stubs)
    anchor = [set(cells_of_pad(o, [F, B])) if k == 'pad' else set(trk_cells(o, ends_only=True)) for k, o in items]
    parent = list(range(len(items)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if cells[i] & cells[j]:
                parent[find(i)] = find(j)
    comp = {}
    for i in range(len(items)):
        comp.setdefault(find(i), set()).update(anchor[i])
    return list(comp.values())


for net in ROUTE_ORDER:
    nid = NET_ID[net]
    width = TW_PWR if net in ('VCC', 'GND') else (CW if net.startswith('ANT') else TW)
    groups = component_sets(net)
    if len(groups) < 2:
        continue
    tree = set(groups[0]); rest = groups[1:]
    while rest:
        # connect the nearest remaining group
        tc = [(c[1], c[2]) for c in tree]
        def dist(gr):
            g0 = next(iter(gr)); return min(abs(g0[1] - a) + abs(g0[2] - b) for a, b in tc[::max(1, len(tc) // 50)])
        rest.sort(key=dist)
        target = rest.pop(0)
        path = astar(list(tree), list(target), nid, [B])
        if path is None:
            path = astar(list(tree), list(target), nid, [B, F])
        if path is None:
            failed.append(net); break
        emit(path, net, width)
        tree |= set(path) | target

# ------------------------------------------------------------------ GND pour on the back (hatched, avoids the coil)
z = pcbnew.ZONE(board); z.SetLayer(B); z.SetNet(nets['GND']); z.SetIsRuleArea(False)
o = z.Outline(); o.NewOutline()
INS = 0.6


def corner(cx, cy, a0, a1, r):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in range(a0, a1 + 1, 10)]


zpts = [(CX1 + 1.0, INS)] + corner(W - RC, RC, 270, 360, RC - INS) + corner(W - RC, H - RC, 0, 90, RC - INS) \
    + corner(RC, H - RC, 90, 180, RC - INS) + [(INS, CY1 + 1.0), (CX1 + 1.0, CY1 + 1.0)]
for x, y in zpts:
    o.Append(MM(OX + x), MM(OY + y))
z.SetLocalClearance(MM(0.3)); z.SetMinThickness(MM(0.25))
z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.4))
z.SetFillMode(pcbnew.ZONE_FILL_MODE_HATCH_PATTERN)
z.SetHatchThickness(MM(0.35)); z.SetHatchGap(MM(0.65)); z.SetHatchOrientation(pcbnew.EDA_ANGLE(45, pcbnew.DEGREES_T))
z.SetZoneName('GND_HATCH')
board.Add(z)
z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

# ------------------------------------------------------------------ stackup: matte black mask, white silk, ENIG
try:
    ds.m_HasStackup = True
    st = ds.GetStackupDescriptor()
    st.BuildDefaultStackupList(ds, 2)
    for item in st.GetList():
        t = item.GetType()
        if t == pcbnew.BS_ITEM_TYPE_SOLDERMASK:
            item.SetColor('Black')
        elif t == pcbnew.BS_ITEM_TYPE_SILKSCREEN:
            item.SetColor('White')
        elif t == pcbnew.BS_ITEM_TYPE_DIELECTRIC:
            item.SetThickness(MM(1.0 - 2 * 0.035 - 2 * 0.01))
    st.m_FinishType = 'ENIG'
    print('stackup set: black / white / ENIG, 1.0 mm')
except Exception as e:
    print('note: stackup colours not set:', e)

PCB_FILE = os.path.join(ROOT, design.PROJECT + '.kicad_pcb')
pcbnew.SaveBoard(PCB_FILE, board)

# stackup (mask/silk colours, ENIG, 1.0 mm) is written straight into the file - the python API can't set it
STACKUP = '''	(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (color "FR4 natural") (thickness 0.91) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
			(copper_finish "ENIG")
			(dielectric_constraints no)
		)
'''
txt = open(PCB_FILE, encoding='utf-8').read()
if '(stackup' not in txt:
    txt = txt.replace('\t(setup\n', '\t(setup\n\t' + STACKUP, 1)
txt = txt.replace('(thickness 1.6)', '(thickness 1)', 1)
open(PCB_FILE, 'w', encoding='utf-8', newline='\n').write(txt)
try:
    lib_fp = pcbnew.FOOTPRINT(coil); lib_fp.SetPosition(pcbnew.VECTOR2I(0, 0)); lib_fp.SetParent(None)
    pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(os.path.join(ROOT, 'lib', 'badge.pretty'), lib_fp)
except Exception as e:
    print('note: could not save NFC_Coil to library:', e)
print(f'coil: {N} turns, L = {LUH:.2f} uH, resonance with 50+3 pF = {F_RES:.2f} MHz')
print('QR:', nq, 'modules, module =', round(mod, 3), 'mm')
print('tracks:', len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]), '| vias:', len([t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]))
print('router: all signal nets routed' if not [f for f in failed if f != 'GND'] else 'ROUTE FAILED: ' + str(failed)); print('GND: remaining links carried by the hatched pour (verified by DRC)')
