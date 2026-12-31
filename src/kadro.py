"""Kadro ajani: takimlarin son maclarindaki ilk 11'lerden duzenli oyunculari bulur, son macin kadrosunda olmayanlari ve kirmizi kart goreni yazar. Yalniz bilgi verir, kupon secmez.
Kaynak ESPN (ucretsiz; sakatlik listesi vermiyor): mac basina bir kez 1 istek, tek tek ve aralikli, ilk redde durur. Aciklanan ilk 11, calisma macin son 80 dakikasina denk gelirse alinir; gelmezse panel arama baglantisi verir.
Panelin tarayicidan sormasi denendi (31 Aralik 2026): iki tarayicida da yanit alinamadi, www.espn.com bu baglantidan hic acilmiyor; nedeni kesin degil. Ayrica tarayici istegi panelin adresini aciga vurur. Yeniden deneme."""
import gzip, json, time, urllib.request
from datetime import timedelta
import skor

URL = 'https://site.api.espn.com/apis/site/v2/sports/soccer/{}/summary?event={}'
EN_COK, UFUK, SAKLA = 40, 4, 60      # calisma basina istek; kac gun sonraki maclar; mac kadrosu kac gun saklanir
SURE = 120                           # calisma basina saniye: kaynak yavaslarsa bulutun 15 dakikasi asilmasin
SON, EN_AZ = 5, 3                    # son kac mac; en az kac macin kadrosu bilinmeli


def bos(): return dict(m={}, ad={}, e={}, sor={})


def al(lig, i):
    with urllib.request.urlopen(urllib.request.Request(URL.format(lig, i), headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'gzip'}), timeout=20) as h: b = h.read()
    return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)


def cevir(s):
    """ESPN mac ozeti -> ({takim: [ilk 11, yedekler, kirmizi kart gorenler]}, {oyuncu: ad}). Iki takimin 11'i de tam degilse bos."""
    T, ad = {}, {}
    for t in s.get('rosters') or []:
        x = [[], [], []]
        for p in t.get('roster') or []:
            i = str(p['athlete']['id']); ad[i] = p['athlete']['displayName']; x[0 if p.get('starter') else 1].append(i)
            if any(q.get('name') == 'redCards' and float(q.get('value') or 0) > 0 for q in p.get('stats') or []): x[2].append(i)
        if len(x[0]) == 11: T[str(t['team']['id'])] = x
    return (T, ad) if len(T) == 2 else ({}, {})


def son_maclar(ars, t): return sorted(((i, m) for i, m in ars['mac'].items() if t in m[2:4]), key=lambda x: x[1][1], reverse=True)[:SON]


def topla(kd, ars, maclar, an, getir=None, ara=1.2, en_cok=EN_COK):
    """Eksik kadrolari ister. maclar: [(baslama, [ev no, dep no])], onemli olan once. Doner: (istek, kalan, sorun)."""
    getir = getir or al; bas = time.monotonic(); I = {}; say = 0; sorun = None; esik = (an - timedelta(days=SAKLA)).strftime('%Y-%m-%dT%H:%M')
    for t, tk in maclar:
        if an < t <= an + timedelta(days=UFUK):
            for x in filter(None, tk):
                for i, m in son_maclar(ars, x):
                    if i not in kd['m'] and m[1] > esik: I.setdefault(i, m[0])
    kalan = len(I)
    for i, lig in I.items():
        if say >= en_cok or time.monotonic() - bas > SURE: break
        if say and ara: time.sleep(ara)
        say += 1
        try: T, ad = cevir(getir(lig, i)); kd['m'][i] = T; kd['ad'].update(ad); kalan -= 1
        except (KeyError, TypeError, AttributeError): kd['m'][i] = {}; kalan -= 1                       # bicimi bozuk: bir daha sorulmaz
        except (OSError, ValueError) as e:
            kod = getattr(e, 'code', None)
            if kod in (400, 404): kd['m'][i] = {}; kalan -= 1; continue
            sorun = f'ESPN kadro bilgisi alınamadı ({type(e).__name__}{f" {kod}" if kod else ""}), eldeki bilgi kullanıldı'; break
    return say, kalan, sorun


