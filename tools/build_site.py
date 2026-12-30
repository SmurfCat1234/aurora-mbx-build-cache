"""Build the report website (GitHub Pages) from the Markdown files.

Usage:  python tools/build_site.py [out-dir]      (default: _site)
No third-party packages. The pages embed the SVG pictures inline, so the links and
hover effects inside them work; a switch in the top bar flips dark/light (dark by default).
"""
import html, json, pathlib, re, shutil, sys, urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import data
import art, social_cards

sys.stdout.reconfigure(encoding='utf-8')
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '_site'
REPO = 'https://github.com/SmurfCat1234/aurora-mbx-build-cache'
SITE = 'https://smurfcat1234.github.io/aurora-mbx-build-cache/'
# Link previews (Discord, Slack, X, ...): Open Graph tags and a PNG card per page, see tools/social_cards.py.
FAVICON = art.MARK.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ', 1)


def meta(title, name):
    big, line, text, _, accent = social_cards.CARDS[name]
    _, img = social_cards.picture(name)
    url = SITE + ('' if name == 'index' else f'docs/{name}.html')
    big = big.replace('<br>', ' ')
    alt = big + ('. ' + social_cards.PROMISE if name == 'index' else f'. {line}.')
    m = lambda k, v, a='property': f'<meta {a}="{k}" content="{html.escape(str(v), quote=True)}">'
    return (m('description', text.replace('\n', ' '), 'name') + m('og:type', 'website' if name == 'index' else 'article') + m('og:site_name', 'Aurora Viewer × mbx build cache')
            + m('og:title', title) + m('og:description', text) + m('og:url', url) + m('og:image', SITE + img) + m('og:image:type', 'image/png')
            + m('og:image:width', 1200) + m('og:image:height', 630) + m('og:image:alt', alt)
            + m('twitter:card', 'summary_large_image', 'name') + m('theme-color', accent, 'name')
            + f'<link rel="canonical" href="{url}"><link rel="icon" type="image/svg+xml" href="data:image/svg+xml,{urllib.parse.quote(FAVICON)}">')

