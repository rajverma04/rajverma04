#!/usr/bin/env python3
"""Generates every animated SVG used by README.md.

Edit the content below, then run:  python tools/build-assets.py   (needs: pip install fonttools brotli)

All assets share one brand system — colors, motion and three embedded typefaces (subset per file,
so they render identically on every OS):
  TZ Display = Unbounded · TZ Sans = Space Grotesk · TZ Mono = JetBrains Mono   (fonts: tools/fonts, OFL)
"""
import base64
import html
import io
import math
import os
import random
import re

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'assets')
FONT_DIR = os.path.join(HERE, 'fonts')



# ── Brand tokens ──────────────────────────────────────────────────────────────
BODY = '#0a0614'
LINE, V, M, C, G, A = '#2b1a4a', '#8b3dff', '#ff3df2', '#22e4ff', '#5cffb0', '#ffb547'
TXT, MUT, DIM = '#f5efff', '#cfc4ea', '#a493cc'


def tc(col):
    """Text-safe tint: deep violet is too dark for small text on the dark cards."""
    return '#bf9bff' if col == V else col

FONTS = {  # key: (family, weight, file)
    'd8': ('TZ Display', 800, 'Unbounded-ExtraBold.ttf'),
    'd5': ('TZ Display', 500, 'Unbounded-Medium.ttf'),
    's4': ('TZ Sans', 400, 'SpaceGrotesk-Regular.ttf'),
    's6': ('TZ Sans', 600, 'SpaceGrotesk-SemiBold.ttf'),
    'm4': ('TZ Mono', 400, 'JetBrainsMono-Regular.ttf'),
    'm7': ('TZ Mono', 700, 'JetBrainsMono-Bold.ttf'),
}
CLASS_FAMILY = {'d': 'TZ Display', 's': 'TZ Sans', 'm': 'TZ Mono'}
FALLBACK = {'d': "'Segoe UI Black', 'Arial Black', sans-serif",
            's': "'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
            'm': "Consolas, Menlo, 'DejaVu Sans Mono', monospace"}

BASE_CSS = (
    ''.join(f".{k}{{font-family:'{CLASS_FAMILY[k]}',{FALLBACK[k]}}}" for k in 'dsm') +
    '@keyframes run{to{stroke-dashoffset:-1000}}'
    '@keyframes pulse{0%,100%{opacity:1}50%{opacity:.2}}'
    '@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}'
    '.pulse{animation:pulse 1.6s ease-in-out infinite}'
)

COMMON_DEFS = f'''<linearGradient id="brand" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{C}"/><stop offset=".5" stop-color="{V}"/><stop offset="1" stop-color="{M}"/></linearGradient>
<linearGradient id="hot" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{C}"/><stop offset=".45" stop-color="#b98cff"/><stop offset="1" stop-color="{M}"/></linearGradient>
<linearGradient id="card" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#140a29"/><stop offset="1" stop-color="#080411"/></linearGradient>
<linearGradient id="ink" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#cdb2ff"/></linearGradient>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="grain" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .07 0"/></filter>'''


# ── Fonts: measuring + per-file subsetting ────────────────────────────────────
_tt = {}


def tt(k):
    if k not in _tt:
        _tt[k] = TTFont(os.path.join(FONT_DIR, FONTS[k][2]))
    return _tt[k]


def measure(text, k, size, ls=0.0):
    f = tt(k)
    cmap, hm, upm = f.getBestCmap(), f['hmtx'], f['head'].unitsPerEm
    return sum(hm[cmap.get(ord(ch), cmap[32])][0] for ch in text) * size / upm + ls * len(text)


def fit(text, k, size, ls, maxw, where):
    w = measure(text, k, size, ls)
    if w > maxw:
        print(f'  ! overflow in {where}: "{text}" {w:.0f}px > {maxw:.0f}px')
    return w


def cap_height(k, size):
    return tt(k)['OS/2'].sCapHeight * size / tt(k)['head'].unitsPerEm


def font_faces(body):
    used = set()
    for cls in re.findall(r'class="([^"]*)"', body):
        used.update(c for c in cls.split() if c in CLASS_FAMILY)
    chars = set(' ')
    for t in re.findall(r'>([^<>]+)<', body):
        chars.update(html.unescape(t))
    css = ''
    for k, (fam, wt, file) in FONTS.items():
        if not any(CLASS_FAMILY[c] == fam for c in used):
            continue
        opts = Options()
        opts.flavor = 'woff2'
        opts.layout_features = ['kern', 'liga', 'calt']
        opts.name_IDs = []
        opts.hinting = False
        f = TTFont(os.path.join(FONT_DIR, file))
        sub = Subsetter(opts)
        sub.populate(text=''.join(chars))
        sub.subset(f)
        f.flavor = 'woff2'
        buf = io.BytesIO()
        f.save(buf)
        css += (f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                f"src:url(data:font/woff2;base64,{base64.b64encode(buf.getvalue()).decode()}) format('woff2')}}")
    return css


def esc(s):
    return html.escape(s, quote=False)


def doc(w, h, body, css='', defs=''):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">\n'
            f'<style>{font_faces(body)}{BASE_CSS}{css}</style>\n<defs>{COMMON_DEFS}{defs}</defs>\n{body}\n</svg>\n')


def write(name, content):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)
    print(f'  {name:<22} {len(content) / 1024:6.1f} KB')


