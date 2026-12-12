from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
import os, sys
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

def text_path(fontfile, text, size, x=0, y=0, tracking=0):
    f = TTFont(fontfile); gs = f.getGlyphSet(); cmap = f.getBestCmap(); upm = f["head"].unitsPerEm
    s = size / upm; pen = SVGPathPen(gs); cx = x
    for ch in text:
        g = cmap[ord(ch)]
        tp = TransformPen(pen, (s, 0, 0, -s, cx, y))
        gs[g].draw(tp)
        cx += gs[g].width * s + tracking
    return pen.getCommands(), cx

INK_L, BLUE_L = "#161616", "#24409A"
INK_D, BLUE_D = "#ECECEA", "#8FA6E8"

# Symbol on a 48 grid: an A whose crossbar is the arc of a roofline.
def symbol(ink, blue, ox=0, oy=0, s=1):
    return (f'<g transform="translate({ox} {oy}) scale({s})" fill="none" stroke-linejoin="miter" stroke-miterlimit="10">'
            f'<path d="M9.2 35.2 C15 19 33 19 38.8 35.2" stroke="{blue}" stroke-width="5.2"/>'
            f'<path d="M6 41 L24 7 L42 41" stroke="{ink}" stroke-width="5"/></g>')

def svg(w, h, body, title="AutoMate AI"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}"><title>{title}</title>{body}</svg>\n'

def wordmark(ink, blue, size, x, y):
    a, cx = text_path("Corben-Regular.ttf", "AutoMate", size, x, y)
    b, end = text_path("Corben-Regular.ttf", "AI", size, cx + size * 0.24, y)
    return f'<path d="{a}" fill="{ink}"/><path d="{b}" fill="{blue}"/>', end

def write(name, content):
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(content)

for variant, ink, blue in (("on-light", INK_L, BLUE_L), ("on-dark", INK_D, BLUE_D)):
    # symbol
    write(f"automate-symbol-{variant}.svg", svg(48, 48, symbol(ink, blue)))
    # horizontal: symbol 36 + wordmark
    size = 26
    wm, end = wordmark(ink, blue, size, 50, 31)
    w = int(end + 4)
    write(f"automate-logo-horizontal-{variant}.svg", svg(w, 48, symbol(ink, blue) + wm))
    # primary: symbol over wordmark
    size = 34
    _, end = wordmark(ink, blue, size, 0, 0)
    W = int(end) + 8
    wm, _ = wordmark(ink, blue, size, 4, 108)
    write(f"automate-logo-primary-{variant}.svg", svg(W, 124, symbol(ink, blue, ox=(W - 72) / 2, oy=0, s=1.5) + wm))
# compact: symbol only, tight, with a little bolder weight for tiny sizes
for variant, ink, blue in (("on-light", INK_L, BLUE_L), ("on-dark", INK_D, BLUE_D)):
    body = (f'<g fill="none" stroke-linejoin="miter" stroke-miterlimit="10">'
            f'<path d="M9 36 C15 19 33 19 39 36" stroke="{blue}" stroke-width="5"/>'
            f'<path d="M5 42 L24 6 L43 42" stroke="{ink}" stroke-width="6.5"/></g>')
    write(f"automate-compact-{variant}.svg", svg(48, 48, body))
# app icon / favicon: blue square, white A, pale arc
icon = (f'<rect width="48" height="48" rx="10" fill="{BLUE_L}"/>'
        f'<g fill="none" stroke-linejoin="miter"><path d="M14.4 33.2 C19 21 29 21 33.6 33.2" stroke="#B9C6F2" stroke-width="4.4"/>'
        f'<path d="M10.5 38.5 L24 11 L37.5 38.5" stroke="#fff" stroke-width="5"/></g>')
write("automate-app-icon.svg", svg(48, 48, icon))
write("favicon.svg", svg(48, 48, icon))
# mono (single colour, currentColor) for embedding
write("automate-symbol-mono.svg", svg(48, 48, '<g fill="none" stroke="currentColor" stroke-linejoin="miter"><path stroke-width="5.2" d="M9.2 35.2 C15 19 33 19 38.8 35.2"/><path stroke-width="5" d="M6 41 L24 7 L42 41"/></g>'))
print("ok", os.listdir(OUT))