CSS = r"""
:root{color-scheme:dark;--page:#2a2d42;--bg:#23263a;--card:#343952;--soft:#3e4461;--fig:#3c4360;--pre:#262a40;--border:#596184;--ink:#f8f8fd;--text:#e0e3ef;--quiet:#bbc1d6;--link:#a5cbff;--code:#a9b3e02b;--stripe:#ffffff08;
 --edge:#474e6d;--shadow:0 1px 2px rgba(12,12,30,.22),0 14px 34px rgba(12,12,30,.2);
 --blue:#8fbcff;--gold:#ffd166;--goldbar:#ffd166;--coral:#ffb199;--green:#86e6b4;--violet:#cdb6ff;--teal:#74e3d0;--pink:#ffabc8;--base:#8b93b0;--on:#10152a;--glass:rgba(40,43,66,.74)}
html[data-theme=light]{color-scheme:light;--page:#f0eef6;--bg:#ffffff;--card:#ffffff;--soft:#f5f3fa;--fig:#e8ebf5;--pre:#f5f5fb;--border:#cac8da;--ink:#191a2e;--text:#30334a;--quiet:#575b73;--link:#1f58bd;--code:#3b557f1c;--stripe:#2a205a08;
 --edge:#dedbea;--shadow:0 1px 2px rgba(30,20,60,.06),0 12px 28px rgba(30,20,60,.08);
 --blue:#2258c8;--gold:#855800;--goldbar:#e0a21a;--coral:#ad3a22;--green:#17683f;--violet:#6a48c0;--teal:#0d6a62;--pink:#a92d64;--base:#9a9fb8;--on:#ffffff;--glass:rgba(255,255,255,.8)}
:root{--acc1:var(--blue)}
html{background:var(--page);scroll-behavior:smooth}
/* the page carries a faint glow of the aurora (teal, violet) and of the coming morning (coral), so it is never one flat colour */
body::before{content:"";position:fixed;inset:0;z-index:-1;background:radial-gradient(60vw 60vh at 4% 34%,#2fa89a38,transparent 70%),radial-gradient(56vw 64vh at 100% 52%,#8a56c842,transparent 70%),radial-gradient(70vw 44vh at 42% 108%,#d9786a30,transparent 72%),var(--page)}
html[data-theme=light] body::before{background:radial-gradient(60vw 60vh at 4% 34%,#5fd3c42e,transparent 70%),radial-gradient(56vw 64vh at 100% 52%,#b79bff33,transparent 70%),radial-gradient(70vw 44vh at 42% 108%,#ffb08a33,transparent 72%),var(--page)}
body{font:16px/1.65 'Segoe UI Variable Text',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:var(--text);margin:0;min-height:100vh}
footer{max-width:1040px;margin:0 auto;padding:0 22px 40px;font-size:.86em;color:var(--quiet);text-align:center}
.wrap{max-width:1040px;margin:0 auto;padding:0 22px 90px}
h1,h2,h3,h4{font-family:'Segoe UI Variable Display',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;font-weight:650;line-height:1.25;margin:26px 0 14px;color:var(--ink);scroll-margin-top:92px}
main.home{font-size:1.04em}main.home .sec p,main.home .sec li{line-height:1.7}h1{font-size:2.1em}h2{font-size:1.6em;margin-top:4px}h3{font-size:1.25em;padding-top:6px}h4{font-size:1.07em}
h2{display:flex;align-items:center;gap:12px}h2 .num{flex:none;display:grid;place-items:center;width:38px;height:38px;border-radius:12px;font-size:.72em;color:var(--acc1);background:color-mix(in srgb,var(--acc1) 14%,transparent);border:1px solid color-mix(in srgb,var(--acc1) 45%,transparent);box-sizing:border-box}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
strong{color:var(--ink)}sub{font-size:.72em;font-weight:500;color:var(--quiet)}
code{font:85% ui-monospace,Consolas,monospace;background:var(--code);padding:.2em .4em;border-radius:6px}
li{margin:4px 0}li>ul,li>ol{margin-top:4px}
table{border-collapse:separate;border-spacing:0;display:block;overflow:auto;margin:0 0 16px;border:1px solid var(--border);border-radius:12px}
th,td{border-bottom:1px solid var(--border);border-right:1px solid var(--border);padding:8px 13px;vertical-align:top}th:last-child,td:last-child{border-right:0}tr:last-child td{border-bottom:0}
th{font-weight:600;background:var(--soft);color:var(--ink);text-align:left}th.mid,td.mid{text-align:center}tr:nth-child(2n) td{background:var(--stripe)}
img{max-width:100%}svg.fig{max-width:100%;height:auto}.figbg{fill:var(--fig);stroke:var(--border)}hr{border:0;border-top:1px solid var(--border);margin:28px 0}
/* cards; each section has its own accent colour */
.sec,.intro{position:relative;background:var(--card);border:1px solid var(--edge);border-radius:18px;box-shadow:var(--shadow);padding:22px 30px 18px;margin:26px 0}
.sec:nth-of-type(8n+1),.toc>ol>li:nth-child(8n+1){--acc1:var(--coral)}.sec:nth-of-type(8n+2),.toc>ol>li:nth-child(8n+2){--acc1:var(--violet)}.sec:nth-of-type(8n+3),.toc>ol>li:nth-child(8n+3){--acc1:var(--blue)}.sec:nth-of-type(8n+4),.toc>ol>li:nth-child(8n+4){--acc1:var(--teal)}.sec:nth-of-type(8n+5),.toc>ol>li:nth-child(8n+5){--acc1:var(--blue)}.sec:nth-of-type(8n+6),.toc>ol>li:nth-child(8n+6){--acc1:var(--violet)}.sec:nth-of-type(8n+7),.toc>ol>li:nth-child(8n+7){--acc1:var(--pink)}.sec:nth-of-type(8n+8),.toc>ol>li:nth-child(8n+8){--acc1:var(--gold)}
/* a strip of night sky on top of each section, from dusk (1) to sunrise (8) */
.band{position:relative;overflow:hidden;display:flex;align-items:center;min-height:118px;margin:-22px -30px 20px;padding:0 30px;border-radius:17px 17px 0 0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.band h1,.band h2{position:relative;z-index:1;color:#fff;margin:14px 0;max-width:calc(100% - 300px);text-shadow:0 1px 10px #0006}.band h2 .num{color:#fff;background:#ffffff26;border-color:#ffffff66}
.band .pic,.end .pic{overflow:visible}.band .pic{position:absolute;right:0;bottom:0;height:100%;width:324px}.band .hand{transform-box:fill-box;transform-origin:0 100%;transition:transform 1.2s cubic-bezier(.3,1.3,.5,1)}.band:hover .hand{transform:rotate(360deg)}
.sec:not(:has(.band))>h2::before{content:"";flex:none;width:7px;height:1.05em;border-radius:4px;background:var(--acc1)}
.end{position:relative;overflow:hidden;max-width:1040px;box-sizing:border-box;margin:-40px auto 26px;width:calc(100% - 44px);border-radius:18px;padding:30px;min-height:170px;color:#fff;background:linear-gradient(90deg,#47294a,#9a5062 48%,#f4b676);box-shadow:var(--shadow)}
.end b{display:block;font-size:1.5em;margin-bottom:14px}.end>*{position:relative;z-index:1;max-width:calc(100% - 330px)}.end .pic{position:absolute;z-index:0;right:0;bottom:0;height:150px;width:412px;max-width:none}
.end .btn{background:#2b183299;border-color:#ffffff55;color:#fff}.end .btn:hover{background:#2b1832cc}
html.js .sec{transform:translateY(20px);transition:transform .6s cubic-bezier(.2,.7,.2,1)}html.js .sec.in{transform:none}
/* floating top bar: the only glass on the page */
.bar{position:sticky;top:12px;z-index:20;max-width:1290px;margin:12px auto 0;box-sizing:border-box;width:calc(100% - 24px);display:flex;align-items:center;gap:2px;padding:7px 8px 7px 16px;font-size:14px;border-radius:18px;
 background:var(--glass);-webkit-backdrop-filter:blur(20px) saturate(160%);backdrop-filter:blur(20px) saturate(160%);border:1px solid var(--border);box-shadow:var(--shadow);transition:padding .3s}
html.scrolled .bar{padding-top:4px;padding-bottom:4px}
.brand{display:flex;align-items:center;gap:9px;color:var(--ink);font-weight:650;margin-right:12px;white-space:nowrap}.brand:hover{text-decoration:none}.brand svg{width:31px;height:31px;flex:none;overflow:visible}
.brand .rays path{transform-origin:16px 18px;transition:transform .4s cubic-bezier(.3,1.5,.5,1)}.brand:hover .rays path:nth-child(odd){transform:scaleY(1.28)}.brand:hover .rays path:nth-child(2){transform:scaleY(.78)}
.nav{position:relative;display:flex;flex:1;overflow-x:auto;scrollbar-width:none}.nav::-webkit-scrollbar{display:none}
.nav a,.bar .x{position:relative;z-index:1;display:flex;align-items:center;gap:6px;color:var(--quiet);padding:7px 10px;border-radius:11px;white-space:nowrap;transition:color .2s}.nav a:hover,.nav a.here,.bar .x:hover{color:var(--ink);text-decoration:none}.nav a.here{font-weight:600}
.nav .ind{position:absolute;z-index:0;top:0;bottom:0;left:0;width:0;border-radius:11px;background:color-mix(in srgb,var(--acc1) 16%,transparent);border:1px solid color-mix(in srgb,var(--acc1) 34%,transparent);box-sizing:border-box;transition:transform .32s cubic-bezier(.3,.9,.3,1),width .32s cubic-bezier(.3,.9,.3,1)}
.theme{display:grid;place-items:center;width:36px;height:36px;cursor:pointer;color:var(--ink);background:none;border:0;border-radius:11px;padding:0}.theme:hover{background:var(--soft)}
.theme{flex:none}.bar .go{flex:none}.theme svg{width:18px;height:18px;transition:transform .5s cubic-bezier(.3,1.5,.5,1)}.theme:hover svg{transform:rotate(35deg)}
html[data-theme=light] .sun,html:not([data-theme=light]) .moon{display:none}
.ic{width:17px;height:17px;flex:none}.nav a .ic,.bar .x .ic{opacity:.85}.nav a.here .ic{color:var(--acc1);opacity:1}.nav a:nth-of-type(8n+2){--ic:var(--teal)}.nav a:hover .ic{color:var(--ic,var(--acc1));opacity:1}
.pulse{width:7px;height:7px;border-radius:50%;background:var(--green);flex:none;position:relative}.pulse::after,.live.fresh .dot::after{content:"";position:absolute;inset:0;border-radius:50%;background:var(--green);animation:pu 2.4s 3 ease-out both}@keyframes pu{0%{opacity:.7;transform:none}80%,100%{opacity:0;transform:scale(2.2)}}
@media(max-width:1330px){.bar .x{padding:7px 8px}.bar .x span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}@media(max-width:1130px){.brand span{display:none}.brand{margin-right:4px}.nav a{padding:7px 8px}}
.bar .go{margin-left:6px;padding:8px 16px;font-size:14px;border-radius:12px}
.prog{position:absolute;left:18px;right:18px;bottom:-1px;height:2px;border-radius:2px;overflow:hidden}.prog i{display:block;height:100%;background:var(--acc1);transform:scaleX(0);transform-origin:0 0}
html[data-theme=light] .th-dark,html:not([data-theme=light]) .th-light{display:none}
a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--acc1);outline-offset:3px;border-radius:8px}
/* banner: a night sky in both themes; the ridge in front has the page's colour */
.hero{position:relative;overflow:hidden;margin-top:-76px;padding:132px 22px 118px;color:#e4e6f6;background:linear-gradient(#141833,#262a58 48%,#4b3d78 78%,#8a5480);
 -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 100' preserveAspectRatio='none'%3E%3Cpath d='M0 0H1440V95C1240 91 1040 98 820 97S380 100 200 93 0 97 0 97z'/%3E%3C/svg%3E") 0 0/100% 100% no-repeat;mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1440 100' preserveAspectRatio='none'%3E%3Cpath d='M0 0H1440V95C1240 91 1040 98 820 97S380 100 200 93 0 97 0 97z'/%3E%3C/svg%3E") 0 0/100% 100% no-repeat}
.hero canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.hero .au{filter:blur(5px);height:92%;opacity:.95}
.hero .ridge{position:absolute;left:0;right:0;bottom:-1px;width:100%;height:150px;pointer-events:none}.hero .ridge .far{fill:#3a2f63}.hero .ridge .mid{fill:#231f47}
.hero .top{position:relative;z-index:2;max-width:1040px;margin:0 auto;display:grid;grid-template-columns:1.12fr .88fr;gap:30px;align-items:end}
.hero .eye{display:inline-flex;align-items:center;gap:8px;font-weight:600;color:#ffd98a;margin:0 0 12px}
.hero h1{font-size:clamp(1.95em,4.3vw,3.1em);font-weight:700;letter-spacing:-.022em;margin:0 0 16px;line-height:1.08;text-wrap:balance;color:#fff}
.hero .lead{font-size:1.1em;margin:0 0 14px;max-width:33em}.hero .adv{list-style:none;margin:6px 0 26px;padding:0;display:grid;grid-template-columns:repeat(3,1fr);gap:14px;max-width:38em}.hero .adv li{position:relative;overflow:hidden;margin:0;padding:18px 10px 16px;text-align:center;border-radius:18px;border:1.5px solid color-mix(in srgb,var(--c) 70%,transparent);background:linear-gradient(160deg,color-mix(in srgb,var(--c) 30%,#14163099),#14163099 75%);box-shadow:0 10px 30px color-mix(in srgb,var(--c) 28%,transparent);animation:advin .7s cubic-bezier(.2,1.3,.4,1) both}.hero .adv li::after{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 38%,#ffffff3d 50%,transparent 62%);transform:translateX(-100%);animation:advshine 5s ease-in-out infinite}.hero .adv svg{width:46px;height:46px;color:var(--c);display:block;margin:0 auto 8px;filter:drop-shadow(0 0 9px var(--c))}.hero .adv b{display:block;font-size:1.28em;line-height:1.2;color:#fff;letter-spacing:.01em}.hero .adv .a1{--c:#5fe0c8}.hero .adv .a2{--c:#c3a6ff;animation-delay:.18s}.hero .adv .a3{--c:#ffd166;animation-delay:.36s}.hero .adv .a2::after{animation-delay:.5s}.hero .adv .a3::after{animation-delay:1s}.hero .adv .spin{transform-origin:24px 24px;animation:advspin 5s ease-in-out infinite}.hero .adv .drop{animation:advdrop 2s ease-in-out infinite}.hero .adv .bolt{fill:color-mix(in srgb,var(--c) 35%,transparent);animation:advbolt 2.4s ease-in-out infinite}@keyframes advin{from{opacity:0;transform:translateY(26px) scale(.9)}}@keyframes advshine{0%,55%{transform:translateX(-100%)}80%,100%{transform:translateX(100%)}}@keyframes advspin{0%,50%{transform:none}80%,100%{transform:rotate(360deg)}}@keyframes advdrop{50%{transform:translateY(4px)}}@keyframes advbolt{50%{opacity:.55}}@media (max-width:560px){.hero .adv{grid-template-columns:1fr;gap:9px}.hero .adv li{display:flex;align-items:center;gap:14px;padding:11px 16px;text-align:left}.hero .adv svg{width:34px;height:34px;margin:0}}.tbl-tools{overflow-x:auto;border:1px solid var(--border);border-radius:16px;background:var(--card);margin:16px 0 12px}.tbl-tools table{display:table!important;table-layout:fixed;width:100%!important;min-width:700px;margin:0!important;border:0!important;border-radius:0!important;box-shadow:none!important;border-collapse:collapse;font-size:1em}.tbl-tools .sbx{margin:0}.tbl-tools col.name{width:23%}.tbl-tools th,.tbl-tools td{box-sizing:border-box;padding:13px 4px!important;text-align:center!important;vertical-align:middle;border:0!important;border-bottom:1px solid color-mix(in srgb,var(--border) 60%,transparent)!important;background:none;min-width:0!important;overflow-wrap:normal}.tbl-tools th{font-size:.84em;font-weight:600;line-height:1.3;color:var(--quiet);background:var(--soft)}.tbl-tools tbody tr:last-child td{border-bottom:0!important}.tbl-tools tr>:first-child{text-align:left!important;padding-left:18px!important;font-size:1.06em}.tbl-tools tr>th:first-child{font-size:.84em}.tbl-tools td a{color:var(--link);text-decoration:none;border:0;font-weight:500;background:none}.tbl-tools td a:hover{text-decoration:underline}@media(max-width:700px){.tbl-tools tr>:first-child{position:sticky;left:0;background:var(--card);z-index:1}.tbl-tools th:first-child{background:var(--soft)}}.tbl-tools .key{background:color-mix(in srgb,#5fe0c8 9%,transparent)}.tbl-tools tr.us td{background:color-mix(in srgb,#ffd166 14%,var(--card));border-bottom:1px solid #e9b33c!important}.tbl-tools tr.us td:first-child{box-shadow:inset 4px 0 0 #e9b33c}.tbl-tools tr.us td a{font-weight:800;font-size:1.08em}.mk{display:inline-grid;place-items:center;width:22px;height:22px;vertical-align:middle}.mk svg{width:22px;height:22px}.mk.y{color:#4fd1b5}.mk.p{color:#e3ad45}.mk.n{color:color-mix(in srgb,var(--quiet) 55%,transparent)}.mk.q{color:color-mix(in srgb,var(--quiet) 60%,transparent)}html[data-theme=light] .mk.y{color:#12906f}html[data-theme=light] .mk.p{color:#a96f08}.legend{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:.85em;color:var(--quiet);margin:0 0 6px}.legend span{display:inline-flex;gap:7px;align-items:center}.legend .mk,.legend .mk svg{width:17px;height:17px}
.scene{display:flex;align-items:flex-end;justify-content:flex-end;gap:16px;margin-bottom:-52px}.scene .mr{display:block;width:138px;transition:transform .3s}.scene .mr:hover{transform:rotate(-3deg) translateY(-4px)}.scene .mr img{display:block;width:100%}
.clone{width:62px;text-align:center;font-size:12.5px;font-weight:600;color:#fff}.clone svg{display:block;width:100%;overflow:visible}.clone .f{fill:#7a5f38;transition:fill .5s}.clone .g{fill:#5f4929;transition:fill .5s}.clone .t{fill:#94764a;transition:fill .5s}.clone .ok{opacity:0;transform:translateY(6px);transition:opacity .3s,transform .3s}
.clone.lit .f{fill:#e6ad54}.clone.lit .g{fill:#cf8f35}.clone.lit .t{fill:#ffdf9e}.clone.lit .ok{opacity:1;transform:none}
/* real numbers: mbx first, plain Cargo as the thin bar under it */
.cmp{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:22px 0 10px}
.cmp .c{background:var(--card);border:1px solid var(--edge);border-radius:18px;box-shadow:var(--shadow);padding:20px 24px 10px}.cmp h2{display:flex;font-size:1.3em;margin:0 0 4px}.cmp h2 svg{width:22px;height:22px;color:var(--acc1)}.cmp .c+.c{--acc1:var(--violet)}
.cmp .row{display:block;color:var(--text);padding:13px 0 14px;border-top:1px solid var(--edge)}.cmp h2+.row{border-top:0}.cmp .row:hover{text-decoration:none}.cmp .row:hover .l b{color:var(--acc1)}
.cmp .l{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.cmp .l b{color:var(--ink);font-weight:600;transition:color .2s}.cmp .pc{margin-left:auto;font-weight:700;font-size:1.12em;color:var(--green);font-variant-numeric:tabular-nums}
.cmp .pc.up{color:var(--coral)}.cmp .pc.eq{color:var(--quiet)}.cmp .sub{margin:0 0 4px;font-size:.88em;color:var(--quiet)}.cmp .end-sub{border-top:1px solid var(--edge);padding:12px 0 10px;margin:0}.cmp .sub+.row{border-top:0}
.cmp .v{display:flex;align-items:center;gap:10px;font-variant-numeric:tabular-nums;white-space:nowrap}.cmp .v i{display:block;height:20px;border-radius:4px;flex:none;width:calc((100% - 240px)*var(--w));min-width:4px;background:var(--acc1);transform-origin:0 0;animation:grow 1.1s cubic-bezier(.2,.8,.2,1) both}.cmp .v{margin-top:7px;color:var(--ink);font-weight:700;font-size:1.06em}
.cmp .v.t i{background:var(--goldbar)}.cmp .v.p{margin-top:5px;font-weight:400;font-size:.88em;color:var(--quiet)}.cmp .v.p i{height:8px;background:var(--base)}
@keyframes grow{from{transform:scaleX(0)}}
.tag{display:inline-block;font-size:.78em;font-weight:600;line-height:1.6;padding:0 8px;border-radius:6px;color:var(--gold);background:color-mix(in srgb,var(--goldbar) 17%,var(--card));white-space:nowrap}.tag.now{color:var(--green);background:color-mix(in srgb,var(--green) 16%,var(--card))}
.note{font-size:.88em;margin:12px 4px 0}
.cta{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.btn{display:inline-flex;align-items:center;gap:9px;padding:11px 17px;border-radius:12px;border:1px solid var(--border);background:var(--soft);color:var(--ink);font-weight:600;transition:transform .18s,background .18s,border-color .18s}.btn svg{width:18px;height:18px;flex:none}
.btn:hover{text-decoration:none;transform:translateY(-2px)}.btn:active{transform:none}
.hero .btn{background:rgba(255,255,255,.1);border-color:rgba(255,255,255,.28);color:#fff}.hero .btn:hover{background:rgba(255,255,255,.17)}.hero .btn.pri{background:#ffd166;color:#1d1a10;border-color:transparent}.hero .btn.pri:hover{background:#ffdd8c}.hero .btn.how{background:none;border-color:transparent}.hero .btn.res{background:rgba(255,255,255,.1);border-color:rgba(255,209,102,.55)}.hero .btn.res:hover{background:rgba(255,255,255,.17)}.hero .btn svg{color:inherit!important}
.btn.pri{color:var(--on);border-color:transparent;background:var(--blue)}.btn.pri:hover{background:color-mix(in srgb,var(--blue) 86%,var(--ink))}
.btn.res{border-color:color-mix(in srgb,var(--goldbar) 65%,var(--card));background:color-mix(in srgb,var(--goldbar) 13%,var(--card))}.btn.res svg{color:var(--gold)}.btn.res:hover{background:color-mix(in srgb,var(--goldbar) 24%,var(--card))}
.btn.how{border-color:transparent;background:none;padding:11px 6px}.btn.how svg:last-child{transition:transform .2s}.btn.how:hover{transform:none}.btn.how svg:first-child{color:var(--coral)}.btn.how:hover svg:last-child{transform:translateX(4px)}
@media(max-width:980px){.hero{padding-top:112px}.hero .top{grid-template-columns:1fr;gap:20px}.scene{justify-content:flex-start}.cmp{grid-template-columns:1fr}}
@media(max-width:940px){.brand span,.bar .x{display:none}.brand{margin-right:4px}.nav{-webkit-mask-image:linear-gradient(90deg,transparent,#000 14px,#000 calc(100% - 26px),transparent);mask-image:linear-gradient(90deg,transparent,#000 14px,#000 calc(100% - 26px),transparent);padding:0 10px}}
@media screen and (max-width:800px){td.long{min-width:215px}td:not(.mid):not(.long){min-width:92px}}@media(max-width:800px){.th-dark,.th-light{overflow-x:auto;-webkit-overflow-scrolling:touch}html[data-theme=light] .th-light,html:not([data-theme=light]) .th-dark{display:block}svg.fig{max-width:none;min-width:780px}}
@media screen and (max-width:800px){.th-dark::before,.th-light::before{content:"Swipe sideways to see the whole picture \2192";display:block;position:sticky;left:0;width:max-content;font-size:.8em;color:var(--quiet);text-align:left;margin-bottom:4px}}
@media(max-width:760px){.scene{gap:10px}.scene .mr{width:104px}.clone{width:50px}.cmp .c{padding:16px 16px 6px}.sec,.intro{padding:18px 16px 12px}.band{margin:-18px -16px 16px;padding:0 16px;min-height:104px}.band h1,.band h2{max-width:none;font-size:1.35em;margin:14px 60px 14px 0}.band .pic{opacity:.42;width:286px}.end>*{max-width:none}.end .pic{opacity:.35}.band::after,.end::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#1c1230b3 55%,#1c123080)}.end>*{z-index:1}.end{width:calc(100% - 24px);padding:22px 18px}.wrap{padding:0 12px 70px}}
/* live tracker */
.live{background:var(--card);border:1px solid var(--edge);border-radius:18px;box-shadow:var(--shadow);padding:20px 24px 16px;margin:26px 0;--acc1:var(--teal)}
.live .lh{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin-bottom:14px}.live h2{margin:0;font-size:1.3em;gap:10px}.live .when{font-size:.86em;color:var(--quiet);font-variant-numeric:tabular-nums}
.live .dot{width:10px;height:10px;border-radius:50%;background:var(--goldbar);flex:none}.live .dot{position:relative}.live.fresh .dot{background:var(--green)}
.live .re,.live .fl button,.live .mo{font:inherit;font-size:.86em;color:var(--ink);background:var(--soft);border:1px solid var(--border);border-radius:9px;padding:4px 11px;cursor:pointer}.live .re{display:inline-flex;align-items:center;gap:6px}.live .re svg{width:14px;height:14px}.live.busy .re svg{animation:spin 1s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
.live .re:hover,.live .mo:hover,.live .fl button:hover{border-color:var(--acc1)}.live .fl{margin-left:auto;display:flex}.live .fl button:first-child{border-radius:9px 0 0 9px}.live .fl button:last-child{border-radius:0 9px 9px 0;border-left:0}.live .fl [aria-pressed=true]{background:color-mix(in srgb,var(--acc1) 24%,var(--card));font-weight:600}
.live .rel{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px;font-size:.88em}.live .rel a{color:var(--text);background:var(--soft);border:1px solid var(--edge);border-radius:9px;padding:3px 11px}.live .rel b{color:var(--ink)}
.live .cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;align-items:start}.live .cols>section{background:var(--soft);border:1px solid var(--edge);border-radius:14px;padding:12px 8px 10px;min-width:0}
.live h3{display:flex;align-items:center;gap:8px;font-size:1em;margin:0;padding:0 8px 8px}.live h3 a{margin-left:auto;font-size:.8em;font-weight:500}.live .ct{font-weight:500;font-size:.85em;color:var(--quiet)}
.live ul{list-style:none;margin:0;padding:0}.live .it{margin:0;border-top:1px solid var(--edge)}.live .hd{all:unset;box-sizing:border-box;width:100%;display:flex;gap:9px;padding:9px 8px;cursor:pointer;border-radius:9px}.live .hd:hover{background:var(--card)}.live .hd:focus-visible{outline:2px solid var(--acc1);outline-offset:-2px}
.gi{width:16px;height:16px;flex:none}.live .hd .gi{margin-top:3px}.gi.g{color:var(--green)}.gi.m{color:var(--violet)}.gi.b{color:var(--blue)}.gi.r{color:var(--coral)}.gi.q{color:var(--quiet)}
.live .tx{min-width:0;flex:1}.live .ti{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;color:var(--ink);font-weight:550;font-size:.92em;line-height:1.4;overflow-wrap:anywhere}.live .on .ti{-webkit-line-clamp:9}.live .ti code{font-size:.9em;padding:.05em .3em}
.live .me{display:flex;flex-wrap:wrap;align-items:center;gap:3px 9px;margin-top:4px;font-size:.79em;color:var(--quiet)}.live .co{display:inline-flex;align-items:center;gap:4px}.live .co svg{width:13px;height:13px}.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.chip{border-radius:6px;padding:0 7px;font-weight:600;line-height:1.65;white-space:nowrap}.chip.g{color:var(--green);background:color-mix(in srgb,var(--green) 15%,var(--card))}.chip.r{color:var(--coral);background:color-mix(in srgb,var(--coral) 15%,var(--card))}.chip.y{color:var(--gold);background:color-mix(in srgb,var(--goldbar) 16%,var(--card))}.chip.v{color:var(--violet);background:color-mix(in srgb,var(--violet) 14%,var(--card))}
.live .bd{padding:0 10px 12px 33px;font-size:.86em;line-height:1.55;overflow-wrap:anywhere}.live .bd p{margin:0 0 8px}.live .who,.live .none,.live .sub{color:var(--quiet)}.live blockquote{margin:0 0 10px;padding:6px 0 6px 11px;border-left:3px solid var(--acc1)}.live blockquote b{color:var(--ink)}
.live .none{margin:0;padding:10px 8px;font-size:.92em;border-top:1px solid var(--edge)}.live .sub{margin:10px 8px 4px;font-size:.8em;font-weight:600}.live .old .ti{font-weight:450}.live .mo{margin:10px 8px 2px}.live .ft{margin:12px 2px 0;font-size:.88em;color:var(--quiet)}
@media(min-width:1180px){.live[data-full="1"]{width:1240px;max-width:calc(100vw - 60px);margin-left:50%;transform:translateX(-50%);box-sizing:border-box}}
@media(max-width:900px){.live .cols{grid-template-columns:1fr}.live{padding:16px 14px 14px}.live .fl{margin-left:0}}
/* contents as a menu */
.toc ol{list-style:none;padding:0;margin:8px 0 0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;counter-reset:t}
.toc>ol>li{counter-increment:t;margin:0;background:var(--soft);border:1px solid var(--edge);border-radius:14px;padding:12px 14px;transition:transform .15s,border-color .15s}
.toc>ol>li:hover{transform:translateY(-3px);border-color:color-mix(in srgb,var(--acc1) 60%,transparent)}
.toc>ol>li{overflow:hidden}.tb{position:relative;display:block;height:64px;margin:-12px -14px 11px;overflow:hidden;-webkit-print-color-adjust:exact;print-color-adjust:exact}.tb .pic{position:absolute;right:0;bottom:0;height:64px;width:176px;overflow:visible}.toc>ol>li>a{font-weight:650;color:var(--ink)}.toc>ol>li>a::before{content:counter(t);display:inline-grid;place-items:center;width:24px;height:24px;margin-right:8px;border-radius:8px;font-size:12px;color:var(--acc1);background:color-mix(in srgb,var(--acc1) 18%,transparent)}html[data-theme=light] .toc>ol>li>a::before{background:color-mix(in srgb,var(--acc1) 7%,#fff)}
.toc ul{list-style:none;padding:0;margin:6px 0 0;font-size:.88em}.toc ul li{margin:2px 0;color:var(--quiet)}.toc ul li::before{content:"› ";color:var(--quiet)}
.toc-h{color:var(--ink);font-weight:650;font-size:1.1em}
/* side menu (wide screens) */
.side{display:none}
@media(min-width:1590px){.side{display:block;position:fixed;top:92px;left:calc(50% - 520px - 262px);width:236px;box-sizing:border-box;max-height:calc(100vh - 120px);overflow:auto;font-size:13.5px;
 background:var(--card);border:1px solid var(--edge);border-radius:14px;padding:12px 10px;box-shadow:var(--shadow)}
 .side .ind{position:absolute;left:10px;right:10px;top:0;height:0;border-radius:9px;background:color-mix(in srgb,var(--acc1) 16%,transparent);border-left:2px solid var(--acc1);box-sizing:border-box;transition:transform .35s cubic-bezier(.3,.9,.3,1),height .35s}
 .side a{position:relative;display:block;color:var(--quiet);padding:4px 10px;border-radius:8px;border-left:2px solid transparent}.side a:hover{color:var(--ink);text-decoration:none;background:var(--stripe)}
 .side a.on{color:var(--ink)}
 .side .s3{padding-left:22px;font-size:12.5px;display:none}.side .grp.open .s3{display:block}}
/* code blocks */
.code{margin:12px 0 16px;border:1px solid var(--border);border-radius:12px;overflow:hidden;background:var(--pre)}
.code .hd{display:flex;align-items:center;gap:8px;padding:6px 10px 6px 14px;font-size:12px;color:var(--quiet);border-bottom:1px solid var(--edge)}
.code .hd .lg{flex:1;font-weight:600}
.code .hd button,.more{font-family:inherit;font-size:12px;line-height:1;padding:5px 10px;border-radius:7px;cursor:pointer;background:var(--card);color:var(--ink);border:1px solid var(--border)}
.code .hd button:hover,.more:hover{border-color:var(--link)}
pre{margin:0;padding:14px 16px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:transparent}pre code{background:none;padding:0;font-size:85%;line-height:1.55}
html.nowrap pre{white-space:pre;overflow-wrap:normal}
.code.fold pre{max-height:9.6em;overflow:hidden;position:relative}
.code.fold pre::after{content:"";position:absolute;left:0;right:0;bottom:0;height:4.5em;background:linear-gradient(transparent,var(--pre))}
.code .ft{padding:0 10px 10px}.code:not(.long) .ft{display:none}
/* expandable blocks */
details{border:1px solid var(--edge);border-radius:16px;margin:16px 0;background:var(--soft);transition:box-shadow .2s,border-color .2s}
details:hover,details[open]{border-color:color-mix(in srgb,var(--acc1) 55%,transparent)}details[open]{box-shadow:var(--shadow)}
details>summary{cursor:pointer;list-style:none;padding:15px 20px;font-size:1.12em;border-radius:16px;color:var(--ink);display:flex;align-items:center;gap:14px;user-select:none}
details>summary::-webkit-details-marker{display:none}details>summary::marker{content:""}
details>summary::before{content:"\25B6";flex:none;display:grid;place-items:center;width:32px;height:32px;border-radius:50%;border:2px solid var(--acc1);color:var(--acc1);font-size:12px;padding-left:2px;box-sizing:border-box;transition:transform .25s ease,background .2s,color .2s}
details>summary:hover::before{background:var(--acc1);color:var(--bg)}
details[open]>summary::before{transform:rotate(90deg);background:var(--acc1);color:var(--bg);padding:0 0 2px}
details[open]>summary{border-radius:16px 16px 0 0;border-bottom:1px solid var(--edge)}
.hint{margin-left:auto;flex:none;font-size:12.5px;color:var(--quiet);border:1px solid var(--border);border-radius:999px;padding:4px 12px;background:var(--card)}
.hint::after{content:"click to expand"}details[open]>summary .hint::after{content:"click to close"}
details>:not(summary){margin-left:22px;margin-right:22px}details>:last-child{margin-bottom:18px}
details[open]>:not(summary){animation:dd .3s ease-out}@keyframes dd{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:none}}
details details{border-radius:12px;margin:10px 0 18px}details details>summary{font-size:.92em;padding:9px 14px;border-radius:12px;color:var(--quiet)}
details details>summary::before{width:24px;height:24px;font-size:9px}details details[open]>summary{border-radius:12px 12px 0 0}
details h4{margin-top:30px;padding-top:14px;border-top:1px dashed var(--edge)}details h4:first-of-type{border-top:0}
/* scrollbars: the browser still does the scrolling, only the bar is drawn by the page (mouse users) */
.side{scrollbar-width:thin;scrollbar-color:var(--border) transparent}
@media(hover:hover){html.js.sb{scrollbar-width:none}html.js.sb::-webkit-scrollbar{width:0;height:0}.sbx>.sbs{scrollbar-width:none}.sbx>.sbs::-webkit-scrollbar{display:none}}
.sbx{position:relative;margin:0 0 16px}.code .sbx{margin:0}.code .sbx:has(>.sbt:not(.off)){margin-bottom:16px}.sbx>.sbs{margin-bottom:0!important}
.sbt{position:absolute;left:2px;right:2px;bottom:-13px;height:12px;cursor:pointer;touch-action:none}.sbt.y{position:fixed;z-index:30;left:auto;right:2px;top:4px;bottom:4px;width:16px;height:auto}
.sbt i{position:absolute;left:0;top:3px;height:6px;border-radius:9px;background:linear-gradient(90deg,#5fd3c4,#7aa8ff 55%,#b79bff);opacity:.62;transition:height .2s,top .2s,opacity .2s,width .2s,right .2s}.sbt.y i{left:auto;right:4px;top:0;width:6px;background:linear-gradient(#5fd3c4,#7aa8ff 45%,#b79bff 75%,#ff9f8a)}
.sbt::before{content:"";position:absolute;left:0;right:0;top:5px;height:2px;border-radius:2px;background:var(--border);opacity:.7}.sbt.y::before{left:auto;right:6px;top:0;bottom:0;width:2px;height:auto;opacity:0;transition:opacity .25s}
.sbt:hover i,.sbt.drag i{opacity:1;height:10px;top:1px}.sbt.y:hover i,.sbt.y.drag i{width:11px;right:2px;top:0}.sbt.y:hover::before,.sbt.y.drag::before{opacity:.7}.sbt.off{display:none!important}.sbt i::after{content:"";position:absolute;inset:0;border-radius:inherit;background:linear-gradient(100deg,transparent 30%,rgba(255,255,255,.6) 50%,transparent 70%) no-repeat -120% 0/60% 100%}.sbt.go i::after{animation:sh 1s ease-out}@keyframes sh{to{background-position:220% 0}}
.wrap table{width:fit-content;max-width:100%}
/* hover cards */
.hc{position:absolute;z-index:40;width:360px;max-width:calc(100vw - 24px);background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:12px;box-shadow:0 8px 24px #0006;padding:12px 14px;font-size:13px;line-height:1.45;opacity:0;transform:translateY(4px);transition:opacity .12s,transform .12s;pointer-events:auto}
.hc.on{opacity:1;transform:none}.hc .rp{color:var(--quiet);font-size:12px}.hc .tt{display:block;color:var(--ink);font-weight:600;font-size:14.5px;margin:4px 0 6px}.hc .tt:hover{color:var(--link)}.hc .tt .n{color:var(--quiet);font-weight:400}
.hc .st{display:inline-block;border-radius:20px;padding:1px 10px;font-size:12px;font-weight:600;color:#fff;margin-right:6px}
.st.open{background:#1f883d}.st.merged{background:#8250df}.st.closed{background:#cf222e}.st.done{background:#8250df}.st.draft,.st.plain{background:#59636e}.st.released{background:#1f883d}.st.answered{background:#1f883d}
.hc .bd{margin:8px 0 0;color:var(--quiet)}.hc .mt{margin-top:8px;color:var(--quiet);font-size:12px}.hc .lb{display:inline-block;border:1px solid var(--border);border-radius:20px;padding:0 8px;margin:6px 4px 0 0;font-size:11.5px}
.hc code{font-size:11.5px}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}html{scroll-behavior:auto!important}html.js .sec{opacity:1;transform:none}}
@media print{:root{color-scheme:light;--page:#fff;--bg:#ffffff;--card:#ffffff;--soft:#f5f3fa;--fig:#e8ebf5;--pre:#f5f5fb;--border:#cac8da;--ink:#191a2e;--text:#30334a;--quiet:#575b73;--link:#1f58bd;--code:#3b557f1c;--stripe:#2a205a08; --edge:#dedbea;--shadow:0 1px 2px rgba(30,20,60,.06),0 12px 28px rgba(30,20,60,.08); --blue:#2258c8;--gold:#855800;--goldbar:#e0a21a;--coral:#ad3a22;--green:#17683f;--violet:#6a48c0;--teal:#0d6a62;--pink:#a92d64;--base:#9a9fb8;--on:#ffffff;--glass:rgba(255,255,255,.8)}.live,.end,.sbt,body::before,.scene,.hero canvas,.hero .ridge{display:none!important}.hero{margin:0;background:none!important;-webkit-mask:none;mask:none;color:var(--text);padding:0!important}.hero h1{color:var(--ink)}.hero .eye{color:var(--gold)}.cmp .c{break-inside:avoid}.cmp .v i{-webkit-print-color-adjust:exact;print-color-adjust:exact}html:not([data-theme=light]) .th-dark{display:none}html:not([data-theme=light]) .th-light{display:inline}table{display:table;overflow:visible;width:auto;font-size:.78em}th,td{padding:5px 7px;overflow-wrap:anywhere}th{overflow-wrap:normal}.bar,.side,.hc,.code .hd,.code .ft,.cta{display:none}html.js .sec{opacity:1;transform:none}*{animation:none!important;transition:none!important}.tag{-webkit-print-color-adjust:exact;print-color-adjust:exact}.code.fold pre{max-height:none}.code.fold pre::after{display:none}}
"""