# ── Shared pieces ─────────────────────────────────────────────────────────────
def card(x, y, w, h, rx=22, delay=0.0, dur=8, fill='url(#card)'):
    """Glass card with a comet of light orbiting its border."""
    r = f'x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{rx}"'
    return (f'<rect {r} fill="{fill}" stroke="{LINE}"/>'
            f'<rect {r} pathLength="1000" stroke="url(#brand)" stroke-width="2" stroke-linecap="round" '
            f'stroke-dasharray="70 930" style="animation:run {dur}s linear -{delay:.2f}s infinite"/>')


def hexmark(cx, cy, r, label='RV'):
    pts = ' '.join(f'{cx + r * math.cos(math.radians(-90 + 60 * k)):.1f},{cy + r * math.sin(math.radians(-90 + 60 * k)):.1f}'
                   for k in range(6))
    size = r * .6
    return (f'<circle cx="{cx}" cy="{cy}" r="{r * 1.38:.1f}" stroke="url(#brand)" stroke-width="1.2" stroke-dasharray="3 7" opacity=".7">'
            f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="14s" repeatCount="indefinite"/></circle>'
            f'<polygon points="{pts}" fill="#0f0820" stroke="url(#brand)" stroke-width="2"/>'
            f'<text x="{cx}" y="{cy + cap_height("d8", size) / 2:.1f}" text-anchor="middle" class="d" font-size="{size:.1f}" font-weight="800" fill="url(#ink)">{label}</text>')


ICONS = {  # drawn in a 44×44 box
    'flame': f'<path d="M22 7c4 6 10 9.5 10 17.5a10 10 0 0 1-20 0c0-5 3-7.5 5-10.5 1 3 2 4.5 4 4.5-1-4 0-8.5 1-11.5z" stroke="{A}" stroke-width="2" stroke-linejoin="round"><animate attributeName="opacity" values="1;.55;1;.8;1" dur="1.2s" repeatCount="indefinite"/></path>',
    'play': f'<rect x="9" y="12" width="26" height="20" rx="5" stroke="{C}" stroke-width="2"/><path d="M19 17.5v9l7.5-4.5z" fill="{C}"/>',
    'layers': f'<path d="M22 9l13 7-13 7-13-7z" stroke="{V}" stroke-width="2" stroke-linejoin="round"/><path d="M9 22l13 7 13-7M9 28l13 7 13-7" stroke="{M}" stroke-width="2" stroke-linejoin="round"/>',
    'crown': f'<path d="M9 31l2-16 7 6 4-10 4 10 7-6 2 16z" stroke="{G}" stroke-width="2" stroke-linejoin="round"/><circle cx="22" cy="25" r="2" fill="{G}"/>',
    'cap': f'<path d="M5 18l17-8 17 8-17 8z" stroke="{V}" stroke-width="2" stroke-linejoin="round"/><path d="M12 22v7c3 3 7 4 10 4s7-1 10-4v-7M37 19v9" stroke="{V}" stroke-width="2" stroke-linecap="round"/>',
    'blueprint': f'<rect x="9" y="9" width="26" height="26" rx="4" stroke="{C}" stroke-width="2"/><path d="M9 18h26M18 18v17" stroke="{C}" stroke-width="2"/><rect x="22" y="22" width="9" height="9" rx="2" fill="{C}"><animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></rect>',
    'shield': f'<path d="M22 7l13 5v9c0 8-6 13-13 16-7-3-13-8-13-16v-9z" stroke="{V}" stroke-width="2" stroke-linejoin="round"/><rect x="17" y="20" width="10" height="8" rx="2" fill="{V}"/><path d="M19 20v-3a3 3 0 0 1 6 0v3" stroke="{V}" stroke-width="2"/>',
    'bolt': f'<path d="M24 6L12 25h9l-2 13 13-20h-9z" stroke="{M}" stroke-width="2" stroke-linejoin="round"><animate attributeName="fill" values="{M};none;none" dur="1.8s" repeatCount="indefinite"/></path>',
    'target': f'<circle cx="22" cy="22" r="12" stroke="{G}" stroke-width="2"/><circle cx="22" cy="22" r="5" stroke="{G}" stroke-width="2"/><path d="M22 5v8M22 31v8M5 22h8M31 22h8" stroke="{G}" stroke-width="2"/><circle cx="22" cy="22" r="1.8" fill="{G}" class="pulse"/>',
}


def icon_tile(x, y, icon, col):
    return (f'<g transform="translate({x} {y})"><rect width="44" height="44" rx="12" fill="{col}" fill-opacity=".1" '
            f'stroke="{col}" stroke-opacity=".4"/>{ICONS[icon]}</g>')


