import sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
FD = sys.argv[1]; OUT = sys.argv[2]
fonts = {'serif': TTFont(f'{FD}/bodoni.ttf'), 'sans': TTFont(f'{FD}/mont.ttf')}

def text_path(font, s, size, spacing, x, y, anchor='middle'):
    f = fonts[font]; gs = f.getGlyphSet(); cmap = f.getBestCmap(); upm = f['head'].unitsPerEm
    k = size / upm; hm = f['hmtx']
    names = [cmap[ord(c)] for c in s]
    widths = [hm[n][0] * k for n in names]
    total = sum(widths) + spacing * (len(s) - 1)
    cx = x - total / 2 if anchor == 'middle' else x
    pen = SVGPathPen(gs)
    for n, w in zip(names, widths):
        gs[n].draw(TransformPen(pen, (k, 0, 0, -k, cx, y)))
        cx += w + spacing
    return pen.getCommands(), total

MARK_DEFS = '''
 <filter id="wood" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="0.16 0.004" numOctaves="4" seed="7"/>
  <feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  1.6 0 0 0 -0.35"/>
  <feComponentTransfer><feFuncA type="table" tableValues="0 .85"/></feComponentTransfer>
 </filter>
 <linearGradient id="woodbase" x1="0" x2="1"><stop offset="0" stop-color="#a5591f"/><stop offset=".5" stop-color="#8a4514"/><stop offset="1" stop-color="#6e3510"/></linearGradient>
 <clipPath id="arches">
  <path d="M-200 200 V-20 A60 60 0 0 1 -80 -20 V200 Z"/>
  <path d="M-70 200 V-110 A70 70 0 0 1 70 -110 V200 Z"/>
  <path d="M80 200 V-20 A60 60 0 0 1 200 -20 V200 Z"/>
 </clipPath>
 <mask id="lines" maskUnits="userSpaceOnUse" x="-220" y="-200" width="440" height="420">
  <rect x="-220" y="-200" width="440" height="420" fill="#fff"/>
  <g fill="none" stroke="#000" stroke-width="10">
   <path d="M-170 210 V-20 A30 30 0 0 1 -110 -20 V210"/>
   <path d="M-38 210 V-110 A38 38 0 0 1 38 -110 V210"/>
   <path d="M110 210 V-20 A30 30 0 0 1 170 -20 V210"/>
  </g>
 </mask>'''
MARK = '''<g mask="url(#lines)"><g clip-path="url(#arches)">
   <rect x="-210" y="-190" width="420" height="400" fill="url(#woodbase)"/>
   <rect x="-210" y="-190" width="420" height="400" filter="url(#wood)" fill="#000"/>
  </g></g>'''
# mark spans x -200..200, y -180..200

def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{MARK_DEFS}</defs>{body}</svg>'

def write(name, content):
    open(f'{OUT}/{name}.svg', 'w').write(content)

for variant, ink in (('dark', '#111111'), ('white', '#ffffff')):
    # vertical
    t1, _ = text_path('serif', 'ROYAL', 160, 18, 600, 720)
    t2, _ = text_path('sans', 'MEBEL · FURNITURE', 44, 20, 600, 810)
    write(f'royal_vertical_{variant}', svg(1200, 880,
        f'<g transform="translate(600 270)">{MARK}</g><path d="{t1}" fill="{ink}"/><path d="{t2}" fill="{ink}"/>'))
    # horizontal
    t1, w1 = text_path('serif', 'ROYAL', 170, 16, 470, 250, anchor='start')
    t2, w2 = text_path('sans', 'MEBEL · FURNITURE', 38, 14, 474, 330, anchor='start')
    W = int(470 + max(w1, w2) + 60)
    write(f'royal_horizontal_{variant}', svg(W, 420,
        f'<g transform="translate(220 210) scale(.95)">{MARK}</g><path d="{t1}" fill="{ink}"/><path d="{t2}" fill="{ink}"/>'))
write('royal_icon', svg(480, 480, f'<g transform="translate(240 250)">{MARK}</g>'))
# avatar (square, background)
t1, _ = text_path('serif', 'ROYAL', 140, 16, 540, 760)
t2, _ = text_path('sans', 'MEBEL', 42, 24, 540, 840)
write('royal_avatar_1080', svg(1080, 1080,
    f'<rect width="1080" height="1080" fill="#fefefe"/><g transform="translate(540 400) scale(.95)">{MARK}</g><path d="{t1}" fill="#111"/><path d="{t2}" fill="#111"/>'))
