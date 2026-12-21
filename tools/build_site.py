"""Build the report website (GitHub Pages) from the Markdown files.

Usage:  python tools/build_site.py [out-dir]      (default: _site)
No third-party packages. The pages embed the SVG pictures inline, so the links and
hover effects inside them work; a switch in the top bar flips dark/light (dark by default).
"""
import html, json, pathlib, re, shutil, sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '_site'
REPO = 'https://github.com/SmurfCat1234/aurora-mbx-build-cache'
SITE = 'https://smurfcat1234.github.io/aurora-mbx-build-cache/'
# Link previews (Discord, Slack, X, ...): Open Graph tags and a PNG card (SVG is not shown by them).
DESCRIPTION = ('Aurora Viewer, second fresh clone: 12 min 26 s to 8 min 1 s (-36 %) with the mbx build cache, '
               '22 s (-97 %) once mbx #1306 is fixed; undo an edit 57 s to 6 s; build output -22 %. '
               'Why we did it, benchmarks, the fixes we sent upstream, and one-line setup for Windows, Linux and macOS.')


def meta(title, url):
    e = lambda s: html.escape(s, quote=True)
    return (f'<meta name="description" content="{e(DESCRIPTION)}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="Aurora Viewer + mbx build cache report">'
            f'<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(DESCRIPTION)}">'
            f'<meta property="og:url" content="{e(url)}"><meta property="og:image" content="{SITE}images/social-card.png">'
            f'<meta property="og:image:type" content="image/png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta property="og:image:alt" content="Faster Rust builds with mbx: second clone -36 %, -97 % with the #1306 fix, undo -89 %, disk -22 %">'
            f'<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#539bf5">')

