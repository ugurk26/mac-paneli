"""Lig ajani: bu sezonun biten maclarindan puan durumu, form, sut/korner/kart ortalamalari, takim gucu ve sezon sonu tahmini. Yalniz bilgi verir, kupon secmez.
Kaynak skor.py ile ayni (ESPN, ucretsiz): lig ve ay basina 1 istek; biten aylar bir kez, icinde bulunulan ay gunde bir kez alinir. Arsiv data/sistem/arsiv.json.
Guc modeli gecmis sezonlarda sinandi (2024-25 ve 2025-26, 26 Aralik'taki bilgiyle): sezon sonu puaninda ortalama hata 4,8; %80 araligi %81 tuttu."""
import json, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import skor

UTC = timezone.utc; ILK_AY = 7                                 # sezon 1 Temmuz'da baslar
EN_COK, SURE = 30, 120                                                    # bir calismada en cok istek ve saniye (bulutun 15 dakikasini asmasin); ilk kurulum birkac calismaya yayilir
CEZA, TUT, GOL_PAY, OYNAK, TUR = 20., .85, .7, .08, 4000       # sinanan ayarlar: gucu gecen sezona ceken pay, gecen sezonun agirligi, golun agirligi, kayma payi, oynatma sayisi
OLCU = ((0, 1.), (1, .31))                                     # gol ve isabetli sut (ikincisi gol olcegine indirilir)
YENI = (-.12, .12)                                             # ligde yeni takimin baslangic gucu: az atar, cok yer
ON = Path(__file__).with_name('guc_baslangic.json')            # 2025-26 sonundaki gucler


def sezon(an): return an.year - (an.month < ILK_AY)
def bos(yil): return dict(yil=yil, mac={}, ad={}, ay={}, on=None)


def satir(e):
    """ESPN kaydi -> [zaman, ev, dep, gol, gol, isabetli, isabetli, sut, sut, korner, korner, kart, kart] ve takim adlari. 90 dakikada bitmemisse ya da bozuksa None."""
    try:
        if e['status']['type']['name'] != 'STATUS_FULL_TIME' or not e['status']['type']['completed']: return None
        c = e['competitions'][0]; t = {x['homeAway']: x for x in c['competitors']}; T = [t['home'], t['away']]; i = [str(x['team']['id']) for x in T]
        ist = [{s['name']: s.get('displayValue') for s in x.get('statistics') or []} for x in T]
        q = lambda ad: [int(float(s[ad])) if s.get(ad) not in (None, '') else None for s in ist]; sut, kor = q('totalShots'), q('wonCorners')
        var = sum(sut) > 0 if None not in sut else False                       # istatistigi girilmemis mac 0 degil bos sayilir
        D = c.get('details') or []; kart = [sum(bool(d.get('yellowCard') or d.get('redCard')) for d in D if str((d.get('team') or {}).get('id')) == x) for x in i]
        x = [skor.zaman(e['date']).strftime('%Y-%m-%dT%H:%M'), *i, *(int(x['score']) for x in T)]
        x += [*q('shotsOnTarget'), *sut, *kor, *kart] if var else [None]*8
        return x, {k: '|'.join(dict.fromkeys(y['team'][a] for a in ('displayName', 'shortDisplayName') if y['team'].get(a))) for k, y in zip(i, T)}
    except (KeyError, TypeError, IndexError, ValueError, AttributeError): return None


def ekle(ars, slug, L):
    n = 0
    for e in L or []:
        r = satir(e)
        if r and sezon(skor.zaman(r[0][0])) == ars['yil']: k = str(e['id']); n += k not in ars['mac']; ars['mac'][k] = [slug, *r[0]]; ars['ad'].update(r[1])
    return n


def topla(ars, an, getir=None, hazir=None, ara=1.2, en_cok=EN_COK):
    """Arsivi gunceller. hazir: ayni calismada zaten alinmis aylar {(lig, ay): kayitlar}, yeniden istenmez. Doner: (istek sayisi, eksik ay sayisi, sorun)."""
    getir = getir or skor.al; hazir = hazir or {}; bu = an.strftime('%Y%m'); bas = time.monotonic(); say = 0; eksik = 0; sorun = None
    aylar = [f'{ars["yil"] + (a > 12)}{(a - 1) % 12 + 1:02d}' for a in range(ILK_AY, ILK_AY + 12)]; IS = []
    for slug in skor.LIG.values():
        for ay in aylar:
            if ay > bu: break
            k = f'{slug}:{ay}'; d = ars['ay'].get(k)
            if (slug, ay) in hazir: ekle(ars, slug, hazir[slug, ay]); ars['ay'][k] = an.isoformat(timespec='seconds')
            elif d and (d[:10] == an.date().isoformat() or skor.zaman(d) > skor.zaman(f'{ay[:4]}-{ay[4:]}-01T00:00') + timedelta(days=35)): continue      # bugun alindi ya da ay bittikten sonra alinmis
            else: IS.append((ay != bu and bool(d), ay != bu, slug, ay, k))
    for *_, slug, ay, k in sorted(IS):                                           # once icinde bulunulan ay, sonra hic alinmamis eski aylar
        if sorun or say >= en_cok or time.monotonic() - bas > SURE: eksik += 1; continue
        if say and ara: time.sleep(ara)
        say += 1
        try: ekle(ars, slug, getir(slug, ay)); ars['ay'][k] = an.isoformat(timespec='seconds')
        except (OSError, ValueError, AttributeError, TypeError) as e:
            eksik += 1; kod = getattr(e, 'code', None)
            if kod not in (400, 404): sorun = f'ESPN lig verisi alınamadı ({type(e).__name__}{f" {kod}" if kod else ""}), eldeki bilgi kullanıldı'
    return say, eksik, sorun


