"""Degerlendirme ajani: sonuclanan kuponu sade dille yorumlar, beklenenden sapan alanlari izler, haftalik yonetici ozeti yazar.
Yalniz okur ve yazar: kupon secmez, kural degistirmez. Kayit tutmaz; her calismada kupon, skor ve kapanis kayitlarindan yeniden hesaplar.
Ders sirasi: az sonucta 'erken' -> beklenenden belirgin az tutarsa 'izleniyor' -> KARAR kadar sonucta ve sansla aciklanamiyorsa 'oneri' -> gecmis maclarda sinama ve kullanici onayi."""
from datetime import timedelta
from statistics import NormalDist
from kapanis import zaman

ERKEN, KARAR, DONUS, SON_HAFTA, SON_KUPON = 30, 100, .02, 8, 250
AILE = {'101': 'Maç sonucu', '102': 'Maç sonucu', '103': 'Maç sonucu', '101902': 'Çifte şans', '101903': 'Çifte şans', '101904': 'Çifte şans', '104': 'Karşılıklı gol', '105': 'Karşılıklı gol',
        '108': 'Gol üstü', '1010': 'Gol üstü', '1012': 'Gol üstü', '109': 'Gol altı', '1011': 'Gol altı', '1013': 'Gol altı'}
def aile(k): return AILE.get(k) or ('Takım golü' if 10224 <= int(k) <= 10255 else 'Gol altı' if k in ('1015', '1017', '1019') else 'Gol üstü' if k in ('1014', '1016', '1018') else 'İlk yarı')      # kural 10 turleri
BANT = ((1, 1.2, '1,20 altı oran'), (1.2, 1.5, '1,20–1,50 oran'), (1.5, 2, '1,50–2,00 oran'), (2, 1e9, '2,00 ve üstü oran'))
GECMIS = dict(kil=.60, yat=.27, tut=.20)      # 2026'nin 2.749 macinda: yatan secimlerin bir golle kacani (10.152 secim); son 24 saatte ihtimali 2+ puan dusenler (yatan, tutan)
SAYI = {1: 'bir', 2: 'iki', 3: 'üç', 4: 'dört', 5: 'beş'}


def yuz(p): return f'%{p*100:.0f}'
def ond(x): return f'{x:.1f}'.replace('.', ',')
def tl(x): return f'{x:+,.0f} TL'.replace(',', '.')
def mac_adi(a): return f"{a['ev']} – {a['dep']}"


def ad(k, TUR):
    """Kural 7'den once verilen gunluk kuponlar kendi adiyla yazilir."""
    return (k['tur'] in ('guvenli', 'dengeli') and {2: 'Günlük ikili', 3: 'Günlük üçlü', 4: 'Günlük dörtlü'}.get(len(k['ayak']))) or TUR[k['tur']]['ad']


def uzaklik(k, s, tuttu):
    """Yatan secimin tutmasi icin skorun en az kac gol degismesi gerekirdi? Ilk yari bahsinde ilk yari skoruna bakilir."""
    if aile(k) == 'İlk yarı': s = s[2:4]
    return min(abs(h - s[0]) + abs(a - s[1]) for h in range(s[0] + s[1] + 7) for a in range(s[0] + s[1] + 7) if tuttu(k, [h, a, h, a]))


def donus(a, KP):
    """Kupon verildikten mac baslayana kadar ihtimal ne kadar degisti? Kapanis bilinmiyorsa None."""
    q = (KP.get(a['mac']) or {}).get(a['k']); return None if q is None else round(q - a['p'], 4)


