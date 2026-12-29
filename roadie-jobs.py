#!/usr/bin/env python3
"""Copy one person's open jobs from Job Scout into Roadie's locked file (roadie-jobs.json).
Darren's rules: only jobs new that month (by the advert's date, or by when Job Scout found it if the advert
shows none), and each one leaves Roadie a week after it arrived and does not come back.
Only the advert's own details are copied: never the CV, emails, or anything worked out from a CV.
The key is never stored in this repo. Pass it in the ROADIE_KEY environment variable.
  python3 roadie-jobs.py CV_ID roadie-jobs.json jobs-list.txt [more-pages.txt ...]
Each jobs-list file is the saved result of listing Job Scout's "jobs" collection, one JSON document per line.
"""
import base64, datetime, json, os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
b64 = lambda b: base64.b64encode(b).decode()
raw = os.environ['ROADIE_KEY']
key = base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4))
assert len(key) == 32, 'ROADIE_KEY must be the 43 character briefing key'
cv, dst, files = sys.argv[1], sys.argv[2], sys.argv[3:]
rows = {}
for f in files:
    for line in open(f, encoding='utf-8'):
        if line.strip().startswith('{'):
            d = json.loads(line)
            if isinstance(d.get('data'), dict) and 'cvId' in d['data']:
                rows[d['id']] = d['data']
assert rows, 'No jobs could be read, so nothing was changed'
today = datetime.date.today()
MON = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
def when(text, found):
    """The date in an advert's own words, or None. found is the day Job Scout saw it."""
    t = str(text or '').lower()
    try:
        if m := re.search(r'(\d{4})-(\d\d)-(\d\d)', t): return datetime.date(*map(int, m.groups()))
        if m := re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b', t): return datetime.date(int(m[3]), int(m[2]), int(m[1]))
        if m := re.search(r'(\d+)\+?\s*(hour|day|week|month)s?\s+ago', t): return found - datetime.timedelta(days=int(m[1]) * {'hour': 0, 'day': 1, 'week': 7, 'month': 30}[m[2]])
        if re.search(r'\byesterday\b', t): return found - datetime.timedelta(days=1)
        if re.search(r'\b(today|just posted|just now)\b', t): return found
        if (m := re.search(r'(?:\b(\d{1,2})(?:st|nd|rd|th)?\s+)?\b(' + '|'.join(MON) + r')(?:uary|ruary|ch|il|e|y|ust|t|tember|ober|ember)?\b\.?(?:\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\d))?,?(?:\s*(\d{4}))?', t)) and (m[1] or m[3] or m[4]):
            mon, day = MON.index(m[2]) + 1, int(m[1] or m[3] or 1)
            d = datetime.date(int(m[4] or found.year), mon, day)
            return d.replace(year=d.year - 1) if not m[4] and d > found else d
    except ValueError:
        pass
def advert_date(j, found):
    if d := when(j.get('posted'), found): return d
    m = re.search(r'\b(?:posted|edited|updated)\b[^.;]{0,25}', str(j.get('gap') or ''), re.I)
    return when(m[0], found) if m else None
old = {'jobs': [], 'seen': {}}
if os.path.exists(dst):
    b = json.load(open(dst))
    old = json.loads(AESGCM(key).decrypt(base64.b64decode(b['iv']), base64.b64decode(b['ct']), None))
seen = dict(old.get('seen') or {j['id']: j['found'] for j in old['jobs']})  # job id: the day it arrived in Roadie
# sentences about the CV or about how the search went stay in Job Scout
private = re.compile(r"\bCVs?\b|advert text|title and notes|title, employer|based on the title|informs? this|couldn't be read|could not be (?:read|opened)", re.I)
def about(t):
    return ' '.join(s for s in re.split(r'(?<=[.!?])\s+', str(t or '').strip()) if s and not private.search(s))[:400]
rank, jobs = {'strong': 0, 'good': 1, 'possible': 2}, []
for i, j in rows.items():
    if j['cvId'] != cv or j.get('status') not in ('new', 'saved') or not j.get('title'):
        continue
    try:
        found = datetime.date.fromisoformat(str(j.get('foundAt'))[:10])
    except ValueError:
        continue
    added = datetime.date.fromisoformat(seen.get(i, today.isoformat()))
    posted = advert_date(j, found)
    if (posted or found).strftime('%Y-%m') != added.strftime('%Y-%m') or today >= added + datetime.timedelta(days=7):
        continue
    o = {k: str(j.get(k) or '').strip()[:900] for k in ('title', 'company', 'location', 'pay', 'type', 'source', 'url')}
    jobs.append({'id': i, **o, 'list': j.get('list') is True, 'fit': j['fit'] if j.get('fit') in rank else 'possible', 'found': found.isoformat(), 'added': added.isoformat(), 'posted': posted.isoformat() if posted else '', 'about': about(j.get('about'))})
jobs.sort(key=lambda j: (rank[j['fit']], j['id']))
jobs.sort(key=lambda j: j['found'], reverse=True)
jobs = jobs[:40]
new = [j for j in jobs if j['id'] not in seen]
seen.update({j['id']: j['added'] for j in new})
if old['jobs'] == jobs and old.get('seen') == seen:
    sys.exit(print(f'No change: {len(jobs)} jobs'))
iv = os.urandom(12)
ct = AESGCM(key).encrypt(iv, json.dumps({'jobs': jobs, 'seen': seen}, ensure_ascii=False).encode(), None)
json.dump({'v': 1, 'note': "Locked. Only Darren's phone has the key.", 'iv': b64(iv), 'ct': b64(ct)}, open(dst, 'w'))
print(f'Locked {len(jobs)} jobs, {len(new)} new')
