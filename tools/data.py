"""All measured numbers come from data/measurements.json: the charts, the tables in README.md, the home page and the share card.

Usage:  python tools/data.py          write the tables into README.md and docs/older-results.md
        python tools/data.py --check  only say whether both are up to date

A table cell may hold {name} or {name|format}. Formats: s (default) seconds, d with one decimal, m minutes and seconds, list every run, r lowest to highest, gb, mb (from GB).
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / 'data' / 'measurements.json').read_text(encoding='utf-8'))


def runs(name):
    return DATA['measurements'][name]['runs']


def one(name):
    r = runs(name)
    assert len(r) == 1, f'{name} has {len(r)} runs: say which'
    return r[0]


def span(name):
    return min(runs(name)), max(runs(name))


def sec(v):
    return f'{v:.1f}'.removesuffix('.0') if v < 30 else f'{v:.0f}'


def minutes(v):
    m, s = divmod(round(v), 60)
    return (f'{m} min {s} s' if s else f'{m} min') if m else f'{sec(v)} s'


def show(name, fmt='s'):
    r = runs(name)
    lo, hi = span(name)
    if fmt == 'list':
        t = [sec(v) for v in r]
        return ', '.join(t[:-1]) + (' and ' if len(t) > 1 else '') + t[-1] + ' s'
    if fmt == 'gb':
        return f'{lo:.1f} GB' if f'{lo:.1f}' == f'{hi:.1f}' else f'{lo:.1f}\u2013{hi:.1f} GB'
    if fmt == 'mb':
        return f'{lo * 1000:.0f} MB' if lo == hi else f'{lo * 1000:.0f}\u2013{hi * 1000:.0f} MB'
    if fmt == 'r' and sec(lo) == sec(hi):
        return sec(lo) + ' s'
    if fmt == 'r':
        return f'{sec(lo)}\u2013{sec(hi)} s'
    if fmt == 'd':
        return f'{one(name):.1f} s'
    return minutes(one(name)) if fmt == 'm' else sec(one(name)) + ' s'


def fill(text):
    return re.sub(r'\{([\w.-]+)(?:\|(\w+))?\}', lambda m: show(m.group(1), m.group(2) or 's'), text)


def tables(md):
    for name, rows in DATA['tables'].items():
        a, z = f'<!-- table:{name} -->\n', '<!-- /table -->'
        if a not in md:
            continue
        i = md.index(a) + len(a)
        md = md[:i] + fill('\n'.join(rows)) + '\n' + md[md.index(z, i):]
    return md


if __name__ == '__main__':
    pages = [ROOT / 'README.md', ROOT / 'docs' / 'details.md', ROOT / 'docs' / 'older-results.md']
    olds = [f.read_bytes().decode('utf-8') for f in pages]
    for name in DATA['tables']:
        assert sum(o.replace('\r\n', '\n').count(f'<!-- table:{name} -->\n') for o in olds) == 1, name
    for f, old in zip(pages, olds):
        new = tables(old.replace('\r\n', '\n'))
        if '\r\n' in old:
            new = new.replace('\n', '\r\n')
        if '--check' in sys.argv:
            if new != old:
                sys.exit(f'{f.name} is not up to date: run python tools/data.py')
        else:
            f.write_bytes(new.encode('utf-8'))
    print('tables', 'checked:' if '--check' in sys.argv else 'written:', len(DATA['tables']))