def kimlik(kd, A, an, espn):
    """Yaklasan maclarin ESPN numaralari: aciklanan ilk 11 bununla sorulur. Lig ve ay basina gunde en cok bir kez bakilir. espn: calisma icinde onbellekli skor.al."""
    kd['e'] = {i: x for i, x in kd['e'].items() if any(m['id'] == i for m in A)}; bugun = an.date().isoformat(); G = {}
    for m in A:
        if m['id'] not in kd['e'] and m['lig'] in skor.LIG: G.setdefault((skor.LIG[m['lig']], (skor.zaman(m['t']) - timedelta(hours=6)).strftime('%Y%m')), []).append(m)
    for (lig, ay), M in sorted(G.items()):
        k = f'{lig}:{ay}'
        if kd['sor'].get(k) == bugun: continue
        try: L = [x for e in espn(lig, ay) or [] if (x := skor.cevir(e))]
        except (OSError, ValueError, AttributeError, TypeError): continue
        kd['sor'][k] = bugun
        for m in M:
            if x := skor.bul(m, L): kd['e'][m['id']] = [lig, x['id']]
    kd['sor'] = {k: g for k, g in kd['sor'].items() if g == bugun}


def ilk11(kd, A, an, getir=None, ara=1.2, en_cok=10):
    """Az sonra baslayacak maclarin aciklanan ilk 11'i: {mac: dict(an, ev, dep: dict(diz, O: [[no, ad, ilk 11'de mi]]))}. A: onemli olan once."""
    getir = getir or al; bas = time.monotonic(); R = {}; say = 0
    for m in A:
        if m['id'] not in kd['e'] or not timedelta(minutes=-10) <= skor.zaman(m['t']) - an <= timedelta(minutes=80) or say >= en_cok or time.monotonic() - bas > SURE: continue
        if ara: time.sleep(ara)
        say += 1
        try: s = getir(*kd['e'][m['id']]); T, ad = cevir(s)
        except (KeyError, TypeError, AttributeError): continue
        except (OSError, ValueError) as e:
            if getattr(e, 'code', None) in (400, 404): continue
            break
        if T:
            yan = {x['homeAway']: (str(x['team']['id']), x.get('formation') or '') for x in s['rosters']}
            if set(yan) == {'home', 'away'}: R[m['id']] = dict(an=an.isoformat(timespec='seconds'), **{y: dict(diz=yan[h][1], O=[[i, ad[i], z == 0] for z in (0, 1) for i in T[yan[h][0]][z]]) for y, h in (('ev', 'home'), ('dep', 'away'))})
    return R


def takim(kd, ars, t, lig):
    """dict(n: bakilan mac, d: duzenliler [no, ad, kac kez 11'de], y: son macin kadrosunda olmayan duzenliler, k: son lig macinda kirmizi kart gorenler)."""
    M = [(m, kd['m'][i][t]) for i, m in son_maclar(ars, t) if t in kd['m'].get(i, {})]; n = len(M); ad = lambda i: kd['ad'].get(i, '?')
    if n < EN_AZ: return None
    c = {}
    for _, (x, *_) in M:
        for i in x: c[i] = c.get(i, 0) + 1
    D = sorted((i for i in c if c[i] >= .6*n), key=lambda i: (-c[i], ad(i))); s = M[0][1]; son = son_maclar(ars, t)[0][1] is M[0][0]      # en yeni macin kadrosu bilinmiyorsa 'son macta yoktu' denmez
    return dict(n=n, d=[[i, ad(i), c[i]] for i in D], y=[ad(i) for i in D if i not in s[0] and i not in s[1]] if son else [], k=[ad(i) for i in s[2]] if son and M[0][0][0] == lig else [])


def ozet(kd, ars, A, E):
    """Panel verisi: {mac: dict(e: [lig, ESPN no], ev: takim, dep: takim)}. E: {mac: [ev no, dep no]}."""
    R = {}
    for m in A:
        lig = skor.LIG.get(m['lig']); x = {k: takim(kd, ars, t, lig) for k, t in zip(('ev', 'dep'), E.get(m['id']) or ()) if t}; x = {k: v for k, v in x.items() if v}
        if m['id'] in kd['e']: x['e'] = kd['e'][m['id']]
        if x: R[m['id']] = x
    return R


def eskit(kd, ars, an):
    """Eski mac kadrolarini ve artik gecmeyen oyuncu adlarini atar."""
    esik = (an - timedelta(days=SAKLA)).strftime('%Y-%m-%dT%H:%M'); kd['m'] = {i: T for i, T in kd['m'].items() if i in ars['mac'] and ars['mac'][i][1] > esik}
    var = {p for T in kd['m'].values() for x in T.values() for L in x for p in L}; kd['ad'] = {i: a for i, a in kd['ad'].items() if i in var}; return kd