def yorum(k, e, S, KP, tuttu):
    """Sonuclanan kupon icin kisa etiket, cumleler ve secim basina (kac gol uzakta, ihtimal degisimi)."""
    A, n, p = k['ayak'], len(k['ayak']), k['hesap']['p_kar']; sis = k['k'] < n
    L = [dict(u=uzaklik(a['k'], S[a['mac']], tuttu) if r is False else None, h=donus(a, KP)) for a, r in zip(A, e['ayak'])]
    Y = [i for i, r in enumerate(e['ayak']) if r is False]; tutan = sum(r is True for r in e['ayak']); iptal = sum(r == 'iptal' for r in e['ayak']); C = []
    if e['durum'] == 'kazandi':
        C.append(f'{n} seçimden {tutan} tanesi tuttu.' if Y or iptal else 'Seçim tuttu.' if n == 1 else 'Bütün seçimler tuttu.')
        C.append(f'Kazanması beklenen bir kupondu: ihtimali {yuz(p)} idi.' if p >= .5 else f'Kazanması da yatması da olasıydı: ihtimali {yuz(p)} idi.' if p >= .2 else f'Şansın payı büyük: ihtimali yalnız {yuz(p)} idi. Aynısını her zaman bekleme.')
        return dict(et='Kazandı', c=C, l=L)
    if not Y: return dict(et='Maç iptal', c=['İptal olan maçın oranı 1 sayıldı, kupon kazanç getirmedi.'], l=L)
    i = min(Y, key=lambda i: (L[i]['u'], i)); u = L[i]['u']; uz = f'{SAYI.get(u, u)} golle kaçtı'
    C.append(f'{mac_adi(A[i])} yatırdı, {uz}.' if len(Y) == 1 else f'Yatan seçimlerden tutmaya en yakını {mac_adi(A[i])}: {uz}.')
    if sis: C.append(f"{n} seçimden {tutan} tanesi tuttu, {'ödeme yatırılanın altında kaldı' if e['odeme'] else str(k['k']) + ' tane gerekiyordu'}.")
    D = [i for i in Y if L[i]['h'] is not None]; z = min(D, key=lambda i: L[i]['h'], default=None)
    if z is not None and L[z]['h'] <= -DONUS: C.append(f"Oran {'biraz ' if L[z]['h'] > -.05 else ''}aleyhimize dönmüştü: {mac_adi(A[z])} ihtimali {yuz(A[z]['p'])} iken maç başında {yuz(A[z]['p'] + L[z]['h'])} oldu.")
    elif D and len(D) == len(Y): C.append('Maç başlayana kadar oranlarda kaybı haber veren bir işaret yoktu.')
    x = round(10*(1 - p))
    C.append(f'Kazanma ihtimali {yuz(p)} idi, yani yatması daha olasıydı.' if p < .5 else f'Olağan bir kayıp: ihtimali {yuz(p)} idi, böyle 10 kupondan yaklaşık {x} tanesi yatar.' if x > 1 else f'Az görülen ama olağan bir kayıp: ihtimali {yuz(p)} idi.')
    return dict(et='Kıl payı' if len(Y) == 1 and u == 1 and not sis and None not in e['ayak'] else f'{len(Y)} seçim yattı', c=C, l=L)


def secimler(K, E):
    """Kupona giren ve sonuclanan her secim bir kez; kiyas kuponu sayilmaz."""
    X = {}
    for k in K:
        if k['tur'] != 'kiyas':
            for a, r in zip(k['ayak'], E[k['id']]['ayak']):
                if r in (True, False): X.setdefault((a['mac'], a['k']), (a, r))
    return list(X.values())


def olc(X):
    """(secim, mac, beklenen tutan, tutan, sapma). Sapma hata payina bolunmus farktir; ayni mactaki secimler birlikte yatip tutabilecegi icin hata payi genis tutulur."""
    M = {}
    for a, _ in X: M[a['mac']] = M.get(a['mac'], 0) + (a['p']*(1 - a['p']))**.5
    b = sum(a['p'] for a, _ in X); t = sum(r for _, r in X); return len(X), len(M), b, t, (t - b)/(sum(v*v for v in M.values())**.5 or 1)


def izle(X, LIG):
    """Bahis turu, lig ve oran araligina gore beklenen ile gercek. Cok alana birden bakildigi icin oneri siniri alan sayisina gore zorlasir."""
    G = {}
    for a, r in X:
        for g in (('Bahis türü', aile(a['k'])), ('Oran', next(b[2] for b in BANT if b[0] <= a['o'] < b[1])), ('Lig', LIG.get(a['lig'], 'Diğer lig'))): G.setdefault(g, []).append((a, r))
    O = {g: olc(x) for g, x in G.items()}; sinir = NormalDist().inv_cdf(1 - .025/max(1, sum(o[0] >= KARAR for o in O.values()))); L = []
    for (tip, ad_), (n, m, b, t, z) in O.items():
        L.append(dict(tip=tip, ad=ad_, n=n, mac=m, bek=round(b, 1), tut=t, z=round(z, 2), d='oneri' if n >= KARAR and z <= -sinir else 'erken' if n < ERKEN else 'izle' if z <= -1.5 else 'olagan'))
    return sorted(L, key=lambda x: (('Bahis türü', 'Oran', 'Lig').index(x['tip']), -x['n'], x['ad']))


def pazartesi(s):
    g = (zaman(s) + timedelta(hours=3)).date(); return g - timedelta(days=g.weekday())