# ── 1. HERO ───────────────────────────────────────────────────────────────────
def hero():
    W, H, HZ = 1200, 600, 420
    random.seed(7)
    roles = ['Full-Stack Development', 'Backend Systems & REST APIs',
             'React Native Mobile Apps', 'Docker Sandboxed Execution',
             'Data Structures & Algorithms', 'Open-Source Contributions']
    LH, TY = 46, 360
    n = len(roles)
    seg = 100 / n
    kf = []
    for i in range(n):
        kf.append(f'{i * seg:.3f}%{{transform:translateY({-i * LH}px)}}')
        kf.append(f'{(i + .8) * seg:.3f}%{{transform:translateY({-i * LH}px)}}')
    kf.append(f'100%{{transform:translateY({-n * LH}px)}}')
    for r in roles:
        fit(r, 's4', 27, 1, 560, 'hero ticker')

    name, NLS = 'RAJ KUMAR VERMA', 4
    NS = min(96.0, 1010 / (measure(name, 'd8', 1) + NLS * len(name) / 96))
    NB = 290
    ch = cap_height('d8', NS)
    name_attrs = f'x="600" y="{NB}" text-anchor="middle" font-size="{NS:.1f}" font-weight="800" letter-spacing="{NLS}"'

    css = (
        '.tw{animation:tw 4s ease-in-out infinite}@keyframes tw{0%,100%{opacity:.1}50%{opacity:.9}}'
        '.fl{animation:fl 4s cubic-bezier(.55,0,1,.45) infinite}'
        f'@keyframes fl{{0%{{transform:translateY(0);opacity:0}}20%{{opacity:1}}100%{{transform:translateY({H - HZ}px);opacity:1}}}}'
        '.a1{animation:d1 14s ease-in-out infinite alternate}@keyframes d1{to{transform:translate(160px,50px)}}'
        '.a2{animation:d2 17s ease-in-out infinite alternate}@keyframes d2{to{transform:translate(-180px,30px)}}'
        '.a3{animation:d3 11s ease-in-out infinite alternate}@keyframes d3{to{transform:translate(60px,60px)}}'
        '.g1{animation:g1 6s steps(1) infinite}.g2{animation:g2 6s steps(1) infinite}'
        '@keyframes g1{0%,88%{transform:translate(0);opacity:0}89%{transform:translate(-8px,2px);opacity:.9}'
        '91%{transform:translate(7px,-1px);opacity:.9}93%{transform:translate(-3px,0);opacity:.9}95%,100%{transform:translate(0);opacity:0}}'
        '@keyframes g2{0%,88%{transform:translate(0);opacity:0}89%{transform:translate(8px,-2px);opacity:.9}'
        '91%{transform:translate(-6px,2px);opacity:.9}93%{transform:translate(4px,0);opacity:.9}95%,100%{transform:translate(0);opacity:0}}'
        '.tick{animation:tick 18s infinite}@keyframes tick{' + ''.join(kf) + '}'
        '.scan{animation:scan 7s linear infinite}@keyframes scan{from{transform:translateY(-20px)}to{transform:translateY(620px)}}'
        '.bob{animation:bob 4s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-6px)}}'
        '.halo{animation:halo 4s ease-in-out infinite}@keyframes halo{50%{opacity:.35}}'
        '.e1,.e2,.e3{animation:ec 5s ease-in-out infinite}.e2{animation-delay:-.4s}.e3{animation-delay:-.8s}'
        '@keyframes ec{50%{transform:translateY(-7px)}}'
    )
    defs = f'''<clipPath id="frame"><rect width="{W}" height="{H}" rx="28"/></clipPath>
<radialGradient id="au1"><stop offset="0" stop-color="{V}" stop-opacity=".55"/><stop offset="1" stop-color="{V}" stop-opacity="0"/></radialGradient>
<radialGradient id="au2"><stop offset="0" stop-color="{M}" stop-opacity=".38"/><stop offset="1" stop-color="{M}" stop-opacity="0"/></radialGradient>
<radialGradient id="au3"><stop offset="0" stop-color="{C}" stop-opacity=".28"/><stop offset="1" stop-color="{C}" stop-opacity="0"/></radialGradient>
<radialGradient id="hz"><stop offset="0" stop-color="{M}" stop-opacity=".8"/><stop offset=".4" stop-color="{V}" stop-opacity=".35"/><stop offset="1" stop-color="{V}" stop-opacity="0"/></radialGradient>
<linearGradient id="floorFade" x1="0" y1="{HZ}" x2="0" y2="{H}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#000"/><stop offset=".35" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff"/></linearGradient>
<mask id="floorMask"><rect y="{HZ}" width="{W}" height="{H - HZ}" fill="url(#floorFade)"/></mask>
<linearGradient id="shine" x1="0" y1="0" x2="700" y2="0" gradientUnits="userSpaceOnUse" spreadMethod="repeat">
<stop offset="0" stop-color="#ffffff"/><stop offset=".3" stop-color="#e4d1ff"/><stop offset=".5" stop-color="#ff9cf6"/><stop offset=".7" stop-color="#e4d1ff"/><stop offset="1" stop-color="#ffffff"/>
<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="700 0" dur="5s" repeatCount="indefinite"/></linearGradient>
<linearGradient id="beam" x1="0" x2="1"><stop offset="0" stop-color="{C}" stop-opacity="0"/><stop offset=".5" stop-color="{C}"/><stop offset="1" stop-color="{M}" stop-opacity="0"/></linearGradient>
<linearGradient id="scanG" x1="0" x2="1"><stop offset="0" stop-color="{V}" stop-opacity="0"/><stop offset=".5" stop-color="#d9c2ff" stop-opacity=".55"/><stop offset="1" stop-color="{V}" stop-opacity="0"/></linearGradient>
<filter id="soft" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur stdDeviation="22"/></filter>
<clipPath id="tickClip"><rect x="0" y="{TY - 32}" width="{W}" height="44"/></clipPath>
<clipPath id="sliceA"><rect y="{NB - ch - 4:.0f}" width="{W}" height="{ch / 2 + 4:.0f}"/></clipPath>
<clipPath id="sliceB"><rect y="{NB - ch / 2 + 6:.0f}" width="{W}" height="{ch / 2:.0f}"/></clipPath>'''

    stars = ''.join(
        f'<circle cx="{random.uniform(20, 1180):.0f}" cy="{random.uniform(20, HZ - 20):.0f}" r="{random.choice([.7, 1, 1.2, 1.6])}" '
        f'fill="#fff" class="tw" style="animation-delay:-{random.uniform(0, 5):.1f}s;animation-duration:{random.uniform(2.5, 6):.1f}s"/>'
        for _ in range(80))
    radial = ''.join(f'<line x1="600" y1="{HZ}" x2="{x}" y2="{H}"/>' for x in range(-3000, 4201, 200))
    horiz = ''.join(f'<line x1="0" y1="{HZ}" x2="{W}" y2="{HZ}" class="fl" style="animation-delay:-{i * .5}s"/>' for i in range(8))
    rings = ''.join(
        f'<circle cx="600" cy="245" r="{r}" stroke="{col}" stroke-width="1" stroke-dasharray="{da}" opacity=".22">'
        f'<animateTransform attributeName="transform" type="rotate" from="0 600 245" to="{sgn * 360} 600 245" dur="{d}s" repeatCount="indefinite"/></circle>'
        for r, col, da, sgn, d in [(185, V, '2 10', 1, 40), (225, C, '60 18 4 18', -1, 60), (265, M, '1 6', 1, 90)])
    echoes = ''.join(
        f'<text {name_attrs} transform="translate(0 {-k * 13})" class="d" stroke="{col}" stroke-width="1.2" opacity="{op}"><tspan class="e{k}">{name}</tspan></text>'
        for k, col, op in [(3, M, .18), (2, V, .32), (1, C, .5)])
    ticker = ''.join(
        f'<text x="600" y="{TY + k * LH}" text-anchor="middle" class="s" font-size="27" letter-spacing="1" fill="{TXT}">{esc(t)}</text>'
        for k, t in enumerate(roles + roles[:1]))

    chips_src = [('REACT', C), ('NODE.JS', V), ('REACT NATIVE', M), ('DOCKER', C), ('DSA', G)]
    cw = [measure(t, 'm7', 12, 2) + 50 for t, _ in chips_src]
    gap = 12
    if sum(cw) + gap * (len(cw) - 1) > 1120:
        print('  ! overflow in hero chips')
    x = 600 - (sum(cw) + gap * (len(cw) - 1)) / 2
    chips = ''
    for i, ((t, col), w) in enumerate(zip(chips_src, cw)):
        chips += (f'<g class="bob" style="animation-delay:-{i * .6:.1f}s"><rect x="{x:.1f}" y="478" width="{w:.1f}" height="36" rx="18" fill="#0c0618" fill-opacity=".85" stroke="{col}" stroke-opacity=".45"/>'
                  f'<circle cx="{x + 21:.1f}" cy="496" r="4" fill="{col}" class="pulse" style="animation-delay:-{i * .3:.1f}s"/>'
                  f'<text x="{x + 34:.1f}" y="500.5" class="m" font-size="12" font-weight="700" letter-spacing="2" fill="{TXT}">{t}</text></g>')
        x += w + gap

    corners = ''.join(f'<path d="{d}" stroke="{C}" stroke-width="1.5" opacity=".6"/>' for d in
                      ['M24 60V24H60', f'M{W - 60} 24H{W - 24}V60', f'M24 {H - 60}V{H - 24}H60', f'M{W - 60} {H - 24}H{W - 24}V{H - 60}'])
    pill = 'COMPUTER SCIENCE · LPU'
    pw = measure('COMPUTER SCIENCE · LPU', 'm7', 12.5, 4) + 52
    live = 'JALANDHAR · INDIA'
    lw = measure(live, 'm4', 12, 3)

    body = f'''<g clip-path="url(#frame)">
<rect width="{W}" height="{H}" fill="#06020d"/>
<ellipse class="a1" cx="260" cy="120" rx="420" ry="230" fill="url(#au1)"/>
<ellipse class="a2" cx="980" cy="150" rx="420" ry="220" fill="url(#au2)"/>
<ellipse class="a3" cx="620" cy="30" rx="320" ry="140" fill="url(#au3)"/>
{stars}
{rings}
<ellipse cx="600" cy="{HZ}" rx="620" ry="70" fill="url(#hz)" class="halo"/>
<g mask="url(#floorMask)" stroke="{V}" stroke-width="1.2" opacity=".75">{radial}{horiz}</g>
<rect x="0" y="{HZ - 1}" width="{W}" height="2" fill="url(#beam)" opacity=".9"/>
<rect class="scan" x="0" y="0" width="{W}" height="2" fill="url(#scanG)"/>
{corners}
<g transform="translate(72 60)">{hexmark(0, 0, 16)}</g>
<text x="108" y="66" class="d" font-size="14" font-weight="500" letter-spacing="3" fill="{TXT}">RAJVERMA04</text>
<circle cx="{W - 48 - lw - 16:.1f}" cy="60" r="4.5" fill="{G}" class="pulse"/>
<text x="{W - 48}" y="64.5" text-anchor="end" class="m" font-size="12" letter-spacing="3" fill="{MUT}">{live}</text>
<rect x="{600 - pw / 2:.1f}" y="134" width="{pw:.1f}" height="36" rx="18" fill="{V}" fill-opacity=".12" stroke="url(#brand)"/>
<circle cx="{600 - pw / 2 + 22:.1f}" cy="152" r="3.5" fill="{M}" class="pulse"/>
<text x="{600 + 8}" y="156.5" text-anchor="middle" class="m" font-size="12.5" font-weight="700" letter-spacing="4" fill="#e4d1ff">{pill}</text>
<text {name_attrs} fill="{V}" filter="url(#soft)" opacity=".9" class="d halo">{name}</text>
{echoes}
<g clip-path="url(#sliceA)"><text {name_attrs} fill="{C}" class="d g1">{name}</text></g>
<g clip-path="url(#sliceB)"><text {name_attrs} fill="{M}" class="d g2">{name}</text></g>
<text {name_attrs} fill="url(#shine)" class="d">{name}</text>
<rect x="360" y="{NB + 24}" width="480" height="2" fill="url(#beam)"/>
<circle r="3.5" fill="#fff" filter="url(#glow)"><animateMotion path="M360 {NB + 25}H840" dur="3s" repeatCount="indefinite"/></circle>
<path d="M230 {TY - 10}H320M880 {TY - 10}H970" stroke="url(#beam)" stroke-width="1.5"/>
<g clip-path="url(#tickClip)"><g class="tick">{ticker}</g></g>
{chips}
<text x="40" y="{H - 36}" class="m" font-size="11" letter-spacing="3" fill="{MUT}">// BUILD · LEARN · SOLVE · CONTRIBUTE</text>
<text x="{W - 40}" y="{H - 36}" text-anchor="end" class="m" font-size="11" letter-spacing="3" fill="{MUT}">FULL-STACK · MOBILE · BACKEND</text>
<rect width="{W}" height="{H}" filter="url(#grain)"/>
</g>
<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="28" stroke="{LINE}" stroke-width="1.5"/>
<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="28" pathLength="1000" stroke="url(#brand)" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="120 880" style="animation:run 9s linear infinite"/>'''
    return doc(W, H, body, css, defs)