# ---------- guc ve sezon sonu
def coz(X, y, w, c, on):
    """Agirlikli Poisson; cezasi takimi baslangic gucune (on) ceker."""
    th = on.copy()
    for _ in range(30):
        mu = np.exp(np.clip(X @ th, -6, 5)); H = X.T @ (X*(w*mu)[:, None]); H[np.diag_indices_from(H)] += c; a = np.linalg.solve(H, X.T @ (w*(y - mu)) - c*(th - on)); th = th + a
        if np.abs(a).max() < 1e-5: break
    return th


def guc(M, tid, on):
    """Takim gucleri (log gol): (atma, yeme, ortalama, ev sahibi payi) ve olcu basina ham gucler. on: {takim: [gol atma, yeme, isabetli atma, yeme]}."""
    ix = {t: i for i, t in enumerate(tid)}; n = len(tid); A = np.zeros(n); Y = np.zeros(n); ham = np.zeros((n, 4)); evp = .25
    for (o, kat), pay in zip(OLCU, (GOL_PAY, 1 - GOL_PAY)):
        q = [m for m in M if m[4 + 2*o] is not None and m[5 + 2*o] is not None]; N = len(q); b = np.array([(on.get(t) or [*YENI, *YENI])[2*o:2*o + 2] for t in tid], float)*TUT
        e, d = (np.array([ix[m[j]] for m in q], int) for j in (2, 3)); X = np.zeros((2*N, 2 + 2*n)); r = np.arange(N); X[:, 0] = 1; X[r, 1] = .5; X[r + N, 1] = -.5
        X[r, 2 + e] = X[r + N, 2 + d] = 1; X[r, 2 + n + d] = X[r + N, 2 + n + e] = 1
        th = coz(X, np.array([m[4 + 2*o] for m in q] + [m[5 + 2*o] for m in q], float), np.full(2*N, kat), np.r_[.05, .05, np.full(2*n, CEZA)], np.r_[-np.log(kat), .25, b[:, 0], b[:, 1]])
        a, y = th[2:2 + n], th[2 + n:]; A += pay*a; Y += pay*y; ham[:, 2*o], ham[:, 2*o + 1] = a, y
        if o == 0: evp = th[1]
    ort = np.log(max(.5, np.mean([g for m in M for g in m[4:6]]))) - np.log(np.exp(A).mean()) - np.log(np.exp(Y).mean()); return A, Y, ort, evp, ham


def oynat(A, Y, ort, evp, puan, av, oynanan, n=TUR, tohum=1):
    """Cift devreli ligin kalan maclarini n kez oynatir. Doner: (n, takim) puan ve sira (1 = lider)."""
    r = np.random.default_rng(tohum); k = len(A); K = [(i, j) for i in range(k) for j in range(k) if i != j and (i, j) not in oynanan]; P = np.tile(np.asarray(puan, float), (n, 1)); G = np.tile(np.asarray(av, float), (n, 1))
    if K:
        i, j = np.array(K).T; ea, ey = r.normal(0, OYNAK, (n, k)), r.normal(0, OYNAK, (n, k))
        x = r.poisson(np.exp(ort + evp/2 + A[i] + Y[j] + ea[:, i] + ey[:, j])); y = r.poisson(np.exp(ort - evp/2 + A[j] + Y[i] + ea[:, j] + ey[:, i]))
        for t in range(k): e, d = i == t, j == t; P[:, t] += (3*(x[:, e] > y[:, e]) + (x[:, e] == y[:, e])).sum(1) + (3*(y[:, d] > x[:, d]) + (x[:, d] == y[:, d])).sum(1); G[:, t] += (x[:, e] - y[:, e]).sum(1) + (y[:, d] - x[:, d]).sum(1)
    return P, (-(P*1000 + G + r.random(P.shape)*.5)).argsort(1).argsort(1) + 1


# ---------- panel ozeti
def harf(a, b): return 'G' if a > b else 'B' if a == b else 'M'
def maclar(ars, slug):
    """Ligin normal maclari: her esleme bir kez (play-off disarida). Sampiyonlar Ligi'nde hepsi."""
    g = set(); out = []
    for m in sorted((m for m in ars['mac'].values() if m[0] == slug), key=lambda m: m[1]):
        if slug.startswith('uefa') or (m[2], m[3]) not in g: g.add((m[2], m[3])); out.append(m)
    return out


