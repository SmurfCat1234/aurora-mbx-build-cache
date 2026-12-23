"""Small drawings of the website: the site logo, the menu icons and the picture in each section's banner.

The banners follow one night: dusk in section 1, the brightest aurora in the results, sunrise in section 8.
Mr Boxington is the official mbx logo (images/mbx-logo.svg, jdx/mr-boxington, MIT License).
"""
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
_logo = (ROOT / 'images' / 'mbx-logo.svg').read_text(encoding='utf-8')
_logo = re.sub(r'<(title|desc)[^>]*>.*?</\1>', '', _logo, flags=re.S)
LOGO_INNER = re.search(r'<svg[^>]*>(.*)</svg>', _logo, re.S).group(1)

# The site's own logo: an open box with aurora light rising out of it.
MARK = ('<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#1a2547"/>'
        '<g stroke-linecap="round" stroke-width="4" class="rays"><path d="M10.500 18V10" stroke="#5fe0c6"/><path d="M16 18V5.500" stroke="#78b4ff"/><path d="M21.500 18V8.500" stroke="#c49bff"/></g>'
        '<path d="M6 17.2h20V26a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2z" fill="#e6ad54"/><path d="M6 17.2h20v2.6H6z" fill="#cf8f35"/>'
        '<path d="M6 17.2 3.2 21.4l3-.4zM26 17.2l2.8 4.2-3-.4z" fill="#f2c479"/><path d="M14 17.2h4v5h-4z" fill="#f7e4b8"/></svg>')


def _i(d, extra=''):
    return ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{extra}<path d="{d}"/></svg>')


def _f(d):
    return f'<svg class="ic" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path fill-rule="evenodd" d="{d}"/></svg>'


ICON = {
    'report': _i('M4 5.5c2.8-1 5.6-.8 8 1 2.4-1.8 5.2-2 8-1V19c-2.8-1-5.6-.8-8 1-2.4-1.8-5.2-2-8-1zM12 6.5V20'),
    'tracker': _i('M2.5 12.5h4l2.6-7 4.6 13.5 2.8-6.5h5'),
    'windows': _f('M3 5.4 10.9 4.300v7.200H3zM12.100 4.100 21 2.900v8.600h-8.900zM3 12.700h7.900v7.200L3 18.800zM12.100 12.700H21v8.500l-8.900-1.200z'),
    'linux': _i('M8.300 9.500C8 5 9.200 2.800 12 2.800S16 5 15.700 9.500c.4 2.300 2.800 4.200 2.800 7.700 0 2.500-2.700 4-6.500 4s-6.500-1.500-6.500-4c0-3.500 2.400-5.400 2.800-7.700zM10.600 9.900 12 11l1.400-1.100M10.500 6.900v.2M13.500 6.900v.2'),
    'macos': _i('M9 9V6.500A2.500 2.500 0 1 0 6.500 9zM9 9h6M9 9v6M15 9V6.500A2.500 2.500 0 1 1 17.500 9zM15 9v6M9 15v2.500A2.500 2.500 0 1 1 6.500 15zM9 15h6M15 15v2.500a2.500 2.500 0 1 0 2.500-2.500z'),
    'platforms': _i('M12 3 21 7.500 12 12 3 7.500zM3.500 12 12 16.300 20.500 12M3.500 16.300 12 20.600l8.500-4.300'),
    'timeline': _i('M6 7.500v9M8.500 5h11M8.500 19h7M8.500 12h11M6 12h.1', '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/>'),
    'pdf': _i('M13.500 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8.500zM13.500 3v5.500H19M9 13h6M9 16.500h4'),
    'github': _f('M12 2a10 10 0 0 0-3.160 19.490c.5.090.680-.220.680-.480v-1.700c-2.780.600-3.370-1.340-3.370-1.340-.450-1.160-1.110-1.470-1.110-1.470-.910-.620.070-.610.070-.610 1 .070 1.530 1.030 1.530 1.030.890 1.530 2.340 1.090 2.910.830.090-.650.350-1.090.630-1.340-2.220-.250-4.560-1.110-4.560-4.940 0-1.090.390-1.980 1.030-2.680-.100-.250-.450-1.270.100-2.650 0 0 .840-.270 2.750 1.020a9.600 9.600 0 0 1 5 0c1.910-1.290 2.750-1.020 2.750-1.020.550 1.380.200 2.400.100 2.650.640.700 1.030 1.590 1.030 2.680 0 3.840-2.340 4.680-4.570 4.930.360.310.680.920.680 1.850V21c0 .270.180.580.690.480A10 10 0 0 0 12 2z'),
    'install': _i('M12 3v11M7.500 10l4.500 4.500L16.500 10M4 15.500V19a1.800 1.800 0 0 0 1.800 1.800h12.400A1.800 1.800 0 0 0 20 19v-3.500'),
}


