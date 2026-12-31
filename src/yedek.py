"""Kupon kayitlarinin gunluk sifreli yedegi. Dosyalar kayit.enc ile ayni bicimde ve ayni parolayla kapalidir; acik kayit hicbir yere yazilmaz.
yedek.py gunluk        : gunde bir kez kayit.enc -> yedek/kayit-GUN.enc, son 14 yedek kalir (bulutta calisir)
yedek.py dene [dosya]  : yedekleri acip denetler, hicbir seyi degistirmez
yedek.py indir         : GitHub'daki guncel kaydin bir kopyasini bu bilgisayara alir (data/yedek)"""
import json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import sifre
from sistem import gun, kilit_tamam
R = Path(__file__).resolve().parent.parent; SAKLA = 14; AD = re.compile(r'kayit-\d{4}-\d\d-\d\d\.enc'); ADRES = 'https://raw.githubusercontent.com/ugurk26/mac-paneli/main/kayit.enc'


def liste(y): return sorted(f for f in y.glob('kayit-*.enc') if AD.fullmatch(f.name)) if y.exists() else []


def denetle(metin, p):
    """Kaydi bellekte acar; bozuksa hata verir. Donen: kupon listesi, skor sayisi."""
    try: Z = {a: json.loads(m) for a, m in json.loads(sifre.coz(metin, p)).items()}
    except Exception as e: raise RuntimeError(f'kayıt açılamadı ({type(e).__name__})') from None
    if not {'kuponlar.json', 'sonuclar.json'} <= set(Z): raise RuntimeError('kayıtta kupon ya da skor dosyası yok')
    if not kilit_tamam(Z['kuponlar.json']): raise RuntimeError('kupon zinciri bozuk')
    return Z['kuponlar.json'], len(Z['sonuclar.json'])


def ekle(metin, y, p, an):
    """Saglam kaydi gunun yedegi yapar. Bozuk ya da kupon kaybetmis kayit yedeklenmez, eski yedekler de silinmez."""
    f = y/f'kayit-{gun(an.isoformat())}.enc'; L = liste(y)
    if f in L: return 'bugünün yedeği zaten var'
    K, n = denetle(metin, p)
    if L:
        try: e = denetle(L[-1].read_text(encoding='ascii'), p)[0]
        except RuntimeError: e = []      # son yedek okunmuyorsa yenisi yine alinir
        if K[:len(e)] != e: raise RuntimeError('kayıtta önceki yedekteki kuponlar eksik ya da değişmiş, yedek alınmadı')
    y.mkdir(parents=True, exist_ok=True); g = f.with_suffix('.gecici'); g.write_text(metin, encoding='ascii'); g.replace(f)
    for x in liste(y)[:-SAKLA]: x.unlink()
    return f'{f.name} yazıldı: {len(K)} kupon, {n} skor; {len(liste(y))} yedek duruyor'


def main(a):
    an = datetime.now(timezone.utc); k = a[0] if a else ''
    if k == 'gunluk': print(ekle((R/'kayit.enc').read_text(encoding='ascii'), R/'yedek', sifre.parola(), an))
    elif k == 'indir':
        with urllib.request.urlopen(urllib.request.Request(ADRES, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r: m = r.read().decode('ascii')
        print(ekle(m, R/'data/yedek', sifre.parola(), an))
    elif k == 'dene':
        p = sifre.parola(); L = [Path(a[1])] if len(a) > 1 else liste(R/'yedek') + liste(R/'data/yedek'); kotu = 0
        for f in L:
            try: K, n = denetle(f.read_text(encoding='ascii'), p); print(f.name, 'sağlam:', len(K), 'kupon,', n, 'skor')
            except (RuntimeError, OSError, UnicodeError) as e: kotu += 1; print(f.name, 'BOZUK:', e)
        if not L: print('yedek yok')
        return 1 if kotu else 0
    else: raise SystemExit(__doc__)
    return 0


if __name__ == '__main__':
    try: sys.exit(main(sys.argv[1:]))
    except (RuntimeError, OSError) as e: print(f'::warning::Yedek alinamadi: {e}'); sys.exit(1)