UI_JS = r"""<script>(function(){
var d=document.documentElement;try{if(localStorage.getItem('wrap')==='off')d.classList.add('nowrap')}catch(e){}
document.addEventListener('DOMContentLoaded',function(){
 var bar=document.querySelector('.prog i');
 function prog(){var h=d.scrollHeight-d.clientHeight;bar&&(bar.style.transform='scaleX('+(h>0?d.scrollTop/h:0)+')');d.classList.toggle('scrolled',d.scrollTop>40)}
 window.addEventListener('scroll',prog,{passive:true});prog();
 var secs=document.querySelectorAll('.sec');
 if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},{rootMargin:'0px 0px -8% 0px'});
  secs.forEach(function(s){io.observe(s)})}else secs.forEach(function(s){s.classList.add('in')});
 function jump(){if(!location.hash)return;var t=null;try{t=document.getElementById(decodeURIComponent(location.hash.slice(1)))}catch(e){}if(!t)return;var s=t.closest('.sec');if(s&&!s.classList.contains('in')){s.style.transition='none';s.classList.add('in');s.getBoundingClientRect();setTimeout(function(){s.style.transition=''},50)}
  var dt=t.closest('details');while(dt){dt.open=true;dt=dt.parentElement.closest('details')}d.style.scrollBehavior='auto';t.scrollIntoView();d.style.scrollBehavior=''}
 jump();window.addEventListener('load',function(){setTimeout(jump,30)});
 document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a[href^="#"]');if(!a)return;var t=document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
  if(!t)return;var s=t.closest('.sec');if(s&&!s.classList.contains('in')){s.style.transition='none';s.classList.add('in');s.getBoundingClientRect();setTimeout(function(){s.style.transition=''},50)}var dt=t.closest('details');while(dt){dt.open=true;dt=dt.parentElement.closest('details')}});
 // side menu: highlight the section in view
 var links=[].slice.call(document.querySelectorAll('.side a')),heads=links.map(function(a){return document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)))});
 var last=-2;function spy(){var y=window.innerHeight*.25,cur=-1;heads.forEach(function(h,i){if(h&&h.getBoundingClientRect().top<y)cur=i});
  if(cur===last)return;last=cur;links.forEach(function(a,i){a.classList.toggle('on',i===cur)});document.querySelectorAll('.side .grp').forEach(function(g){g.classList.toggle('open',!!g.querySelector('a.on'))});
  var si=document.querySelector('.side .ind'),on=links[cur];if(si){si.style.height=on?on.offsetHeight+'px':0;if(on)si.style.transform='translateY('+on.offsetTop+'px)'}}
 if(links.length){window.addEventListener('scroll',spy,{passive:true});spy();window.addEventListener('resize',function(){last=-2;spy()})}
 // code blocks: language label, wrap switch, copy, fold long ones
 document.querySelectorAll('pre').forEach(function(p){var c=p.querySelector('code');if(!c)return;
  var box=document.createElement('div');box.className='code';p.parentNode.insertBefore(box,p);
  var lg={powershell:'PowerShell',sh:'Shell',toml:'TOML'}[p.dataset.lang]||p.dataset.lang||'Text';
  var hd=document.createElement('div');hd.className='hd';hd.innerHTML='<span class="lg"></span><button type="button" class="wr" title="Wrap long lines on or off"></button><button type="button" class="cpy">Copy</button>';
  hd.querySelector('.lg').textContent=lg;box.appendChild(hd);box.appendChild(p);
  hd.querySelector('.cpy').onclick=function(){var b=this;navigator.clipboard.writeText(c.innerText).then(function(){b.textContent='Copied \u2713';setTimeout(function(){b.textContent='Copy'},1500)})};
  hd.querySelector('.wr').onclick=function(){var off=!d.classList.contains('nowrap');d.classList.toggle('nowrap',off);try{localStorage.setItem('wrap',off?'off':'on')}catch(e){}wl()};
  var n=c.textContent.replace(/\n$/,'').split('\n').length;
  if(n>6){box.classList.add('long','fold');var ft=document.createElement('div');ft.className='ft';var b=document.createElement('button');b.type='button';b.className='more';
   function lab(){b.textContent=box.classList.contains('fold')?'\u25BE Show all '+n+' lines':'\u25B4 Show less'}lab();
   b.onclick=function(){box.classList.toggle('fold');lab();if(box.classList.contains('fold'))box.scrollIntoView({block:'nearest'})};ft.appendChild(b);box.appendChild(ft)}});
 // top bar: the marker slides to the link under the pointer
 var nav=document.querySelector('.nav');if(nav){var ind=nav.querySelector('.ind'),here=nav.querySelector('.here');
  var mv=function(a){if(!a){ind.style.width=0;return}ind.style.width=a.offsetWidth+'px';ind.style.transform='translateX('+a.offsetLeft+'px)'};
  nav.querySelectorAll('a').forEach(function(a){a.addEventListener('mouseenter',function(){mv(a)})});nav.addEventListener('mouseleave',function(){mv(here)});ind.style.transition='none';mv(here);ind.offsetWidth;ind.style.transition='';if(here)nav.scrollLeft=here.offsetLeft-(nav.clientWidth-here.offsetWidth)/2;window.addEventListener('resize',function(){mv(here)})}
 // scrollbars: a drawn thumb over native scrolling; drag it, or click the track to page
 if(window.matchMedia&&matchMedia('(hover:hover)').matches){var sb=function(el,root,y){var t=document.createElement('div'),th=document.createElement('i'),tm;t.className='sbt'+(y?' y':'');t.setAttribute('aria-hidden','true');t.appendChild(th);root.appendChild(t);
  var V=function(){return y?[el.clientHeight,el.scrollHeight,el.scrollTop,t.clientHeight]:[el.clientWidth,el.scrollWidth,el.scrollLeft,t.clientWidth]},len=0,g0=null,t0=0;
  var up=function(){var v=V();t.classList.toggle('off',v[1]-v[0]<3);v=V();len=Math.max(36,v[3]*v[0]/v[1]);th.style[y?'height':'width']=len+'px';th.style.transform='translate'+(y?'Y':'X')+'('+(v[1]>v[0]?(v[3]-len)*v[2]/(v[1]-v[0]):0)+'px)'};
  (y?window:el).addEventListener('scroll',function(){up();if(!tm)t.classList.add('go');clearTimeout(tm);tm=setTimeout(function(){tm=0;t.classList.remove('go')},1000)},{passive:true});
  t.addEventListener('pointerdown',function(ev){if(ev.button)return;ev.preventDefault();var r=th.getBoundingClientRect(),p=y?ev.clientY:ev.clientX,a=y?r.top:r.left,v=V();
   if(p<a||p>a+len){var q=p<a?-1:1,g=v[2],calm=matchMedia('(prefers-reduced-motion: reduce)').matches,rp,step=function(){var c=th.getBoundingClientRect(),z=y?c.top:c.left;if(rp&&(q<0?p>=z:p<=z+len))return;if(g0!=null&&Date.now()-t0<900)g=g0;g=Math.max(0,Math.min(v[1]-v[0],g+q*v[0]*.9));g0=g;t0=Date.now();var o={behavior:calm||rp?'instant':'smooth'};o[y?'top':'left']=g;el.scrollTo(o)},stop=function(){clearTimeout(rp);clearInterval(rp);window.removeEventListener('pointerup',stop);window.removeEventListener('pointercancel',stop)};step();rp=setTimeout(function(){rp=setInterval(step,90)},400);window.addEventListener('pointerup',stop);window.addEventListener('pointercancel',stop);return}
   t.setPointerCapture(ev.pointerId);t.classList.add('drag');var s0=v[2];d.style.scrollBehavior='auto';
   var mv=function(e){var n=(y?e.clientY:e.clientX)-p;el[y?'scrollTop':'scrollLeft']=s0+n*(v[1]-v[0])/(v[3]-len)},end=function(){t.classList.remove('drag');d.style.scrollBehavior='';t.removeEventListener('pointermove',mv);t.removeEventListener('pointerup',end);t.removeEventListener('pointercancel',end)};
   t.addEventListener('pointermove',mv);t.addEventListener('pointerup',end);t.addEventListener('pointercancel',end)});
  up();window.addEventListener('resize',up);if('ResizeObserver' in window)new ResizeObserver(up).observe(y?document.body:el);return up};
  d.classList.add('sb');sb(document.scrollingElement||d,document.body,true);
  document.querySelectorAll('table,.th-dark,.th-light,.code pre').forEach(function(el){if(el.closest('.sbx'))return;var b=document.createElement('div');b.className='sbx';el.parentNode.insertBefore(b,el);b.appendChild(el);el.classList.add('sbs');sb(el,b,false)})}
 function wl(){var on=!d.classList.contains('nowrap');document.querySelectorAll('.code .wr').forEach(function(b){b.textContent=on?'\u21B5 Wrap: on':'\u2194 Wrap: off'})}wl();
})})()</script>"""