def mr(x, y, s):
    return f'<svg x="{x}" y="{y}" width="{s}" height="{s}" viewBox="0 0 128 128">{LOGO_INNER}</svg>'


def crate(x, y, s, c=('#ffdf9e', '#e6ad54', '#cf8f35')):
    """An isometric box standing at x (middle), y (bottom), s wide."""
    h, q = s / 2, s / 4.4
    b = s * .56
    return (f'<path d="M{x} {y - b - 2 * q:.1f} {x + h} {y - b - q:.1f} {x} {y - b:.1f} {x - h} {y - b - q:.1f}z" fill="{c[0]}"/>'
            f'<path d="M{x - h} {y - b - q:.1f} {x} {y - b:.1f}V{y}L{x - h} {y - q:.1f}z" fill="{c[1]}"/>'
            f'<path d="M{x + h} {y - b - q:.1f} {x} {y - b:.1f}V{y}l{h} {-q:.1f}z" fill="{c[2]}"/>')


OLD = ('#b9a3c4', '#8f7aa3', '#6f5c86')  # boxes that were built again and again
BLUE = ('#cfe3ff', '#8db9f5', '#6493d8')


def stars(n, seed):
    out, r = [], seed
    for _ in range(n):
        r = r * 16807 % 2147483647; x = r % 330
        r = r * 16807 % 2147483647; y = r % 62 + 4
        r = r * 16807 % 2147483647
        out.append(f'<circle cx="{x}" cy="{y}" r="{.6 + r % 9 / 10:.1f}" opacity="{.35 + r % 6 / 10:.2f}"/>')
    return '<g fill="#fff">' + ''.join(out) + '</g>'


def ridge(c1, c2):
    return (f'<path d="M-40 120 48 78 92 94 150 58 204 88 262 62 330 86V120z" fill="{c1}"/>'
            f'<path d="M-60 120C10 112 110 104 180 104S290 98 330 104V120z" fill="{c2}"/>')


def curtain(k, op=.75):
    """Aurora rays; k picks where they stand."""
    out = []
    for i in range(46):
        x = 8 + i * 6.7
        foot = 62 + 7 * math.sin(i * .17 + k) + 3.5 * math.sin(i * .43 + 2 * k)
        fold = .5 + .5 * math.sin(i * .21 + k * 1.7)
        h = 26 + 26 * fold + 5 * math.sin(i * 1.9)
        out.append(f'<rect x="{x:.1f}" y="{foot - h:.1f}" width="7.200" height="{h:.1f}" fill="url(#au{(i // 8 + k) % 3})" opacity="{.3 + .7 * fold * (.8 + .2 * math.sin(i * 2.3)):.2f}"/>')
    g = ''.join(f'<linearGradient id="au{n}" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{a}" stop-opacity="0"/><stop offset=".14" stop-color="{a}" stop-opacity=".95"/>'
                f'<stop offset=".5" stop-color="{b}" stop-opacity=".45"/><stop offset="1" stop-color="{b}" stop-opacity="0"/></linearGradient>'
                for n, (a, b) in enumerate([('#6ff0d6', '#6fb7ff'), ('#7fc4ff', '#a98bff'), ('#b79cff', '#f08bd0')]))
    return f'<defs>{g}</defs><g opacity="{op}">' + ''.join(out) + '</g>'


def watch(x, y, r):
    return (f'<g transform="translate({x} {y})"><rect x="-4" y="{-r - 9}" width="8" height="8" rx="2" fill="#ffd166"/><circle r="{r}" fill="#fff8e6" stroke="#ffd166" stroke-width="4.500"/>'
            f'<path d="M0 0V{-r * .62:.1f}A{r * .62:.1f} {r * .62:.1f} 0 0 1 {r * .3:.1f} {-r * .54:.1f}z" fill="#e58b5a"/>'
            f'<path d="M0 0 {r * .3:.1f} {-r * .54:.1f}" stroke="#33304a" stroke-width="2.600" stroke-linecap="round" class="hand"/><circle r="2.400" fill="#33304a"/></g>')


def _scene(body, far, near, n, seed, aur=None):
    return ('<svg class="pic" viewBox="0 0 330 120" preserveAspectRatio="xMaxYMax slice" aria-hidden="true">' + stars(n, seed)
            + (curtain(*aur) if aur else '') + ridge(far, near) + body + '</svg>')