# ── 2. SECTION HEADERS ────────────────────────────────────────────────────────
SECTIONS = [
    ('01', 'ABOUT ME', '// developer · student · problem solver'),
    ('02', 'HIGHLIGHTS', '// competitive programming'),
    ('03', 'PROJECTS', '// mobile apps & backend systems'),
    ('04', 'TECH STACK', '// tools I build with'),
    ('05', 'OPEN SOURCE', '// contributing through code'),
    ('06', 'LIVE GRID', '// GitHub contributions · every commit'),
    ('07', "LET'S CONNECT", '// build · learn · collaborate'),
]


def header(num, title, sub, idx):
    W, H = 1200, 110
    tw = fit(title, 'd8', 28, 3, 560, 'header')
    bx = max(720, round(176 + tw + 60))
    css = (f'.sw{{animation:sw 3.2s cubic-bezier(.6,0,.4,1) infinite}}@keyframes sw{{from{{transform:translateX(0)}}to{{transform:translateX({1130 - bx + 100}px)}}}}')
    defs = (f'<linearGradient id="hb" x1="0" x2="1"><stop offset="0" stop-color="{V}" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="{M}" stop-opacity="0"/></linearGradient>'
            f'<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="{V}" opacity=".18"/></pattern>'
            f'<clipPath id="bc"><rect x="{bx}" y="40" width="{1130 - bx}" height="30"/></clipPath>')
    body = f'''{card(0, 0, W, H, 20, idx * 1.3, 10)}
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="20" fill="url(#dots)"/>
<text x="36" y="76" class="d" font-size="50" font-weight="800" fill="none" stroke="url(#brand)" stroke-width="1.3">{num}</text>
<rect x="148" y="28" width="2" height="54" fill="url(#brand)"/>
<text x="176" y="63" class="d" font-size="28" font-weight="800" letter-spacing="3" fill="url(#ink)">{esc(title)}</text>
<text x="177" y="88" class="m" font-size="13" letter-spacing="1" fill="{MUT}">{esc(sub)}</text>
<rect x="{bx}" y="54.5" width="{1130 - bx}" height="1" fill="{LINE}"/>
<g clip-path="url(#bc)"><rect class="sw" x="{bx - 100}" y="54" width="100" height="2" fill="url(#hb)" style="animation-delay:-{idx * .5}s"/></g>
<circle cx="{bx}" cy="55" r="3" fill="{V}"/>
<g transform="translate(1152 55)"><polygon points="0,-12 10.4,-6 10.4,6 0,12 -10.4,6 -10.4,-6" stroke="url(#brand)" stroke-width="1.5" fill="#0f0820">
<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="8s" repeatCount="indefinite"/></polygon>
<circle r="3" fill="{M}" class="pulse"/></g>'''
    return doc(W, H, body, css, defs)


