"""Collect every link in the report and fetch what a hover card shows for it.

GitHub links (pull requests, issues, discussions, releases, repositories, branches,
issue comments) come from the GitHub API; other links from the page's own title and
description. Writes a JSON map  href -> card  that the website's hover cards read.
Uses GITHUB_TOKEN / GH_TOKEN, or `gh auth token` when run locally; without a token
only the REST calls work (60 an hour) and discussions are skipped.
"""
import concurrent.futures as cf
import html
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request

UA = {"User-Agent": "aurora-mbx-build-cache-site"}


def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not t:
        try:
            t = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=15).stdout.strip()
        except Exception:
            t = ""
    return t


TOKEN = token()


def get(url, data=None, accept="application/vnd.github+json"):
    h = dict(UA, Accept=accept)
    if TOKEN and url.startswith("https://api.github.com"):
        h["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=h)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def excerpt(md, n=240):
    if not md:
        return ""
    s = re.sub(r"```.*?```", " ", md, flags=re.S)
    s = re.sub(r"<!--.*?-->|<[^>]+>", " ", s, flags=re.S)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"^\s*(#+|>|[-*]|\|.*)\s*", " ", s, flags=re.M)
    s = re.sub(r"`+|\*{1,3}", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def issue_or_pr(o, r, n):
    i = get(f"https://api.github.com/repos/{o}/{r}/issues/{n}")
    card = {"kind": "issue", "repo": f"{o}/{r}", "num": n, "title": i["title"], "by": i["user"]["login"],
            "date": i["created_at"], "body": excerpt(i.get("body")), "comments": i["comments"],
            "labels": [l["name"] for l in i.get("labels", [])],
            "state": "closed" if i["state"] == "closed" else "open"}
    if i["state"] == "closed" and i.get("state_reason") == "not_planned":
        card["state"] = "not planned"
    if "pull_request" in i:
        p = get(f"https://api.github.com/repos/{o}/{r}/pulls/{n}")
        card.update(kind="pr", base=p["base"]["label"], head=p["head"]["label"],
                    state="merged" if p.get("merged_at") else ("draft" if p.get("draft") and p["state"] == "open" else card["state"]),
                    when=p.get("merged_at") or p.get("closed_at"))
    else:
        card["when"] = i.get("closed_at")
    return card


def discussion(o, r, n):
    if not TOKEN:
        return None
    q = """query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){discussion(number:$n){
      title body createdAt closed answerChosenAt author{login} category{name} comments{totalCount}}}}"""
    d = get("https://api.github.com/graphql", {"query": q, "variables": {"o": o, "r": r, "n": int(n)}})
    d = d["data"]["repository"]["discussion"]
    return {"kind": "discussion", "repo": f"{o}/{r}", "num": n, "title": d["title"], "by": d["author"]["login"],
            "date": d["createdAt"], "body": excerpt(d["body"]), "comments": d["comments"]["totalCount"],
            "labels": [d["category"]["name"]],
            "state": "answered" if d["answerChosenAt"] else ("closed" if d["closed"] else "open")}


def card_for(url):
    u = urllib.parse.urlsplit(url)
    if u.netloc == "github.com":
        parts = [p for p in u.path.split("/") if p]
        if len(parts) >= 2:
            o, r = parts[0], parts[1]
            rest = parts[2:]
            if rest[:1] in (["pull"], ["issues"]) and len(rest) >= 2 and rest[1].isdigit():
                c = issue_or_pr(o, r, rest[1])
                m = re.match(r"issuecomment-(\d+)", u.fragment)
                if m:
                    cm = get(f"https://api.github.com/repos/{o}/{r}/issues/comments/{m.group(1)}")
                    c.update(comment_by=cm["user"]["login"], comment_date=cm["created_at"], body=excerpt(cm["body"]))
                return c
            if rest[:1] == ["discussions"] and len(rest) >= 2:
                return discussion(o, r, rest[1])
            if rest[:1] == ["releases"] and (len(rest) == 1 or rest[1] == "latest" or (rest[1] == "tag" and len(rest) >= 3)):
                which = f"tags/{rest[2]}" if len(rest) >= 3 else "latest"
                t = get(f"https://api.github.com/repos/{o}/{r}/releases/{which}")
                return {"kind": "release", "repo": f"{o}/{r}", "title": ("Latest: " if which == "latest" else "") + (t.get("name") or t["tag_name"]), "tag": t["tag_name"],
                        "by": t["author"]["login"], "date": t["published_at"], "body": excerpt(t.get("body")), "state": "released"}
            if rest[:1] == ["tree"] and len(rest) >= 2:
                ref = "/".join(rest[1:])
                b = get(f"https://api.github.com/repos/{o}/{r}/branches/{urllib.parse.quote(ref, safe='')}")
                cm = b["commit"]["commit"]
                return {"kind": "branch", "repo": f"{o}/{r}", "title": ref, "by": cm["author"]["name"],
                        "date": cm["author"]["date"], "body": excerpt(cm["message"], 160)}
            if rest[:1] == ["blob"] and len(rest) >= 3:
                return {"kind": "file", "repo": f"{o}/{r}", "title": "/".join(rest[2:]), "tag": rest[1]}
            if not rest:
                g = get(f"https://api.github.com/repos/{o}/{r}")
                return {"kind": "repo", "repo": g["full_name"], "title": g["full_name"], "body": g.get("description") or "",
                        "stars": g["stargazers_count"], "lang": g.get("language"), "date": g["pushed_at"],
                        "labels": (g.get("topics") or [])[:4]}
        return None
    # any other site: its title and description
    req = urllib.request.Request(url, headers=dict(UA, Accept="text/html"))
    with urllib.request.urlopen(req, timeout=12) as r:
        page = r.read(300_000).decode("utf-8", "replace")

    def meta(*names):
        for n in names:
            m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']*)' % re.escape(n), page, re.I) \
                or re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name)=["\']%s["\']' % re.escape(n), page, re.I)
            if m:
                return html.unescape(m.group(1)).strip()
        return ""
    t = meta("og:title", "twitter:title")
    if not t:
        m = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
        t = html.unescape(m.group(1)).strip() if m else u.netloc
    return {"kind": "web", "repo": u.netloc, "title": re.sub(r"\s+", " ", t)[:140],
            "body": excerpt(meta("og:description", "description", "twitter:description"), 220)}


def collect(texts):
    urls = set()
    for t in texts:
        for m in re.finditer(r'(?:\]\(|href=")(https?://[^)"\s]+)', t):
            urls.add(html.unescape(m.group(1)))
    return sorted(urls)


def build(urls, workers=8):
    out = {}

    def one(u):
        try:
            return u, card_for(u)
        except Exception as e:  # a card is optional; the link still works
            return u, {"error": type(e).__name__}
    with cf.ThreadPoolExecutor(workers) as ex:
        for u, c in ex.map(one, urls):
            if c and "error" not in c:
                c["url"] = u
                out[u] = c
            elif c:
                print("  no card:", u, c["error"])
    return out