CSS = """
:root{--page:#15191e;--bg:#1b1f25;--panel:#252b33;--border:#3d444d;--ink:#f0f6fc;--text:#d6dee6;--quiet:#9ea8b3;--link:#6cb6ff;--code:#656c7666;--stripe:#252b3380}
html[data-theme=light]{--page:#f6f8fa;--bg:#ffffff;--panel:#f6f8fa;--border:#d0d7de;--ink:#1f2328;--text:#1f2328;--quiet:#59636e;--link:#0969da;--code:#afb8c133;--stripe:#f6f8fa}
html{background:var(--page)}
body{font:16px/1.6 -apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:var(--text);max-width:1012px;margin:0 auto;padding:0 24px 80px;background:var(--bg)}
h1,h2,h3{font-weight:600;line-height:1.25;margin:28px 0 16px;color:var(--ink)}h1,h2{padding-bottom:.3em;border-bottom:1px solid var(--border)}
h1{font-size:2em}h2{font-size:1.5em}h3{font-size:1.25em}a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
strong{color:var(--ink)}code{font:85% ui-monospace,Consolas,monospace;background:var(--code);padding:.2em .4em;border-radius:6px}
pre{background:var(--panel);padding:16px 76px 16px 16px;border-radius:8px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}pre code{background:none;padding:0;font-size:85%}
table{border-collapse:collapse;display:block;overflow:auto;margin:0 0 16px}th,td{border:1px solid var(--border);padding:6px 13px;vertical-align:top}
th{font-weight:600;background:var(--panel);color:var(--ink)}tr:nth-child(2n) td{background:var(--stripe)}img{max-width:100%}svg.fig{max-width:100%;height:auto}hr{border:0;border-top:4px solid var(--border);margin:24px 0}
details{border:1px solid var(--border);border-radius:16px;margin:18px 0;background:var(--bg);transition:box-shadow .2s,border-color .2s}details:hover,details[open]{border-color:var(--link)}details[open]{box-shadow:0 6px 22px #0004}details>summary{cursor:pointer;list-style:none;padding:16px 20px;font-size:1.17em;background:var(--panel);border-radius:16px;color:var(--ink);display:flex;align-items:center;gap:14px;user-select:none}details>summary::-webkit-details-marker{display:none}details>summary::marker{content:""}details>summary::before{content:"\\25B6";flex:none;display:grid;place-items:center;width:32px;height:32px;border-radius:50%;border:2px solid var(--link);color:var(--link);font-size:12px;padding-left:2px;box-sizing:border-box;transition:transform .25s ease,background .2s,color .2s}details>summary:hover::before{background:var(--link);color:var(--bg)}details[open]>summary::before{transform:rotate(90deg);background:var(--link);color:var(--bg);padding:0 0 2px}details[open]>summary{border-radius:16px 16px 0 0;border-bottom:1px solid var(--border)}.hint{margin-left:auto;flex:none;font-size:13px;color:var(--quiet);border:1px solid var(--border);border-radius:999px;padding:4px 12px;background:var(--bg)}.hint::after{content:"click to expand"}details[open]>summary .hint::after{content:"click to close"}details>:not(summary){margin-left:22px;margin-right:22px}details>:last-child{margin-bottom:18px}details[open]>:not(summary){animation:dd .28s ease-out}@keyframes dd{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:none}}details details{border-radius:12px;margin:14px 0}details details>summary{font-size:1em;padding:11px 16px;border-radius:12px}details details>summary::before{width:26px;height:26px;font-size:10px}details details[open]>summary{border-radius:12px 12px 0 0}
pre{position:relative}.cp{position:absolute;top:8px;right:8px;font:12px/1 inherit;padding:6px 10px;border-radius:6px;cursor:pointer;background:var(--bg);color:var(--ink);border:1px solid var(--border);opacity:.85}.cp:hover{opacity:1;border-color:var(--link)}
.bar{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;background:var(--panel);border:1px solid var(--border);border-top:0;padding:8px 14px;border-radius:0 0 8px 8px;font-size:13.5px;margin:0 -8px 16px}
.bar b{color:var(--ink)}.bar .sp{flex:1}
.theme{font:inherit;cursor:pointer;color:var(--ink);background:var(--bg);border:1px solid var(--border);border-radius:20px;padding:2px 12px}.theme:hover{border-color:var(--link)}
html[data-theme=light] .th-dark,html:not([data-theme=light]) .th-light{display:none}
.hc{position:absolute;z-index:10;width:360px;max-width:calc(100vw - 24px);background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:10px;box-shadow:0 8px 24px #0006;padding:12px 14px;font-size:13px;line-height:1.45;opacity:0;transform:translateY(4px);transition:opacity .12s,transform .12s;pointer-events:auto}
.hc.on{opacity:1;transform:none}.hc .rp{color:var(--quiet);font-size:12px}.hc .tt{display:block;color:var(--ink);font-weight:600;font-size:14.5px;margin:4px 0 6px}.hc .tt:hover{color:var(--link)}.hc .tt .n{color:var(--quiet);font-weight:400}
.hc .st{display:inline-block;border-radius:20px;padding:1px 10px;font-size:12px;font-weight:600;color:#fff;margin-right:6px}
.st.open{background:#1f883d}.st.merged{background:#8250df}.st.closed{background:#cf222e}.st.done{background:#8250df}.st.draft,.st.plain{background:#59636e}.st.released{background:#1f883d}.st.answered{background:#1f883d}
.hc .bd{margin:8px 0 0;color:var(--quiet)}.hc .mt{margin-top:8px;color:var(--quiet);font-size:12px}.hc .lb{display:inline-block;border:1px solid var(--border);border-radius:20px;padding:0 8px;margin:6px 4px 0 0;font-size:11.5px}
.hc code{font-size:11.5px}
@media print{.bar{display:none}.hc{display:none}.cp{display:none}}
"""

JS = r"""<script>(function(){var k='theme',d=document.documentElement,s=null;try{s=localStorage.getItem(k)}catch(e){}
if(s==='light')d.setAttribute('data-theme','light');
window.toggleTheme=function(){var l=d.getAttribute('data-theme')!=='light';if(l)d.setAttribute('data-theme','light');else d.removeAttribute('data-theme');
try{localStorage.setItem(k,l?'light':'dark')}catch(e){}label()};
function label(){var b=document.getElementById('tt');if(b)b.textContent=d.getAttribute('data-theme')==='light'?'\u{1F319} Dark':'\u2600\uFE0F Light'}
document.addEventListener('DOMContentLoaded',label)})()</script>"""