def scenes():
    s = {}
    pile = ''.join(crate(x, y, 32, OLD) for x, y in [(196, 108), (228, 110), (260, 108), (292, 110), (212, 86), (244, 87), (276, 86), (228, 63), (261, 63), (245, 40)])
    s[1] = _scene('<circle cx="120" cy="44" r="15" fill="#ffd9a0" opacity=".9"/>' + pile, '#5a3353', '#40263f', 9, 71)
    s[2] = _scene(watch(196, 76, 25) + mr(226, 42, 68) + crate(311, 110, 24), '#34305f', '#262449', 16, 1234, (1, .7))
    pod = ('<path d="M150 88h46v28h-46zM242 94h46v22h-46z" fill="#40508a"/><path d="M196 74h46v42h-46z" fill="#5268ad"/>'
           '<path d="M216 88l4-3v16" fill="none" stroke="#ffd166" stroke-width="3.500" stroke-linecap="round" stroke-linejoin="round"/>')
    s[3] = _scene(pod + crate(173, 90, 30, BLUE) + crate(265, 96, 30, OLD) + mr(193, 20, 54), '#2a3a72', '#1f2c5a', 18, 99)
    many = ''.join(crate(150 + 15 * i + (j % 2) * 7, 110 - 13 * j, 14, OLD) for j in range(3) for i in range(8 if j < 2 else 6))
    s[4] = _scene(many + mr(272, 60, 50) , '#17505f', '#113b49', 14, 4321, (2, 1))
    trail = ('<path d="M96 112C130 96 150 104 172 90S196 66 226 72 262 50 284 38" fill="none" stroke="#ffd166" stroke-width="2.600" stroke-dasharray="1 7.500" stroke-linecap="round"/>'
             '<path d="M286 38V12" stroke="#fff" stroke-width="2.400" stroke-linecap="round"/><path d="M286 12l21 6.500-21 7z" fill="#5fe0c6"/>')
    s[5] = _scene('<path d="M172 112 286 36 330 70V120H172z" fill="#33498f"/><path d="M268 48 286 36 305 51 294 49 287 54 279 47z" fill="#e8efff"/>' + trail + mr(80, 74, 38), '#263a78', '#1b2b5c', 20, 777)
    scope = ('<path d="M252 112 262 82 274 112M262 82V112" stroke="#d9c6ff" stroke-width="3.600" stroke-linecap="round" fill="none"/>'
             '<g transform="rotate(-32 262 76)"><rect x="240" y="69" width="50" height="15" rx="4" fill="#ffd166"/><rect x="286" y="66" width="10" height="21" rx="3" fill="#e6ad54"/><rect x="230" y="72" width="11" height="9" rx="2" fill="#cf8f35"/></g>'
             '<path d="M312 12l2.600 6.400 6.400 2.600-6.400 2.600-2.600 6.400-2.600-6.400-6.400-2.600 6.400-2.600z" fill="#fff"/>')
    s[6] = _scene(scope + mr(172, 60, 50), '#463580', '#33265f', 22, 2024, (3, .7))
    opened = ('<g stroke-width="10" stroke-linecap="round" opacity=".85"><path d="M236 70V26" stroke="#5fe0c6"/><path d="M251 70V12" stroke="#7fb8ff"/><path d="M266 70V22" stroke="#c49bff"/></g>'
              '<path d="M219 68h64v44h-64z" fill="#e6ad54"/><path d="M219 68h64v7h-64z" fill="#cf8f35"/><path d="M219 68l-17 13 5 5 12-8zM283 68l17 13-5 5-12-8z" fill="#f2c479"/>'
              '<path d="M251 82v16M244 92l7 7 7-7" fill="none" stroke="#4a3216" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    s[7] = _scene(opened + crate(180, 111, 24), '#6d3b68', '#4d2a50', 12, 31)
    books = ('<rect x="196" y="98" width="74" height="13" rx="3" fill="#4f8fd8"/><rect x="202" y="85" width="64" height="13" rx="3" fill="#7a5bb8"/><rect x="194" y="72" width="70" height="13" rx="3" fill="#2f9d8d"/>'
             '<path d="M204 98v13M210 85v13M202 72v13" stroke="#ffffff88" stroke-width="3"/>')
    s[8] = _scene('<circle cx="134" cy="92" r="24" fill="#ffe2a6"/><circle cx="134" cy="92" r="36" fill="#ffe2a6" opacity=".25"/>' + books + mr(204, 25, 48) + watch(300, 88, 17), '#8a4f5e', '#5e3550', 5, 8)
    return s


# left (dark, behind the white title) -> right
SKY = {1: '#36203f,#6d3a5c 45%,#e08a62', 2: '#28224d,#3d3678 50%,#7c67b8', 3: '#1a2350,#28438a 55%,#5488cf', 4: '#0f2d44,#17566b 50%,#2f9d92',
       5: '#182555,#2f479c 55%,#7d86dd', 6: '#2a2056,#523c97 55%,#a678cf', 7: '#36214e,#7a3f77 55%,#d97f8e', 8: '#47294a,#9a5062 48%,#f4b676'}
SCENES = scenes()
