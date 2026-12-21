#!/usr/bin/env python3
"""Lock or unlock Roadie's company briefings (roadie-visit.json).
The key is never stored in this repo. Pass it in the ROADIE_KEY environment variable.
  python3 roadie-seal.py open  roadie-visit.json  plain.json   # unlock to a file outside the repo
  python3 roadie-seal.py seal  plain.json  roadie-visit.json   # lock it again
plain.json = {"briefings":[{"date":"YYYY-MM-DD","company":"...","title":"...","paras":["..."],"sources":[{"label":"...","url":"https://..."}],"checked":"YYYY-MM-DD"}]}
"""
import base64, json, os, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
b64 = lambda b: base64.b64encode(b).decode()
key = base64.urlsafe_b64decode(os.environ['ROADIE_KEY'] + '=' * (-len(os.environ['ROADIE_KEY']) % 4))
assert len(key) == 32, 'ROADIE_KEY must be the 43 character briefing key'
mode, src, dst = sys.argv[1:4]
if mode == 'open':
    b = json.load(open(src))
    plain = AESGCM(key).decrypt(base64.b64decode(b['iv']), base64.b64decode(b['ct']), None) if b.get('ct') else b'{"briefings":[]}'
    open(dst, 'wb').write(plain)
elif mode == 'seal':
    plain = json.load(open(src))
    assert isinstance(plain.get('briefings'), list)
    iv = os.urandom(12)
    json.dump({'v': 1, 'note': 'Locked. Only Darren\'s phone has the key.', 'iv': b64(iv), 'ct': b64(AESGCM(key).encrypt(iv, json.dumps(plain, ensure_ascii=False).encode(), None))}, open(dst, 'w'))
else:
    sys.exit('use open or seal')