# ── 6. TERMINAL ───────────────────────────────────────────────────────────────
def terminal():
    W, H = 1200, 500
    X0, Y0, LH = 40, 98, 34
    CW = measure('0', 'm4', 16)
    prompt = [('raj', M, 700), ('@', MUT, 400), ('dev', C, 700), (':', MUT, 400), ('~', V, 700), ('$ ', TXT, 400)]
    plen = sum(len(t) for t, _, _ in prompt)
    ok = [('■ ', G, 700)]
    lines = [
        ('cmd', 'whoami'),
        ('out', [('Raj Kumar Verma — Computer Science @ LPU', TXT, 700)]),
        ('cmd', 'cat ./focus.txt'),
        ('out', [('Full-stack development · Mobile apps · Backend systems', C, 400)]),
        ('cmd', 'ls projects/'),
        ('out', [('Freshly   CodeNexus   docker-code-executor', TXT, 400)]),
        ('cmd', 'cat ./achievements.txt'),
        ('out', [('AIR 7 · Coding Ninjas Premier League', G, 700)]),
        ('out', [('1653 · Maximum LeetCode contest rating', M, 700)]),
        ('out', [('Build. Learn. Solve. Contribute.', C, 700)]),
        ('idle', ''),
    ]

    t, ev = .8, []
    for kind, content in lines:
        if kind == 'cmd':
            s, e = t + .45, t + .45 + len(content) * .075
            ev.append((t, s, e))
            t = e + .55
        elif kind in ('out', 'bar'):
            dur = 1.8 if kind == 'bar' else .3
            ev.append((t, t, t + dur))
            t += dur + (.25 if kind == 'bar' else .5)
        else:
            ev.append((t, t, t))
    T = t + 5
    D = t + 1.5  # start offset: first frame shows the finished session
    pct = lambda s: f'{s / T * 100:.3f}%'

    css = (f'.all{{animation:all {T:.2f}s linear infinite}}'
           f'@keyframes all{{0%,{pct(T - 1.3)}{{opacity:1}}{pct(T - .5)},100%{{opacity:0}}}}'
           '.blk{animation:blink 1s infinite}')
    body_lines, covers = '', ''
    for i, ((kind, content), (p, s, e)) in enumerate(zip(lines, ev)):
        y = Y0 + i * LH
        segs = prompt + ([(content, TXT, 400)] if kind == 'cmd' else []) if kind in ('cmd', 'idle') else content
        body_lines += f'<text x="{X0}" y="{y}" class="m" font-size="16" xml:space="preserve">' + ''.join(
            f'<tspan fill="{c}" font-weight="{w}">{esc(tx)}</tspan>' for tx, c, w in segs) + '</text>'
        cx = X0 + plen * CW
        if kind in ('cmd', 'idle'):
            css += f'.p{i}{{animation:p{i} {T:.2f}s linear infinite}}@keyframes p{i}{{0%,{pct(p - .001)}{{opacity:1}}{pct(p)},100%{{opacity:0}}}}'
            covers += f'<rect class="p{i}" x="{X0 - 4}" y="{y - 23}" width="{plen * CW + 4:.1f}" height="32" fill="{BODY}"/>'
        if kind == 'cmd':
            n = len(content)
            css += (f'.c{i}{{animation:c{i} {T:.2f}s infinite}}@keyframes c{i}{{0%{{transform:translateX(0)}}'
                    f'{pct(s)}{{transform:translateX(0);animation-timing-function:steps({n},end)}}'
                    f'{pct(e)}{{transform:translateX({n * CW:.1f}px);animation-timing-function:steps(1,end)}}'
                    f'{pct(e + .01)},100%{{transform:translateX(1200px)}}}}'
                    f'.k{i}{{animation:k{i} {T:.2f}s infinite}}@keyframes k{i}{{0%,{pct(p - .001)}{{opacity:0}}{pct(p)},{pct(e)}{{opacity:1}}{pct(e + .01)},100%{{opacity:0}}}}')
            covers += (f'<g class="c{i}"><rect x="{cx:.1f}" y="{y - 23}" width="{W}" height="32" fill="{BODY}"/>'
                       f'<rect class="k{i}" x="{cx + 1:.1f}" y="{y - 17}" width="{CW:.1f}" height="21" fill="{V}"/></g>')
        elif kind in ('out', 'bar'):
            steps = 34 if kind == 'bar' else 6
            css += (f'.c{i}{{animation:c{i} {T:.2f}s infinite}}@keyframes c{i}{{0%{{transform:translateX(0)}}'
                    f'{pct(s)}{{transform:translateX(0);animation-timing-function:steps({steps},end)}}'
                    f'{pct(e)},100%{{transform:translateX({W - X0 + 8}px)}}}}')
            covers += f'<rect class="c{i}" x="{X0 - 4}" y="{y - 23}" width="{W}" height="32" fill="{BODY}"/>'
        else:
            css += f'.k{i}{{animation:k{i} {T:.2f}s infinite}}@keyframes k{i}{{0%,{pct(p - .001)}{{opacity:0}}{pct(p)},100%{{opacity:1}}}}'
            covers += f'<g class="k{i}"><rect class="blk" x="{cx + 1:.1f}" y="{y - 17}" width="{CW:.1f}" height="21" fill="{V}"/></g>'

    css = css.replace(f'{T:.2f}s infinite}}', f'{T:.2f}s -{D:.2f}s infinite}}').replace(f'{T:.2f}s linear infinite}}', f'{T:.2f}s linear -{D:.2f}s infinite}}')
    defs = f'<clipPath id="win"><rect width="{W}" height="{H}" rx="18"/></clipPath>'
    body = f'''<g clip-path="url(#win)">
<rect width="{W}" height="{H}" fill="{BODY}"/>
<rect width="{W}" height="48" fill="#120a22"/><path d="M0 48.5H{W}" stroke="{LINE}"/>
<circle cx="28" cy="24" r="6.5" fill="#ff5f57"/><circle cx="50" cy="24" r="6.5" fill="#febc2e"/><circle cx="72" cy="24" r="6.5" fill="#28c840"/>
<text x="600" y="29" text-anchor="middle" class="m" font-size="13" fill="{MUT}">raj@dev: ~ — zsh — 120×32</text>
<circle cx="1110" cy="24" r="4" fill="{M}" class="pulse"/><text x="1122" y="28.5" class="m" font-size="11" letter-spacing="2" fill="{MUT}">LIVE</text>
<g class="all">{body_lines}{covers}</g>
</g>
{card(0, 0, W, H, 18, 0, 12, fill='none')}'''
    return doc(W, H, body, css, defs)


