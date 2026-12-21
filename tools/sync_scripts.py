"""Copy the install scripts into README.md, so the README shows exactly what they run.

Between <!-- script:PATH --> and <!-- /script --> the README gets a code block with
the current text of PATH.  Run after editing a script:  python tools/sync_scripts.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANG = {".ps1": "powershell", ".sh": "sh"}


def fill(m):
    path = m.group(1)
    body = (ROOT / path).read_text(encoding="utf-8").rstrip("\n")
    fence = "````" if "```" in body else "```"
    return f"<!-- script:{path} -->\n{fence}{LANG.get(Path(path).suffix, '')}\n{body}\n{fence}\n<!-- /script -->"


readme = ROOT / "README.md"
text = readme.read_text(encoding="utf-8")
new, n = re.subn(r"<!-- script:(\S+) -->.*?<!-- /script -->", fill, text, flags=re.S)
readme.write_text(new, encoding="utf-8", newline="\n")
print(f"synced {n} script block(s)")