JS = r"""<script>(function(){var k='theme',d=document.documentElement,s=null;d.classList.add('js');try{s=localStorage.getItem(k)}catch(e){}
if(s==='light')d.setAttribute('data-theme','light');
window.toggleTheme=function(){var l=d.getAttribute('data-theme')!=='light';if(l)d.setAttribute('data-theme','light');else d.removeAttribute('data-theme');
try{localStorage.setItem(k,l?'light':'dark')}catch(e){}label()};
function label(){var b=document.getElementById('tt');if(b)b.setAttribute('aria-label',d.getAttribute('data-theme')==='light'?'Switch to dark':'Switch to light')}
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




HERO = """<header class="hero sky"><canvas class="au" aria-hidden="true"></canvas><canvas class="st" aria-hidden="true"></canvas>
<svg class="ridge" viewBox="0 0 1440 150" preserveAspectRatio="none" aria-hidden="true"><path class="far" d="M0 92 130 40 250 78 392 18 520 74 640 46 790 92 930 30 1060 76 1200 26 1330 70 1440 38V150H0z"/><path class="mid" d="M0 112 170 74 300 104 470 58 650 108 820 80 980 112 1150 66 1310 104 1440 80V150H0z"/></svg>
<div class="top"><div><p class="eye">Aurora Viewer &times; mbx build cache</p>
<h1>Build Aurora once.<br>Reuse it everywhere.</h1>
<p class="lead">mbx is a build cache: one cache for your whole computer. What one clone of Aurora compiles, the next one reuses.</p>
<ul class="adv"><li class="a1"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><g class="spin"><path d="M38 20a15 15 0 0 0-27-4M10 28a15 15 0 0 0 27 4"/><path d="M11 8v9h9M37 40v-9h-9"/></g></svg><b>Reuses builds</b></li><li class="a2"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><g class="drop"><path d="M24 6v13M18 14l6 6 6-6"/></g><path d="M8 27h32v13H8z"/><path d="M15 33.5h2M22 33.5h2"/></svg><b>Saves disk</b></li><li class="a3"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="bolt" d="M27 5 12 27h11l-2 16 15-23H25z"/></svg><b>Saves time</b></li></ul>
<div class="cta"><a class="btn pri" href="#install"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10.5l5 5 5-5M4 20.5h16"/></svg>Install it</a><a class="btn res" href="docs/details.html#4-results"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 20v-7M12 20V4M19 20v-11"/></svg>See the results</a><a class="btn how" href="docs/details.html#how-mbx-works">How it works<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg></a></div></div>
<div class="scene"><a class="mr" href="https://mr-boxington.jdx.dev" title="mbx (Mr Boxington), the build cache" target="_blank" rel="noopener"><img src="images/mbx-logo.svg" alt="Mr Boxington, the mbx logo: a cardboard box with a monocle and a mustache"></a><div class="clone"><svg viewBox="0 0 24 30" aria-hidden="true"><g class="ok"><circle cx="12" cy="4" r="4" fill="#5fd083"/><path d="M10.2 4l1.3 1.4 2.4-2.7" fill="none" stroke="#0f2a18" stroke-width="1.2" stroke-linecap="round"/></g><path class="t" d="M12 9.5 22 14 12 18.5 2 14z"/><path class="f" d="M2 14 12 18.5V29L2 24.5z"/><path class="g" d="M22 14 12 18.5V29l10-4.5z"/></svg>clone 2</div><div class="clone"><svg viewBox="0 0 24 30" aria-hidden="true"><g class="ok"><circle cx="12" cy="4" r="4" fill="#5fd083"/><path d="M10.2 4l1.3 1.4 2.4-2.7" fill="none" stroke="#0f2a18" stroke-width="1.2" stroke-linecap="round"/></g><path class="t" d="M12 9.5 22 14 12 18.5 2 14z"/><path class="f" d="M2 14 12 18.5V29L2 24.5z"/><path class="g" d="M22 14 12 18.5V29l10-4.5z"/></svg>clone 3</div><div class="clone"><svg viewBox="0 0 24 30" aria-hidden="true"><g class="ok"><circle cx="12" cy="4" r="4" fill="#5fd083"/><path d="M10.2 4l1.3 1.4 2.4-2.7" fill="none" stroke="#0f2a18" stroke-width="1.2" stroke-linecap="round"/></g><path class="t" d="M12 9.5 22 14 12 18.5 2 14z"/><path class="f" d="M2 14 12 18.5V29L2 24.5z"/><path class="g" d="M22 14 12 18.5V29l10-4.5z"/></svg>clone 4</div></div></div></header>"""
HERO = (HERO.replace('@CLONE@', social_cards.CLONE).replace('@PLAIN@', social_cards.PLAIN).replace('@TODAY@', social_cards.TODAY))

CLOCK = '''<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM12 9v4l2.5 2M9.5 2h5"/></svg>'''
CLOCK_HEAD = '''<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'''
CHECK = CLOCK_HEAD + '<path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
HOURGLASS = CLOCK_HEAD + '<path d="M6 3h12M6 21h12M7 3c0 5 5 6 5 9s-5 4-5 9M17 3c0 5-5 6-5 9s5 4 5 9"/></svg>'
DISKS = '''<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></svg>'''


def number_row(link, name, tag, base, lo, hi, fmt, say=None):
    """One comparison of the home page: mbx (lo to hi) against plain Cargo, with bars to scale."""
    k = max(base, hi)
    p = [round((v / base - 1) * 100) for v in (lo, hi)]
    sign = lambda v: f'&minus;{-v} %' if v < 0 else f'+{v} %'
    near = max(abs(v) for v in p) < 3
    change = 'same' if near else sign(p[1]) if hi < base and p[1] - p[0] < 3 or p[0] == p[1] else f'{sign(p[0])} to {sign(p[1])}'
    change, near = say or change, near or say == 'about the same'
    value = fmt(lo) if fmt(lo) == fmt(hi) else (fmt(lo).rsplit(' ', 1)[0] if fmt(lo)[-1] == fmt(hi)[-1] and 'min' not in fmt(hi) else fmt(lo)) + ' to ' + fmt(hi)
    return (f'<a class="row" href="{link}"><span class="l"><b>{name}</b>' + (f'<span class="tag{" now" if tag == "released" else ""}">{tag}</span>' if tag else '')
            + f'<span class="pc{" eq" if near else " up" if hi > base else ""}">{change}</span></span><span class="v t"><i style="--w:{hi / k:.3f}"></i>{value}</span>'
            + f'<span class="v p"><i style="--w:{base / k:.3f}"></i>plain Cargo {fmt(base)}</span></a>')


def numbers():
    """The home page: what gets better and what gets a little worse, on current Aurora."""
    d = data
    whole = lambda v: d.minutes(round(v))
    gb = lambda v: f'{v:.1f}'.removesuffix('.0') + ' GB'
    mean = lambda w, *keys: (lambda r: sum(r) / len(r))([v for k in keys for v in d.runs(w + k)])
    def row(link, name, keys, fmt=whole, say=None):
        m = mean('laptop260-on.', *keys)
        # very first build: plain Cargo's run on the quiet PC (its other run was disturbed)
        p = min(d.runs('laptop260-cargo.first-build')) if keys == ['first-build'] else mean('laptop260-cargo.', *keys)
        return number_row('docs/details.html#' + link, name, '', p, m, m, fmt, say)
    top = 'mbx-against-plain-cargo'
    good = row(top, 'Build a new clone', ['new-clone']) + row(top, 'Undo all your edits and build', ['undo-all']) + row('disk-space', 'Extra disk for a second clone', ['extra-disk'], gb)
    bad = (row(top, 'First edit in a new clone', ['first-edit'], say='a little slower')
           + row('does-it-make-small-edits-faster', 'Later small edits (average of two files)', ['edit-places', 'edit-people'], say='2 to 4 s more')
           + row('the-very-first-build', 'Very first build', ['first-build'], say='a little slower'))
    return (f'<div class="cmp"><div class="c"><h2>{CHECK}Much better</h2><p class="sub">Code that was built before.</p>{good}</div>'
            f'<div class="c"><h2>{HOURGLASS}A little slower</h2><p class="sub">Everything you change or build for the first time.</p>{bad}</div></div>'
            '<p class="note">Current Aurora, mbx 2.6.0, one Windows laptop. <a href="docs/details.html">Full report</a>.</p>')


NUMBERS = numbers()


def tracker(snap, full):
    re_ic = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.300 6.300M20 4.500V11h-6.500"/></svg>'
    data = json.dumps(snap, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    foot = '<p class="ft">' + ('' if full else 'Click an item for its summary and last reply. <a href="docs/tracker.html">Open the full tracker</a> or see <a href="docs/details.html#6-status-today">what we are waiting for</a>. ') + 'Your browser loads this list from api.github.com, so GitHub sees your IP address.</p>'
    return (f'<div class="live" id="mbx-now" data-full="{int(full)}"><div class="lh"><h2><span class="dot"></span>mbx on GitHub, live</h2><span class="when" role="status"></span>'
            f'<button type="button" class="re">{re_ic}Refresh</button><span class="fl"><button type="button" data-f="all" aria-pressed="true">Everything</button><button type="button" data-f="us" aria-pressed="false">Related to Aurora</button></span></div>'
            f'<div class="rel"></div><div class="cols"><noscript>This list needs JavaScript. See <a href="https://github.com/jdx/mr-boxington">mbx on GitHub</a>.</noscript></div>{foot}<script type="application/json">{data}</script></div>')


def band(n, inner):
    return f'<div class="band" style="background:linear-gradient(90deg,{art.SKY[n]})">{inner}{art.SCENES[n]}</div>'


def toc_pictures(ol):
    """Put a small copy of each section's banner on its card in the contents."""
    for n in art.SCENES:
        ol = re.sub(rf'<li>(<a href="#{n}-)', lambda m: f'<li><span class="tb" style="background:linear-gradient(90deg,{art.SKY[n]})">{art.SCENES[n]}</span>{m.group(1)}', ol, count=1)
    return ol