# Hover cards: like GitHub's, for every link that has an entry in cards.json.
CARD_JS = r"""<script>(function(){var C=null,card=null,cur=null,t1=0,t2=0,base=document.currentScript.dataset.base||'';
fetch(base+'cards.json').then(function(r){return r.json()}).then(function(j){C=j}).catch(function(){});
var MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function dt(s){if(!s)return'';var d=new Date(s);return d.getUTCDate()+' '+MON[d.getUTCMonth()]+' '+d.getUTCFullYear()}
function e(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
var KIND={pr:'Pull request',issue:'Issue',discussion:'Discussion',release:'Release',repo:'Repository',branch:'Branch',file:'File',web:''};
var ST={open:'open',merged:'merged',closed:'closed','not planned':'closed',draft:'draft',released:'released',answered:'answered'};
function html(c){var h='<div class="rp">'+e(KIND[c.kind]?KIND[c.kind]+' · ':'')+e(c.repo)+(c.date?' · '+dt(c.date):'')+'</div>';
 h+='<a class="tt" href="'+e(c.url)+'" target="_blank" rel="noopener">'+e(c.title)+(c.num?' <span class="n">#'+e(c.num)+'</span>':'')+(c.tag&&c.kind=='release'&&c.tag!=c.title?' <span class="n">'+e(c.tag)+'</span>':'')+'</a>';
 var s=c.state&&ST[c.state];var m=[];
 if(s)m.push('<span class="st '+s+'">'+e(c.state.charAt(0).toUpperCase()+c.state.slice(1))+'</span>');
 if(c.by)m.push((c.kind=='release'?'published by ':c.kind=='branch'?'last commit by ':'by ')+e(c.by));
 if(c.when&&(c.state=='merged'||c.state=='closed'))m.push(e(c.state)+' '+dt(c.when));
 if(c.stars!=null)m.push('★ '+e(c.stars)+(c.lang?' · '+e(c.lang):''));
 if(m.length)h+='<div>'+m.join(' · ')+'</div>';
 if(c.comment_by)h+='<div class="mt">Comment by '+e(c.comment_by)+', '+dt(c.comment_date)+':</div>';
 if(c.body)h+='<div class="bd">'+e(c.body)+'</div>';
 if(c.base)h+='<div class="mt"><code>'+e(c.base)+'</code> ← <code>'+e(c.head)+'</code></div>';
 var x=[];if(c.comments)x.push(c.comments+' comment'+(c.comments>1?'s':''));if(x.length)h+='<div class="mt">'+x.join(' · ')+'</div>';
 if(c.labels&&c.labels.length)h+='<div>'+c.labels.map(function(l){return'<span class="lb">'+e(l)+'</span>'}).join('')+'</div>';
 return h}
function href(a){return a.getAttribute('href')||a.getAttribute('xlink:href')}
function show(a,c){hide(true);card=document.createElement('div');card.className='hc';card.innerHTML=html(c);document.body.appendChild(card);
 card.onmouseenter=function(){clearTimeout(t2)};card.onmouseleave=function(){t2=setTimeout(hide,150)};
 var r=a.getBoundingClientRect(),w=card.offsetWidth,h=card.offsetHeight,x=Math.min(Math.max(8,r.left),document.documentElement.clientWidth-w-8),y=r.bottom+8;
 if(y+h>window.innerHeight-8&&r.top-h-8>0)y=r.top-h-8;card.style.left=(x+window.scrollX)+'px';card.style.top=(y+window.scrollY)+'px';
 requestAnimationFrame(function(){card&&card.classList.add('on')})}
function hide(now){if(card){card.remove();card=null}}
document.addEventListener('mouseover',function(ev){var a=ev.target.closest&&ev.target.closest('a');if(!a||!C||card&&card.contains(a))return;var c=C[href(a)];
 if(!c)return;clearTimeout(t2);if(a===cur&&card)return;cur=a;clearTimeout(t1);t1=setTimeout(function(){if(cur===a)show(a,c)},350)});
document.addEventListener('mouseout',function(ev){var a=ev.target.closest&&ev.target.closest('a');if(!a||a!==cur||a.contains(ev.relatedTarget))return;
 cur=null;clearTimeout(t1);t2=setTimeout(hide,200)});
window.addEventListener('scroll',function(){if(card&&!card.matches(':hover'))hide()},{passive:true})})()</script>"""


COPY_JS = "<script>document.addEventListener('DOMContentLoaded',function(){document.querySelectorAll('pre').forEach(function(p){var b=document.createElement('button');b.className='cp';b.type='button';b.textContent='Copy';b.onclick=function(){navigator.clipboard.writeText(p.querySelector('code').innerText).then(function(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy'},1500)})};p.appendChild(b)})})</script>"


