"""Toto ajani: Spor Toto'nun 15 maclik haftalik listesine uc boy kupon onerir. Kupon oynamaz, hesaba girmez; iddaa kuponlarina karismaz.
Liste, sonuc ve ikramiye: Spor Toto'nun herkese acik sayfasinin kullandigi adres (giris ve anahtar istemez). Kalabalik yuzdeleri: sportotokazan.com ana sayfasi (acik, robots.txt izinli), calisma basina en cok 1 okuma.
Ihtimal sirasi: Pinnacle > takim gucu ile kalabaligin ortalamasi > biri yoksa digeri > bilgi yok. Kupon hesabi Gol Pusulasi'ndan (kaba kuvvetle denetlenmis).
Her boy PARCA kucuk kupona bolunur: ayni kolon sayisiyla birbirinin kacirdigini tamamlarlar, amac en az birinin 12+ bilmesi (1 Ocak 2027, src/arastirma-1ocak/toto_parca.py).
Olcum (31 Aralik 2026): takim gucu 1.031 macta hata 0,974 (sabit oran 1,068). Kalabalikla ortak 72 macta aralarinda guvenilir fark yok."""
import http.client, json, math, re, time, urllib.request
from datetime import datetime, timedelta, timezone
from html import unescape
from itertools import combinations
from pathlib import Path
import numpy as np
import lig, skor

API = 'https://webapi.sportoto.gov.tr/api/'; KALABALIK = 'https://sportotokazan.com/'; IST = timezone(timedelta(hours=3))
KOLON_TL, VERGI_ALT = 10, 66935      # kolon ucreti ve vergisiz ikramiye siniri: acik kaynaktan, resmi tablodan dogrulanmadi
BOY = {'kucuk': ('Küçük', 32), 'orta': ('Orta', 144), 'buyuk': ('Büyük', 576)}      # en cok kolon sayisi
PARCA = 4          # her boy kac kucuk kupona bolunur
KESIN = 30         # kupon, kapanisa en cok bu kadar saat kala kesinlesir; o ana kadar taslaktir
BOS_SINIR = 3      # hakkinda hic bilgimiz olmayan mac bundan coksa o hafta kupon verilmez
FARK_SINIR = 15    # kalabalik ile Pinnacle arasi ortalama fark (puan) bundan buyukse kaynak bozuk sayilir
SAKLA = 20         # kac hafta kayitta kalir
TABAN = (.44, .26, .30)      # bilgi olmayan macta genel ortalama: ev, beraberlik, deplasman
ISARET = ('1', '0', '2')     # Spor Toto'da beraberlik 0 yazilir
GECMIS = Path(__file__).with_name('toto_gecmis.json')      # gecmis denemesinin ozeti (Gol Pusulasi'nin tahminleriyle, ayni kupon hesabi)
AD = {"M'gladbach": 'Borussia Mönchengladbach', 'Amed Sportif Faaliyetler': 'Amed SFK', 'Olympique Lyon': 'Lyon', 'Marsilya': 'Marseille', 'Rennes': 'Stade Rennais', 'FC Köln': 'FC Cologne', 'Sporting Lizbon': 'Sporting CP', 'Bayern Münih': 'Bayern Munich', 'Rams Başakşehir': 'Istanbul Basaksehir'}
HATA = (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, IndexError, AttributeError)      # ag ya da beklenmeyen yanit