# the banner picture of the other pages
PAGE_SCENE = {'details': 4, 'setup-windows': 7, 'setup-linux': 2, 'setup-macos': 8, 'platform-support': 3, 'timeline': 5, 'tracker': 6, 'older-results': 4}
TRACK = (ROOT / 'tools' / 'tracker.js').read_text(encoding='utf-8')
SKY = (ROOT / 'tools' / 'sky.js').read_text(encoding='utf-8')
FOOT = ('An independent report, not an official mbx or Aurora Viewer page. Mr Boxington logo, also used inside our drawings: '
        '<a href="https://github.com/jdx/mr-boxington">jdx/mr-boxington</a>, MIT License. Visits and clicks are counted with <a href="https://www.goatcounter.com">GoatCounter</a>, without cookies.')


# Visit counts (GoatCounter: no cookies). Page views count by themselves; the script below adds one named event per important click.
# It ignores localhost, and any browser that has once opened a page with #toggle-goatcounter.
STATS = r"""<script>(function(){
function name(t){
  var a=t.closest('a'),pg=(location.pathname.split('/').pop()||'index').replace('.html','')||'index';
  if(t.closest('.cpy'))return'copy-command: '+pg;
  if(t.closest('.live .re'))return'tracker: refresh';
  if(t.closest('.live [data-id]')&&!a)return'tracker: open item';
  if(!a)return'';
  var u;try{u=new URL(a.getAttribute('href')||a.getAttribute('xlink:href')||'',document.baseURI)}catch(e){return''}  // also right for links inside the SVG pictures
  var h=u.href;
  if(a.matches('.go')||(a.matches('.btn')&&/#install$/.test(h)))return'button: install';
  if(/\.pdf($|[?#])/.test(h))return'link: PDF';
  if(u.host===location.host)return'';
  if(h.replace(/\/$/,'')==='@REPO@')return'link: our GitHub repo';
  if(h.indexOf('@REPO@')===0)return'link: our GitHub files';
  if(/^mr-boxington\./.test(u.host))return'link: mbx website';
  if(h.indexOf('https://github.com/jdx/mr-boxington')===0)return'link: mbx on GitHub';
  return/^https?:$/.test(u.protocol)?'link: '+u.host:'';
}
function on(e){if(e.type==='auxclick'&&e.button!==1)return;var g=window.goatcounter,n=e.target.closest&&name(e.target);if(n&&g&&g.count)g.count({path:n,title:n,event:true})}
document.addEventListener('click',on,true);document.addEventListener('auxclick',on,true);
})()</script><script data-goatcounter="https://sloth7-mbx.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>""".replace('@REPO@', REPO)