def slug(text, seen):
    t = re.sub(r'<[^>]+>', '', text)
    t = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', t)
    t = t.replace('`', '').replace('*', '').lower()
    t = re.sub(r'[^\w\- ]', '', t).replace(' ', '-')
    n = seen.get(t, 0)
    seen[t] = n + 1
    return t if n == 0 else f'{t}-{n}'


def inline(s):
    out, i = [], 0
    codes = []

    def keep_code(m):
        codes.append('<code>' + html.escape(m.group(1)) + '</code>')
        return f'\x00{len(codes) - 1}\x00'
    s = re.sub(r'`([^`]+)`', keep_code, s)
    # raw html tags pass through; escape stray < > &
    parts = re.split(r'(<[a-zA-Z/][^>]*>)', s)
    s = ''.join(p if re.match(r'<[a-zA-Z/][^>]*>', p) else html.escape(p, quote=False) for p in parts)
    s = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', r'<img alt="\1" src="\2">', s)

    def link(m):
        href = m.group(2)
        if not href.startswith('http'):
            href = re.sub(r'\.md(#|$)', r'.html\1', href)
        return f'<a href="{href}">{m.group(1)}</a>'
    s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w*\\])\*(?!\s)(.+?)(?<!\s)\*(?!\w)', r'<em>\1</em>', s)
    s = s.replace('\\*', '*')
    s = re.sub(r'\x00(\d+)\x00', lambda m: codes[int(m.group(1))], s)
    return s


def cells(row):
    row = row.strip()
    if row.startswith('|'):
        row = row[1:]
    if row.endswith('|'):
        row = row[:-1]
    # split on | not inside backticks
    out, cur, tick = [], '', False
    for ch in row:
        if ch == '`':
            tick = not tick
        if ch == '|' and not tick:
            out.append(cur.strip()); cur = ''
        else:
            cur += ch
    out.append(cur.strip())
    return out


def convert(md):
    lines = md.split('\n')
    out, seen, i = [], {}, 0
    para = []

    def flush():
        if para:
            out.append('<p>' + inline(' '.join(para)) + '</p>')
            para.clear()
    while i < len(lines):
        l = lines[i]
        s = l.strip()
        if s.startswith('```'):
            flush()
            ind = len(l) - len(l.lstrip())
            j = i + 1; code = []
            while j < len(lines) and not lines[j].strip().startswith('```'):
                code.append(lines[j][ind:] if lines[j][:ind].strip() == '' else lines[j]); j += 1
            out.append('<pre><code>' + html.escape('\n'.join(code)) + '</code></pre>')
            i = j + 1; continue
        m = re.match(r'(#{1,6}) (.*)', l)
        if m:
            flush()
            n = len(m.group(1)); t = m.group(2)
            out.append(f'<h{n} id="{slug(t, seen)}">{inline(t)}</h{n}>')
            i += 1; continue
        if s == '---':
            flush(); out.append('<hr>'); i += 1; continue
        if s.startswith('|') and i + 1 < len(lines) and re.match(r'\s*\|[\s:|-]+\|\s*$', lines[i + 1]):
            flush()
            head = cells(l); i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(cells(lines[i])); i += 1
            t = ['<table><thead><tr>'] + [f'<th>{inline(c)}</th>' for c in head] + ['</tr></thead><tbody>']
            for r in rows:
                t.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>')
            out.append(''.join(t) + '</tbody></table>')
            continue
        lm = re.match(r'(\s*)([-*]|\d+\.) (.*)', l)
        if lm and len(lm.group(1)) == 0:
            flush()
            tag = 'ol' if lm.group(2)[0].isdigit() else 'ul'
            items = []
            while i < len(lines):
                l = lines[i]
                mm = re.match(r'([-*]|\d+\.) (.*)', l)
                if mm:
                    items.append([mm.group(2)]); i += 1; continue
                if l.startswith('   ') and items:  # continuation / nested code
                    items[-1].append(l[3:]); i += 1; continue
                if l.strip() == '' and i + 1 < len(lines) and (lines[i + 1].startswith('   ') or re.match(r'([-*]|\d+\.) ', lines[i + 1])):
                    i += 1; continue
                break
            h = [f'<{tag}>']
            for it in items:
                body = '\n'.join(it)
                inner = convert(body)
                if inner.startswith('<p>') and inner.count('<p>') == 1 and inner.endswith('</p>'):
                    inner = inner[3:-4]
                h.append(f'<li>{inner}</li>')
            out.append(''.join(h) + f'</{tag}>')
            continue
        if s.startswith('<') and not s.startswith('<code'):
            flush(); out.append(s); i += 1; continue
        if s == '':
            flush(); i += 1; continue
        para.append(s); i += 1
    flush()
    return '\n'.join(out)



