"""Ajanlar: veri -> analiz -> kupon -> sonuc -> karne, hepsinin ustunde muhafiz. Para yatirmaz, siteye girmez; yalniz panel/veri.js uretir.
Kullanim: sistem.py [--onbellek] [--son]   (--onbellek: oranlari yeniden istemez; --son: yeni kupon vermez; biten maclarin skorunu sorar, yaklasan kupon maclarini yeniden kontrol eder)"""
import calendar, gzip, hashlib, json, sys, time
from datetime import datetime, timedelta, timezone
from itertools import combinations, product
from math import ceil, comb, prod
import numpy as np
import ders, gozcu, kadro, kapanis, lig, skor, toto
from kalibre import kuvvet
from papi import C, R, al, kota

D = R/'data/sistem'; TR = timezone(timedelta(hours=3)); UTC = timezone.utc
LIG = {52: 'Süper Lig', 7: 'Şampiyonlar Ligi', 17: 'İngiltere Premier Lig', 8: 'İspanya La Liga',
       35: 'Almanya Bundesliga', 23: 'İtalya Serie A', 34: 'Fransa Ligue 1', 37: 'Hollanda Eredivisie', 238: 'Portekiz Primeira Liga'}
BILGI = ('Lig', 'Haber', 'Kadro', 'Kapanış', 'Toto', 'Değerlendirme')                                              # yalniz bilgi veren ajanlar: hatasi yayini ve kuponu durdurmaz
GRUP = ('52,34,238,7', '23,37,35,17,8')                       # tek istekte en cok 5 lig
BOS_ARA = timedelta(hours=4)                                  # oran listesi bos geldiyse ayni gun en erken bu kadar sonra yeniden istenir
ORAN_ISTEK = 2*len(GRUP)                                      # gunluk oran istegi: grup basina iddaa + Pinnacle
SON_PAY = 25                                                  # son kontrol bu payi ay sonuna kadar harcamaz: gunde cok calisma varken oran istegi aksarsa yeniden denemeye hak kalsin
YEDEK = 10                                                    # bosa giden istekler icin ay sonuna kadar saklanan pay
PAZAR = {'101': {'101': 'MS 1', '102': 'MS X', '103': 'MS 2'}, '104': {'104': 'KG var', '105': 'KG yok'}, '108': {'108': '1,5 üst', '109': '1,5 alt'},
         '1010': {'1010': '2,5 üst', '1011': '2,5 alt'}, '1012': {'1012': '3,5 üst', '1013': '3,5 alt'}}
# Kural 10 turleri. CIZGI: kod -> (kimin golu, sinir, ust mu); 'iy' ile baslayan yalniz ilk yariyi sayar. IY_ES: ilk yari bahsi -> ayni bahsin mac sonu kodu
CIZGI = {str(b + 2*i + j): (kim, s + i, j == 0) for kim, b, n, s in (('mac', 1014, 3, 4.5), ('ev', 10224, 5, .5), ('dep', 10240, 5, .5), ('iymac', 10256, 3, .5), ('iyev', 102206, 2, .5), ('iydep', 102220, 2, .5)) for i in range(n) for j in (0, 1)}
IY_ES = {'10208': '101', '10209': '102', '10210': '103', '10300': '104', '10301': '105'}
IY = {*IY_ES, *(k for k, x in CIZGI.items() if x[0].startswith('iy'))}      # sonucu ilk yari skoru isteyen secimler
KIM = dict(mac='', ev='Ev sahibi ', dep='Deplasman ', iymac='İlk yarı ', iyev='İlk yarı ev sahibi ', iydep='İlk yarı deplasman ')
for _k, (_kim, _s, _ust) in CIZGI.items(): PAZAR.setdefault(_k if _ust else str(int(_k) - 1), {})[_k] = f"{KIM[_kim]}{str(_s).replace('.', ',')} {'üst' if _ust else 'alt'}"
PAZAR |= {'10208': {'10208': 'İlk yarı sonucu 1', '10209': 'İlk yarı sonucu X', '10210': 'İlk yarı sonucu 2'}, '10300': {'10300': 'İlk yarı KG var', '10301': 'İlk yarı KG yok'}}
CS = {'101902': ('ÇŞ 1X', 0, 1), '101903': ('ÇŞ 12', 0, 2), '101904': ('ÇŞ X2', 1, 2)}      # cifte sans: ihtimali Pinnacle mac sonucundan toplanir
ISABET = ('tek', 'guvenli', 'dengeli', 't160', 't200', 'sis4', 'kombo')       # en yuksek ihtimali secen turler; cifte sans yalniz bunlarda kullanilir
KURAL = 10                                                    # kupon kurali surumu: 4 = en yuksek ihtimal + cifte sans (26 Aralik 2026); 5 = gunluk kuponlar birer mac kisaldi (28 Aralik 2026); 6 = en dusuk oran 1,05 (30 Aralik 2026); 7 = gunluk ikili ve uclu yerine 1,20 ve 1,35 civari tek mac (1 Ocak 2027); 8 = kombo, yuksek oran ve sistem yerine 1,60 ve 2,00 civari tek mac (1 Ocak 2027); 9 = dusuk oranli dortlu sistem eklendi (1 Ocak 2027); 10 = takim golu, 4,5 ve ustu gol ve ilk yari bahisleri adaylara eklendi (1 Ocak 2027)
EN_AZ_TUTAR = 100                                             # iddaa: kolon 1 TL, en dusuk kupon 100 TL
UFUK_GUN = 4; HAREKET_SINIRI = -.02; TAZE_SAAT = 26; HEDEF_MAC = 200
# tur: (ad, mac sayisi, sistem k, kural, risk)   kural: p araligi, iddaa orani araligi, ayni gun mu. kapali: yeni kupon verilmez, verilmis olanlar sonuclanir ve karnede kalir
TUR = {
    'tek': dict(ad='Günün tek maçı', n=1, k=1, p=(.70, 1), o=(1.05, 99), gun=True, risk='düşük'),
    'guvenli': dict(ad='Tek maç 1,20', n=1, k=1, p=(.70, 1), o=(1.18, 1.27), gun=True, risk='orta'),
    'dengeli': dict(ad='Tek maç 1,35', n=1, k=1, p=(.62, 1), o=(1.32, 1.45), gun=True, risk='orta'),
    't160': dict(ad='Tek maç 1,60', n=1, k=1, p=(.48, 1), o=(1.55, 1.75), gun=True, risk='orta'),
    't200': dict(ad='Tek maç 2,00', n=1, k=1, p=(.38, 1), o=(1.90, 2.20), gun=True, risk='yüksek'),
    'kiyas': dict(ad='Kıyas kuponu', n=2, k=2, p=None, o=(1.05, 99), gun=True, risk='kıyas'),
    'sis4': dict(ad='Dörtlü sistem', n=4, k=2, p=(.50, 1), o=(1.43, 1.65), gun=False, risk='yüksek'),      # alt sinir 1,43: 4 mactan 3'u tutunca odeme yatirilani gecer (3*1,43^2/6 > 1)
    'kombo': dict(ad='Çok günlü kombo', n=4, k=4, p=(.72, 1), o=(1.05, 99), gun=False, risk='yüksek', kapali=True),
    'yuksek': dict(ad='Yüksek oran', n=5, k=5, p=(.45, .65), o=(1.3, 99), gun=False, risk='yüksek', kapali=True),
    'sistem1': dict(ad='Sistem 1', n=4, k=2, p=(0, 1), o=(1.80, 2.50), gun=False, risk='yüksek', kapali=True),
    'sistem2': dict(ad='Sistem 2', n=4, k=3, p=(0, 1), o=(1.80, 2.50), gun=False, risk='yüksek', kapali=True),
    'sistem3': dict(ad='Sistem 3', n=5, k=3, p=(0, 1), o=(1.80, 2.50), gun=False, risk='yüksek', kapali=True)}


