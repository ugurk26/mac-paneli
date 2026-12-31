"""Kayitlari ve panel verisini parolayla sifreler (PBKDF2-SHA256 + AES-256-GCM). Parola PANEL_PAROLA'dan okunur.
sifre.py parola : yeni parola uretir, Windows kullanici ayarina yazar ve ekranda gosterir (yalniz kullanici calistirir)
sifre.py kapat  : data/sistem -> kayit.enc, panel/veri.js -> panel/veri.enc.json
sifre.py ac     : kayit.enc -> data/sistem"""
import json, os, secrets, sys, zlib
from base64 import b64decode, b64encode
from hashlib import pbkdf2_hmac
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
R = Path(__file__).resolve().parent.parent; D = R/'data/sistem'; TUR = 600_000
DOSYA = ('kuponlar.json', 'sonuclar.json', 'hareket.json', 'takimlar.json', 'anlik.json', 'son.json', 'tumskor.json', 'haber.json', 'kapanis.json', 'toto.json')
ARSIV = ('arsiv.json', 'kadro.json')      # lig maclari ve kadrolar: ayri dosyada (arsiv.enc), sikistirilmis; yalniz icerigi degisince yeniden yazilir. kayit.enc bicimi degismez (Gol Pusulasi da okuyor)


def parola():
    p = os.environ.get('PANEL_PAROLA')
    if not p and sys.platform == 'win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as h: p = winreg.QueryValueEx(h, 'PANEL_PAROLA')[0]
        except OSError: pass
    if not p or len(p.strip()) < 16: raise SystemExit('PANEL_PAROLA yok ya da 16 karakterden kisa')
    return p.strip()


def sifrele(metin, p):
    t, iv = secrets.token_bytes(16), secrets.token_bytes(12); k = pbkdf2_hmac('sha256', p.encode(), t, TUR)
    return json.dumps(dict(v=1, tur=TUR, tuz=b64encode(t).decode(), iv=b64encode(iv).decode(), veri=b64encode(AESGCM(k).encrypt(iv, metin.encode(), None)).decode()))


def coz(s, p):
    x = json.loads(s); return AESGCM(pbkdf2_hmac('sha256', p.encode(), b64decode(x['tuz']), x['tur'])).decrypt(b64decode(x['iv']), b64decode(x['veri']), None).decode()


def kapat(p, r=R):
    d = r/'data/sistem'; (r/'kayit.enc').write_text(sifrele(json.dumps({a: (d/a).read_text(encoding='utf-8') for a in DOSYA if (d/a).exists()}, ensure_ascii=False), p), encoding='ascii')
    if a := {x: (d/x).read_text(encoding='utf-8') for x in ARSIV if (d/x).exists()}:
        if arsiv_oku(p, r) != a: (r/'arsiv.enc').write_text(sifrele(b64encode(zlib.compress(json.dumps(a, ensure_ascii=False).encode(), 9)).decode(), p), encoding='ascii')
    v = (r/'panel/veri.js').read_text(encoding='utf-8'); (r/'panel/veri.enc.json').write_text(sifrele(v.removeprefix('window.VERI=').removesuffix(';'), p), encoding='ascii')


def arsiv_oku(p, r=R):
    f = r/'arsiv.enc'; return json.loads(zlib.decompress(b64decode(coz(f.read_text(encoding='ascii'), p)))) if f.exists() else {}


def ac(p, r=R):
    d = r/'data/sistem'; d.mkdir(parents=True, exist_ok=True)
    for a, m in json.loads(coz((r/'kayit.enc').read_text(encoding='ascii'), p)).items():
        if a not in DOSYA: raise SystemExit('beklenmeyen dosya adi')
        (d/a).write_text(m, encoding='utf-8')
    for a, m in arsiv_oku(p, r).items():
        if a not in ARSIV: raise SystemExit('beklenmeyen dosya adi')
        (d/a).write_text(m, encoding='utf-8')


if __name__ == '__main__':
    k = sys.argv[1] if len(sys.argv) > 1 else ''
    if k == 'parola':
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment', 0, winreg.KEY_ALL_ACCESS) as h:
            try: p = winreg.QueryValueEx(h, 'PANEL_PAROLA')[0]; print('Parola zaten var:')
            except OSError: p = '-'.join(''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(5)) for _ in range(4)); winreg.SetValueEx(h, 'PANEL_PAROLA', 0, winreg.REG_SZ, p); print('Panel parolan olusturuldu:')
        print('\n   ' + p + '\n\nBunu guvenli bir yere not et ve kimseyle, sohbette de, paylasma.')
    elif k == 'kapat': kapat(parola()); print('sifrelendi')
    elif k == 'ac': ac(parola()); print('acildi')
    else: raise SystemExit(__doc__)