_n = [0]


def svg_inline(path):
    _n[0] += 1
    s = path.read_text(encoding='utf-8')
    s = re.sub(r'<\?xml[^>]*>', '', s)
    s = re.sub(r'<title>.*?</title>', '', s, count=1, flags=re.S)
    s = s.replace('id="arr"', f'id="arr{_n[0]}"').replace('url(#arr)', f'url(#arr{_n[0]})')
    return s.replace('<svg ', '<svg class="fig" ', 1)


def embed(md_dir, m):
    """<picture> or <img> of an SVG -> the dark and the light picture, inline."""
    block = m.group(0)
    src = re.search(r'<img [^>]*src="([^"]+\.svg)"', block).group(1)
    dark = (md_dir / src).resolve()
    light = dark.parent / 'light' / dark.name
    out = f'<span class="th-dark">{svg_inline(dark)}</span>'
    if light.exists():
        out += f'<span class="th-light">{svg_inline(light)}</span>'
    return out


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'docs').mkdir(parents=True)
    shutil.copytree(ROOT / 'images', OUT / 'images')
    shutil.copytree(ROOT / 'install', OUT / 'install')
    for f in ROOT.glob('*.pdf'):
        shutil.copy(f, OUT / f.name)
    pages = [ROOT / 'README.md', *sorted((ROOT / 'docs').glob('*.md'))]
    for md in pages:
        text = md.read_text(encoding='utf-8')
        text = '\n'.join(l for l in text.split('\n') if '<!-- site:skip -->' not in l)
        body = convert(text)
        body = re.sub(r'<a href="[^"]*github\.io[^"]*"[^>]*>\s*(<picture>.*?</picture>)\s*</a>', r'\1', body, flags=re.S)
        body = re.sub(r'<picture>.*?</picture>|<img [^>]*src="[^"]+\.svg"[^>]*>',
                      lambda m: embed(md.parent, m), body, flags=re.S)
        body = re.sub(r'href="((?:\.\./)?)README\.html', r'href="\1index.html', body)
        body = body.replace(' · click to expand</summary>', '<span class="hint"></span></summary>')
        title = re.search(r'^# (.*)', text, re.M).group(1)
        up = '' if md.parent == ROOT else '../'
        rel = md.relative_to(ROOT).as_posix()
        nav = [('index.html', 'Report'), ('docs/setup-windows.html', 'Windows'), ('docs/setup-linux.html', 'Linux'),
               ('docs/setup-macos.html', 'macOS'), ('docs/platform-support.html', 'Platforms'), ('docs/timeline.html', 'Timeline')]
        bar = ('<div class="bar"><b>Faster Rust builds for Aurora with mbx</b>'
               + ''.join(f'<a href="{up}{h}">{t}</a>' for h, t in nav)
               + f'<span class="sp"></span><a href="{REPO}/blob/main/{rel}">Markdown on GitHub</a>'
               + f'<a href="{up}Faster-Rust-builds-Aurora-mbx.pdf">PDF</a>'
               + '<button id="tt" class="theme" onclick="toggleTheme()" title="Switch dark / light">Light</button></div>')
        doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
               f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
               + meta(title, SITE + ('' if md.parent == ROOT else f'docs/{md.stem}.html'))
               + f'<style>{CSS}</style>{JS}</head><body>{bar}{body}'
               + CARD_JS.replace('<script>', f'<script data-base="{up}">', 1) + COPY_JS + '</body></html>')
        dest = OUT / ('index.html' if md.parent == ROOT else f'docs/{md.stem}.html')
        dest.write_text(doc, encoding='utf-8')
        print('wrote', dest.relative_to(OUT))
    sys.path.insert(0, str(ROOT / 'tools'))
    import link_cards
    texts = [md.read_text(encoding='utf-8') for md in pages] + [f.read_text(encoding='utf-8') for f in (ROOT / 'images').glob('*.svg')]
    urls = link_cards.collect(texts)
    cards = link_cards.build(urls)
    (OUT / 'cards.json').write_text(json.dumps(cards, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'cards.json: {len(cards)} of {len(urls)} links have a card')


if __name__ == '__main__':
    build()