def side_menu(body):
    """A menu of the h2 and h3 headings, for wide screens; the one in view is highlighted."""
    out = []
    for m in re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h\1>', body):
        lvl, hid, txt = m.group(1), m.group(2), re.sub(r'<[^>]+>', '', m.group(3))
        if lvl == '2':
            txt = re.sub(r'<[^>]+>', '', re.sub(r'<span class="num">(\d)</span>', r'\1. ', m.group(3))).split(':')[0]
            out.append(('2', hid, txt))
        else:
            out.append(('3', hid, txt))
    if not out:
        return ''
    h, open_grp = ['<nav class="side"><span class="ind"></span>'], False
    for lvl, hid, txt in out:
        if lvl == '2':
            if open_grp:
                h.append('</div>')
            h.append(f'<div class="grp"><a href="#{hid}">{txt}</a>'); open_grp = True
        else:
            h.append(f'<a class="s3" href="#{hid}">{txt}</a>')
    if open_grp:
        h.append('</div>')
    return ''.join(h) + '</nav>'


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
    s = re.sub(r'~~(.+?)~~', r'<del>\1</del>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w*\\])\*(?!\s)(.+?)(?<!\s)\*(?!\w)', r'<em>\1</em>', s)
    s = s.replace('\\*', '*')
    s = re.sub(r'\x00(\d+)\x00', lambda m: codes[int(m.group(1))], s)
    return s