# ── 7. TECH STACK MARQUEE ─────────────────────────────────────────────────────
STACK = [
    ('LANGUAGES', C, ['JavaScript', 'TypeScript', 'C++', 'Java', 'Python', 'SQL']),
    ('FRONTEND · MOBILE', V, ['React', 'React Native', 'Expo', 'Redux Toolkit', 'React Router', 'Tailwind CSS', 'HTML5']),
    ('BACKEND · DATA', M, ['Node.js', 'Express.js', 'REST APIs', 'WebSockets', 'MongoDB', 'PostgreSQL', 'Prisma', 'Redis', 'JWT', 'OAuth 2.0', 'Zod']),
    ('CLOUD · DEVOPS', G, ['Docker', 'Kubernetes', 'AWS', 'EC2', 'S3', 'GitHub Actions', 'CI/CD', 'Linux', 'Vercel']),
    ('TOOLS · CORE CS', A, ['Git', 'Postman', 'Kafka', 'Prometheus', 'Grafana', 'Loki', 'DSA', 'OOP', 'DBMS', 'OS', 'CN', 'System Design']),
]


def marquee():
    W, RH, TOP = 1200, 54, 26
    H = TOP + RH * len(STACK) + 18
    css, rows = '', ''
    for i, (label, col, items) in enumerate(STACK):
        y = TOP + i * RH
        pills, x, reps = '', 0.0, []
        while x < W + 200:
            for it in items:
                w = measure(it, 'm4', 13) + 44
                reps.append((x, it, w))
                x += w + 12
        copy_w = x
        for off in (0, copy_w):
            for px, it, w in reps:
                pills += (f'<rect x="{px + off:.1f}" y="{y}" width="{w:.1f}" height="36" rx="18" fill="#120a24" stroke="{col}" stroke-opacity=".28"/>'
                          f'<circle cx="{px + off + 18:.1f}" cy="{y + 18}" r="3.5" fill="{col}"/>'
                          f'<text x="{px + off + 30:.1f}" y="{y + 22.5}" class="m" font-size="13" fill="{TXT}">{esc(it)}</text>')
        dur = copy_w / 38
        frm, to = (0, -copy_w) if i % 2 == 0 else (-copy_w, 0)
        css += f'.row{i}{{animation:row{i} {dur:.1f}s linear infinite}}@keyframes row{i}{{from{{transform:translateX({frm:.1f}px)}}to{{transform:translateX({to:.1f}px)}}}}'
        rows += f'<g class="row{i}">{pills}</g>'
    labels = ''.join(
        f'<circle cx="34" cy="{TOP + i * RH + 18}" r="4" fill="{col}" class="pulse" style="animation-delay:-{i * .3:.1f}s"/>'
        f'<text x="48" y="{TOP + i * RH + 22}" class="m" font-size="11" font-weight="700" letter-spacing="2.5" fill="{tc(col)}">{esc(label)}</text>'
        for i, (label, col, _) in enumerate(STACK))
    defs = (f'<clipPath id="mq"><rect width="{W}" height="{H}" rx="22"/></clipPath>'
            '<linearGradient id="fadeL" x1="0" x2="1"><stop offset=".7" stop-color="#0c0619"/><stop offset="1" stop-color="#0c0619" stop-opacity="0"/></linearGradient>'
            '<linearGradient id="fadeR" x1="0" x2="1"><stop offset="0" stop-color="#0c0619" stop-opacity="0"/><stop offset="1" stop-color="#0c0619"/></linearGradient>')
    body = f'''<g clip-path="url(#mq)"><rect width="{W}" height="{H}" fill="#0c0619"/>
{rows}
<rect width="340" height="{H}" fill="url(#fadeL)"/><rect x="{W - 160}" width="160" height="{H}" fill="url(#fadeR)"/>
{labels}</g>
{card(0, 0, W, H, 22, 2, 11, fill='none')}'''
    return doc(W, H, body, css, defs)


