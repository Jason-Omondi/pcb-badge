"""Builds the README animations from KiCad 3D renders:
  media/badge_spin.gif   the card turning around (front -> back -> front)
  media/badge_blink.gif  the five LEDs playing the firmware's Morse message with its real timing

Usage:  py tools/make_media.py <path to kicad-cli.exe>
Needs Pillow (py -m pip install Pillow). The Morse timing is read from firmware/main.c, so it always matches."""
import os, re, sys, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import design

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, design.PROJECT + '.kicad_pcb')
OUT = os.path.join(ROOT, 'media')
KICAD_CLI = sys.argv[1] if len(sys.argv) > 1 else 'kicad-cli'
BG = (13, 17, 23)              # GitHub dark; reads as a "card" on the light theme too
GOLD = (242, 205, 46)
CARD_W, CARD_H = 85.6, 54.0
LED_X, LED_Y = [46, 54, 62, 70, 78], 16.5   # mm from the card's top-left corner (gen_pcb.py)


def render(path, w, h, rotate=None, side='top', perspective=True, zoom=0.9):
    cmd = [KICAD_CLI, 'pcb', 'render', '--side', side, '--quality', 'high', '--use-board-stackup-colors',
           '--background', 'transparent', '--width', str(w), '--height', str(h), '--zoom', str(zoom), '-o', path]
    if perspective:
        cmd.append('--perspective')
    if rotate:
        cmd += ['--rotate', rotate]
    subprocess.run(cmd + [PCB], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return Image.open(path).convert('RGBA')


def centered(im, size):
    """Place the board in the middle of a size canvas (the renderer drifts it sideways when rotated)."""
    box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    canvas = Image.new('RGBA', size, BG + (255,))
    if box:
        part = im.crop(box)
        canvas.alpha_composite(part, ((size[0] - part.width) // 2, (size[1] - part.height) // 2))
    return canvas


def to_gif(frames, durations, path):
    # one shared palette learned from a strip of distinct frames, so colours don't flicker between frames
    uniq = list({id(f): f for f in frames}.values())
    pick = uniq[::max(1, len(uniq) // 8)][:8]
    w, h = pick[0].size
    strip = Image.new('RGB', (w, h * len(pick)))
    for i, f in enumerate(pick):
        strip.paste(f.convert('RGB'), (0, i * h))
    pal = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [f.convert('RGB').quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=durations, loop=0, optimize=True, disposal=1)
    print(f'{os.path.relpath(path, ROOT)}: {len(frames)} frames, {sum(durations) / 1000:.1f} s, '
          f'{os.path.getsize(path) / 1e6:.2f} MB')


def spin(tmp, tilt=-22, steps=30):
    """Turntable: the card tilted towards the camera, turning front -> back -> front with eased motion."""
    import math
    size = (800, 480)
    angles = []
    for half in (0, 180):
        for i in range(steps):
            t = i / steps
            angles.append(round(half + 180 * (1 - math.cos(math.pi * t)) / 2, 1))   # ease in/out
    cache, frames, durs = {}, [], []
    for a in angles:
        if a not in cache:
            im = render(os.path.join(tmp, f'spin_{a:05.1f}.png'), 1000, 640, rotate=f'{tilt},{a},0')
            cache[a] = centered(im, size)
        frames.append(cache[a])
        durs.append(1500 if a in (0, 180) else 40)   # rest on the front and on the back
    to_gif(frames, durs, os.path.join(OUT, 'badge_spin.gif'))


def morse_schedule():
    """Replays firmware/main.c: returns [(leds_on, ms, letter_index)] for one sweep + one message + word gap."""
    src = open(os.path.join(ROOT, 'firmware', 'main.c'), encoding='utf-8').read()
    unit = int(re.search(r'#define UNIT_MS\s+(\d+)', src).group(1))
    msg = re.search(r'MESSAGE\[\] PROGMEM = "([^"]+)"', src).group(1).upper()
    table = ''.join(re.findall(r'"([^"]*)"', re.search(r'MORSE\[\] PROGMEM =(.*?);', src, re.S).group(1)))
    code = {rec[0]: rec[1:] for rec in table.split('|') if rec}
    ev = [((i,), 70, -1) for i in range(5)] + [((), 400, -1)]                       # sweep()
    for k, ch in enumerate(msg):
        for s in code[ch]:
            ev += [((0, 1, 2, 3, 4), unit * (1 if s == '.' else 3), k), ((), unit, k)]
        ev.append(((), unit * 2, k))
    ev.append(((), unit * 4, -1))                                                    # word gap
    merged = []                                                                      # join equal frames
    for on, ms, k in ev:
        if merged and merged[-1][0] == on and merged[-1][2] == k:
            merged[-1] = (on, merged[-1][1] + ms, k)
        else:
            merged.append((on, ms, k))
    return msg, merged


def blink(tmp):
    msg, sched = morse_schedule()
    base = render(os.path.join(tmp, 'front.png'), 1600, 1040, perspective=False, zoom=1.0)
    alpha = base.getchannel('A')
    box = alpha.point(lambda a: 255 if a > 8 else 0).getbbox()       # card + its soft shadow
    edge = alpha.point(lambda a: 255 if a > 128 else 0).getbbox()    # the card itself
    card = base.crop(box)
    s = 900 / card.width
    card = card.resize((900, round(card.height * s)), Image.LANCZOS)
    px = (edge[2] - edge[0]) * s / CARD_W                            # pixels per mm
    ox, oy = (edge[0] - box[0]) * s, (edge[1] - box[1]) * s           # card corner inside the crop
    W, H = 980, card.height + 140
    font = ImageFont.truetype('bahnschrift.ttf', 34) if os.name == 'nt' else ImageFont.load_default()
    small = ImageFont.truetype('bahnschrift.ttf', 20) if os.name == 'nt' else ImageFont.load_default()

    # one glow sprite, reused for every LED
    r = int(4.2 * px)
    glow = Image.new('RGBA', (4 * r, 4 * r), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([r, r, 3 * r, 3 * r], fill=(255, 40, 30, 200))
    glow = glow.filter(ImageFilter.GaussianBlur(r * 0.45))
    g = ImageDraw.Draw(glow)
    c = 2 * r
    g.rounded_rectangle([c - 0.45 * px, c - 0.8 * px, c + 0.45 * px, c + 0.8 * px], radius=3, fill=(255, 235, 225, 255))

    cache, frames, durs = {}, [], []
    for on, ms, k in sched:
        key = (on, k)
        if key not in cache:
            f = Image.new('RGBA', (W, H), BG + (255,))
            f.alpha_composite(card, ((W - card.width) // 2, 30))
            for i in on:
                x = (W - card.width) // 2 + ox + LED_X[i] * px
                y = 30 + oy + LED_Y * px
                f.alpha_composite(glow, (round(x - c), round(y - c)))
            d = ImageDraw.Draw(f)
            spaced = [ch for ch in msg]
            widths = [d.textlength(ch, font=font) + 18 for ch in spaced]
            x = (W - sum(widths)) / 2
            ty = 30 + card.height + 32
            for j, ch in enumerate(spaced):
                col = GOLD if j == k else (110, 118, 129)
                d.text((x, ty), ch, font=font, fill=col)
                x += widths[j]
            d.text((W / 2, ty + 58), 'GitHub handle in Morse  //  ITU timing, 1 unit = 120 ms', font=small,
                   fill=(110, 118, 129), anchor='mm')
            cache[key] = f
        frames.append(cache[key])
        durs.append(ms)
    to_gif(frames, durs, os.path.join(OUT, 'badge_blink.gif'))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        which = sys.argv[2:] or ['blink', 'spin']
        if 'blink' in which:
            blink(tmp)
        if 'spin' in which:
            spin(tmp)
