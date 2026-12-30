"""Link-preview cards (Discord, Slack, X, ...): the texts, and the HTML the pictures are taken from.

Usage:  python tools/social_cards.py [out-dir]      (default: _site/cards)
Then take a 1200x630 headless-browser screenshot of each <name>.html, served from the repository root, and save it as
images/social-card.png (index) or images/cards/<name>.png. Discord shows a card about 430 px wide: large text, few elements.
"""
import hashlib, html, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import art
import data

ROOT = pathlib.Path(__file__).resolve().parent.parent
MEAN = lambda name: data.minutes(round(sum(data.runs(name)) / len(data.runs(name))))
CLONE, TODAY, PLAIN = MEAN('laptop271-mbx.new-clone'), MEAN('laptop260-today-on.new-clone'), MEAN('laptop271-cargo.new-clone')
PROMISE = f"A new clone of an already built Aurora commit builds in {CLONE} instead of {PLAIN} (mbx 2.7.1)."
# page: (big text, small line on the picture, description under the title, scene, accent)
CARDS = {
    'index': ('Faster new clones<br>of Aurora Viewer', 'The mbx build cache, measured on Aurora Viewer',
              'The mbx build cache against plain Cargo on Aurora Viewer: measured build times and disk space, what is still open, and a one-command setup.\n'
              + PROMISE + ' The very first build and the first edit are slower.', 0, '#a78bfa'),
    'details': ('The full report', 'All results, and how we got there',
                'All build times and disk numbers of Aurora Viewer with the mbx build cache, the other tools, the bugs found, and manual setup.', 4, '#7d86dd'),
    'tracker': ('What is happening<br>in mbx right now', 'Issues, pull requests and discussions, live',
                'Open issues, pull requests with their checks, and the 10 latest discussions of the mbx build cache, read live from GitHub.', 6, '#a678cf'),
    'setup-windows': ('mbx setup<br>on Windows 11', 'One command, or step by step',
                      'Set up the mbx build cache for Aurora Viewer on Windows 11 with one command, or do the same steps by hand. Tested by us.', 7, '#d97f8e'),
    'setup-linux': ('mbx setup<br>on Linux', 'One command, or step by step',
                    'Set up the mbx build cache on Linux with one command, or by hand. The steps follow mbx\'s documentation; our Aurora timings are from Windows.', 2, '#7c67b8'),
    'setup-macos': ('mbx setup<br>on macOS', 'One command, or step by step',
                    'Set up the mbx build cache on macOS with one command, or by hand. Tested on one Mac (M4), with Aurora build times.', 8, '#f4b676'),
    'platform-support': ('Windows, Linux<br>and macOS', 'What works where, and what differs',
                         'Which mbx features work on Windows, Linux and macOS, and what is still different between them.', 3, '#5488cf'),
    'older-results': ('Older results', 'With earlier versions of mbx, 18 to 24 Dec',
                      'Earlier build times of Aurora Viewer with older versions of the mbx build cache, and how the bugs behind them were found.', 4, '#7d86dd'),
    'timeline': ('Timeline of<br>the mbx work', 'Every report, fix and idea, with its status',
                 'Every bug report, fix and idea from our mbx work for Aurora Viewer, in order, with links and the current status.', 5, '#7d86dd'),
}


def picture(name):
    """Path of the picture, and the same with a content mark so that chat apps fetch a changed picture again."""
    p = 'images/social-card.png' if name == 'index' else f'images/cards/{name}.png'
    f = ROOT / p
    return p, p + ('?v=' + hashlib.sha256(f.read_bytes()).hexdigest()[:8] if f.exists() else '')