# ── 9. CONNECT BUTTONS ────────────────────────────────────────────────────────
BUTTONS = [
    ('github', 'GITHUB', 'rajverma04', '#ff2d55',
     '<path d="M17 13L8 22l9 9M27 13l9 9-9 9M24 10l-4 24" stroke="#ff2d55" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'),
    ('website', 'WEBSITE', 'rajverma.vercel.app', V,
     f'<circle cx="22" cy="22" r="11" stroke="{V}" stroke-width="2"/><ellipse cx="22" cy="22" rx="5" ry="11" stroke="{V}" stroke-width="2"/><path d="M11 22h22" stroke="{V}" stroke-width="2"/>'),
    ('linkedin', 'LINKEDIN', 'Raj Kumar Verma', '#2f8fff',
     '<rect x="10" y="10" width="24" height="24" rx="6" fill="#2f8fff"/><path d="M16 20v8M16 16.2v.1M20.5 28v-8M20.5 23.5c0-2 1.5-3.5 3.5-3.5s3 1.4 3 3.5V28" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>'),
    ('email', 'EMAIL', 'Get in touch', M,
     f'<rect x="9" y="13" width="26" height="18" rx="4" stroke="{M}" stroke-width="2"/><path d="M10 15l12 9 12-9" stroke="{M}" stroke-width="2" stroke-linejoin="round"/>'),
]


