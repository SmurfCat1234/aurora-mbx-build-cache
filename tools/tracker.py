"""Snapshot for the live tracker: mbx's open issues and pull requests, its newest discussions and releases.

The website paints this snapshot at once; tools/tracker.js then asks GitHub's public API for the current state.
Same item format on both sides:
  n number, k kind, t title, u url, by author, up updated, st state, c comments, lb labels, x text, l last reply,
  pull requests also: sha, ck {ok, bad, run}, ap approved
"""
import datetime
import re

OWNER, NAME = 'jdx', 'mr-boxington'
US = 'SmurfCat1234'
BOTS = re.compile(r'\[bot\]$|^(coderabbitai|greptile-apps|cursor|github-actions|socket-security)$')
_C = 'comments(last:5){totalCount nodes{author{login} createdAt bodyText}}'
QUERY = '''{repository(owner:"%s",name:"%s"){
 issues(first:50,states:OPEN,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{...I}}
 closed:issues(first:4,states:CLOSED,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{...I}}
 pullRequests(first:30,states:OPEN,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{...P}}
 merged:pullRequests(first:5,states:MERGED,orderBy:{field:UPDATED_AT,direction:DESC}){nodes{...P}}
 discussions(first:10,orderBy:{field:UPDATED_AT,direction:DESC}){totalCount nodes{number title url updatedAt closed isAnswered bodyText author{login} category{name}
  comments(last:50){totalCount nodes{author{login} createdAt bodyText replies(last:5){totalCount nodes{author{login} createdAt bodyText}}}}}}
 latestRelease{tagName publishedAt url}
}}
fragment I on Issue{number title url updatedAt closedAt state bodyText author{login} labels(first:6){nodes{name}} %s}
fragment P on PullRequest{number title url updatedAt mergedAt state isDraft reviewDecision bodyText author{login} labels(first:6){nodes{name}} %s
 commits(last:1){nodes{commit{oid statusCheckRollup{contexts(first:100){nodes{__typename ...on CheckRun{status conclusion} ...on StatusContext{state}}}}}}}}
''' % (OWNER, NAME, _C, _C)


def short(s, n=300):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return s if len(s) <= n else s[:n].rsplit(' ', 1)[0] + ' …'


def item(x, kind):
    cs, extra = [], 0
    for c in x['comments']['nodes']:
        r = c.get('replies') or {'nodes': [], 'totalCount': 0}
        cs += [c, *r['nodes']]
        extra += r['totalCount']
    cs.sort(key=lambda c: c['createdAt'])
    people = [c for c in cs if c['author'] and not BOTS.search(c['author']['login'])]
    r = {'n': x['number'], 'k': kind, 't': x['title'], 'u': x['url'], 'by': (x['author'] or {}).get('login', 'ghost'), 'up': x['updatedAt'],
         'c': x['comments']['totalCount'] + extra, 'x': short(x['bodyText']), 'refs': sorted({int(n) for n in re.findall(r'(?:^|[\s(])#(\d+)', x['bodyText'] or '')}),
         'lb': [l['name'] for l in x.get('labels', {}).get('nodes', [])]}
    if people:
        c = people[-1]
        r['l'] = {'by': c['author']['login'], 'at': c['createdAt'], 'x': short(c['bodyText'], 260)}
    if kind == 'disc':
        r['st'] = 'closed' if x['closed'] else 'answered' if x['isAnswered'] else 'open'
        r['lb'] = [x['category']['name']]
    elif kind == 'pr':
        r['st'] = 'draft' if x['isDraft'] and x['state'] == 'OPEN' else x['state'].lower()
        r['up'] = x['mergedAt'] or r['up']
        r['ap'] = x['reviewDecision'] == 'APPROVED'
        c = x['commits']['nodes'][0]['commit'] if x['commits']['nodes'] else {}
        r['sha'] = c.get('oid')
        ck = {'ok': 0, 'bad': 0, 'run': 0}
        for n in ((c.get('statusCheckRollup') or {}).get('contexts') or {}).get('nodes', []):
            v = (n.get('conclusion') or n.get('state') or '').upper()
            if n['__typename'] == 'CheckRun' and n['status'] != 'COMPLETED' or v in ('PENDING', 'EXPECTED'):
                ck['run'] += 1
            elif v in ('SUCCESS', 'NEUTRAL', 'SKIPPED'):
                ck['ok'] += 1
            else:
                ck['bad'] += 1
        r['ck'] = ck
    else:
        r['st'] = x['state'].lower()
        r['up'] = x['closedAt'] or r['up']
    return r


def snapshot(get, texts):
    """get: link_cards.get (adds the token). texts: the report's Markdown, to know which items it mentions."""
    known = sorted({int(n) for t in texts for n in re.findall(OWNER + '/' + NAME + r'/(?:issues|pull|discussions)/(\d+)', t)})
    out = {'at': None, 'us': US, 'known': known, 'issues': [], 'closed': [], 'prs': [], 'merged': [], 'disc': [], 'rel': None}
    try:
        fill(out, get('https://api.github.com/graphql', {'query': QUERY})['data']['repository'])
    except Exception as e:
        # the page still works: the browser reads the lists itself
        print('::warning::tracker: no snapshot,', type(e).__name__, e)
    return out


def fill(out, r):
    new = {'issues': [item(x, 'issue') for x in r['issues']['nodes']], 'closed': [item(x, 'issue') for x in r['closed']['nodes']],
           'prs': [item(x, 'pr') for x in r['pullRequests']['nodes']], 'merged': [item(x, 'pr') for x in r['merged']['nodes']],
           'disc': [item(x, 'disc') for x in r['discussions']['nodes']], 'total': r['discussions']['totalCount']}
    rel = r['latestRelease']
    if rel:
        new['rel'] = {'tag': rel['tagName'], 'at': rel['publishedAt'], 'u': rel['url']}
    for x in r['pullRequests']['nodes']:
        m = re.search(r'\bmbx: (\d+\.\d+\.\d+) -> (\d+\.\d+\.\d+)', x['bodyText'] or '')
        if m:
            new['next'] = {'n': x['number'], 'v': m.group(2)}
    new['at'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    out.update(new)