def oku(ad, yoksa):
    f = D/ad; return json.loads(f.read_text(encoding='utf-8')) if f.exists() else yoksa


def yaz(f, v):
    """Once gecici dosyaya yazar, sonra yerine koyar: yarida kesilirse eski dosya bozulmaz."""
    f.parent.mkdir(parents=True, exist_ok=True); g = f.with_suffix('.gecici')
    g.write_text(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, separators=(',', ':')), encoding='utf-8'); g.replace(f)      # bosluksuz: kayit dosyasi her calismada depoya eklenir, kucuk kalsin


def zaman(s): return datetime.fromisoformat(s[:19]).replace(tzinfo=UTC)
def gun(s): return zaman(s).astimezone(TR).date().isoformat()
BOZUK = (KeyError, TypeError, AttributeError, ValueError, IndexError)      # tek kaydin bicimi bozuk: yalniz o mac atlanir, digerleri devam eder


def fiyat(b, pz, S):
    """Bir sitenin bir bahis turundeki acik oranlari: {secim: oran}."""
    return {k: y['players']['0']['price'] for k, y in (b.get('markets', {}).get(pz) or {}).get('outcomes', {}).items() if k in S and y['players'].get('0', {}).get('active') and (y['players']['0'].get('price') or 0) > 1}