def tablo(ars, slug, on):
    """Puan sirasina gore takimlar. Averaj genel gol farki; ikili averaj ve puan silme cezasi bilinmez."""
    M = maclar(ars, slug); T = {}
    for m in M:
        for t, r, ev, a, b, j in ((m[2], m[3], 1, m[4], m[5], 0), (m[3], m[2], 0, m[5], m[4], 1)):
            x = T.setdefault(t, dict(i=t, ad=ars['ad'].get(t, '?').split('|')[0], o=0, g=0, b=0, m=0, ag=0, yg=0, p=0, ev=[0, 0, 0], dp=[0, 0, 0], f='', _s=[]))
            h = harf(a, b); x['o'] += 1; x[h.lower()] += 1; x['ag'] += a; x['yg'] += b; x['p'] += 3*(a > b) + (a == b); x['ev' if ev else 'dp']['GBM'.index(h)] += 1; x['f'] = (x['f'] + h)[-5:]
            if m[8] is not None: x['_s'].append([m[k + j] for k in (8, 6, 10, 12)] + [m[k + 1 - j] for k in (8, 6, 10, 12)])      # sut, isabetli, korner, kart; sonra rakibin ayni sayilari
    L = sorted(T.values(), key=lambda x: (-x['p'], x['yg'] - x['ag'], -x['ag'], x['ad']))
    for x in L:
        s = x.pop('_s'); s = [[v for v in k if v is not None] for k in zip(*s)]
        x['st'] = [round(sum(k)/len(k), 1) if k else None for k in s] if s else None; x['sn'] = len(max(s, key=len)) if s else 0
    if not slug.startswith('uefa') and len(L) in (16, 18, 20) and min(x['o'] for x in L) >= 3:
        tid = [x['i'] for x in L]; ix = {t: i for i, t in enumerate(tid)}; A, Y, ort, evp, _ = guc(M, tid, on.get(slug, {})); n = len(tid)
        P, S = oynat(A, Y, ort, evp, [x['p'] for x in L], [x['ag'] - x['yg'] for x in L], {(ix[m[2]], ix[m[3]]) for m in M})
        for i, x in enumerate(L):
            x['gu'] = [round(float(np.exp(ort + v)), 2) for v in (A[i], Y[i])]
            x['son'] = [round(float(P[:, i].mean())), *(int(np.quantile(P[:, i], q)) for q in (.1, .9)), *(round(float(k.mean()), 3) for k in (S[:, i] == 1, S[:, i] <= 4, S[:, i] > n - 3))]
    return L


def devir(ars, an):
    """Yeni sezon: biten sezonun gucleri baslangic olur, mac arsivi bosalir."""
    y = sezon(an)
    if ars['yil'] == y: return ars
    on = {}
    for slug in skor.LIG.values():
        M = maclar(ars, slug); tid = sorted({t for m in M for t in m[2:4]})
        if not slug.startswith('uefa') and len(M) > 100: on[slug] = {t: [round(float(v), 3) for v in r] for t, r in zip(tid, guc(M, tid, baslangic(ars).get(slug, {}))[4])}
    return {**bos(y), 'on': on or ars['on'], 'ad': ars['ad']}


def baslangic(ars): return ars['on'] or json.loads(ON.read_text(encoding='utf-8'))


def takim_bul(ad, slug, ars, L):
    """OddsPapi takim adi -> ESPN takim numarasi; belirsizse None."""
    y = sorted(((skor.benzer(ad, ars['ad'].get(x['i'], '').split('|')), x['i']) for x in L), reverse=True)
    return y[0][1] if y and y[0][0] >= skor.ESIK and (len(y) == 1 or y[0][0] - y[1][0] >= .05) else None


def ozet(ars, A):
    """Panel verisi: (lig tablolari, takimlarin son 5 maci, yaklasan maclarin takim numaralari)."""
    on = baslangic(ars); LG = {i: tablo(ars, s, on) for i, s in skor.LIG.items()}; E = {}; ad = lambda t: ars['ad'].get(t, '?').split('|')[0]; SM = {}
    for m in A:
        s = skor.LIG.get(m['lig'])
        if s and LG.get(m['lig']): E[m['id']] = [takim_bul(m[t], s, ars, LG[m['lig']]) for t in ('ev', 'dep')]
    lazim = {t for e in E.values() for t in e if t}; kod = {s: i for i, s in skor.LIG.items()}
    for m in sorted(ars['mac'].values(), key=lambda m: m[1]):
        for t, r, ev, a, b in ((m[2], m[3], 1, m[4], m[5]), (m[3], m[2], 0, m[5], m[4])):
            if t in lazim: SM.setdefault(t, []).append([m[1], ad(r), ev, a, b, kod[m[0]]])
    return {k: v for k, v in LG.items() if v}, {t: v[-5:][::-1] for t, v in SM.items()}, E
