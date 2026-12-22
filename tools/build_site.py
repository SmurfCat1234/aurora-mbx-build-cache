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

CSS = r"""
:root{--page:#0d1117;--bg:#161b22;--panel:#1f262e;--border:#3d444d;--ink:#f0f6fc;--text:#d6dee6;--quiet:#9ea8b3;--link:#6cb6ff;--code:#656c7666;--stripe:#ffffff08;
 --glass:rgba(22,27,34,.66);--glass2:rgba(31,38,46,.72);--edge:rgba(240,246,252,.10);--shadow:0 10px 40px rgba(0,0,0,.35);--acc1:#6cb6ff;--acc2:#b083f0;--acc3:#57ab5a}
html[data-theme=light]{--page:#eef2f7;--bg:#ffffff;--panel:#f3f6fa;--border:#d0d7de;--ink:#1f2328;--text:#1f2328;--quiet:#59636e;--link:#0969da;--code:#afb8c133;--stripe:#0000000a;
 --glass:rgba(255,255,255,.72);--glass2:rgba(246,248,250,.85);--edge:rgba(31,35,40,.10);--shadow:0 10px 30px rgba(31,35,40,.10);--acc1:#0969da;--acc2:#8250df;--acc3:#1a7f37}
html{background:var(--page);scroll-behavior:smooth}
body{font:16px/1.65 -apple-system,'Segoe UI',Helvetica,Arial,sans-serif;color:var(--text);margin:0;min-height:100vh;
 background:radial-gradient(900px 600px at 8% -5%,color-mix(in srgb,var(--acc1) 22%,transparent),transparent 70%),
  radial-gradient(800px 600px at 100% 20%,color-mix(in srgb,var(--acc2) 18%,transparent),transparent 70%),
  radial-gradient(900px 700px at 40% 110%,color-mix(in srgb,var(--acc3) 12%,transparent),transparent 70%),var(--page);background-attachment:fixed}
.wrap{max-width:1040px;margin:0 auto;padding:0 22px 90px}
h1,h2,h3,h4{font-weight:650;line-height:1.25;margin:26px 0 14px;color:var(--ink);scroll-margin-top:76px}
h1{font-size:2.1em}h2{font-size:1.6em;margin-top:4px}h3{font-size:1.25em;padding-top:6px}h4{font-size:1.07em}
h2{display:flex;align-items:center;gap:12px}h2 .num{flex:none;display:grid;place-items:center;width:38px;height:38px;border-radius:12px;font-size:.72em;color:#fff;background:linear-gradient(135deg,var(--acc1),var(--acc2))}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
strong{color:var(--ink)}sub{font-size:.72em;font-weight:500;color:var(--quiet)}
code{font:85% ui-monospace,Consolas,monospace;background:var(--code);padding:.2em .4em;border-radius:6px}
li{margin:4px 0}li>ul,li>ol{margin-top:4px}
table{border-collapse:separate;border-spacing:0;display:block;overflow:auto;margin:0 0 16px;border:1px solid var(--border);border-radius:12px}
th,td{border-bottom:1px solid var(--border);border-right:1px solid var(--border);padding:8px 13px;vertical-align:top}th:last-child,td:last-child{border-right:0}tr:last-child td{border-bottom:0}
th{font-weight:600;background:var(--glass2);color:var(--ink);text-align:left}tr:nth-child(2n) td{background:var(--stripe)}
img{max-width:100%}svg.fig{max-width:100%;height:auto}hr{border:0;border-top:1px solid var(--border);margin:28px 0}
/* glass cards */
.sec,.intro{position:relative;background:var(--glass);-webkit-backdrop-filter:blur(16px) saturate(140%);backdrop-filter:blur(16px) saturate(140%);
 border:1px solid var(--edge);border-radius:22px;box-shadow:var(--shadow);padding:22px 30px 18px;margin:26px 0}
html.js .sec{opacity:0;transform:translateY(28px);transition:opacity .6s ease,transform .6s cubic-bezier(.2,.7,.2,1)}html.js .sec.in{opacity:1;transform:none}
/* top bar + progress */
.bar{position:sticky;top:0;z-index:20;display:flex;flex-wrap:wrap;gap:4px 16px;align-items:center;padding:10px 22px;font-size:13.5px;
 background:color-mix(in srgb,var(--page) 70%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--edge)}
.bar b{color:var(--ink)}.bar .sp{flex:1}.bar a{color:var(--quiet)}.bar a:hover{color:var(--ink);text-decoration:none}.bar a.here{color:var(--ink);font-weight:600}
.prog{position:fixed;top:0;left:0;height:3px;width:0;z-index:30;background:linear-gradient(90deg,var(--acc1),var(--acc2),var(--acc3));box-shadow:0 0 10px var(--acc1);transition:width .1s linear}
.theme{font:inherit;cursor:pointer;color:var(--ink);background:var(--glass2);border:1px solid var(--border);border-radius:20px;padding:3px 12px}.theme:hover{border-color:var(--link)}
html[data-theme=light] .th-dark,html:not([data-theme=light]) .th-light{display:none}
/* hero */
.hero{text-align:center;padding:64px 10px 20px}
.hero .eyebrow{display:inline-block;font-size:13px;letter-spacing:.4px;color:var(--quiet);border:1px solid var(--edge);background:var(--glass);border-radius:999px;padding:5px 14px}
.hero h1{font-size:clamp(2.1em,5.2vw,3.6em);font-weight:800;letter-spacing:-.02em;margin:18px 0 10px;line-height:1.08}
.grad{background:linear-gradient(90deg,var(--acc1),var(--acc2),var(--acc1));background-size:200% auto;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shine 6s linear infinite}
@keyframes shine{to{background-position:200% center}}
.hero .lead{font-size:1.18em;color:var(--text);max-width:700px;margin:0 auto}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:34px 0 26px;text-align:left}
.stat{background:var(--glass);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid var(--edge);border-radius:18px;padding:16px 18px;box-shadow:var(--shadow);
 opacity:0;transform:translateY(16px);animation:up .7s cubic-bezier(.2,.7,.2,1) forwards}
.stat:nth-child(2){animation-delay:.1s}.stat:nth-child(3){animation-delay:.2s}.stat:nth-child(4){animation-delay:.3s}
@keyframes up{to{opacity:1;transform:none}}
.stat .n{font-size:2.1em;font-weight:800;line-height:1;color:var(--acc3)}.stat .n.soon{color:var(--acc1)}
.stat .l{margin-top:8px;color:var(--ink);font-weight:600;font-size:.95em}.stat .d{color:var(--quiet);font-size:.85em}
.stat .meter{height:6px;border-radius:6px;background:var(--border);margin-top:10px;overflow:hidden}.stat .meter i{display:block;height:100%;border-radius:6px;background:currentColor;width:0;animation:fill 1.4s .4s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes fill{to{width:var(--w)}}
.cta{display:flex;flex-wrap:wrap;gap:10px;justify-content:center}
.btn{display:inline-flex;align-items:center;gap:8px;padding:10px 18px;border-radius:12px;border:1px solid var(--edge);background:var(--glass2);color:var(--ink);font-weight:600;transition:transform .15s,box-shadow .15s}
.btn:hover{text-decoration:none;transform:translateY(-2px);box-shadow:var(--shadow)}.btn.pri{color:#fff;border:0;background:linear-gradient(135deg,var(--acc1),var(--acc2))}
@media(max-width:760px){.stats{grid-template-columns:1fr 1fr}.sec,.intro{padding:18px 18px 12px}}
/* contents as a menu */
.toc ol{list-style:none;padding:0;margin:8px 0 0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px;counter-reset:t}
.toc>ol>li{counter-increment:t;margin:0;background:var(--glass2);border:1px solid var(--edge);border-radius:16px;padding:12px 14px;transition:transform .15s,border-color .15s}
.toc>ol>li:hover{transform:translateY(-2px);border-color:var(--link)}
.toc>ol>li>a{font-weight:650;color:var(--ink)}.toc>ol>li>a::before{content:counter(t);display:inline-grid;place-items:center;width:24px;height:24px;margin-right:8px;border-radius:8px;font-size:12px;color:#fff;background:linear-gradient(135deg,var(--acc1),var(--acc2))}
.toc ul{list-style:none;padding:0;margin:6px 0 0;font-size:.88em}.toc ul li{margin:2px 0;color:var(--quiet)}.toc ul li::before{content:"› ";color:var(--quiet)}
.toc-h{font-size:.8em;text-transform:uppercase;letter-spacing:1px;color:var(--quiet);font-weight:700}
/* side menu (wide screens) */
.side{display:none}
@media(min-width:1500px){.side{display:block;position:fixed;top:78px;left:calc(50% - 520px - 270px);width:240px;max-height:calc(100vh - 110px);overflow:auto;font-size:13.5px;
 background:var(--glass);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid var(--edge);border-radius:18px;padding:14px 10px}
 .side a{display:block;color:var(--quiet);padding:4px 10px;border-radius:8px;border-left:2px solid transparent}.side a:hover{color:var(--ink);text-decoration:none;background:var(--stripe)}
 .side a.on{color:var(--ink);background:color-mix(in srgb,var(--link) 14%,transparent);border-left-color:var(--link)}
 .side .s3{padding-left:22px;font-size:12.5px;display:none}.side .grp.open .s3{display:block}}
/* code blocks */
.code{margin:12px 0 16px;border:1px solid var(--edge);border-radius:12px;overflow:hidden;background:var(--glass2)}
.code .hd{display:flex;align-items:center;gap:8px;padding:6px 10px 6px 14px;font-size:12px;color:var(--quiet);border-bottom:1px solid var(--edge)}
.code .hd .lg{flex:1;text-transform:uppercase;letter-spacing:.6px;font-weight:600}
.code .hd button,.more{font:12px/1 inherit;padding:5px 10px;border-radius:7px;cursor:pointer;background:var(--glass);color:var(--ink);border:1px solid var(--border)}
.code .hd button:hover,.more:hover{border-color:var(--link)}
pre{margin:0;padding:14px 16px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:transparent}pre code{background:none;padding:0;font-size:85%;line-height:1.55}
html.nowrap pre{white-space:pre;overflow-wrap:normal}
.code.fold pre{max-height:9.6em;overflow:hidden;position:relative}
.code.fold pre::after{content:"";position:absolute;left:0;right:0;bottom:0;height:4.5em;background:linear-gradient(transparent,var(--glass2))}
.code .ft{padding:0 10px 10px}.code:not(.long) .ft{display:none}
/* expandable blocks */
details{border:1px solid var(--edge);border-radius:16px;margin:16px 0;background:var(--glass2);transition:box-shadow .2s,border-color .2s}
details:hover,details[open]{border-color:var(--link)}details[open]{box-shadow:var(--shadow)}
details>summary{cursor:pointer;list-style:none;padding:15px 20px;font-size:1.12em;border-radius:16px;color:var(--ink);display:flex;align-items:center;gap:14px;user-select:none}
details>summary::-webkit-details-marker{display:none}details>summary::marker{content:""}
details>summary::before{content:"\25B6";flex:none;display:grid;place-items:center;width:32px;height:32px;border-radius:50%;border:2px solid var(--link);color:var(--link);font-size:12px;padding-left:2px;box-sizing:border-box;transition:transform .25s ease,background .2s,color .2s}
details>summary:hover::before{background:var(--link);color:var(--bg)}
details[open]>summary::before{transform:rotate(90deg);background:var(--link);color:var(--bg);padding:0 0 2px}
details[open]>summary{border-radius:16px 16px 0 0;border-bottom:1px solid var(--edge)}
.hint{margin-left:auto;flex:none;font-size:12.5px;color:var(--quiet);border:1px solid var(--border);border-radius:999px;padding:4px 12px;background:var(--glass)}
.hint::after{content:"click to expand"}details[open]>summary .hint::after{content:"click to close"}
details>:not(summary){margin-left:22px;margin-right:22px}details>:last-child{margin-bottom:18px}
details[open]>:not(summary){animation:dd .3s ease-out}@keyframes dd{from{opacity:0;transform:translateY(-8px)}to{opacity:1;transform:none}}
details details{border-radius:12px;margin:10px 0 18px}details details>summary{font-size:.92em;padding:9px 14px;border-radius:12px;color:var(--quiet)}
details details>summary::before{width:24px;height:24px;font-size:9px}details details[open]>summary{border-radius:12px 12px 0 0}
details h4{margin-top:30px;padding-top:14px;border-top:1px dashed var(--edge)}details h4:first-of-type{border-top:0}
/* hover cards */
.hc{position:absolute;z-index:40;width:360px;max-width:calc(100vw - 24px);background:var(--bg);color:var(--text);border:1px solid var(--border);border-radius:12px;box-shadow:0 8px 24px #0006;padding:12px 14px;font-size:13px;line-height:1.45;opacity:0;transform:translateY(4px);transition:opacity .12s,transform .12s;pointer-events:auto}
.hc.on{opacity:1;transform:none}.hc .rp{color:var(--quiet);font-size:12px}.hc .tt{display:block;color:var(--ink);font-weight:600;font-size:14.5px;margin:4px 0 6px}.hc .tt:hover{color:var(--link)}.hc .tt .n{color:var(--quiet);font-weight:400}
.hc .st{display:inline-block;border-radius:20px;padding:1px 10px;font-size:12px;font-weight:600;color:#fff;margin-right:6px}
.st.open{background:#1f883d}.st.merged{background:#8250df}.st.closed{background:#cf222e}.st.done{background:#8250df}.st.draft,.st.plain{background:#59636e}.st.released{background:#1f883d}.st.answered{background:#1f883d}
.hc .bd{margin:8px 0 0;color:var(--quiet)}.hc .mt{margin-top:8px;color:var(--quiet);font-size:12px}.hc .lb{display:inline-block;border:1px solid var(--border);border-radius:20px;padding:0 8px;margin:6px 4px 0 0;font-size:11.5px}
.hc code{font-size:11.5px}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}html.js .sec,.stat{opacity:1;transform:none}.stat .meter i{width:var(--w)}}
@media print{.bar,.prog,.side,.hc,.code .hd,.code .ft,.cta{display:none}.grad{background:none;color:var(--acc1);-webkit-text-fill-color:var(--acc1)}html.js .sec,.stat{opacity:1;transform:none;animation:none}.stat .meter i{width:var(--w);animation:none}*{animation:none!important;transition:none!important}.sec,.intro,.stat{-webkit-backdrop-filter:none;backdrop-filter:none;box-shadow:none}.code.fold pre{max-height:none}.code.fold pre::after{display:none}}
"""