def long_cell(c):
    """Cells with a sentence keep a readable width on phones."""
    return ' class="long"' if len(re.sub(r'\]\([^)]*\)', '', c)) > 60 else ''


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
            lang = s[3:].strip()
            out.append(f'<pre data-lang="{lang}"><code>' + html.escape('\n'.join(code)) + '</code></pre>')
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
            head = cells(l)
            mid = [' class="mid"' if re.fullmatch(r':-+:', c.strip()) else '' for c in cells(lines[i + 1])]; i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(cells(lines[i])); i += 1
            t = ['<table><thead><tr>'] + [f'<th{a}>{inline(c)}</th>' for a, c in zip(mid, head)] + ['</tr></thead><tbody>']
            for r in rows:
                t.append('<tr>' + ''.join(f'<td{a or long_cell(c)}>{inline(c)}</td>' for a, c in zip(mid, r)) + '</tr>')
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
    s = re.sub(r'(<rect x="0.5" y="0.5" [^>]*?)fill="[^"]*" stroke="[^"]*"', r'\1class="figbg"', s, count=1, flags=re.S)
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


def mark(kind):
    """A quiet line mark in place of the emoji of the plain table."""
    body = {'y': '<path d="M5 12.8l4.6 4.4L19 7.4"/>', 'p': '<circle cx="12" cy="12" r="7.5"/><path d="M12 4.5a7.5 7.5 0 0 1 0 15z" fill="currentColor"/>',
            'n': '<path d="M8 8l8 8M16 8l-8 8"/>', 'q': '<path d="M9 12h6"/>'}[kind]
    word = {'y': 'yes', 'p': 'partly', 'n': 'no', 'q': 'not checked'}[kind]
    return (f'<span class="mk {kind}" role="img" aria-label="{word}" title="{word}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg></span>')