# ---------- 1) Veri ajani
def veri(onbellek=False):
    ad = oku('takimlar.json', {}); n0 = len(ad); sorulan = set()

    def ekle(F):
        for m in F or []:
            for i in '12': ad[str(m[f'participant{i}Id'])] = m[f'participant{i}Name']
    if not ad:
        for f in C.glob('fixtures_*'): ekle(json.loads(gzip.decompress(f.read_bytes())))

    def isim(m, i):
        """Bilinmeyen takim cikarsa o ligin fiksturu bir kez sorulur (1 istek)."""
        k = str(m[f'participant{i}Id'])
        if k not in ad and m['tournamentId'] not in sorulan and not onbellek: sorulan.add(m['tournamentId']); ekle(al('fixtures', taze=True, tournamentId=m['tournamentId'], **{'from': (an - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ')}))
        return ad.get(k)
    out, an = [], datetime.now(UTC); atlanan = 0; pin = []

    def mac(m, p):
        o = {}
        for s, x in (('pinnacle', p), ('iddaa', m)):
            b = (x.get('bookmakerOdds') or {}).get(s) or {}      # oransiz gelen mac atlanir
            if not b or b.get('suspended') or b.get('bookmakerIsActive') is False: continue
            o[s] = {pz: fiyat(b, pz, S) for pz, S in PAZAR.items()}
            if s == 'iddaa': o[s]['101902'] = fiyat(b, '101902', CS)
        if len(o) < 2: return
        zaman(m['startTime']); r = dict(id=m['fixtureId'], lig=m['tournamentId'], t=m['startTime'][:19], ev=isim(m, 1), dep=isim(m, 2), oran=o)
        if not r['ev'] or not r['dep']: raise ValueError('takim adi yok')
        no = str(m['bookmakerOdds']['iddaa'].get('bookmakerFixtureId') or '')      # iddaa.com'daki mac numarasi: yalniz paneldeki baglanti icin, secimi etkilemez
        if no.isdigit(): r['no'] = no
        return r
    for g in GRUP:
        q = lambda b: al('odds-by-tournaments', taze=not onbellek, tournamentIds=g, bookmaker=b) or []
        I = q('iddaa'); P = {m.get('fixtureId'): m for m in q('pinnacle')} if I else {}      # iddaa bossa Pinnacle istegi harcanmaz
        for m in I:
            p = P.get(m.get('fixtureId'))
            if not p: continue
            try: r = mac(m, p)
            except BOZUK: atlanan += 1; continue
            if r: out.append(r)
        for i, p in P.items():                                                  # Toto: iddaa'nin henuz acmadigi maclarin da mac sonucu orani; ek istek harcamaz
            try:
                b = p['bookmakerOdds']['pinnacle']; o = {} if b.get('suspended') or b.get('bookmakerIsActive') is False else fiyat(b, '101', PAZAR['101']); e, d = (ad.get(str(p[f'participant{x}Id'])) for x in '12')
                if len(o) == 3 and e and d and 1 < sum(1/x for x in o.values()) < 1.15: zaman(p['startTime']); pin.append(dict(id=i, t=p['startTime'][:19], ev=e, dep=d, o=[o[x] for x in PAZAR['101']]))
            except BOZUK: pass
    if len(ad) != n0: yaz(D/'takimlar.json', ad)
    if onbellek: an = datetime.fromtimestamp(min((f.stat().st_mtime for f in C.glob('odds-by-tournaments_*')), default=0), UTC)
    return dict(alindi=an.isoformat(timespec='seconds'), maclar=out, atlanan=atlanan, pin=pin)


# ---------- 2) Analiz ajani
def cifte(P, i, c):
    """Cifte sans secimleri: (kod, ad, ihtimal, oran). P: 1/X/2 ihtimalleri, i: iddaa mac sonucu, c: iddaa cifte sans oranlari.
    Cifte sans orani, icindeki iki sonucun oranlarindan dusuk olmali; degilse veri karismistir, kullanilmaz."""
    M = list(PAZAR['101']); return [(k, ad, float(P[a] + P[b]), c[k]) for k, (ad, a, b) in CS.items() if k in c and M[a] in i and M[b] in i and c[k] < min(i[M[a]], i[M[b]])]


def analiz(v, hareket):
    """Her secim icin Pinnacle'in paysiz olasiligi, iddaa orani, beklenen sonuc ve ilk gorulmeye gore hareket."""
    out = []
    for m in v['maclar']:
        sec = []

        def ekle(k, ad, q, o):
            a = f"{m['id']}:{k}"; ilk = hareket.setdefault(a, dict(p=round(q, 4), an=v['alindi']))
            sec.append(dict(k=k, ad=ad, p=round(q, 4), o=o, b=round(q*o - 1, 4), h=round(q - ilk['p'], 4) if ilk['an'] != v['alindi'] else None))
        for pz, S in PAZAR.items():
            p, i = (m['oran'][s].get(pz, {}) for s in ('pinnacle', 'iddaa'))
            if set(p) != set(S) or not 1 < sum(1/x for x in p.values()) < 1.15: continue
            P = kuvvet(np.array([[p[k] for k in S]], float))[0]
            for k, q in zip(S, P):
                if k in i: ekle(k, S[k], float(q), i[k])
            if pz == '101':
                for x in cifte(P, i, m['oran']['iddaa'].get('101902', {})): ekle(*x)
        out.append({**{x: m[x] for x in ('id', 'lig', 't', 'ev', 'dep', 'no') if x in m}, 'sec': sec})
    return sorted(out, key=lambda m: (m['t'], m['id']))


def saglam(v, A):
    """Muhafizin kupon oncesi kapisi: sorun listesi bossa kupon yayinlanabilir."""
    s = []; M = v['maclar']
    if not M: return ['Yaklaşan maç verisi gelmedi']
    if len({m['id'] for m in M}) != len(M): s.append('Aynı maç iki kez geldi')
    if (n := v.get('atlanan', 0)) > max(1, .3*(len(M) + n)): s.append(f'{n} maçın kaydı okunamadı, veri biçimi değişmiş olabilir')
    if any(not m['ev'] or not m['dep'] for m in M): s.append('Takım adı eksik maç var')
    pay = lambda site: [sum(1/x for x in m['oran'][site]['101'].values()) - 1 for m in M if len(m['oran'][site].get('101', {})) == 3]
    a, b = pay('pinnacle'), pay('iddaa')
    if len(a) < .8*len(M): s.append('Pinnacle oranlarının çoğu eksik')
    if a and not 0 < np.median(a) < .09: s.append(f'Pinnacle payı olağan dışı (%{np.median(a)*100:.0f})')
    if b and not .05 < np.median(b) < .30: s.append(f'iddaa payı olağan dışı (%{np.median(b)*100:.0f})')
    x = [z['b'] for m in A for z in m['sec']]
    if x and np.mean(np.array(x) > .10) > .05: s.append('Çok sayıda oran gerçek olamayacak kadar yüksek')
    return s


# ---------- 3) Kupon ajani
def hesap(p, o, k):
    """n mactan k'li sistem (k=n duz kupon). Maclar bagimsiz sayilir; tum sonuclar tek tek sayilir."""
    n = len(p); K = comb(n, k); mis = ceil(EN_AZ_TUTAR/K); tutar = K*mis; oder = kar = hepsi = bek = 0.
    for w in product((0, 1), repeat=n):
        q = prod(a if x else 1 - a for a, x in zip(p, w)); d = mis*sum(prod(c) for c in combinations([a for a, x in zip(o, w) if x], k)) if sum(w) >= k else 0
        oder += q*(d > 0); kar += q*(d > tutar); bek += q*d
        if sum(w) == n: hepsi = d
    en_az = sorted(o)[:k]
    return dict(kolon=K, misli=mis, tutar=tutar, enaz=round(mis*prod(en_az), 2), hepsi=round(hepsi, 2), p_oder=round(oder, 4), p_kar=round(kar, 4), bek=round(bek/tutar - 1, 4))


def grup(k): return 'ilkyari' if k in IY else 'sonuc' if k in PAZAR['101'] or k in CS else 'kg' if k in PAZAR['104'] else 'gol'


def sec(tur, A, an, hedef, kullan):
    """Kurala uyan, her mactan en fazla bir secimle, tutma ihtimali en yuksek ve bahis turu karisik ayaklar. Yetmezse None: zorla doldurulmaz.
    yuksek ve sistem: oran araligi sabit oldugu icin beklenen kaybi en dusuk secim (718 maclik testte lig ve bahis turu farki yok; isabeti yalniz ihtimal belirliyor).
    kullan: baska kuponlarda gecen mac ve secimler; tekrar eden secim geri plana duser."""
    T = TUR[tur]; n = T['n']; M = [m for m in A if an + timedelta(minutes=20) <= zaman(m['t']) <= an + timedelta(days=UFUK_GUN) and (not T['gun'] or gun(m['t']) == hedef)]
    uy = lambda s: T['o'][0] <= s['o'] <= T['o'][1]
    if T['p'] is None:                                                   # kiyas: analizsiz, yalniz en dusuk oranli favoriler
        y = sorted(((m, min(u, key=lambda s: s['o'])) for m in M if (u := [s for s in m['sec'] if s['k'] in PAZAR['101'] and uy(s)])), key=lambda x: (x[1]['o'], x[0]['id']))[:n]
        return sorted(y, key=lambda x: x[0]['t']) if len(y) == n else None
    bedel = lambda m, s: (-s['p'] if tur in ISABET else -s['b']) + .05*kullan.get(m['id'], 0) + .08*kullan.get((m['id'], s['k']), 0)
    G = {}
    for m in M:
        iyi = {}
        for s in m['sec']:
            if uy(s) and (tur in ISABET or s['k'] not in CS) and T['p'][0] <= s['p'] <= T['p'][1] and (s['h'] is None or s['h'] > HAREKET_SINIRI):
                g = grup(s['k'])
                if g not in iyi or bedel(m, s) < iyi[g][0]: iyi[g] = (bedel(m, s), m, s)
        for g, x in iyi.items(): G.setdefault(g, []).append(x)
    aday = [x for g in sorted(G) for x in sorted(G[g], key=lambda x: (x[0], x[1]['id']))[:8]]
    for ust, ayni in ((ceil(n/2), max(1, n//2)), (max(1, n - 1), n), (n, n)):      # once karisik; olmazsa kural gevser
        en = None
        for c in combinations(aday, n):
            if len({x[1]['id'] for x in c}) < n or (tur == 'kombo' and len({gun(x[1]['t']) for x in c}) < 2): continue
            g = [grup(x[2]['k']) for x in c]; a = [x[2]['k'] for x in c]
            if max(map(g.count, g)) > ust or max(map(a.count, a)) > ayni: continue
            b = sum(x[0] for x in c)
            if en is None or b < en[0] - 1e-12: en = (b, c)
        if en: return sorted(((m, s) for _, m, s in en[1]), key=lambda x: (x[0]['t'], x[0]['id']))
    return None

def ozet(k): return hashlib.sha256(json.dumps({x: k[x] for x in k if x != 'kilit'}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def kilit_tamam(K):
    o = ''
    for k in K:
        if k['onceki'] != o or ozet(k) != k['kilit']: return False
        o = k['kilit']
    return True


def not_ver(tur, ayak, alindi, an):
    if TUR[tur]['risk'] in ('yüksek', 'kıyas'): return 'C'
    taze = an - datetime.fromisoformat(alindi) < timedelta(hours=6); h = [s['h'] for _, s in ayak]
    if taze and min(s['p'] for _, s in ayak) >= .70 and all(x is not None and x > -.01 for x in h): return 'A'
    return 'B' if taze or all(x is not None for x in h) else 'C'


def kupon(A, K, acik, alindi, an):
    """Yeni kuponlari listeye ekler; verilmis kupona dokunmaz. Cok gunlu turlerde onceki sonuclanmadan yenisi verilmez."""
    g = sorted({gun(m['t']) for m in A if m['sec'] and an + timedelta(minutes=20) <= zaman(m['t'])}); yeni = []; bos = {}
    if not g: return yeni, {t: 'Yaklaşan maç yok' for t, T in TUR.items() if not T.get('kapali')}
    hedef = g[0]; kullan = {}
    for t, T in TUR.items():
        if T.get('kapali') or any(k['tur'] == t and (k['gun'] == hedef if T['gun'] else k['id'] in acik) for k in K): continue
        y = sec(t, A, an, hedef, {} if t == 'tek' else kullan)
        if y is None: bos[t] = 'Kurala uyan yeterli maç yok'; continue
        for m, s in y:
            for a in (m['id'], (m['id'], s['k'])): kullan[a] = kullan.get(a, 0) + (t != 'kiyas')
        k = dict(id=f'{hedef}-{t}', tur=t, kural=KURAL, gun=hedef, verildi=an.isoformat(timespec='seconds'), k=T['k'], guven=not_ver(t, y, alindi, an),
                 ayak=[dict(mac=m['id'], lig=m['lig'], t=m['t'], ev=m['ev'], dep=m['dep'], **{x: s[x] for x in ('k', 'ad', 'p', 'o', 'h')}) for m, s in y],
                 **{'hesap': hesap([s['p'] for _, s in y], [s['o'] for _, s in y], T['k'])}, onceki=K[-1]['kilit'] if K else '')
        if any(x['id'] == k['id'] for x in K): continue
        k['kilit'] = ozet(k); K.append(k); yeni.append(k['id'])
    return yeni, bos


# ---------- 4) Sonuc ajani
def tuttu(k, s):
    """s: [ev, dep] ya da [ev, dep, ilk yari ev, ilk yari dep] ya da 'iptal'. iptal: oran 1 sayilir. Ilk yari bahsinde ilk yari skoru yoksa None: sonuc bekler."""
    if s == 'iptal': return 'iptal'
    if k in IY:
        if len(s) < 4: return None
        s = s[2:4]; k = IY_ES.get(k, k)
    h, a = s[:2]; t = h + a
    if k in CIZGI: kim, c, ust = CIZGI[k]; return ({'mac': t, 'ev': h, 'dep': a}[kim.removeprefix('iy')] > c) == ust
    return {'101': h > a, '102': h == a, '103': h < a, '104': h > 0 and a > 0, '105': not (h > 0 and a > 0), '108': t > 1, '109': t < 2, '1010': t > 2, '1011': t < 3, '1012': t > 3, '1013': t < 4, '101902': h >= a, '101903': h != a, '101904': h <= a}[k]


def degerlendir(k, S):
    r = [tuttu(a['k'], S[a['mac']]) if a['mac'] in S else None for a in k['ayak']]; h = k['hesap']; kaybeden = sum(x is False for x in r)
    if len(r) - kaybeden < k['k']: return dict(ayak=r, durum='kaybetti', odeme=0, net=-h['tutar'])
    if None in r: return dict(ayak=r, durum='acik', odeme=None, net=None)
    od = [1 if x == 'iptal' else a['o'] for x, a in zip(r, k['ayak']) if x]; d = round(h['misli']*sum(prod(c) for c in combinations(od, k['k'])), 2)
    return dict(ayak=r, durum='kazandi' if d > h['tutar'] else 'kismi', odeme=d, net=round(d - h['tutar'], 2))


def sonuc(K, S, an, butce, getir=None, sorun=None, sorulan=None, suren=()):
    """Yedek skor kaynagi (OddsPapi); asil kaynak skor.py (ESPN, ucretsiz). Biten kupon maclarinin 90 dakika skoru (iki devrenin toplami; uzatma sayilmaz). Istek basina 1 kota.
    Yalniz sonucu hala acik kuponlarin maclari sorulur; yatmis kupona hak harcanmaz. Once isabet turleri (tek, ikili, uclu, kombo), sonra eski gun; ayni gunde once ihtimali dusuk secim: kupon erken kapanir.
    Skoru okunamayan ya da celiskili mac tahminle kapatilmaz: bekler, sorun listesine yazilir, digerleri devam eder.
    sorulan: bugun yaniti alinmis maclar; ayni gun ikinci kez sorulmaz (yenileri listeye eklenir). suren: ESPN'e gore henuz bitmemis maclar, sorulmaz."""
    sorun = [] if sorun is None else sorun; sorulan = [] if sorulan is None else sorulan; ag = 0
    getir = getir or (lambda i: al('scores', taze=True, fixtureId=i)); say = 0; bekleyen = 0
    acik = [k for k in K if degerlendir(k, S)['durum'] == 'acik']; sira = {}
    for k in acik:
        for a in k['ayak']:
            if a['mac'] not in S: y = (k.get('tur') not in ISABET, a['t'][:10], a['p'], a['t']); sira[a['mac']] = min(sira.get(a['mac'], y), y)
    for i, (*_, t) in sorted(sira.items(), key=lambda x: (x[1], x[0])):
        if an < zaman(t) + timedelta(hours=3) or not any(i == a['mac'] for k in acik for a in k['ayak'] if degerlendir(k, S)['durum'] == 'acik'): continue
        if say >= butce or i in sorulan or i in suren: bekleyen += 1; continue
        say += 1
        try:
            y = getir(i); sorulan.append(i); p = ((y or {}).get('scores') or {}).get('periods') or {}
            if 'p1' in p and 'p2' in p:
                s = [int(p['p1'][f'participant{x}Score'] + p['p2'][f'participant{x}Score']) for x in '12']; f = p.get('fulltime')
                if f and s != [f['participant1Score'], f['participant2Score']]: raise ValueError('devre toplamı ile maç sonu skoru uyuşmuyor')
                S[i] = s + [int(p['p1'][f'participant{x}Score']) for x in '12']
            elif an > zaman(t) + timedelta(days=3): S[i] = 'iptal'; sorun.append((i, 'skoru 3 gündür gelmedi, iptal sayıldı'))
            else: bekleyen += 1
        except BOZUK: bekleyen += 1; sorun.append((i, 'skoru okunamadı ya da çelişkili, bekletiliyor'))
        except RuntimeError:                                             # istek hatasi: bir kez gecilir, tekrarlarsa sorun genel demektir
            ag += 1; bekleyen += 1; sorun.append((i, 'skoru sorulamadı, sonra yeniden denenecek'))
            if ag > 1: raise
    return say, bekleyen


# ---------- 5) Son kontrol ajani
def butce(kalan, an):
    """Kalan istek hakkini ay sonuna yayar: (bugun sorulabilecek skor sayisi, son kontrole izin var mi). Gunde ORAN_ISTEK oranlara ayrilir."""
    g = calendar.monthrange(an.year, an.month)[1] - an.day + 1; bos = kalan - ORAN_ISTEK*g - min(YEDEK, 2*(g - 1))      # yedek son gunlerde azalir, son gun kullanilir
    return max(0, min(12, bos, ceil(1.5*bos/g))), bos >= g      # skorlar oranlarin payini yiyemez


def son_izni(kalan, an):
    """Son kontrol Pinnacle'a sorabilir mi? Yalniz bilgi verir; bu yuzden oranlarin ve yeniden denemelerin payina dokunamaz. Pay ayin son gunlerinde azalir."""
    g = calendar.monthrange(an.year, an.month)[1] - an.day + 1; return kalan - ORAN_ISTEK*g - min(YEDEK, 2*(g - 1)) >= g + min(SON_PAY, 3*g)


def son_isle(son, K, S, A, an):
    """Acik kuponlardaki baslamamis secimlerin guncel ihtimalini yazar. Verilmis kupona dokunmaz."""
    P = {(m['id'], s['k']): s['p'] for m in A for s in m['sec']}; n = zayif = 0
    for a in {(a['mac'], a['k']): a for k in K if an - datetime.fromisoformat(k['verildi']) > timedelta(hours=1) for a in k['ayak'] if a['mac'] not in S and zaman(a['t']) > an}.values():
        if (a['mac'], a['k']) in P:
            p = P[a['mac'], a['k']]; son[f"{a['mac']}:{a['k']}"] = dict(p=p, an=an.isoformat(timespec='seconds')); n += 1; zayif += p - a['p'] < HAREKET_SINIRI
    return n, zayif


def son_kontrol(son, K, S, an, izin, getir=None):
    """Onumuzdeki 5 saatte baslayacak kupon maclarinin Pinnacle oranina yeniden bakar: lig grubu basina 1 istek."""
    getir = getir or (lambda g: al('odds-by-tournaments', taze=True, tournamentIds=g, bookmaker='pinnacle')); L = {a['lig'] for k in K for a in k['ayak'] if a['mac'] not in S and an < zaman(a['t']) < an + timedelta(hours=5)}
    G = [g for g in GRUP if L & set(map(int, g.split(',')))]
    if not G: return 0, 0, 'yakında başlayacak kupon maçı yok'
    if not izin: return 0, 0, 'istek hakkını korumak için atlandı'
    A = []
    for g in G:
        for m in getir(g) or []:
            sec = []
            try: b = ((m.get('bookmakerOdds') or {}).get('pinnacle') or {}); i = m['fixtureId']; O = {pz: fiyat(b, pz, S_) for pz, S_ in PAZAR.items()}
            except BOZUK: continue
            if b.get('suspended') or b.get('bookmakerIsActive') is False: continue
            for pz, S_ in PAZAR.items():
                o = O[pz]
                if set(o) == set(S_) and 1 < sum(1/x for x in o.values()) < 1.15:
                    P = kuvvet(np.array([[o[k] for k in S_]], float))[0]; sec += [dict(k=k, p=round(float(q), 4)) for k, q in zip(S_, P)]
                    if pz == '101': sec += [dict(k=k, p=round(float(P[a] + P[b]), 4)) for k, (_, a, b) in CS.items()]
            A.append(dict(id=i, sec=sec))
    n, z = son_isle(son, K, S, A, an); return n, z, f'{n} seçim kontrol edildi, {z} zayıfladı'


# ---------- 6) Karne
def karne(K, S):
    """Tur basina sanal sonuc. Mac sayisi bugunku kuraldan farkli olan eski kuponlar mac sayisina gore ayri satirda durur: guvenli-2-eski."""
    E = {k['id']: degerlendir(k, S) for k in K}; T = {}; ayak = {}
    for k in K:
        e = E[k['id']]; x = T.setdefault(k['tur'] + f"-{len(k['ayak'])}-eski"*(len(k['ayak']) != TUR[k['tur']]['n']), dict(verilen=0, biten=0, kazanan=0, tutar=0, net=0, bek=0, bekk=0))
        x['verilen'] += 1
        if e['durum'] != 'acik': x['biten'] += 1; x['kazanan'] += e['durum'] == 'kazandi'; x['tutar'] += k['hesap']['tutar']; x['net'] = round(x['net'] + e['net'], 2); x['bek'] = round(x['bek'] + k['hesap']['bek']*k['hesap']['tutar'], 2); x['bekk'] = round(x['bekk'] + k['hesap']['p_kar'], 4)
        if k['tur'] != 'kiyas':
            for a, r in zip(k['ayak'], e['ayak']):
                if r in (True, False): ayak.setdefault((a['mac'], a['k']), (a['p'], r, a['lig']))   # ayni secim bir kez sayilir
    kal = []
    for lo, hi in ((0, .5), (.5, .62), (.62, .7), (.7, .8), (.8, 1.01)):
        z = [v for v in ayak.values() if lo <= v[0] < hi]
        if z: kal.append(dict(ad=f'%{lo*100:.0f}–{min(hi, 1)*100:.0f}', n=len(z), bek=round(float(np.mean([v[0] for v in z])), 4), ger=round(float(np.mean([v[1] for v in z])), 4)))
    return E, dict(tur=T, kal=kal, mac=len({a for a, _ in ayak}), hedef=HEDEF_MAC)


# ---------- 7) Muhafiz
def muhafiz(dr, v, K, S, kt, an, bekleyen, kapi):
    """Tum ajanlari denetler. kirmizi: yayin durur; sari: bilgin olsun."""
    u = [dict(d='kirmizi', m=f'Kupon verilmedi: {x}') for x in kapi]
    for a, x in dr.items():
        if not x['ok']: u.append(dict(d='sari' if a in BILGI else 'kirmizi', m=f'{a} ajanı hata verdi: {x["mesaj"]}'))
    yas = (an - datetime.fromisoformat(v['alindi'])).total_seconds()/3600 if v else 1e9
    if yas > TAZE_SAAT: u.append(dict(d='kirmizi', m='Oran verisi eski'))
    if not kilit_tamam(K): u.append(dict(d='kirmizi', m='Verilmiş bir kupon sonradan değişmiş, karne güvenilir değil'))
    if kt and kt[1] - kt[0] < 30: u.append(dict(d='sari', m=f'Aylık istek hakkı azaldı: {kt[1] - kt[0]} kaldı'))
    if bekleyen: u.append(dict(d='sari', m=f'{bekleyen} maçın sonucu bekleniyor'))
    say = {}
    for k in K:
        if k['tur'] != 'kiyas' and degerlendir(k, S)['durum'] == 'acik':
            for a in k['ayak']: say.setdefault(a['mac'], [f"{a['ev']} - {a['dep']}", 0])[1] += a['mac'] not in S
    for ad, n in say.values():
        if n >= 4: u.append(dict(d='sari', m=f'Beraber batma riski: {ad} maçı {n} açık kuponda var'))
    return u


def dene(dr, ad, f):
    """Ajani calistirir; hata verirse bir kez daha dener, yine olmazsa kaydeder ve digerlerini durdurmaz."""
    t = time.time()
    for i in (1, 2):
        try: x, mesaj = f(); dr[ad] = dict(ok=True, mesaj=mesaj, an=datetime.now(UTC).isoformat(timespec='seconds'), sn=round(time.time() - t, 1), deneme=i); return x
        except Exception as e: h = f'{type(e).__name__}: {str(e)[:160]}'; time.sleep(1.5*(i == 1))
    dr[ad] = dict(ok=False, mesaj=h, an=datetime.now(UTC).isoformat(timespec='seconds'), sn=round(time.time() - t, 1), deneme=2)


def main(onbellek=False, son=False):
    an = datetime.now(UTC); dr = {}
    e = oku('anlik.json', None); bugun = bool(e) and gun(e['alindi']) == gun(an.isoformat())
    if son and not bugun: son = False      # sabahki calisma atlanmis ya da veri alamamis: tam calisma yapilir
    K, S, H = oku('kuponlar.json', []), oku('sonuclar.json', {}), oku('hareket.json', {}); kt = dene(dr, 'Kota', lambda: ((k := kota()), f'{k[0]}/{k[1]} istek kullanıldı'))
    yeniden = bool(son and kt and not e['maclar'] and an - datetime.fromisoformat(e['alindi']) >= BOS_ARA and butce(kt[1] - kt[0], an)[1])      # gece bos gelen liste gun icinde dolabilir; ay sonuna yetecek hak yoksa istenmez
    if yeniden: son = False
    sorulan = list(e.get('sorulan', [])) if son or yeniden else []; n0 = len(sorulan)      # bugun skoru sorulan maclar: gunluk skor siniri butun calismalarin toplamina uygulanir
    kalan = kt[1] - kt[0] if kt else 0; bekleyen = 0; skor_b = butce(kalan + n0, an)[0] if kt else 0; son_izin = son_izni(kalan, an); Sn = oku('son.json', {})

    sorun = []; acikti = {k['id'] for k in K if degerlendir(k, S)['durum'] == 'acik'}      # bu calismada sonuclanan kuponlar telefona bildirilir

    alinan = {}; red = []                                                # bu calismada ESPN'den alinan aylar: ayni istek ikinci kez atilmaz; kaynak reddederse bir daha sorulmaz

    def espn(slug, ay):
        if red: raise red[0]
        if (slug, ay) not in alinan:
            try: alinan[slug, ay] = skor.al(slug, ay)
            except OSError as e:
                if getattr(e, 'code', None) not in (400, 404): red.append(e)
                raise
        return alinan[slug, ay]
    acik_skor = [0, None]                                                # ESPN'den yazilan skor sayisi, ESPN sorunu

    def f_sonuc():
        sorun.clear(); e, suren, acik_skor[1] = skor.isle(K, S, an, espn, IY=IY); acik_skor[0] += e; yaz(D/'sonuclar.json', S)      # yedek kaynak hata verse de yazilanlar kalir
        n, b = sonuc(K, S, an, max(0, skor_b - len(sorulan)), sorun=sorun, sorulan=sorulan, suren=suren); return b, f"{acik_skor[0]} skor ESPN'den, {n} istek yedek kaynağa, {b} bekliyor"
    bekleyen = dene(dr, 'Sonuç', f_sonuc) or 0; yaz(D/'sonuclar.json', S)

    def f_veri():
        if son: v = oku('anlik.json', None); return v, f"{len(v['maclar'])} maç, sabahki oranlar"
        if not onbellek and (k := kota())[1] - k[0] < ORAN_ISTEK: raise RuntimeError('aylık istek hakkı bitmek üzere')
        v = veri(onbellek); return v, f"{len(v['maclar'])} yaklaşan maç"
    v = dene(dr, 'Veri', f_veri)
    if v:
        if not son or len(sorulan) > n0: yaz(D/'anlik.json', {**v, 'sorulan': sorulan})
    else: v = oku('anlik.json', None)
    A = dene(dr, 'Analiz', lambda: ((a := analiz(v, H)), f"{sum(len(m['sec']) for m in a)} seçenek incelendi")) if v else None
    mac_yok = A is not None and not v['maclar'] and v.get('atlanan', 0) < 2; kapi = [] if A is None or mac_yok else saglam(v, A)      # lig arasi ariza degildir
    if A is not None and not dr['Veri']['ok']: kapi.append('yeni oran alınamadı')
    if not kilit_tamam(K): kapi.append('kupon kayıtları bozulmuş')
    bos = {}
    if son: dr['Kupon'] = dict(ok=True, mesaj='Son kontrolde yeni kupon verilmez', an=an.isoformat(timespec='seconds'), sn=0, deneme=1)
    elif A is not None and not kapi:
        esik = (an - timedelta(days=12)).isoformat(); H = {x: y for x, y in H.items() if y['an'] > esik}; yaz(D/'hareket.json', H); acik = {k['id'] for k in K if degerlendir(k, S)['durum'] == 'acik'}; yedek = list(K)

        def f_kupon():
            K[:] = yedek; y, b = kupon(A, K, acik, v['alindi'], an); return (y, b), f'{len(y)} yeni kupon'
        x = dene(dr, 'Kupon', f_kupon)
        if x: bos = x[1]; yaz(D/'kuponlar.json', K)
        else: K[:] = yedek
    else: dr['Kupon'] = dict(ok=not kapi, mesaj='Muhafız yayını durdurdu' if kapi else 'Veri yok', an=an.isoformat(timespec='seconds'), sn=0, deneme=1)

    def f_son():
        if son: return None, son_kontrol(Sn, K, S, an, son_izin)[2]
        n, z = son_isle(Sn, K, S, A or [], datetime.fromisoformat(v['alindi']) if v else an); return None, f'{n} seçime bakıldı, {z} zayıfladı'
    dene(dr, 'Son kontrol', f_son); aktif = {f"{a['mac']}:{a['k']}" for k in K[-250:] for a in k['ayak']}; Sn = {x: y for x, y in Sn.items() if x in aktif}; yaz(D/'son.json', Sn)
    Lg = [{}, {}, {}]; TS = oku('tumskor.json', dict(bekle={}, skor={}))      # TS: orani gorulen butun maclar; kullanicinin kendi kuponu da sonuclansin

    def f_lig():
        TS['bekle'].update({m['id']: {x: m[x] for x in ('lig', 't', 'ev', 'dep')} for m in A or [] if m['id'] not in TS['skor']})
        y = {}; skor.isle([dict(ayak=[dict(mac=i, **m) for i, m in TS['bekle'].items()])], y, an, espn)
        TS['skor'].update({i: [*x, TS['bekle'].pop(i)['t'][:10]] for i, x in y.items()})      # [ev, dep, (ilk yari ev, dep,) gun]
        TS['bekle'] = {i: m for i, m in TS['bekle'].items() if zaman(m['t']) > an - skor.GERI}; TS['skor'] = {i: x for i, x in TS['skor'].items() if x[-1] > (an - timedelta(days=45)).date().isoformat()}; yaz(D/'tumskor.json', TS)
        ars = lig.devir(oku('arsiv.json', None) or lig.bos(lig.sezon(an)), an); n, eksik, h = lig.topla(ars, an, espn, alinan); yaz(D/'arsiv.json', ars)
        Lg[:] = lig.ozet(ars, A or [])
        acik_skor[1] = acik_skor[1] or h
        return None, f"{len(ars['mac'])} lig maçı, {n} istek" + (f', {eksik} ay sonraki çalışmaya kaldı' if eksik else '')
    dene(dr, 'Lig', f_lig); Hb, Kd, KP = {}, {}, oku('kapanis.json', {})

    def f_haber():
        ad = {x['i']: x['ad'] for L in Lg[0].values() for x in L}; isim = lambda m, i: ad.get((Lg[2].get(m['id']) or [None, None])[i]) or m[('ev', 'dep')[i]]
        H_, h = gozcu.tara(an); C = gozcu.isle(oku('haber.json', {}), H_, {m['id']: (isim(m, 0), isim(m, 1), zaman(m['t'])) for m in A or []}, an, ad.values())
        yaz(D/'haber.json', C); Hb.update(C); kotu = [x for x, y in h.items() if y]
        if len(kotu) == len(h): raise RuntimeError('hiçbir haber kaynağı açılmadı')
        return None, f"{len(H_)} haber okundu, {sum(any(x['ko'] != 'genel' for x in L) for L in C.values())} maçta uyarı var" + (f", açılmayan: {', '.join(kotu)}" if kotu else '')
    dene(dr, 'Haber', f_haber)

    def f_kadro():
        ars = oku('arsiv.json', None)
        if not ars: raise RuntimeError('lig arşivi henüz yok')
        kd = {**kadro.bos(), **oku('kadro.json', {})}; kupon_mac = {a['mac'] for k in K for a in k['ayak']}
        SA = sorted(A or [], key=lambda m: (m['id'] not in kupon_mac, m['t'])); kadro.kimlik(kd, SA, an, espn); ilk = kadro.ilk11(kd, SA, an, espn_kadro)
        n, kalan, h = kadro.topla(kd, ars, [(zaman(m['t']), Lg[2].get(m['id']) or []) for m in SA], an, espn_kadro)
        kd = kadro.eskit(kd, ars, an); yaz(D/'kadro.json', kd); Kd.update(kadro.ozet(kd, ars, A or [], Lg[2])); [Kd.setdefault(i, {}).update(o=x) for i, x in ilk.items()]; acik_skor[1] = acik_skor[1] or h
        return None, f"{sum('ev' in x or 'dep' in x for x in Kd.values())} maçın kadro bilgisi hazır, {len(ilk)} maçın ilk 11'i açıklandı, {n} istek" + (f', {kalan} kadro sonraki çalışmaya kaldı' if kalan else '')

    def espn_kadro(lig_, i):
        if red: raise red[0]
        return kadro.al(lig_, i)
    dene(dr, 'Kadro', f_kadro)

    def f_kapanis():
        n, kalan, h = kapanis.topla(KP, K, an, lambda i: al('historical-odds', taze=True, isle=lambda v: dict(bookmakers=dict(pinnacle=dict(markets={x: y for x, y in ((((v or {}).get('bookmakers') or {}).get('pinnacle') or {}).get('markets') or {}).items() if x in PAZAR}))), fixtureId=i, bookmakers='pinnacle'), PAZAR, CS)
        aktif = {a['mac'] for k in K for a in k['ayak']}; [KP.pop(i) for i in [*KP] if i not in aktif]; yaz(D/'kapanis.json', KP)
        if h: raise RuntimeError(h)
        return None, f"{sum('n' not in x for x in KP.values())} maçın kapanışı var, {n} yeni" + (f', {kalan} sonraya kaldı' if kalan else '')
    dene(dr, 'Kapanış', f_kapanis); To = {}

    def f_toto():
        T = oku('toto.json', {}); al_an = v and v['alindi']; pin = [{**m, 'p': kuvvet(np.array([m['o']], float))[0]} for m in (v or {}).get('pin', []) if an < zaman(m['t'])] if al_an and an - datetime.fromisoformat(al_an) < timedelta(hours=TAZE_SAAT) else []
        h = toto.guncelle(T, pin, oku('arsiv.json', None), Hb, al_an, an, {m['id'] for m in A or []}); yaz(D/'toto.json', T); To.update(toto.ozet(T, an, h))
        if h: raise RuntimeError(h)
        return None, f"{len(To['acik'])} açık liste, {sum(r['kesin'] for r in To['acik'])} kesin kupon" if To['acik'] else 'açık liste yok'
    dene(dr, 'Toto', f_toto)
    E, Kr = dene(dr, 'Karne', lambda: ((x := karne(K, S)), f"{x[1]['mac']} sonuçlanan maç")) or ({}, dict(tur={}, kal=[], mac=0, hedef=HEDEF_MAC))
    Kr['kap'] = kapanis.ozet(K, KP, TUR); Kr['karar'] = kapanis.karar(Kr['tur'], TUR); Dg = {}

    def f_ders():
        if len(E) < len(K): raise RuntimeError('karne hazır değil')
        Dg.update(ders.degerlendir(K, E, S, KP, TUR, LIG, Kr['karar'], an, tuttu)); return None, f"{len(Dg['k'])} kupon yorumlandı, {len(Dg['karar']['l'])} öneri var"
    dene(dr, 'Değerlendirme', f_ders)
    kt = dene(dr, 'Kota', lambda: ((k := kota()), f'{k[0]}/{k[1]} istek kullanıldı')) or kt; u = muhafiz(dr, v, K, S, kt, datetime.now(UTC), bekleyen, kapi)
    adi = {a['mac']: f"{a['ev']} - {a['dep']}" for k in K for a in k['ayak']}; u += [dict(d='sari', m=f'{adi[i]} maçının {x}') for i, x in sorun]
    if acik_skor[1]: u.append(dict(d='sari', m=acik_skor[1]))
    if v and v.get('atlanan'): u.append(dict(d='sari', m=f"{v['atlanan']} maçın kaydı okunamadı, atlandı"))
    u += [dict(d='sari', m=f"Karar günü: {TUR[t]['ad']} {x['n']} sonuçta zararda. Sürdürüp sürdürmemek senin kararın") for t, x in Kr['karar'].items() if x['durum'] == 'zarar']
    if (Y := sorted((R/'yedek').glob('kayit-*.enc'))) and Y[-1].name[6:16] < gun((an - timedelta(days=2)).isoformat()): u.append(dict(d='sari', m=f'Günlük yedek alınamıyor, son yedek {Y[-1].name[14:16]}.{Y[-1].name[11:13]}'))
    if mac_yok: u.append(dict(d='sari', m='iddaa yaklaşan maç göstermiyor; lig arası olabilir'))
    yaz(R/'panel/veri.js', 'window.VERI=' + json.dumps(dict(uretildi=datetime.now(UTC).isoformat(timespec='seconds'), calisma='son' if son else 'tam', alindi=v and v['alindi'], tazeSaat=TAZE_SAAT, lig=LIG, tur={t: {**{x: T[x] for x in ('ad', 'n', 'k', 'risk', 'gun')}, 'kapali': T.get('kapali', False)} for t, T in TUR.items()},
        maclar=[{**m, 'tk': Lg[2].get(m['id'])} for m in A or []], lg=Lg[0], sm=Lg[1], hb=Hb, kd=Kd, toto=To, tskor={i: x[:-1] for i, x in TS['skor'].items()}, kupon=[{**k, 'sonuc': E.get(k['id'])} for k in K[-250:]], skor={a['mac']: S[a['mac']] for k in K[-250:] for a in k['ayak'] if a['mac'] in S}, biten=[i for i, x in E.items() if i in acikti and x['durum'] != 'acik'], bos=bos, son=Sn, karne=Kr, dg=Dg, ajan=dr, uyari=u, kota=kt), ensure_ascii=False).replace('</', '<\\/') + ';')
    for a, x in dr.items(): print(f"{a:<8} {'TAMAM' if x['ok'] else 'HATA '} {x['mesaj']} ({x['sn']} sn)")
    for x in u: print('MUHAFIZ', x['d'], x['m'])
    return 1 if any(x['d'] == 'kirmizi' for x in u) else 0


if __name__ == '__main__': sys.exit(main('--onbellek' in sys.argv, '--son' in sys.argv))