CSS = """
html,body{margin:0;width:1200px;height:630px;overflow:hidden;font-family:'Segoe UI Variable Display','Segoe UI',Helvetica,Arial,sans-serif;color:#fff}
.sky{position:relative;box-sizing:border-box;width:1200px;height:630px;padding:46px 60px;overflow:hidden}.sky>*{position:relative;z-index:2}
.w{display:flex;align-items:center;gap:16px;font-size:31px;font-weight:650;color:#f3eefe;text-shadow:0 1px 8px #140f2c}.w svg{width:52px;height:52px}
h1{font-size:83px;line-height:1.05;margin:22px 0 0;letter-spacing:-2px;text-shadow:0 3px 22px #140f2caa}p{font-size:36px;margin:20px 0 0;color:#f3eefe;font-weight:600;text-shadow:0 1px 10px #140f2c}
canvas{position:absolute!important;z-index:0!important;inset:0;width:100%;height:100%}.au{filter:blur(7px)}
.pic{position:absolute!important;z-index:1!important;left:0;bottom:0;width:1200px;height:437px;overflow:visible}
.g{position:absolute!important;left:60px;bottom:44px;display:flex;gap:22px}.c{width:292px;background:#221c45e8;border:1px solid #6d62a6;border-radius:22px;padding:18px 26px 20px}
.k{font-size:27px;font-weight:600;color:#e6e0f8}.n{font-size:74px;font-weight:700;line-height:1.1;color:#ffd166;letter-spacing:-2px}.t{font-size:27px;color:#d3cbea}
.tag{position:absolute!important;left:60px;bottom:266px;font-size:26px;font-weight:650;color:#ffd166;text-shadow:0 1px 8px #140f2c}
"""


def page(name):
    big, line, _, scene, _ = CARDS[name]
    brand = f'<div class="w">{art.MARK}<span>{"Aurora Viewer × mbx build cache" if not scene else "mbx for Aurora Viewer"}</span></div><h1>{big}</h1>'
    if scene:
        # keep the aurora and the stars away from the small line
        fade = '<style>.pic{-webkit-mask-image:linear-gradient(97deg,#0003 34%,#000 58%)}</style>' if scene in (2, 6) else f'<style>.pic{{-webkit-mask-image:radial-gradient({360 if scene == 3 else 460}px 130px at 330px 100px,#0000 78%,#000)}}</style>'
        body = f'<div class="sky" style="background:linear-gradient(120deg,{art.SKY[scene]})">{brand}<p>{html.escape(line)}</p>{art.SCENES[scene]}</div>'
        return f'<!DOCTYPE html><meta charset="utf-8"><style>{CSS}</style>{fade}{body}'
    hills = ('<svg class="pic" viewBox="0 0 1200 437"><path d="M0 437V300L120 210 230 285 380 175 520 280 680 190 830 285 980 165 1200 300V437z" fill="#43357a"/>'
             '<path d="M0 437V350L200 300 420 365 640 305 860 372 1060 318 1200 350V437z" fill="#2c2358"/>'
             + ''.join(art.crate(x, 408, 78) for x in (1144,)) + art.mr(816, 126, 284) + '</svg>')
    nums = ('<div class="tag">Build a new clone</div><div class="g"><div class="c"><div class="k">mbx</div><div class="n">' + CLONE + '</div><div class="t">same commit</div></div>'
            '<div class="c"><div class="k">Plain Cargo</div><div class="n" style="font-size:52px;line-height:81px">' + PLAIN + '</div><div class="t">same commit</div></div></div>')
    return (f'<!DOCTYPE html><meta charset="utf-8"><style>{CSS}h1{{font-size:78px;margin-top:16px}}</style><div class="sky" style="background:linear-gradient(#171336,#2b2360 45%,#6a4690 78%,#b0688f)">'
            f'<canvas class="au"></canvas><canvas class="st"></canvas>{brand}{hills}{nums}</div><script>{(ROOT / "tools/sky.js").read_text(encoding="utf-8")}</script>')


if __name__ == '__main__':
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '_site' / 'cards'
    out.mkdir(parents=True, exist_ok=True)
    for n in CARDS:
        (out / f'{n}.html').write_text(page(n), encoding='utf-8')
    print('wrote', len(CARDS), 'cards to', out)