UI_JS = r"""<script>(function(){
var d=document.documentElement;try{if(localStorage.getItem('wrap')==='off')d.classList.add('nowrap')}catch(e){}
document.addEventListener('DOMContentLoaded',function(){
 var bar=document.querySelector('.prog');
 function prog(){var h=d.scrollHeight-d.clientHeight;bar&&(bar.style.width=(h>0?d.scrollTop/h*100:0)+'%')}
 window.addEventListener('scroll',prog,{passive:true});prog();
 var secs=document.querySelectorAll('.sec');
 if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}})},{rootMargin:'0px 0px -8% 0px'});
  secs.forEach(function(s){io.observe(s)})}else secs.forEach(function(s){s.classList.add('in')});
 function jump(){if(!location.hash)return;var t=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(!t)return;var s=t.closest('.sec');s&&s.classList.add('in');
  var dt=t.closest('details');while(dt){dt.open=true;dt=dt.parentElement.closest('details')}d.style.scrollBehavior='auto';t.scrollIntoView();d.style.scrollBehavior=''}
 jump();window.addEventListener('load',function(){setTimeout(jump,30)});
 document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('a[href^="#"]');if(!a)return;var t=document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));
  if(!t)return;var s=t.closest('.sec');s&&s.classList.add('in');var dt=t.closest('details');while(dt){dt.open=true;dt=dt.parentElement.closest('details')}});
 // side menu: highlight the section in view
 var links=[].slice.call(document.querySelectorAll('.side a')),heads=links.map(function(a){return document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)))});
 function spy(){var y=window.innerHeight*.25,cur=-1;heads.forEach(function(h,i){if(h&&h.getBoundingClientRect().top<y)cur=i});
  links.forEach(function(a,i){a.classList.toggle('on',i===cur)});document.querySelectorAll('.side .grp').forEach(function(g){g.classList.toggle('open',!!g.querySelector('a.on'))})}
 if(links.length){window.addEventListener('scroll',spy,{passive:true});spy()}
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
 function wl(){var on=!d.classList.contains('nowrap');document.querySelectorAll('.code .wr').forEach(function(b){b.textContent=on?'\u21B5 Wrap: on':'\u2194 Wrap: off'})}wl();
})})()</script>"""