def haftalar(K, E, TUR, an):
    """Yonetici ozeti: her kupon, son macinin oynandigi haftaya (pazartesi-pazar) yazilir."""
    H = {}; bu = pazartesi(an.isoformat())
    for k in K:
        if k['tur'] != 'kiyas' and E[k['id']]['durum'] != 'acik': H.setdefault(pazartesi(max(a['t'] for a in k['ayak'])), []).append((k, E[k['id']]))
    Z = []
    for h, L in sorted(H.items(), reverse=True)[:SON_HAFTA]:
        kaz = sum(e['durum'] == 'kazandi' for _, e in L); bek = sum(k['hesap']['p_kar'] for k, _ in L); net = round(sum(e['net'] for _, e in L), 2); tutar = sum(k['hesap']['tutar'] for k, _ in L); iyi, kotu = [], []; T, M = {}, {}
        (iyi if kaz >= bek else kotu).append(f'{len(L)} kupondan {kaz} tanesi kazandı; beklenen {ond(bek)} idi.')
        for k, e in L:
            T.setdefault(ad(k, TUR), []).append(e['durum'] == 'kazandi')
            for a, r in zip(k['ayak'], e['ayak']):
                if r is False: M.setdefault(a['mac'], [mac_adi(a), 0])[1] += 1
        iyi += [f'{t}: {len(r)} kuponun hepsi tuttu.' for t, r in T.items() if len(r) > 1 and all(r)]
        k, e = max(L, key=lambda x: x[1]['net'])
        if e['net'] > 0: iyi.append(f"En iyi kupon: {ad(k, TUR)}, {tl(e['net'])}.")
        kotu += [f'{t}: {len(r)} kupondan hiçbiri tutmadı.' for t, r in T.items() if len(r) > 1 and not any(r)]
        if M and (m := max(M.values(), key=lambda x: x[1]))[1] > 1: kotu.append(f'{m[0]} maçı {m[1]} kuponda yattı.')
        Z.append(dict(h=h.isoformat(), surer=h >= bu, n=len(L), kaz=kaz, bek=round(bek, 1), net=net, yuz=round(100 + 100*net/tutar) if tutar else None, iyi=iyi, kotu=kotu))
    return Z


def kararlar(I, D, TUR):
    """Kullanicidan beklenen kararlar; yoksa en yakin karar gunu yazilir."""
    L = [f"{x['ad']} seçimleri beklenenden belirgin az tutuyor: {x['n']} seçimde beklenen {ond(x['bek'])}, tutan {x['tut']}. Geçmiş maçlarda sınayalım mı?" for x in I if x['d'] == 'oneri']
    L += [f"{TUR[t]['ad']} {x['n']} sonuçta zararda. Sürdürelim mi, durduralım mı?" for t, x in D.items() if x['durum'] == 'zarar']
    y = max(((t, x) for t, x in D.items() if x['durum'] == 'bekle'), key=lambda x: x[1]['n'], default=None)
    return dict(l=L, not_=f"Karar gününe en yakın tür {TUR[y[0]]['ad']}: {y[1]['n']} / {y[1]['hedef']} sonuç." if y else None)


def degerlendir(K, E, S, KP, TUR, LIG, D, an, tuttu):
    """Panelin Analiz sekmesi icin butun degerlendirme."""
    B = [k for k in K if E[k['id']]['durum'] != 'acik']; X = secimler(K, E); I = izle(X, LIG); J = [k for k in B if k['tur'] != 'kiyas']
    say = lambda r_: [d for a, r in X if r is r_ and (d := donus(a, KP)) is not None]; yat, tut = say(False), say(True)
    return dict(k={k['id']: yorum(k, E[k['id']], S, KP, tuttu) for k in B[-SON_KUPON:]}, izle=I, hafta=haftalar(K, E, TUR, an), karar=kararlar(I, D, TUR), hedef=KARAR, gecmis=GECMIS,
                gen=dict(n=len(J), kaz=sum(E[k['id']]['durum'] == 'kazandi' for k in J), bek=round(sum(k['hesap']['p_kar'] for k in J), 1), sec=len(X), tut=sum(r for _, r in X), sbek=round(sum(a['p'] for a, _ in X), 1),
                         yat=sum(not r for _, r in X), kil=sum(uzaklik(a['k'], S[a['mac']], tuttu) == 1 for a, r in X if r is False), don=[sum(d <= -DONUS for d in yat), len(yat), sum(d <= -DONUS for d in tut), len(tut)]))
