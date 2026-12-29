#!/usr/bin/env python3
"""Copy one person's open jobs from Job Scout into Roadie's locked file (roadie-jobs.json).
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
since = (datetime.date.today() - datetime.timedelta(days=60)).isoformat()
# sentences about the CV or about how the search went stay in Job Scout
private = re.compile(r"\bCVs?\b|advert text|title and notes|title, employer|based on the title|informs? this|couldn't be read|could not be (?:read|opened)", re.I)
def about(t):
    return ' '.join(s for s in re.split(r'(?<=[.!?])\s+', str(t or '').strip()) if s and not private.search(s))[:400]
rank, jobs = {'strong': 0, 'good': 1, 'possible': 2}, []
for i, j in rows.items():
    if j['cvId'] != cv or j.get('status') not in ('new', 'saved') or str(j.get('foundAt', '')) < since or not j.get('title'):
        continue
    o = {k: str(j.get(k) or '').strip()[:900] for k in ('title', 'company', 'location', 'pay', 'type', 'source', 'url')}
    jobs.append({'id': i, **o, 'list': j.get('list') is True, 'fit': j['fit'] if j.get('fit') in rank else 'possible', 'found': j['foundAt'], 'about': about(j.get('about'))})
jobs.sort(key=lambda j: (rank[j['fit']], j['id']))
jobs.sort(key=lambda j: j['found'], reverse=True)
jobs = jobs[:40]
if os.path.exists(dst):
    b = json.load(open(dst))
    if json.loads(AESGCM(key).decrypt(base64.b64decode(b['iv']), base64.b64decode(b['ct']), None)).get('jobs') == jobs:
        sys.exit(print(f'No change: {len(jobs)} jobs'))
iv = os.urandom(12)
ct = AESGCM(key).encrypt(iv, json.dumps({'jobs': jobs}, ensure_ascii=False).encode(), None)
json.dump({'v': 1, 'note': "Locked. Only Darren's phone has the key.", 'iv': b64(iv), 'ct': b64(ct)}, open(dst, 'w'))
print(f'Locked {len(jobs)} jobs')
