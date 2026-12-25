"""OddsPapi istemcisi: anahtar ODDSPAPI_KEY'den okunur, her yanit diske yazilir (ayni istek iki kez harcanmaz)."""
import gzip, hashlib, http.client, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parent.parent; C = R/'data/oddspapi'; C.mkdir(parents=True, exist_ok=True)
ARA = {'historical-odds': 3.15, 'odds': .3}; _son = {}


def anahtar():
    k = os.environ.get('ODDSPAPI_KEY')
    if not k and sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as h: k = winreg.QueryValueEx(h, 'ODDSPAPI_KEY')[0]
        except OSError: pass
    if not k: raise SystemExit('ODDSPAPI_KEY tanimli degil')
    return k.strip()


def al(uc, taze=False, isle=None, **q):
    s = urllib.parse.urlencode(sorted(q.items())); f = C/f"{uc}_{hashlib.md5(s.encode()).hexdigest()[:16]}.json.gz"
    if f.exists() and not taze: return json.loads(gzip.decompress(f.read_bytes()))
    for d in range(3):
        b = ARA.get(uc, .6) - (time.time() - _son.get(uc, 0))
        if b > 0: time.sleep(b)
        try:
            with urllib.request.urlopen(f'https://api.oddspapi.io/v4/{uc}?{s}&apiKey={anahtar()}', timeout=30) as r: v = json.load(r)
            _son[uc] = time.time(); break
        except urllib.error.HTTPError as e:       # adres anahtar icerir: yalniz kod ve mesaj aktarilir
            _son[uc] = time.time(); m = e.read().decode('utf-8', 'replace')[:300].replace(anahtar(), '***')
            if e.code == 404: v = None; break
            if (e.code == 429 and 'RATE_LIMITED' in m or e.code >= 500) and d < 2: time.sleep(4); continue
            raise RuntimeError(f'OddsPapi {e.code}: {m}') from None
        except (OSError, http.client.HTTPException, json.JSONDecodeError) as e:       # kopan baglanti, zaman asimi, yarim yanit
            _son[uc] = time.time()
            if d < 2: time.sleep(4); continue
            raise RuntimeError(f'OddsPapi baglanti hatasi: {type(e).__name__}') from None
    if uc == 'account': return v       # hesap yaniti anahtar ve e-posta icerir: diske yazilmaz
    if isle: v = isle(v)
    f.write_bytes(gzip.compress(json.dumps(v).encode())); return v


def kota(): a = al('account', taze=True)['subscriptions'][0]; return a.get('request_count'), a.get('request_limit')