# ---------- kaynak
def ham(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as h: return h.read(3_000_000).decode('utf-8', 'replace')


def al(yol, ac): return json.loads(ac(API + yol)).get('object')
def sezon(an): y = lig.sezon(an); return f'{y}%2F{y + 1}'
def ist(s): return datetime.fromisoformat(s).replace(tzinfo=IST)


def mac_oku(L):
    """Resmi listedeki sira korunur. s: 0 ev, 1 beraberlik, 2 deplasman; mac bitmediyse None. noter: ertelenen macin sonucu kurayla belirlendi."""
    C = []
    for x in L or []:
        q = x['match']; C.append(dict(e=str(q['homeTeam']['name'])[:60], d=str(q['awayTeam']['name'])[:60], t=ist(q['date']).isoformat(), s={1: 0, 0: 1, 2: 2}.get(q.get('fullTimeWin')), noter=bool(q.get('noterWin'))))
    return C


def odul_oku(o):
    """{15: [kazanan kolon, kolon basina TL]}"""
    if not o or o.get('twelveWinPrize') is None: return None
    return {str(n): [int(o.get(a + 'WinCount') or 0), float(o.get(a + 'WinPrize') or 0)] for n, a in ((15, 'fifteen'), (14, 'fourteen'), (13, 'thirteen'), (12, 'twelve'))}


def kalabalik_oku(h):
    """Ana sayfa -> [(ev, dep, [1, X, 2 payi])]. Bicim taninmazsa hata verir."""
    C = []; duz = lambda s: unescape(re.sub(r'<[^>]+>', '', s)).strip()
    for b in h.split('<div class="match ')[1:16]:
        a = re.search(r'class="names"><span>(.*?)</span><span class="vs">.*?</span><span>(.*?)</span>', b, re.S); y = re.findall(r'class="pick s([1X2])[^>]*>.*?class="p">(\d+)%', b, re.S)[:3]
        if not a or [k for k, _ in y] != ['1', 'X', '2'] or not 94 <= sum(int(v) for _, v in y) <= 106: raise ValueError('oynanma yuzdesi okunamadi')
        q = np.maximum([int(v) for _, v in y], .5); C.append((duz(a[1]), duz(a[2]), q/q.sum()))
    if len(C) != 15: raise ValueError(f'{len(C)} mac')
    return C


# ---------- eslestirme
def benzer(a, adlar): return max(skor.benzer(x, adlar) for x in {a, AD.get(a, a)})


def esle(x, Y, saat=48):
    """x: listedeki mac. Y: [(zaman ya da None, ev adlari, dep adlari, deger)]. Iki takim adi da benzemeli; belirsizse None."""
    t = datetime.fromisoformat(x['t']); s = sorted(((min(benzer(x['e'], e), benzer(x['d'], d)), i) for i, (z, e, d, _) in enumerate(Y) if z is None or abs(z - t) <= timedelta(hours=saat)), reverse=True)
    return Y[s[0][1]][3] if s and s[0][0] >= skor.ESIK and (len(s) == 1 or s[0][0] - s[1][0] >= .1) else None


def kalabalik_esle(L, K):
    """Sayfadaki yuzdeler -> listedeki sira. En az 12 mac taninmazsa sayfa baska haftanindir, kullanilmaz."""
    Y = [(None, [e], [d], q) for e, d, q in K or []]; C = {j: q for j, x in enumerate(L) if (q := esle(x, Y)) is not None} if Y else {}
    return C if len(C) >= 12 else {}


# ---------- takim gucunden ihtimal
def uclu(a, b, r=-.06, n=11):
    """Gol beklentilerinden 1-X-2 ihtimali (az gollu skorlar duzeltilmis Poisson)."""
    x, y = (np.array([math.exp(-v)*v**k/math.factorial(k) for k in range(n)]) for v in (a, b)); M = np.outer(x, y); M[0, 0] *= 1 - a*b*r; M[0, 1] *= 1 + a*r; M[1, 0] *= 1 + b*r; M[1, 1] *= 1 - r; M /= M.sum()
    return np.array([np.tril(M, -1).sum(), np.trace(M), np.triu(M, 1).sum()])


def lig_bul(x, ars):
    """Iki takim da ayni ligdeyse (slug, ev no, dep no)."""
    A = []
    for slug in {m[0] for m in ars['mac'].values()}:
        if slug.startswith('uefa'): continue
        T = [dict(i=t) for t in {t for m in ars['mac'].values() if m[0] == slug for t in m[2:4]}]; bul = lambda ad: lig.takim_bul(ad, slug, ars, T) or lig.takim_bul(AD.get(ad, ad), slug, ars, T)
        e, d = bul(x['e']), bul(x['d'])
        if e and d and e != d: A.append((min(benzer(a, ars['ad'][i].split('|')) for a, i in ((x['e'], e), (x['d'], d))), (slug, e, d)))
    A.sort(reverse=True); return A[0][1] if A and (len(A) == 1 or A[0][0] - A[1][0] >= .1) else None


def guc_ihtimal(x, ars, onb):
    """Bu sezonun maclarindan kurulan takim gucuyle 1-X-2 ihtimali. onb: ayni calismada lig basina bir kez hesaplanir."""
    k = lig_bul(x, ars) if ars else None
    if not k: return None
    slug, e, d = k
    if slug not in onb:
        M = lig.maclar(ars, slug); tid = sorted({t for m in M for t in m[2:4]}); onb[slug] = (tid, lig.guc(M, tid, lig.baslangic(ars).get(slug, {})), {t: sum(t in m[2:4] for m in M) for t in tid}) if len(M) >= 20 else None
    if not onb[slug] or min(onb[slug][2][e], onb[slug][2][d]) < 3: return None
    tid, (A, Y, ort, evp, _), _n = onb[slug]; i, j = tid.index(e), tid.index(d); return uclu(math.exp(ort + evp/2 + A[i] + Y[j]), math.exp(ort - evp/2 + A[j] + Y[i]))


# ---------- kupon hesabi (Gol Pusulasi'ndan)
def dagilim(c):
    """c: her macin isaretlerimizin icinde kalma ihtimali -> [0..15] tutma dagilimi."""
    d = np.zeros(len(c) + 1); d[0] = 1.
    for x in c: d[1:] = d[1:]*(1 - x) + d[:-1]*x; d[0] *= 1 - x
    return d


def sec(P, en, tekyok=()):
    """Kolon siniri icinde 15'te 15 ihtimalini en yuksek yapan isaretler (kesin cozum). P: (15, 3). tekyok: {sira: tek basina yazilamayan sonuc kumesi}."""
    tekyok = dict(tekyok); DP = {(0, 0): (0., ())}
    for j, p in enumerate(np.asarray(P, float)):
        s = list(np.argsort(-p, kind='stable')); tek = [k for k in s if k not in tekyok.get(j, ())]; A = [((0, 0), (tek[0],))] if tek else []; A += [((1, 0), tuple(sorted(s[:2]))), ((0, 1), (0, 1, 2))]; Y = {}
        for (a, b), (v, L) in DP.items():
            for (x, y), k in A:
                c = (a + x, b + y)
                if 2**c[0]*3**c[1] > en: continue
                w = v + math.log(max(1e-12, p[list(k)].sum()))
                if c not in Y or w > Y[c][0] + 1e-12: Y[c] = (w, L + (k,))
        DP = Y
    return [tuple(int(i) for i in k) for k in max(DP.values(), key=lambda x: x[0])[1]] if DP else None


def olc(P, L):
    d = dagilim([float(np.asarray(P)[j][list(k)].sum()) for j, k in enumerate(L)]); return dict(kolon=math.prod(len(k) for k in L), p15=float(d[15]), p14=float(d[14:].sum()), p13=float(d[13:].sum()), p12=float(d[12:].sum()), ort=float((d*np.arange(16)).sum()))


ALT = ((0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)); _N = np.array([len(a) for a in ALT]); _IC = np.array([[i in a for i in range(3)] for a in ALT], np.float32)      # bir macin 7 isaret secenegi


def orne(P, n, tohum):
    """n hayali hafta: her macin sonucu kendi ihtimaliyle cekilir. Tohum sabit: ayni ihtimal hep ayni kuponu verir."""
    return (np.random.default_rng(tohum).random((n, 15))[:, :, None] > np.asarray(P, float).cumsum(1)[None, :, :2]).sum(2)


def _kutu(C, en, bas, yasak, K):
    """C: (15 mac, 7 isaret, hayali hafta) tuttu mu. K ve ustunu en cok haftada bilen kupon; her adimda iki macin isareti birlikte degisir, iyilesme bitince durur."""
    b = list(bas)
    for _ in range(40):
        say = sum(C[j, b[j]] for j in range(15)); en_iyi = int((say >= K).sum()); adim = None; top = int(np.prod(_N[b]))
        for x in range(15):
            for y in range(x + 1, 15):
                izin = (_N[:, None]*_N[None]*(top//(_N[b[x]]*_N[b[y]])) <= en) & ~yasak[x][:, None] & ~yasak[y][None]; t = say - C[x, b[x]] - C[y, b[y]]; m1, m2 = np.flatnonzero(t == K - 1), np.flatnonzero(t == K - 2)
                A, B = C[x][:, m1], C[y][:, m1]; v = np.where(izin, (t >= K).sum() + A.sum(1)[:, None] + B.sum(1)[None] - A @ B.T + C[x][:, m2] @ C[y][:, m2].T, -1); i = int(v.argmax())
                if round(float(v.flat[i])) > en_iyi: en_iyi = round(float(v.flat[i])); adim = (x, y, *divmod(i, 7))
        if not adim: return b
        x, y, i, j = adim; b[x], b[y] = i, j


def parcala(P, en, tekyok=(), adet=PARCA, K=12, n=5000):
    """en kolonu 'adet' kucuk kupona boler. Her yeni kupon, oncekilerin K bilemedigi hayali haftalara gore secilir."""
    tekyok = dict(tekyok); C = _IC[:, orne(P, n, 0).T].transpose(1, 0, 2); yasak = np.array([[len(a) == 1 and a[0] in tekyok.get(j, ()) for a in ALT] for j in range(15)]); ilk = sec(P, en//adet, tekyok)
    if not ilk: return None
    bas = [ALT.index(tuple(k)) for k in ilk]; L = []
    for _ in range(adet): b = _kutu(C, en//adet, bas, yasak, K); L.append(b); C = C[:, :, sum(C[j, b[j]] for j in range(15)) < K]
    return [[ALT[x] for x in b] for b in L]


def olc_hepsi(P, L):
    """Kuponlarin EN IYISI icin 12+..15 ihtimali. 15 kesin hesap; digerleri secimde kullanilmayan 200 bin hayali haftadan."""
    P = np.asarray(P, float); S = orne(P, 200_000, 1); M = [[np.isin(range(3), k) for k in b] for b in L]; h = np.max([sum(m[j][S[:, j]].astype(np.int8) for j in range(15)) for m in M], 0); p15 = 0.
    for r in range(1, len(L) + 1):
        for c in combinations(M, r): p15 -= (-1)**r*math.prod(float(P[j][np.logical_and.reduce([m[j] for m in c])].sum()) for j in range(15))
    return dict(kolon=sum(math.prod(len(k) for k in b) for b in L), p15=p15, p14=float((h >= 14).mean()), p13=float((h >= 13).mean()), p12=float((h >= 12).mean()), ort=float(h.mean()))


def parcalar(c):
    """Kayitli kuponun kucuk kuponlari. 1 Ocak 2027'den once kilitlenenlerde tek kupon vardir (s)."""
    return [[coz_isaret(s) for s in b] for b in (c['l'] if 'l' in c else [c['s']])]


def tutan_hepsi(L, S):
    d = {}
    for b in L:
        for n, c in tutan(b, S).items(): d[n] = d.get(n, 0) + c
    return dict(sorted(d.items(), reverse=True))


def tutan(L, S):
    """Sistem kuponunun kac kolonu kac bildi: {15: 1, 14: 6, ...} (12 ve ustu). S: gercek sonuclar."""
    d = {0: 1}
    for k, s in zip(L, S):
        y = {}
        for n, c in d.items():
            if s in k: y[n + 1] = y.get(n + 1, 0) + c
            if (z := len(k) - (s in k)): y[n] = y.get(n, 0) + c*z
        d = y
    return {n: c for n, c in sorted(d.items(), reverse=True) if n >= 12}


def kazanc(B, od):
    """Sanal kazanc: bizim kolonlar oynansaydi ikramiye onlarla da bolunurdu; sinirin ustunden %20 vergi kesilir."""
    t = 0.
    for n, c in B.items(): k, tl = od[str(n)]; x = tl*max(1, k)/(k + c); t += c*(x - .2*max(0, x - VERGI_ALT))
    return round(t)


def yaz_isaret(k): return ''.join(ISARET[i] for i in k)
def coz_isaret(s): return tuple(ISARET.index(c) for c in s)


# ---------- haftalik akis
def uyari(L, alindi):
    """Oranlar alindiktan SONRA cikan kesin haber: 'ertelendi' ya da tek basina yazilmayacak taraflar. Eski haber oranda zaten vardir."""
    if any(x['ko'] == 'ertelendi' and x['kesin'] for x in L): return 'ertelendi'
    T = {x['ta'] for x in L if x['kesin'] and x['ko'] in ('sakat', 'ceza', 'hoca') and alindi and skor.zaman(x['t']) > skor.zaman(alindi)}; return [s for s, t in (('1', 'e'), ('2', 'd')) if t in T]


def tahta(L, pin, ars, haber, alindi, K, acik=()):
    """Her mac icin ihtimal, kaynagi ve kalabaligin payi. pin: [dict(id, t, ev, dep, p)]; acik: panelde dosyasi olan mac numaralari."""
    Y = [(skor.zaman(m['t']), [m['ev']], [m['dep']], m) for m in pin]; q = kalabalik_esle(L, K); onb = {}; C = []
    for j, x in enumerate(L):
        m = esle(x, Y); g = None if m else guc_ihtimal(x, ars, onb); k = q.get(j); r = dict(x, ky='yok', p=TABAN)
        if m: r.update(ky='pinnacle', p=m['p'])
        elif g is not None and k is not None: z = np.sqrt(g*k); r.update(ky='karma', p=z/z.sum())
        elif g is not None: r.update(ky='guc', p=g)
        elif k is not None: r.update(ky='kalabalik', p=k)
        if k is not None: r['k'] = k
        if m and m['id'] in acik: r['id'] = m['id']
        if m and (u := uyari((haber or {}).get(m['id'], []), alindi)):
            r['uy'] = u
            if u == 'ertelendi': r['p'] = (1/3, 1/3, 1/3)      # ertelenen macin sonucu noter kurasiyla belirlenir
        C.append(r)
    F = [100*abs(float(a) - float(b)) for r in C if r['ky'] == 'pinnacle' and 'k' in r and r.get('uy') != 'ertelendi' for a, b in zip(r['p'], r['k'])]
    if len(F) >= 15 and np.mean(F) > FARK_SINIR: return tahta(L, pin, ars, haber, alindi, None, acik)      # kaynak yuzdeleri karistirmis
    for r in C:
        for a in ('p', 'k'):
            if a in r: r[a] = [round(float(v), 4) for v in r[a]]
    return C


def kuponla(T, eski=None):
    """Uc boy kupon ya da neden verilmedigi. eski: haftanin onceki taslagi; ihtimaller degismediyse yeniden hesaplanmaz."""
    ayni = lambda M: [(x['e'], x['d'], x['p'], x.get('uy')) for x in M]
    if eski and eski.get('kupon') and all('l' in c for c in eski['kupon'].values()) and ayni(eski['mac']) == ayni(T): return eski['kupon'], None
    n = sum(x['ky'] == 'yok' for x in T)
    if len(T) != 15: return None, 'Liste 15 maç değil.'
    if n > BOS_SINIR: return None, f'{n} maç hakkında elimizde bilgi yok. Bu hafta kupon vermiyorum.'
    P = [x['p'] for x in T]; y = {j: {ISARET.index(s) for s in x['uy']} for j, x in enumerate(T) if isinstance(x.get('uy'), list)}; C = {}
    for b, (_, en) in BOY.items(): L = parcala(P, en, y); C[b] = dict(l=[[yaz_isaret(k) for k in x] for x in L], **{k: v if k == 'kolon' else round(v, 6) for k, v in olc_hepsi(P, L).items()})
    return C, None


def guncelle(T, pin, ars, haber, alindi, an, acik=(), ac=None, ara=1.2):
    """Acik listeleri alir, taslagi tazeler, zamani gelince kilitler, biten haftanin sonucunu yazar. Kilitli kupon bir daha degismez.
    Doner: sorun yazisi ya da None. Bir haftadaki sorun otekileri durdurmaz."""
    H = []; say = [0]; ac = ac or ham

    def sor(u):
        if say[0] and ara: time.sleep(ara)
        say[0] += 1; return ac(u)
    try: R = sorted((r for r in al(f'GameRound?year={sezon(an)}&isPublished=true', sor) or [] if ist(r['roundCloseDate']) > an), key=lambda r: r['roundCloseDate'])[:3]
    except HATA as h: return f'Spor Toto listesi alınamadı ({type(h).__name__})'
    R = [r for r in R if not T.get(str(r['id']), {}).get('kesin')]; K = None
    if R:
        try: K = kalabalik_oku(sor(KALABALIK))
        except HATA as h: H.append(f'Kalabalık yüzdeleri alınamadı ({type(h).__name__})')
    for r in R:
        try:
            L = mac_oku(al(f"GameMatch/GetGameMatches/?gameRoundId={int(r['id'])}", sor)); kap = ist(r['roundCloseDate'])
            Q = K or [(x['e'], x['d'], np.array(x['k'])) for x in T.get(str(r['id']), {}).get('mac', []) if 'k' in x]      # sayfa acilmadiysa son bilinen yuzdeler
            B = tahta(L, pin, ars, haber, alindi, Q, acik); C, neden = kuponla(B, T.get(str(r['id'])))
            T[str(r['id'])] = dict(ad=str(r['name'])[:40], kapanis=kap.isoformat(), an=an.isoformat(timespec='seconds'), mac=B, kupon=C, neden=neden, kesin=bool(C) and kap - an <= timedelta(hours=KESIN))
        except HATA as h: H.append(f'Bir hafta okunamadı ({type(h).__name__})')
    for i, r in list(T.items()):
        k = datetime.fromisoformat(r['kapanis'])
        if k > an: continue
        if not r['kesin']:
            if an - k > timedelta(days=7): del T[i]      # kesinlesmemis taslak: karneye girmez
            continue
        try: bitir(r, i, an, sor)
        except HATA as h: H.append(f'Bir haftanın sonucu alınamadı ({type(h).__name__})')
    for i in sorted(T, key=lambda i: T[i]['kapanis'], reverse=True)[SAKLA:]: del T[i]
    return '; '.join(dict.fromkeys(H)) or None


def bitir(r, i, an, ac):
    """Biten hafta: skor ve ikramiye bir kez tamamlaninca yeniden istenmez."""
    if r.get('odul') or an - datetime.fromisoformat(r['kapanis']) > timedelta(days=30) or an < max(datetime.fromisoformat(x['t']) for x in r['mac']) + timedelta(hours=2): return
    L = mac_oku(al(f'GameMatch/GetGameMatches/?gameRoundId={int(i)}', ac))
    if [(x['e'], x['d']) for x in L] == [(x['e'], x['d']) for x in r['mac']]:
        for x, y in zip(r['mac'], L): x['s'], x['noter'] = y['s'], y['noter']
        if all(x['s'] is not None for x in r['mac']): r['odul'] = odul_oku(al(f'GameResult/GetGameResultByGameRoundId?id={int(i)}', ac))
    else: r['fark'] = True      # liste sonradan degismis: kupon karneye sayilmaz


def ozet(T, an, hata=None):
    """Panel icin: acik haftalar, biten haftalar ve gecmis denemesi."""
    A, G = [], []
    for i, r in T.items():
        r = dict(r, id=i)
        if r['kupon'] and all(x['s'] is not None for x in r['mac']) and not r.get('fark'):
            S = [x['s'] for x in r['mac']]; r['bilen'] = {b: tutan_hepsi(parcalar(c), S) for b, c in r['kupon'].items()}; r['dogru'] = {b: [sum(s in k for k, s in zip(x, S)) for x in parcalar(c)] for b, c in r['kupon'].items()}
            if r.get('odul'): r['kaz'] = {b: kazanc(x, r['odul']) for b, x in r['bilen'].items()}
        (A if datetime.fromisoformat(r['kapanis']) > an else G).append(r)
    A.sort(key=lambda x: x['kapanis']); G.sort(key=lambda x: x['kapanis'], reverse=True)
    return dict(hata=hata, acik=A, biten=[r for r in G if r['kesin']][:12], boy={k: list(v) for k, v in BOY.items()}, tl=KOLON_TL, gecmis=json.loads(GECMIS.read_text(encoding='utf-8')) if GECMIS.exists() else None)