JS = r"""<script>(function(){var k='theme',d=document.documentElement,s=null;d.classList.add('js');try{s=localStorage.getItem(k)}catch(e){}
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




HERO = """<header class="hero"><div class="eyebrow">Aurora Viewer · Rust · Windows / Linux / macOS · measured Dec 2026</div>
<h1>Faster Rust builds with <span class="grad">mbx</span></h1>
<p class="lead">A shared build cache under Cargo: build each commit once, reuse it in every clone, store it once.</p>
<div class="stats">
<div class="stat"><div class="n">−36 %</div><div class="l">Second fresh clone</div><div class="d">12 min 26 s → 8 min 1 s</div><div class="meter" style="color:var(--acc3)"><i style="--w:64%"></i></div></div>
<div class="stat"><div class="n soon">−97 %</div><div class="l">Once #1306 is fixed</div><div class="d">second clone in 22 s</div><div class="meter" style="color:var(--acc1)"><i style="--w:3%"></i></div></div>
<div class="stat"><div class="n">−89 %</div><div class="l">Undo an edit, rebuild</div><div class="d">57 s → 6 s</div><div class="meter" style="color:var(--acc3)"><i style="--w:11%"></i></div></div>
<div class="stat"><div class="n">−22 %</div><div class="l">Disk, two clones</div><div class="d">13.2 → 10.3 GB</div><div class="meter" style="color:var(--acc3)"><i style="--w:78%"></i></div></div>
</div>
<div class="cta"><a class="btn pri" href="#7-install-and-use">⚡ Install in one command</a><a class="btn" href="#2-summary-what-mbx-changed">📊 See the numbers</a><a class="btn" href="{pdf}">📄 PDF</a><a class="btn" href="{repo}">GitHub</a></div>
</header>"""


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
    h, open_grp = ['<nav class="side">'], False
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
        page = 'index.html' if md.parent == ROOT else f'docs/{md.stem}.html'
        body = re.sub(r'<h2 id="([^"]+)">(\d)\. ', r'<h2 id="\1"><span class="num">\2</span>', body)
        body = re.sub(r'<p><strong>Contents</strong></p>\n(<ol>.*?</ol>)',
                      lambda m: '<nav class="toc"><div class="toc-h">Contents</div>' + re.sub(r'<li><p>(.*?)</p>\s*', r'<li>\1', m.group(1)) + '</nav>',
                      body, count=1, flags=re.S)
        hero = ''
        if md.parent == ROOT:
            body = re.sub(r'<h1 id="[^"]*">.*?</h1>\n?', '', body, count=1)
            hero = HERO.format(pdf='Faster-Rust-builds-Aurora-mbx.pdf', repo=REPO)
        parts = re.split(r'(?=<h2 )', body)
        intro = parts[0].strip()
        body = (f'<div class="intro">{intro}</div>' if intro else '') + ''.join(f'<section class="sec">{x}</section>' for x in parts[1:])
        side = side_menu(body)
        nav = [('index.html', 'Report'), ('docs/setup-windows.html', 'Windows'), ('docs/setup-linux.html', 'Linux'),
               ('docs/setup-macos.html', 'macOS'), ('docs/platform-support.html', 'Platforms'), ('docs/timeline.html', 'Timeline')]
        bar = ('<div class="prog"></div><div class="bar"><b>Faster Rust builds with mbx</b>'
               + ''.join(f'<a href="{up}{h}"' + (' class="here"' if h == page else '') + f'>{t}</a>' for h, t in nav)
               + f'<span class="sp"></span><a href="{REPO}/blob/main/{rel}">GitHub</a>'
               + f'<a href="{up}Faster-Rust-builds-Aurora-mbx.pdf">PDF</a>'
               + '<button id="tt" class="theme" onclick="toggleTheme()" title="Switch dark / light">Light</button></div>')
        doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
               f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
               + meta(title, SITE + ('' if md.parent == ROOT else f'docs/{md.stem}.html'))
               + f'<style>{CSS}</style>{JS}</head><body>{bar}{side}<div class="wrap">{hero}{body}</div>'
               + CARD_JS.replace('<script>', f'<script data-base="{up}">', 1) + UI_JS + '</body></html>')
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