def tool_name(cell):
    """One link for the whole name, "Cargo (build-dir)", so that a row has one colour."""
    m = re.search(r'\[([^\]]+)\]\(([^)]+)\)', cell)
    before = cell[:m.start()].strip(' *')
    name = m.group(1).strip('`')
    text = f'{before} ({name})' if before else name
    return f'<a href="{html.escape(m.group(2))}" target="_blank" rel="noopener">{html.escape(text)}</a>'


def tools_table(block):
    """The front page's feature table, drawn from the markdown table between the tools-table marks."""
    rows = [[c.strip() for c in l.strip().strip('|').split('|')] for l in block.split('\n') if l.startswith('|')]
    head, rows = rows[0], rows[2:]
    names = {'Build gate': "Aurora's build gate", 'Reuse across clones': 'Reuses across clones', 'Incremental': 'Keeps incremental'}
    kinds = {'\u2705': 'y', '\u26a0\ufe0f': 'p', '\u274c': 'n', '\u2013': 'q'}
    key = head.index('Reuse across clones')
    order = [0, key] + [i for i in range(1, len(head)) if i != key]
    cls = lambda i: ' class="key"' if i == key else ''
    out = ['<div class="tbl-tools"><table><colgroup><col class="name">' + '<col>' * (len(head) - 1) + '</colgroup><thead><tr>'] + [f'<th{cls(i)}>{html.escape(names.get(head[i], head[i]))}</th>' for i in order] + ['</tr></thead><tbody>']
    for r in rows:
        us = 'mbx' in r[0]
        out.append('<tr class="us">' if us else '<tr>')
        for i in order:
            out.append(f'<td{cls(i)}>{tool_name(r[i]) if i == 0 else mark(kinds[r[i]])}</td>')
        out.append('</tr>')
    legend = ''.join(f'<span>{mark(k)}{w}</span>' for k, w in (('y', 'yes'), ('p', 'partly or with limits'), ('n', 'no'), ('q', 'not checked')))
    return ''.join(out) + f'</tbody></table></div><div class="legend">{legend}</div>'


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'docs').mkdir(parents=True)
    shutil.copytree(ROOT / 'images', OUT / 'images')
    shutil.copytree(ROOT / 'install', OUT / 'install')
    for f in ROOT.glob('*.pdf'):
        shutil.copy(f, OUT / f.name)
    pages = [ROOT / 'README.md', *sorted((ROOT / 'docs').glob('*.md'))]
    texts = [md.read_text(encoding='utf-8') for md in pages] + [f.read_text(encoding='utf-8') for f in (ROOT / 'images').glob('*.svg')]
    import link_cards
    import tracker as tr
    snap = tr.snapshot(link_cards.get, texts)
    for md in pages:
        text = md.read_text(encoding='utf-8')
        text = '\n'.join(l for l in text.split('\n') if '<!-- site:skip -->' not in l and not re.match(r'<!-- /?table\b', l))
        drawn = [tools_table(m) for m in re.findall(r'<!-- tools-table -->(.*?)<!-- /tools-table -->', text, flags=re.S)]
        text = re.sub(r'<!-- tools-table -->.*?<!-- /tools-table -->', 'TOOLSTABLE', text, flags=re.S)
        body = convert(text)
        body = re.sub(r'<a href="[^"]*github\.io[^"]*"[^>]*>\s*(<picture>.*?</picture>)\s*</a>', r'\1', body, flags=re.S)
        body = re.sub(r'<picture>.*?</picture>|<img [^>]*src="[^"]+\.svg"[^>]*>',
                      lambda m: m.group(0) if 'mbx-logo' in m.group(0) else embed(md.parent, m), body, flags=re.S)
        body = re.sub(r'href="((?:\.\./)?)README\.html', r'href="\1index.html', body)
        body = body.replace(' · click to expand</summary>', '<span class="hint"></span></summary>')
        title = re.search(r'^# (.*)', text, re.M).group(1)
        up = '' if md.parent == ROOT else '../'
        rel = md.relative_to(ROOT).as_posix()
        page = 'index.html' if md.parent == ROOT else f'docs/{md.stem}.html'
        body = re.sub(r'<h2 id="([^"]+)">(\d)\. ', r'<h2 id="\1"><span class="num">\2</span>', body)
        body = re.sub(r'<p><strong>Contents</strong></p>\n(<ol>.*?</ol>)',
                      lambda m: '<nav class="toc"><div class="toc-h">Contents</div>' + toc_pictures(re.sub(r'<li><p>(.*?)</p>\s*', r'<li>\1', m.group(1))) + '</nav>',
                      body, count=1, flags=re.S)
        hero = ''
        if md.parent == ROOT:
            body = re.sub(r'<!-- github-only -->.*?<!-- /github-only -->', '', body, flags=re.S)
            body = re.sub(r'<h1 id="[^"]*">.*?</h1>\n?', '', body, count=1)
            hero, body = HERO, NUMBERS + '\n@@' + body
        nums, sep, body = body.partition('\n@@')
        if not sep:
            nums, body = '', nums
        parts = re.split(r'(?=<h2 )', body)
        intro = parts[0].strip()
        live = ''
        if hero:
            # links into the old one-page report go on working
            nums += '<script>if(location.hash&&!document.getElementById(location.hash.slice(1)))location.replace("docs/details.html"+location.hash)</script>'
        elif '<!-- tracker -->' in intro:
            intro, live = intro.replace('<!-- tracker -->', ''), tracker(snap, True)
        if not hero:
            intro = re.sub(r'<h1 .*?</h1>', lambda m: band(PAGE_SCENE.get(md.stem, 6), m.group(0)), intro, count=1, flags=re.S)
        parts = [re.sub(r'<h2 [^>]*><span class="num">(\d)</span>.*?</h2>', lambda m: band(int(m.group(1)), m.group(0)), x, count=1, flags=re.S) for x in parts]
        if hero and drawn:
            parts = [x.replace('<p>TOOLSTABLE</p>', drawn[0]) for x in parts]
        body = (f'<div class="intro">{intro}</div>' if intro else '') + live + ''.join(f'<section class="sec">{x}</section>' for x in parts[1:]) + (tracker(snap, False) if hero else '')
        side = '' if live and not hero else side_menu(body)
        nav = [('index.html', 'Home', 'report'), ('docs/details.html', 'Details', 'report'), ('docs/tracker.html', 'Tracker', 'tracker'), ('docs/setup-windows.html', 'Windows', 'windows'), ('docs/setup-linux.html', 'Linux', 'linux'),
               ('docs/setup-macos.html', 'macOS', 'macos'), ('docs/platform-support.html', 'Platforms', 'platforms'), ('docs/timeline.html', 'Timeline', 'timeline')]
        sun = '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5.3 5.3 7 7M17 17l1.7 1.7M5.3 18.7 7 17M17 7l1.7-1.7"/></svg>'
        moon = '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M20 14.2A8.3 8.3 0 0 1 9.8 4 8.3 8.3 0 1 0 20 14.2z"/></svg>'
        bar = (f'<div class="bar"><a class="brand" href="{up}index.html">{art.MARK}<span>mbx for Aurora</span></a><nav class="nav"><span class="ind"></span>'
               + ''.join(f'<a href="{up}{h}"' + (' class="here"' if h == page else '') + f'>{art.ICON[i]}{t}' + ('<i class="pulse"></i>' if i == 'tracker' else '') + '</a>' for h, t, i in nav)
               + f'</nav><a class="x mbx" href="https://mr-boxington.jdx.dev" title="mbx website" target="_blank" rel="noopener"><img src="{up}images/mbx-logo.svg" alt="" width="18" height="18"><span>mbx</span></a><a class="x" href="{up}Faster-Rust-builds-Aurora-mbx.pdf" title="PDF">{art.ICON["pdf"]}<span>PDF</span></a><a class="x" href="{REPO}" title="The repository on GitHub">{art.ICON["github"]}<span>GitHub</span></a>'
               + f'<button id="tt" class="theme" onclick="toggleTheme()" title="Switch dark / light">{sun}{moon}</button>'
               + f'<a class="btn pri go" href="{up}index.html#install">Install</a><div class="prog"><i></i></div></div>')
        end = (f'<div class="end"><b>Next steps</b><div class="cta"><a class="btn" href="{up}index.html#install">{art.ICON["install"]}How to install mbx</a>'
               f'<a class="btn" href="{up}docs/tracker.html">{art.ICON["tracker"]}Open the live tracker</a></div>{art.SCENES[8]}</div>')
        doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
               f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
               + meta(title, 'index' if md.parent == ROOT else md.stem)
               + f'<style>{CSS}</style>{JS}</head><body>{bar}{side}{hero}<main class="wrap{" home" if hero else ""}">{nums}{body}</main>{end}<footer>{FOOT} <a href="{REPO}/blob/main/{rel}">Source of this page</a>.</footer>'
               + CARD_JS.replace('<script>', f'<script data-base="{up}">', 1) + UI_JS + (f'<script>{SKY}</script>' if hero else '') + (f'<script>{TRACK}</script>' if 'class="live"' in nums + body else '') + STATS + '</body></html>')
        dest = OUT / ('index.html' if md.parent == ROOT else f'docs/{md.stem}.html')
        dest.write_text(doc, encoding='utf-8')
        print('wrote', dest.relative_to(OUT))
    urls = link_cards.collect(texts)
    cards = link_cards.build(urls)
    (OUT / 'cards.json').write_text(json.dumps(cards, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'cards.json: {len(cards)} of {len(urls)} links have a card')


if __name__ == '__main__':
    build()
