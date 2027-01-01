"""Kapanis karnesi: kupona giren secimin, mac baslarken Pinnacle'daki adil ihtimali neydi? Sonuc sansindan daha az etkilenen olcu. Yalniz olcer, kupon secmez.
Oran gecmisi OddsPapi'nin aylik hakkindan dusmez (31 Aralik 2026'da sayildi); istekler tek tek ve en az 3 sn arali (papi.ARA)."""
from datetime import datetime, timedelta, timezone
import time
import numpy as np
from kalibre import kuvvet

EN_COK, DENEME, SURE = 12, 3, 120    # calisma basina istek; bir mac en cok kac kez denenir; calisma basina saniye
BITIS, GEC = timedelta(hours=2), timedelta(hours=24)      # ucretsiz plan gecmisi yalniz biten macta verir: once istenmez; bu kadar sonra hala kapaliysa sorun sayilir
BAYAT = timedelta(hours=3)           # son fiyat mactan bu kadar once kesildiyse kapanis sayilmaz


def zaman(s): return datetime.fromisoformat(s[:19]).replace(tzinfo=timezone.utc)


def coz(v, t, PAZAR, CS):
    """OddsPapi oran gecmisi -> {secim: mac basindaki adil ihtimal}. t: baslama. Mac basladiktan sonraki ve kapali (active=False) fiyat kullanilmaz."""
    P = (((v or {}).get('bookmakers') or {}).get('pinnacle') or {}).get('markets') or {}; C = {}
    for pz, S in PAZAR.items():
        O = {}
        for k in S:
            z = [x for x in (((P.get(pz) or {}).get('outcomes') or {}).get(k) or {}).get('players', {}).get('0', []) if x.get('active', True) and (x.get('price') or 0) > 1 and t - timedelta(days=30) < zaman(x['createdAt']) < t]
            if z: y = max(z, key=lambda x: x['createdAt']); O[k] = (y['price'], zaman(y['createdAt']))
        if len(O) < len(S) or t - max(x[1] for x in O.values()) > BAYAT or not 1 < sum(1/x[0] for x in O.values()) < 1.15: continue
        p = kuvvet(np.array([[O[k][0] for k in S]], float))[0]; C.update({k: round(float(q), 4) for k, q in zip(S, p)})
        if pz == '101': C.update({k: round(float(p[a] + p[b]), 4) for k, (_, a, b) in CS.items()})
    return C


def topla(KP, K, an, getir, PAZAR, CS, en_cok=EN_COK):
    """Bitmis kupon maclarinin kapanisini ekler. Uzayan mac (RESTRICTED_ACCESS) atlanir, sonraki calismada yeniden denenir. KP: {mac: {secim: ihtimal}} ya da {'n': deneme sayisi}. Ilk genel hatada durur. Doner: (yeni, kalan, sorun)."""
    M = {a['mac']: a['t'] for k in K for a in k['ayak'] if zaman(a['t']) + BITIS < an}; bas = time.monotonic(); yeni = say = 0; sorun = None
    I = [i for i in sorted(M, key=lambda i: M[i], reverse=True) if i not in KP or 0 < KP[i].get('n', 0) < DENEME]
    for i in I[:en_cok]:
        if time.monotonic() - bas > SURE: break
        try: C = coz(getir(i), zaman(M[i]), PAZAR, CS)
        except (KeyError, TypeError, AttributeError, ValueError): C = {}
        except RuntimeError as e:
            if 'RESTRICTED_ACCESS' in str(e) and an - zaman(M[i]) < GEC: continue
            sorun = f'Kapanış oranları alınamadı ({str(e)[:60]})'
            if 'RESTRICTED_ACCESS' not in str(e): break
            C = {}
        say += 1; KP[i] = C or dict(n=KP.get(i, {}).get('n', 0) + 1); yeni += bool(C)
    return yeni, len(I) - say, sorun


def ozet(K, KP, TUR=None):
    """Tur basina ve toplam (kiyas haric): n secim, hareket (kapanis ihtimali - alinan ihtimal), deger (alinan oran x kapanis ihtimali - 1), hata payi. Ayni secim bir turde bir kez, ilk alindigi haliyle sayilir.
    TUR verilirse eski kuralin kuponlari karnedeki gibi ayri (tur-N-eski) toplanir."""
    G = {}
    for k in K:
        for a in k['ayak']:
            q = KP.get(a['mac'], {}).get(a['k'])
            if q:
                for t in {k['tur'] + f"-{len(k['ayak'])}-eski"*bool(TUR and len(k['ayak']) != TUR[k['tur']]['n']), *(['hepsi'] if k['tur'] != 'kiyas' else [])}: G.setdefault(t, {}).setdefault((a['mac'], a['k']), (q - a['p'], a['o']*q - 1))

    def bir(X):
        M = {}
        for (m, _), v in X.items(): M.setdefault(m, []).append(v[0])
        h = [float(np.mean(v)) for v in M.values()]; V = np.array(list(X.values()))      # ayni mactaki secimler birlikte oynar: hata payi mac basina
        return dict(n=len(V), mac=len(h), har=round(float(V[:, 0].mean()), 4), deg=round(float(V[:, 1].mean()), 4), hp=round(1.96*float(np.std(h, ddof=1))/len(h)**.5, 4) if len(h) >= 10 else None, iyi=round(float((V[:, 0] > 0).mean()), 3))
    return {t: bir(X) for t, X in G.items()}


def karar(T, TUR, hedef=100):
    """Karar gunu: tur basina hedef kadar sonuc birikmeden hukum verilmez. Yalniz bilgi; kupon turunu durdurmak kullanicinin karari. Eski kuralin (tur-N-eski) kuponlari sayilmaz."""
    return {t: dict(n=x['biten'], hedef=hedef*max(1, x['biten']//hedef), tuttu=x['kazanan'], bek=round(x.get('bekk', 0), 1), net=x['net'], durum='bekle' if x['biten'] < hedef else 'zarar' if x['net'] < 0 else 'surer') for t, x in T.items() if t in TUR and t != 'kiyas' and not TUR[t].get('kapali')}