def button(i, key, title, sub, col, icon):
    W, H = 290, 76
    fit(sub, 'm4', 11.5, 0, 175, 'button sub')
    css = '.sh{animation:sh 4.5s ease-in-out infinite}@keyframes sh{0%,55%{transform:translateX(-120px) skewX(-20deg)}100%{transform:translateX(420px) skewX(-20deg)}}'
    defs = (f'<clipPath id="b"><rect width="{W}" height="{H}" rx="20"/></clipPath>'
            '<linearGradient id="sg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".16"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    body = f'''<g clip-path="url(#b)">{card(0, 0, W, H, 20, i * 2, 7)}
<g transform="translate(16 16)"><rect width="44" height="44" rx="12" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-opacity=".45"/>{icon}</g>
<text x="76" y="37" class="d" font-size="14" font-weight="500" letter-spacing="2" fill="{TXT}">{title}</text>
<text x="76" y="56" class="m" font-size="11.5" fill="{MUT}">{esc(sub)}</text>
<path d="M258 30l10 8-10 8" stroke="{col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><animateTransform attributeName="transform" type="translate" values="0 0;4 0;0 0" dur="1.6s" repeatCount="indefinite"/></path>
<rect class="sh" x="0" y="-20" width="70" height="120" fill="url(#sg)" style="animation-delay:{i * .4:.1f}s"/></g>'''
    return doc(W, H, body, css, defs)


def panel(title, lines, height=260):
    body = card(0, 0, 1200, height, 24)
    fit(title, 'd8', 28, 0, 1112, 'panel title')
    body += f'<text x="44" y="64" class="d" font-size="28" font-weight="800" fill="url(#ink)">{esc(title)}</text>'
    for i, line in enumerate(lines):
        fit(line, 's4', 21, 0, 1112, 'panel line')
        body += f'<text x="44" y="{112 + i * 36}" class="s" font-size="21" fill="{MUT}">{esc(line)}</text>'
    return doc(1200, height, body)


PROJECTS = [
    ('FRESHLY', 'Food delivery · Mobile application', [
        'React Native food delivery with persistent carts, dietary filters and Clerk authentication.',
        'Live rider tracking, GPS-based ETAs and a real-time kitchen administration portal.',
        'Express APIs with order lifecycle validation, PostgreSQL, Prisma and rate limiting.'
    ], 'REACT NATIVE · EXPO · TYPESCRIPT · SOCKET.IO · POSTGRESQL · PRISMA'),
    ('DOCKER CODE EXECUTOR', 'Sandboxed execution · Backend microservice', [
        'Runs C++, Java and JavaScript in isolated, ephemeral Docker containers.',
        'Network isolation, read-only mounts, 256 MB memory limits and 10-second timeouts.',
        'Single and batch execution APIs, API-key authentication, cgroups v2 monitoring and cleanup.'
    ], 'NODE.JS · EXPRESS · DOCKER · LINUX · REST APIs · CGROUPS V2'),
    ('CODENEXUS', 'Coding practice · Evaluation platform', [
        'Monaco-powered editor, problem management, submissions and test-case evaluation.',
        'Docker compiler with Judge0 fallback and Gemini-assisted compiler/runtime error analysis.',
        'JWT, OTP and OAuth authentication, Redis token revocation and GitHub Actions CI/CD.'
    ], 'REACT · NODE.JS · MONGODB · REDIS · DOCKER · JUDGE0 · GEMINI'),
]


def project_card(index, title, subtitle, lines, stack):
    col = [C, M, G][index]
    body = card(0, 0, 1200, 350, 24, index * 1.7)
    body += f'<rect x="32" y="36" width="4" height="70" rx="2" fill="{col}"/>'
    body += f'<text x="54" y="52" class="m" font-size="12" letter-spacing="2" fill="{col}">PROJECT 0{index + 1} / {esc(subtitle.upper())}</text>'
    fit(title, 'd8', 32, 0, 1080, 'project title')
    body += f'<text x="54" y="101" class="d" font-size="32" font-weight="800" fill="url(#ink)">{esc(title)}</text>'
    for i, line in enumerate(lines):
        fit(line, 's4', 20, 0, 1090, 'project description')
        body += f'<text x="54" y="{153 + i * 34}" class="s" font-size="20" fill="{MUT}">{esc(line)}</text>'
    fit(stack, 'm4', 13, 0, 1090, 'project stack')
    body += f'<path d="M54 248H1146" stroke="{LINE}"/>'
    body += f'<text x="54" y="279" class="m" font-size="13" fill="{col}">{esc(stack)}</text>'
    body += f'<text x="54" y="321" class="m" font-size="13" font-weight="700" letter-spacing="2" fill="{TXT}">EXPLORE SOURCE ON GITHUB →</text>'
    return doc(1200, 350, body)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    write('hero.svg', hero())
    for i, (num, title, sub) in enumerate(SECTIONS):
        write(f'header-{num}.svg', header(num, title, sub, i))
    write('identity.svg', panel('Building across web, mobile and backend.', [
        'Computer Science and Engineering student at Lovely Professional University.',
        'I build full-stack applications, real-time mobile experiences and backend services.',
        'My projects explore secure code execution, authentication and developer tools.',
        'Based in Jalandhar, Punjab, India.'], 280))
    write('stats.svg', panel('Competitive programming', [
        'AIR 7 — Coding Ninjas Premier League',
        '1653 — Maximum LeetCode contest rating'], 210))
    for i, project in enumerate(PROJECTS):
        write(f'project-{i + 1}.svg', project_card(i, *project))
    write('terminal.svg', terminal())
    write('stack.svg', marquee())
    write('services.svg', panel('Open-source contribution · REA', [
        'PR #5116: Improved Electron lifecycle test isolation.',
        'Updated Electron fuse handling and macOS process-ownership test setup.',
        'Validated with 26 focused tests, check:fast and git diff --check.'], 250))
    for i, b in enumerate(BUTTONS):
        write(f'btn-{b[0]}.svg', button(i, *b))
    write('footer.svg', panel('Build. Learn. Solve. Contribute.', [
        'Raj Kumar Verma · rajverma04',
        'Full-stack development · Mobile applications · Backend systems'], 210))
