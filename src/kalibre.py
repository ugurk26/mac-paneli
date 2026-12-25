"""Pinnacle kalibrasyonu (veri: TipsAudit, CC-BY-4.0). Ayar ilk %60'ta, sinav son %40'ta."""
import re, unicodedata
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize_scalar
R = Path(__file__).resolve().parent.parent
rng = np.random.default_rng(0)


def duz(C): q = 1/C; return q/q.sum(1, keepdims=True)
def kuvvet(C): return np.array([x**brentq(lambda k: (x**k).sum() - 1, .3, 5) for x in 1/C])


def shin(C):
    o = []
    for q in 1/C:
        S = q.sum(); f = lambda z: (np.sqrt(z*z + 4*(1 - z)*q*q/S) - z)/(2*(1 - z))
        o.append(f(brentq(lambda z: f(z).sum() - 1, 0, .4)) if S > 1.0001 else q/S)
    return np.array(o)


def ad(s):
    s = unicodedata.normalize('NFKD', s.replace('ı', 'i')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(w for w in re.sub(r'[^a-z ]', ' ', s).split() if w not in ('fc', 'cf', 'afc', 'sc', 'ac', 'as', 'sk', 'fk', 'jk', 'de', 'club', 'the'))


def main():
    d = pd.read_csv(R/'data/tipsaudit/veri.csv'); d['t'] = pd.to_datetime(d.kickoff_utc, utc=True); n0 = len(d)
    print('satir', n0, d.t.min().date(), d.t.max().date(), '| sonuc', d.result.value_counts(dropna=False).to_dict())
    print('id tekrar', d.id.duplicated().sum(), '| mac tekrar', d.duplicated(['home', 'away', d.t.name]).sum(), '| bos acilis', d.pin_open_home.isna().sum(), 'bos kapanis', d.pin_close_home.isna().sum())
    d = d[d.result.isin(['1', 'X', '2'])]
    for x in ('open', 'close'):
        c = d[[f'pin_{x}_{k}' for k in ('home', 'draw', 'away')]]; m = (1/c).sum(axis=1)[c.notna().all(axis=1)]; print(x, 'marj dilim', m.quantile([0, .01, .5, .99, 1]).round(3).tolist())
    # 1) Bagimsiz dogrulama
    e = pd.read_pickle(R/'data/maclar.pkl'); e = e[e.bitti & (e.durum == 'STATUS_FULL_TIME') & (e.tarih >= '2026-06-01')].copy()
    G = {g: x for g, x in e.groupby(e.tarih.dt.floor('h'))}; es = []
    for r in d.itertuples():
        g = G.get(r.t.floor('h'))
        if g is None: continue
        s = [(min(SequenceMatcher(None, ad(r.home), ad(q.ev)).ratio(), SequenceMatcher(None, ad(r.away), ad(q.dep)).ratio()), q) for q in g.itertuples()]; b = max(s, key=lambda x: x[0])
        if b[0] >= .62: q = b[1]; es.append((r.id, q.id, q.lig, r.result, '1' if q.ev_gol > q.dep_gol else 'X' if q.ev_gol == q.dep_gol else '2', r.home, r.away, q.ev, q.dep))
    es = pd.DataFrame(es, columns=['id', 'eid', 'lig', 's', 'g', 'h', 'a', 'eh', 'ea']); z = es[es.s != es.g]
    print('ESPN ile eslesen', len(es), 'sonuc uyusmayan', len(z)); print(z.head(6).to_string() if len(z) else '')
    # 2) Marj yontemi
    k3 = ['home', 'draw', 'away']
    d = d[d[[f'pin_{x}_{k}' for x in ('open', 'close') for k in k3]].notna().all(axis=1)]
    O, K = (d[[f'pin_{x}_{k}' for k in k3]].values.astype(float) for x in ('open', 'close')); iyi = ((1/O).sum(1) > 1.0) & ((1/O).sum(1) < 1.2) & ((1/K).sum(1) > 1.0) & ((1/K).sum(1) < 1.2)
    d = d[iyi].sort_values(['t', 'id'])   # oranlar siralamadan SONRA okunur: satirlar karisamaz
    O, K = (d[[f'pin_{x}_{k}' for k in k3]].values.astype(float) for x in ('open', 'close')); d = d.reset_index(drop=True)
    n = np.arange(len(d)); y = d.result.map({'1': 0, 'X': 1, '2': 2}).values; g = pd.factorize(d.t.dt.date)[0]; te = g >= g[int(len(d)*.6)]; tr = ~te
    print('\nkullanilan', len(d), 'ayar', tr.sum(), 'sinav', te.sum(), 'sinav baslangici', d.t[te].min().date()); L = lambda P: -np.log(P[n, y])

    def ci(x, m, w=None):
        S = np.bincount(g[m], x[m]); c = np.bincount(g[m]); k = c > 0; S, c = S[k], c[k]; r = rng.integers(0, len(S), (4000, len(S))); v = S[r].sum(1)/c[r].sum(1); return x[m].mean(), *np.percentile(v, [2.5, 97.5])
    P = {(a, f.__name__): f(C) for a, C in (('acilis', O), ('kapanis', K)) for f in (duz, kuvvet, shin)}
    for k, p in P.items(): print(k, 'hata tum %.4f sinav %.4f' % (L(p).mean(), L(p)[te].mean()))
    for a in ('acilis', 'kapanis'):
        for f in ('kuvvet', 'shin'): print(a, 'duz ->', f, 'x1000 %+.2f [%+.2f,%+.2f] (tum)' % tuple(np.array(ci(L(P[a, 'duz']) - L(P[a, f]), te | tr))*1000))
    print('acilis -> kapanis (kuvvet) x1000 %+.1f [%+.1f,%+.1f]' % tuple(np.array(ci(L(P['acilis', 'kuvvet']) - L(P['kapanis', 'kuvvet']), te | tr))*1000))
    p = P['acilis', 'kuvvet']; us = lambda p, a: p**a/(p**a).sum(1, keepdims=True); a = minimize_scalar(lambda a: L(us(p, a))[tr].mean(), bounds=(.6, 1.6), method='bounded').x
    print('ek keskinlik katsayisi %.3f; sinav etkisi x1000 %+.2f [%+.2f,%+.2f]' % (a, *(np.array(ci(L(p) - L(us(p, a)), te))*1000)))
    print('\nFAVORI (1/2) KALIBRASYONU, tum veri'); print('yontem              aralik    n    soylenen  tutan')
    for ky in (('acilis', 'duz'), ('acilis', 'kuvvet'), ('acilis', 'shin'), ('kapanis', 'kuvvet')):
        q = P[ky][:, [0, 2]]; c = q.argmax(1)*2; v = q.max(1); h = c == y
        for lo, hi in ((.6, .7), (.7, .8), (.8, 1)): m = (v >= lo) & (v < hi); print(f'{ky[0]:<8}{ky[1]:<8} {lo:.1f}-{hi:.1f} {m.sum():>5}  %{v[m].mean()*100:.1f}  %{h[m].mean()*100:.1f} +-{196*np.sqrt(h[m].mean()*(1 - h[m].mean())/m.sum()):.1f}')
    # 3) Getiri
    q = p[:, [0, 2]]; c = q.argmax(1)*2; v = q.max(1); S = d[[f'best_soft_{k}' for k in k3]].values.astype(float); temiz = (d.t >= '2026-09-28').values   # 21 Eyl sonrasi kayit; mac gunune pay
    print('\nGETIRI, acilis olasiligi (kuvvet)')
    def yaz(et, m, od):
        m = m & np.isfinite(od)
        if m.sum() < 25: print(et, 'n', m.sum()); return
        x = (c == y)*od - 1; r = ci(x, m); print(f'{et:<52} n={m.sum():<5} isabet %{(c == y)[m].mean()*100:.1f} oran {od[m].mean():.2f} getiri %{r[0]*100:+.1f} [{r[1]*100:+.1f},{r[2]*100:+.1f}]')
    for e in (.6, .7, .8): yaz(f'Pinnacle orani, >= {e}', v >= e, O[n, c])
    so = S[n, c]
    for e in (.6, .7): yaz(f'en iyi diger site, >= {e} (temiz donem)', (v >= e) & temiz, so); yaz(f'  ve oran adil sinirin ustunde', (v >= e) & temiz & (v*so > 1), so); yaz(f'  ve oran adil sinirin altinda', (v >= e) & temiz & (v*so <= 1), so)
    # favori sarti olmadan tum deger bahisleri
    A, B = np.where((p*S > 1.02) & temiz[:, None]); x = (B == y[A])*S[A, B] - 1; print('tum deger bahisleri EV>%%2 (temiz) n=%d ort oran %.2f getiri %%%+.1f +-%.1f' % (len(A), S[A, B].mean(), x.mean()*100, 196*x.std()/np.sqrt(len(x))))
    # 4) Kendi modelimizle ayni maclar
    z = pd.read_pickle(R/'data/tahmin2.pkl'); i = pd.Series(range(len(z['mac'])), index=z['mac'].id); w = es[es.eid.isin(i.index)].merge(pd.DataFrame({'id': d.id, 'j': n}), on='id'); Q = z['P']['v2'][i[w.eid].values][:, :3]; Q = Q/Q.sum(1, keepdims=True); j = w.j.values
    if len(w): f = -np.log(Q[np.arange(len(w)), y[j]]) - L(p)[j]; b = f[rng.integers(0, len(f), (4000, len(f)))].mean(1); print('\nayni maclarda (n=%d, SuperLig %d) model hata %.4f Pinnacle acilis %.4f fark x1000 %+.1f [%+.1f,%+.1f]' % (len(w), (w.lig == 'tur.1').sum(), (f + L(p)[j]).mean(), L(p)[j].mean(), f.mean()*1000, *(np.percentile(b, [2.5, 97.5])*1000)))


if __name__ == '__main__': main()
