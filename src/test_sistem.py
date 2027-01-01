"""Ajanlarin cevrimdisi testleri: python src/test_sistem.py"""
import time, copy, json, tempfile, types, unittest
from datetime import datetime, timedelta, timezone
import unittest.mock
from itertools import combinations
from math import prod
from unittest import mock
import numpy as np
import bildir, ders
import sistem as s
AN = datetime(2026, 12, 25, 10, tzinfo=timezone.utc)
s.skor.al = lambda lig, ay: []; s.lig.time = s.skor.time = s.kadro.time = types.SimpleNamespace(monotonic=time.monotonic, sleep=lambda x: None); s.gozcu.tara, HABER_TARA = lambda an: ([], {'x': None}), s.gozcu.tara; s.toto.time = s.lig.time; s.toto.ham = lambda u: '{"object": []}'; s.kadro.al = lambda lig, i: {}      # testler internete cikmaz, beklemez


def mac(i, saat, sec, lig=17): return dict(id=f'm{i}', lig=lig, t=(AN + timedelta(hours=saat)).isoformat()[:19], ev=f'E{i}', dep=f'D{i}', sec=sec)
def se(k, p, o, h=None): return dict(k=k, ad=k, p=p, o=o, b=round(p*o - 1, 4), h=h)
def havuz(): return [mac(i, 3 + 11*i, [se('101', .75 - .005*i, 1.17), se('1010', .44, 2.0 + .02*i), se('104', .55, 1.6)]) for i in range(8)] + [mac(i, 4 + i/10, [se('101', .74, 1.18), se('104', .64, 1.35)]) for i in range(10, 16)]
def ver(m=None, eski=False):
    """eski: kural 8'de kapatilan cok macli turler de verilir; kodlari durdugu icin sinanir."""
    K = []
    with mock.patch.object(s, 'TUR', {t: {**T_, 'kapali': False} for t, T_ in s.TUR.items()} if eski else s.TUR): return K, *s.kupon(m or havuz(), K, set(), AN.isoformat(), AN)


class T(unittest.TestCase):
    def test_hesap_elle(self):
        h = s.hesap([.4]*4, [2.2]*4, 2); self.assertEqual((h['kolon'], h['misli'], h['tutar']), (6, 17, 102)); self.assertAlmostEqual(h['p_oder'], 1 - .6**4 - 4*.4*.6**3, 3)
        self.assertAlmostEqual(h['p_kar'], 4*.4**3*.6 + .4**4, 3); self.assertAlmostEqual(h['bek'], .88**2 - 1, 3); self.assertAlmostEqual(h['hepsi'], 17*6*2.2**2, 1)
        d = s.hesap([.7, .8], [1.25, 1.1], 2); self.assertAlmostEqual(d['p_oder'], .56, 4); self.assertAlmostEqual(d['bek'], .56*1.375 - 1, 4); self.assertEqual(d['tutar'], 100)

    def test_kurallar(self):
        K, yeni, bos = ver(eski=True); self.assertEqual(len(K), len(s.TUR), bos); self.assertGreaterEqual(min(k['hesap']['tutar'] for k in K), 100)
        for k in K:
            T_ = s.TUR[k['tur']]; self.assertEqual(len({a['mac'] for a in k['ayak']}), T_['n']); self.assertTrue(all(s.zaman(a['t']) > AN for a in k['ayak']))
            if T_['gun']: self.assertEqual({s.gun(a['t']) for a in k['ayak']}, {k['gun']})
            if T_['p']: self.assertTrue(all(T_['p'][0] <= a['p'] <= T_['p'][1] and T_['o'][0] <= a['o'] <= T_['o'][1] for a in k['ayak']))
        self.assertGreaterEqual(len({s.gun(a['t']) for a in next(k for k in K if k['tur'] == 'kombo')['ayak']}), 2)
        self.assertTrue(all(len(k['ayak']) >= 4 for k in K if k['tur'].startswith('sistem')))

    def test_kural8_tek_mac(self):
        K, _, bos = ver(); self.assertEqual({k['tur']: (len(k['ayak']), k['k']) for k in K}, dict(tek=(1, 1), guvenli=(1, 1), dengeli=(1, 1), t160=(1, 1), t200=(1, 1), kiyas=(2, 2), sis4=(4, 2))); self.assertEqual(bos, {})
        o = {k['tur']: k['ayak'][0]['o'] for k in K}; self.assertTrue(1.55 <= o['t160'] <= 1.75 and 1.9 <= o['t200'] <= 2.2, o); self.assertFalse({'kombo', 'sistem1'} & set(s.kupon([], [], set(), AN.isoformat(), AN)[1]))      # kapali tur 'verilmedi' diye de yazilmaz
        E_ = ver(eski=True)[0]; n = len(E_); once = copy.deepcopy(E_); s.kupon(havuz(), E_, {k['id'] for k in E_}, AN.isoformat(), AN); self.assertEqual(E_, once)      # verilmis cok macli kuponlar yerinde kalir
        S = {a['mac']: [2, 1] for k in E_ for a in k['ayak']}; Kr = s.karne(E_, S)[1]; self.assertLessEqual({'kombo', 'yuksek', 'sistem1'}, set(Kr['tur'])); self.assertEqual(set(s.kapanis.karar(Kr['tur'], s.TUR)), {'tek', 'guvenli', 'dengeli', 't160', 't200', 'sis4'})

    def test_kural9_dortlu_sistem(self):
        M = [mac(i, 3 + 11*i, [se('101', .60 + .01*i, 1.43 + .03*i), se('1010', .59, 1.45)]) for i in range(7)]; K = ver(M)[0]; k = next(k for k in K if k['tur'] == 'sis4'); h = k['hesap']; o = [a['o'] for a in k['ayak']]
        self.assertEqual((len({a['mac'] for a in k['ayak']}), k['k'], k['guven'], k['kural'], h['kolon'], h['tutar']), (4, 2, 'C', s.KURAL, 6, 102)); self.assertTrue(all(1.43 <= x <= 1.65 for x in o), o)
        for uc in combinations([1.43]*4, 3): self.assertGreater(17*sum(a*b for a, b in combinations(uc, 2)), 102)      # en dusuk oranlarda bile 3 mac tutunca zarar yok
        p = [a['p'] for a in k['ayak']]; self.assertAlmostEqual(h['p_kar'], prod(p) + sum(prod(p[:i] + p[i+1:])*(1 - p[i]) for i in range(4)), 3)
        iyi = {'101': [1, 0], '1010': [3, 0]}; kotu = {'101': [0, 3], '1010': [0, 0]}; S = lambda n: {a['mac']: (iyi if i < n else kotu)[a['k']] for i, a in enumerate(k['ayak'])}
        self.assertEqual([s.degerlendir(k, S(n))['durum'] for n in (4, 3, 2, 1)], ['kazandi', 'kazandi', 'kismi', 'kaybetti'])
        n = len(K); s.kupon(M, K, {k['id']}, (AN + timedelta(days=1)).isoformat(), AN + timedelta(days=1)); self.assertFalse([x for x in K[n:] if x['tur'] == 'sis4'])      # oncekisi sonuclanmadan yenisi yok

    def test_kural7_mac_sayisi(self):
        K, *_ = ver([mac(i, 3, [se('101', p, o)]) for i, (p, o) in enumerate([(.84, 1.05), (.80, 1.17), (.75, 1.18), (.69, 1.25), (.68, 1.31), (.66, 1.33), (.61, 1.40)])]); self.assertEqual({k['tur']: k['ayak'][0]['o'] for k in K if k['tur'] in ('tek', 'guvenli', 'dengeli')}, dict(tek=1.05, guvenli=1.18, dengeli=1.33))      # oran araligi disindaki daha yuksek ihtimal alinmaz

    def test_en_dusuk_oran(self):
        f = lambda o: {k['tur'] for k in ver([mac(i, 3 + 8*i, [se('101902', .84, o)]) for i in range(2)] + [mac(5 + i, 3, [se('101902', .84, o)]) for i in range(3)], True)[0]}; self.assertLessEqual({'tek', 'kombo'}, f(1.05)); self.assertFalse(set(s.ISABET) & f(1.04))

    def test_cesit(self):
        M = [mac(i, 3 + i/10, [se('101', .72, 1.20), se('104', .72, 1.19), se('108', .72, 1.22), se('1013', .72, 1.21)]) for i in range(9)]; K, *_ = ver(M)
        z = [k['ayak'][0]['mac'] for k in K if k['tur'] in ('tek', 'guvenli')]; self.assertEqual(len(set(z)), 2)      # esit ihtimalde ayni mac iki kuponda kullanilmaz
        K, *_ = ver([mac(i, 3 + 8*i, [se('101', .72, 1.20), se('104', .72, 1.19), se('1013', .72, 1.21)]) for i in range(9)], True); g = [s.grup(a['k']) for a in next(k for k in K if k['tur'] == 'kombo')['ayak']]; self.assertLessEqual(max(map(g.count, g)), 2)
        self.assertIn('kombo', [k['tur'] for k in ver([mac(i, 3 + 11*i, [se('108', .72, 1.2)]) for i in range(5)], True)[0]])          # tek bahis turu varsa kural gevser

    def test_zorla_doldurmaz_ve_baslamis_mac(self):
        K, yeni, bos = ver([mac(1, 3, [se('101', .75, 1.17)])]); self.assertEqual([k['tur'] for k in K], ['tek']); self.assertLessEqual({'guvenli', 'dengeli', 't160', 't200'}, set(bos))
        self.assertEqual(ver([mac(1, -1, [se('101', .75, 1.17)])])[0], []); self.assertEqual(ver([mac(1, .2, [se('101', .75, 1.17)])])[0], [])

    def test_tek_en_yuksek_ihtimal(self): self.assertEqual(ver([mac(1, 3, [se('101', .72, 1.30)]), mac(2, 3, [se('101', .84, 1.05)])])[0][0]['ayak'][0]['mac'], 'm2')

    def test_zayiflayan_elenir(self): self.assertNotIn('tek', [k['tur'] for k in ver([mac(1, 3, [se('101', .75, 1.17, -.03)])])[0]])

    def test_ayni_gun_tekrar_vermez_ve_kilit(self):
        K, *_ = ver(); n = len(K); y, _ = s.kupon(havuz(), K, {k['id'] for k in K}, AN.isoformat(), AN); self.assertEqual((y, len(K)), ([], n)); self.assertTrue(s.kilit_tamam(K))
        B = copy.deepcopy(K); B[2]['ayak'][0]['o'] = 9; self.assertFalse(s.kilit_tamam(B)); self.assertFalse(s.kilit_tamam(K[:1] + K[2:]))

    def test_degerlendir(self):
        a = lambda i, o: dict(mac=f'm{i}', k='101', o=o); k = dict(k=2, ayak=[a(1, 1.5), a(2, 2.), a(3, 2.5)], hesap=dict(tutar=102, misli=34))
        self.assertAlmostEqual(s.degerlendir(k, dict(m1=[1, 0], m2=[2, 0], m3=[3, 1]))['odeme'], 34*11.75, 2)          # iddaa.com yardim sayfasindaki ornek: 3 + 3,75 + 5
        self.assertEqual(s.degerlendir(k, dict(m1=[0, 0], m2=[0, 1]))['durum'], 'kaybetti'); self.assertEqual(s.degerlendir(k, dict(m1=[1, 0], m2=[1, 0]))['durum'], 'acik')
        self.assertAlmostEqual(s.degerlendir(k, dict(m1='iptal', m2=[1, 0], m3=[0, 0]))['odeme'], 68, 2); self.assertEqual(s.degerlendir(k, dict(m1='iptal', m2=[1, 0], m3=[0, 0]))['durum'], 'kismi')

    def test_tuttu(self):
        for sk, d in (((3, 1), '101 104 108 1010 1012 101902 101903'), ((0, 0), '102 105 109 1011 1013 101902 101904'), ((0, 2), '103 105 108 1011 1013 101903 101904'), ((2, 1), '101 104 108 1010 1013 101902 101903')):
            self.assertEqual({k for S in (*s.PAZAR.values(), s.CS) for k in S if k not in s.CIZGI and k not in s.IY and s.tuttu(k, sk)}, set(d.split()), sk)

    def test_kural10_turler(self):
        """Takim golu, yuksek gol cizgileri ve ilk yari: adi ne diyorsa o sayilir; her cizgide ust ve altin tam biri tutar."""
        from itertools import product as carp
        for h, a, hh, ha in carp(range(6), range(6), range(3), range(3)):
            if hh > h or ha > a: continue
            sk = [h, a, hh, ha]; say = dict(mac=h + a, ev=h, dep=a, iymac=hh + ha, iyev=hh, iydep=ha)
            for k, (kim, c, ust) in s.CIZGI.items(): self.assertEqual(s.tuttu(k, sk), say[kim] > c if ust else say[kim] < c, (k, sk))
            self.assertEqual([s.tuttu(k, sk) for k in ('10208', '10209', '10210', '10300', '10301')], [hh > ha, hh == ha, hh < ha, hh > 0 and ha > 0, hh == 0 or ha == 0])
        ad = {k: x for S in s.PAZAR.values() for k, x in S.items()}; self.assertEqual([ad[k] for k in ('1015', '10226', '10241', '10258', '102221', '10209', '10301')], ['4,5 alt', 'Ev sahibi 1,5 üst', 'Deplasman 0,5 alt', 'İlk yarı 1,5 üst', 'İlk yarı deplasman 0,5 alt', 'İlk yarı sonucu X', 'İlk yarı KG yok'])
        self.assertEqual(len(ad), sum(map(len, s.PAZAR.values()))); self.assertTrue(all(x.startswith('İlk yarı') == (k in s.IY) for k, x in ad.items())); self.assertEqual({s.grup(k) for k in s.IY}, {'ilkyari'}); self.assertEqual(s.grup('10226'), 'gol')
        self.assertEqual({ders.aile(k) for k in s.IY}, {'İlk yarı'}); self.assertEqual([ders.aile(k) for k in ('10224', '10249', '1014', '1019', '101', '101904')], ['Takım golü', 'Takım golü', 'Gol üstü', 'Gol altı', 'Maç sonucu', 'Çifte şans'])
        k = dict(k=1, ayak=[dict(mac='m', k='10259', o=1.3)], hesap=dict(tutar=100, misli=100)); self.assertEqual([s.degerlendir(k, dict(m=x))['durum'] for x in ([3, 1], [3, 1, 1, 0], [3, 1, 2, 0], 'iptal')], ['acik', 'kazandi', 'kaybetti', 'kismi'])      # ilk yari skoru yoksa sonuc uydurulmaz
        self.assertEqual([ders.uzaklik(k, x, s.tuttu) for k, x in (('10259', [4, 1, 2, 1]), ('10226', [0, 2, 0, 0]), ('1014', [1, 1]), ('10300', [2, 2, 0, 0]))], [2, 2, 3, 2])

    def test_kural10_secim(self):
        """Yeni turler Pinnacle'dan olculur, kupona girer; eksik cizgi kullanilmaz."""
        o = dict(pinnacle={'101': {'101': 1.5, '102': 4.4, '103': 6.8}, '10226': {'10226': 1.45, '10227': 2.80}, '10258': {'10258': 2.9}}, iddaa={'101': {'101': 1.32, '102': 4.0, '103': 5.4}, '10226': {'10226': 1.33, '10227': 2.4}, '10258': {'10258': 2.4, '10259': 1.3}})
        x = {z['k']: z for z in s.analiz(dict(alindi=AN.isoformat(), maclar=[dict(id='x', lig=17, t='2026-12-26T12:00:00', ev='A', dep='B', oran=o)]), {})[0]['sec']}; self.assertAlmostEqual(x['10226']['p'] + x['10227']['p'], 1, 3); self.assertEqual(x['10226']['ad'], 'Ev sahibi 1,5 üst'); self.assertNotIn('10259', x)
        K, *_ = ver([mac(1, 3, [se('101', .71, 1.19), se('10241', .78, 1.20)]), mac(2, 3, [se('10301', .80, 1.10)])]); self.assertEqual({k['tur']: k['ayak'][0]['k'] for k in K if k['tur'] in ('tek', 'guvenli')}, dict(tek='10301', guvenli='10241'))

    def test_ilk_yari_skoru(self):
        """Ilk yari skoru gol dakikalarindan okunur; olaylar skoru tutturmazsa yazilmaz ve mac yedek kaynaga kalir."""
        g = lambda dk, t, **x: dict(scoringPlay=True, clock=dict(displayValue=dk), team=dict(id=t), **x); tk = [dict(homeAway='home', team=dict(id='1', displayName='Hull City')), dict(homeAway='away', team=dict(id='2', displayName='Leeds United'))]
        f = lambda s_, *D: s.skor.ilk_yari(dict(competitors=tk, details=list(D)), s_)
        self.assertEqual(f(['2', '1'], g("45'+3'", '1'), g("46'", '1'), g("12'", '2'), dict(yellowCard=True)), [1, 1]); self.assertEqual(f(['0', '0']), [0, 0]); self.assertEqual(f(['1', '0'], g("30'", '2', ownGoal=True)), [1, 0]); self.assertEqual(f(['1', '0'], g("30'", '1', ownGoal=True)), [1, 0])
        self.assertIsNone(f(['2', '0'], g("30'", '1'))); self.assertIsNone(f(['1', '0'], dict(scoringPlay=True, team=dict(id='1')))); self.assertIsNone(s.skor.ilk_yari({}, ['1', '0']))
        e = lambda *D: dict(id='9', date='2026-12-25T05:00Z', status=dict(type=dict(name='STATUS_FULL_TIME', completed=True)), competitions=[dict(details=list(D), competitors=[dict(tk[0], score='2'), dict(tk[1], score='0')])]); a = lambda k: dict(mac='m', lig=17, t='2026-12-25T05:00:00', ev='Hull City', dep='Leeds United', k=k, p=.7, o=1.2); L = lambda *A: [dict(k=1, tur='tek', hesap=dict(tutar=100, misli=100), ayak=[x]) for x in A]
        def yap(K, *D): S = {}; s.skor.isle(K, S, AN, lambda *z: [e(*D)], 0, IY=s.IY); return S
        tam = (g("10'", '1'), g("70'", '1')); self.assertEqual(yap(L(a('10259')), *tam), {'m': [2, 0, 1, 0]}); self.assertEqual(yap(L(a('101')), *tam[:1]), {'m': [2, 0]}); self.assertEqual(yap(L(a('101'), a('10259'), a('101')), *tam[:1]), {})      # ayni macta biri ilk yari isterse eksik skor yazilmaz
        V = dict(skor=dict(m=[2, 0, 1, 0], x='iptal')); self.assertEqual([bildir.skor_yaz(V, dict(mac=m, ad=ad)) for m, ad in (('m', 'İlk yarı 1,5 üst'), ('m', 'MS 2'), ('x', 'MS 2'), ('y', 'MS 2'))], [', skor 2-0, ilk yarı 1-0', ', skor 2-0', '', ''])

    def test_sonuc(self):
        K = [dict(k=1, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t=t, k='102', p=.5, o=2.) for m, t in (('a', '2026-12-25T05:00:00'), ('b', '2026-12-25T09:00:00'), ('c', '2026-12-20T09:00:00'), ('d', '2026-12-25T06:00:00'))])]; S = {}; q = []
        p = lambda a, b: dict(participant1Score=a, participant2Score=b)
        def g(i): q.append(i); return dict(scores=dict(periods=dict(p1=p(1, 0), p2=p(0, 1), fulltime=p(1, 1), result=p(2, 1)))) if i == 'a' else None
        self.assertEqual(s.sonuc(K, S, AN, 9, g), (3, 1)); self.assertEqual(S, dict(a=[1, 1, 1, 0], c='iptal')); self.assertNotIn('b', q)     # b hala oynaniyor; ilk yari skoru da yazilir
        self.assertEqual(s.sonuc(K, {}, AN, 1, g)[0], 1)
        q.clear(); t = '2026-12-25T05:00:00'; K = [dict(k=2, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t=t, k='103', p=p_, o=1.2) for m, p_ in (('z', .9), ('a', .6))])]; self.assertEqual(s.sonuc(K, {}, AN, 9, g)[0], 1); self.assertEqual(q, ['a'])      # once zayif secim; kupon yatti, 'z' icin hak harcanmaz

    def test_bozuk_skor_digerlerini_durdurmaz(self):
        p = lambda a, b: dict(participant1Score=a, participant2Score=b); K = [dict(k=1, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t='2026-12-20T09:00:00', k='101', p=p_, o=1.2)]) for m, p_ in (('celiski', .5), ('eksik', .6), ('hata', .7), ('iyi', .8))]
        def g(i):
            if i == 'hata': raise RuntimeError('OddsPapi 400')
            return dict(scores=dict(periods=dict(p1=p(1, 0) if i != 'eksik' else {}, p2=p(0, 0), fulltime=p(2, 0) if i == 'celiski' else p(1, 0))))
        S = {}; L = []; self.assertEqual(s.sonuc(K, S, AN, 9, g, L), (4, 3)); self.assertEqual(S, dict(iyi=[1, 0, 1, 0])); self.assertEqual([x[0] for x in L], ['celiski', 'eksik', 'hata'])
        with self.assertRaises(RuntimeError): s.sonuc(K, {}, AN, 9, lambda i: g('hata'))      # her istek basarisizsa sorun geneldir

    def test_espn_skor(self):
        """ESPN'den yalniz emin olunan, 90 dakikada bitmis mac yazilir; digerleri yedek kaynaga kalir."""
        o = lambda i, ev, dep, t='2026-12-25T05:00:00', lig=17: dict(mac=i, lig=lig, t=t, ev=ev, dep=dep, k='101', p=.7, o=1.2); k = lambda *A: [dict(k=1, tur='tek', hesap=dict(tutar=100, misli=100), ayak=[a]) for a in A]
        e = lambda ev, dep, h, a, d='STATUS_FULL_TIME', b=True, t='2026-12-25T05:00Z': dict(id=ev, date=t, status=dict(type=dict(name=d, completed=b)), competitions=[dict(competitors=[dict(homeAway='home', team=dict(displayName=ev), score=h), dict(homeAway='away', team=dict(displayName=dep), score=a)])])
        L = [e('Santa Clara', 'Estrela', '2', '1'), e('Hull City', 'Leeds United', '0', '5'), e('Fulham', 'Arsenal', '1', '1', 'STATUS_SECOND_HALF', False), e('Real Madrid', 'Ajax', '3', '2', 'STATUS_FINAL_AET'), e('Everton', 'Chelsea', None, '1'), dict(bozuk=1)]; q = []
        K = k(o('a', 'Santa Clara Azores', 'Estrela Amadora'), o('b', 'Hull City', 'Leeds United'), o('c', 'Fulham FC', 'Arsenal FC'), o('d', 'Real Madrid', 'AFC Ajax'), o('e', 'Everton FC', 'Chelsea FC'), o('f', 'Porto', 'Nacional'), o('g', 'Lyon', 'Nice', '2026-12-25T08:30:00'), o('h', 'Lyon', 'Nice', '2026-12-01T08:30:00'))
        S = dict(b=[9, 9]); n, suren, h = s.skor.isle(K, S, AN - timedelta(hours=1), lambda *z: q.append(z) or L, 0); self.assertEqual((n, S, suren, h), (1, dict(a=[2, 1], b=[9, 9]), {'c'}, None)); self.assertEqual(q, [('eng.1', '202612')])      # yazilmis skor degismez; yeni ve cok eski mac sorulmaz
        def kapali(*z): raise OSError('x')
        S = {}; n, suren, h = s.skor.isle(K, S, AN, kapali, 0); self.assertEqual((n, S, suren), (0, {}, set())); self.assertIn('yedek', h)
        def ret(kod):
            def g(lig, ay):
                q.append((lig, ay))
                if lig == 'eng.1': raise s.skor.urllib.error.HTTPError('', kod, '', None, None)
                return L
            return g
        K2 = k(o('a', 'Santa Clara Azores', 'Estrela Amadora'), o('b', 'Hull City', 'Leeds United', '2026-12-01T03:00:00', 52)); an2 = datetime(2026, 12, 5, tzinfo=timezone.utc); K2[0]['ayak'][0]['t'] = '2026-12-01T05:00:00'
        for kod, n_ in ((404, 3), (403, 1)): q.clear(); self.assertIn(str(kod), s.skor.isle(K2, {}, an2, ret(kod), 0)[2]); self.assertEqual(len(q), n_)      # 404 yalniz o ligi atlar, 403'te kaynaga yuklenilmez; ay basinda onceki aya da bakilir
        q.clear(); s.sonuc(k(o('c', 'x', 'y'), o('d', 'x', 'y')), {}, AN, 9, lambda i: q.append(i), suren={'c'}); self.assertEqual(q, ['d'])      # suren maca hak harcanmaz

    def test_espn_eslesme(self):
        m = lambda ev, dep, dk=0: dict(ev=[ev], dep=[dep], t=AN + timedelta(minutes=dk)); f = lambda ev, dep, L: s.skor.bul(dict(t=AN.isoformat()[:19], ev=ev, dep=dep), L); A = m('Paris FC', 'Lyon'); B = m('Paris Saint-Germain', 'Nice')
        self.assertIs(f('Paris FC', 'Olympique Lyon', [A, B]), A); self.assertIs(f('Paris Saint Germain', 'OGC Nice', [A, B]), B); self.assertIsNone(f('Lyon', 'Paris FC', [A, B]))      # ev ve deplasman ters: eslesmez
        self.assertIsNone(f('Paris FC', 'Lyon', [m('Paris FC', 'Lyon', 60*20)])); self.assertIsNotNone(f('Paris FC', 'Lyon', [m('Paris FC', 'Lyon', 60)])); self.assertIsNone(f('Paris FC', 'Lyon', [A, dict(A)]))      # belirsizse eslesmez
        for a, b in (('Inter Milano', 'Internazionale'), ('Nacional da Madeira', 'C.D. Nacional'), ('Amed Sportif Faaliyetler', 'Amed SFK'), ('FC Copenhagen', 'F.C. København'), ('Erzurumspor FK', 'Erzurum BB')): self.assertGreaterEqual(s.skor.benzer(a, [b]), .85)

    def test_ayni_gun_iki_kez_sorulmaz(self):
        K = [dict(k=1, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t='2026-12-25T05:00:00', k='101', p=.5, o=1.2)]) for m in 'ab']; q = []; L = ['a']
        self.assertEqual(s.sonuc(K, {}, AN, 9, lambda i: q.append(i), sorulan=L), (1, 2)); self.assertEqual((q, L), (['b'], ['a', 'b']))
        def hata(i): raise RuntimeError('x')
        L = []; self.assertEqual(s.sonuc(K[:1], {}, AN, 9, hata, sorulan=L), (1, 1)); self.assertEqual(L, [])      # yanit gelmediyse ayni gun yeniden denenir

    def test_son_calisma_skor_sorar(self):
        """Gunun ilk calismasi mac bitmeden olduysa sonuc ayni gun, --son calismasinda islenir; gunluk skor siniri asilmaz."""
        import contextlib, io, json, tempfile
        from pathlib import Path
        from unittest import mock
        p = lambda a, b: dict(participant1Score=a, participant2Score=b); q = []; saat = [None]
        class Saat(datetime):
            @classmethod
            def now(cls, tz=None): return saat[0]
        def al(uc, **z):
            if uc == 'scores': q.append(z['fixtureId']); return None if z['fixtureId'] == 'm0' else dict(scores=dict(periods=dict(p1=p(1, 0), p2=p(1, 0), fulltime=p(2, 0))))
            return []
        g0 = datetime(2026, 12, 25, 22, 22, tzinfo=timezone.utc); K = []      # Turkiye'de 26 Aralik 01.22
        for i in range(20): k = dict(id=f'k{i}', tur='tek', kural=6, gun='2026-12-25', verildi='2026-12-25T01:00:00+00:00', k=1, guven='B', ayak=[dict(mac=f'm{i}', lig=17, t='2026-12-25T19:30:00', ev='A', dep='B', k='101', ad='MS 1', p=.7 + i/100, o=1.2, h=None)], hesap=s.hesap([.7], [1.2], 1), onceki=K[-1]['kilit'] if K else ''); k['kilit'] = s.ozet(k); K.append(k)
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(s, 'R', Path(t)), mock.patch.object(s, 'D', Path(t)/'d'), mock.patch.object(s, 'al', al), mock.patch.object(s.skor, 'al', mock.Mock(side_effect=OSError())), mock.patch.object(s, 'kota', lambda: (79 + len(q), 250)), mock.patch.object(s, 'datetime', Saat):      # ESPN kapali: yedek kaynak eskisi gibi calisir
            s.yaz(s.D/'kuponlar.json', K); S = lambda: s.oku('sonuclar.json', {})
            saat[0] = g0; self.assertEqual(s.main(son=True), 0); self.assertEqual((q, S()), ([], {}))                       # tam calisma, mac daha bitmedi
            saat[0] = g0 + timedelta(hours=8); self.assertEqual(s.main(son=True), 0); self.assertEqual((len(q), len(S())), (12, 11))      # ayni gun islendi; 'm0' skoru henuz yok
            saat[0] = g0 + timedelta(hours=12); self.assertEqual(s.main(son=True), 0); self.assertEqual(len(q), 12)         # gunluk 12 siniri dolu, 'm0' yeniden sorulmaz
            saat[0] = g0 + timedelta(hours=24); self.assertEqual(s.main(son=True), 0); self.assertEqual((len(S()), q.count('m0')), (19, 2)); self.assertEqual(s.oku('kuponlar.json', []), K)

    def test_bozuk_mac_atlanir(self):
        import json, tempfile
        from pathlib import Path
        from unittest import mock
        O = lambda S, L: dict(outcomes={k: {'players': {'0': dict(price=x, active=True)}} for k, x in zip(S, L)}); b = lambda *x: dict(markets={'101': O(('101', '102', '103'), x)})
        def ver_(n, boz):
            I = [dict(fixtureId=f'm{i}', tournamentId=52, startTime='2026-12-26T12:00:00.000Z', participant1Id=2*i, participant2Id=2*i + 1, bookmakerOdds=dict(iddaa=b(1.32, 4., 5.4))) for i in range(5)]; P = [dict(m, bookmakerOdds=dict(pinnacle=b(1.5, 4.4, 6.8))) for m in I]
            for m in I[:n]: boz(m)
            with tempfile.TemporaryDirectory() as t, mock.patch.object(s, 'D', Path(t)), mock.patch.object(s, 'al', lambda uc, **q: [] if uc != 'odds-by-tournaments' or q['tournamentIds'] != s.GRUP[0] else I if q['bookmaker'] == 'iddaa' else P):
                (Path(t)/'takimlar.json').write_text(json.dumps({str(i): f'T{i}' for i in range(10)}), encoding='utf-8'); return s.veri()
        for boz in (lambda m: m.pop('startTime'), lambda m: m.update(startTime='x'), lambda m: m.pop('participant1Id'), lambda m: m.update(participant1Id=99), lambda m: m['bookmakerOdds']['iddaa'].update(markets=None), lambda m: m['bookmakerOdds']['iddaa']['markets']['101']['outcomes']['101'].pop('players')):
            v = ver_(1, boz); self.assertEqual((len(v['maclar']), v['atlanan']), (4, 1)); self.assertEqual(s.saglam(v, s.analiz(v, {})), [])
        A0 = s.analiz(ver_(0, None), {}); v = ver_(2, lambda m: m['bookmakerOdds']['iddaa'].update(bookmakerFixtureId='34232' if m['fixtureId'] == 'm0' else 'x/y')); A = s.analiz(v, {}); self.assertEqual({m['id']: m.get('no') for m in A}, dict(m0='34232', m1=None, m2=None, m3=None, m4=None)); self.assertEqual([{x: y for x, y in m.items() if x != 'no'} for m in A], A0)      # iddaa mac numarasi yalniz panele gider, secimler ayni kalir
        v = ver_(3, lambda m: m.pop('startTime')); self.assertIn('okunamadı', ' '.join(s.saglam(v, s.analiz(v, {})))); self.assertEqual(ver_(0, None)['atlanan'], 0)      # cogu bozuksa kupon verilmez

    def test_lig(self):
        """Puan durumu, form, istatistik, arsiv ve sezon sonu tahmini elle hesaplanan kucuk ligle ayni."""
        lg = s.lig; tk = [f'{i}' for i in range(18)]; st = lambda a, b, c: [dict(name='totalShots', displayValue=a), dict(name='shotsOnTarget', displayValue=b), dict(name='wonCorners', displayValue=c)]
        def e(i, ev, dep, h, a, gun='2026-10-01', d='STATUS_FULL_TIME', sut='10'): return dict(id=i, date=f'{gun}T15:00Z', status=dict(type=dict(name=d, completed=True)), competitions=[dict(details=[dict(yellowCard=True, team=dict(id=ev))], competitors=[dict(homeAway='home', team=dict(id=ev, displayName=f'Takim {ev}', shortDisplayName=f'T{ev}'), score=str(h), statistics=st(sut, '4', '6')), dict(homeAway='away', team=dict(id=dep, displayName=f'Takim {dep}'), score=str(a), statistics=st(sut, '2', '3'))])])
        A = lg.bos(2026); self.assertEqual(lg.ekle(A, 'eng.1', [e('a', '1', '2', 2, 0), e('b', '2', '1', 1, 1, '2026-10-08'), e('c', '1', '3', 0, 1, '2026-10-15', 'STATUS_POSTPONED'), e('d', '1', '2', 5, 5, '2026-05-01'), e('e', '1', '2', 9, 0, '2026-12-01'), dict(bozuk=1)]), 3)
        x, y = lg.tablo(A, 'eng.1', {}); self.assertEqual((x['ad'], x['o'], x['p'], x['ag'], x['yg'], x['f'], x['ev'], x['dp']), ('Takim 1', 2, 4, 3, 1, 'GB', [1, 0, 0], [0, 1, 0])); self.assertEqual((y['p'], y['f']), (1, 'MB')); self.assertNotIn('son', x)      # ayni eslemenin ikincisi (play-off) sayilmaz
        self.assertEqual(x['st'], [10, 3, 4.5, .5, 10, 3, 4.5, .5]); B = lg.bos(2026); lg.ekle(B, 'eng.1', [e('a', '1', '2', 2, 0, sut='0')]); self.assertIsNone(lg.tablo(B, 'eng.1', {})[0]['st'])      # girilmemis istatistik 0 sayilmaz
        A = lg.bos(2026); n = 0
        for i in range(18):
            for j in range(18):
                if i != j and (i + j) % 3 == 0: n += 1; lg.ekle(A, 'tur.1', [e(f'{i}-{j}', tk[i], tk[j], 3 if i < j else 0, 0 if i < j else 2, f'2026-{9 + n % 3:02d}-{1 + n % 27:02d}')])
        T_ = lg.tablo(A, 'tur.1', {}); self.assertEqual(len(T_), 18); self.assertAlmostEqual(sum(x['son'][3] for x in T_), 1, 2); self.assertAlmostEqual(sum(x['son'][5] for x in T_), 3, 2); ust, alt = (next(x for x in T_ if x['i'] == i) for i in ('0', '17')); self.assertGreater(ust['gu'][0], alt['gu'][0]); self.assertGreater(ust['son'][0], alt['son'][0])
        self.assertTrue(all(x['son'][1] <= x['son'][0] <= x['son'][2] and x['p'] <= x['son'][1] for x in T_))
        A['ad'].update({'0': 'Galatasaray', '1': 'Besiktas'}); LG, SM, E = lg.ozet(A, [dict(id='m', lig=52, ev='Galatasaray Istanbul', dep='Olmayan', t='')]); self.assertEqual(E, {'m': ['0', None]}); self.assertEqual(len(SM['0']), 5); self.assertGreater(SM['0'][0][0], SM['0'][-1][0]); self.assertEqual(set(LG), {52})
        C = lg.devir(A, datetime(2027, 8, 1, tzinfo=timezone.utc)); self.assertEqual((C['yil'], C['mac'], set(C['on'])), (2027, {}, {'tur.1'})); self.assertIs(lg.devir(A, AN), A); json.dumps(C)

    def test_lig_istekleri(self):
        """Biten ay bir kez, bu ay gunde bir kez; calisma basina sinir; ilk redde durur."""
        lg = s.lig; q = []; A = lg.bos(2026); g = lambda lig, ay: q.append((lig, ay)) or []
        self.assertEqual(lg.topla(A, AN, g, {('tur.1', '202612'): []}), (30, 23, None)); self.assertNotIn(('tur.1', '202612'), q); self.assertEqual({a for _, a in q[:8]}, {'202612'})
        self.assertEqual(lg.topla(A, AN, g)[:2], (23, 0)); self.assertEqual(lg.topla(A, AN, g)[:2], (0, 0)); self.assertEqual(len(q), len(set(q)))
        q.clear(); self.assertEqual(lg.topla(A, AN + timedelta(days=1), g)[:2], (9, 0)); q.clear(); lg.topla(A, datetime(2027, 1, 8, tzinfo=timezone.utc), g); self.assertEqual({a for _, a in q}, {'202612', '202701'}); q.clear(); lg.topla(A, datetime(2027, 1, 9, tzinfo=timezone.utc), g); self.assertEqual({a for _, a in q}, {'202701'})      # biten ay, bittikten sonra bir kez daha alinir
        def red(lig, ay): q.append(1); raise s.skor.urllib.error.HTTPError('', 403, '', None, None)
        q.clear(); n, eksik, h = lg.topla(lg.bos(2026), AN, red); self.assertEqual((n, len(q), eksik), (1, 1, 54)); self.assertIn('403', h)

    def test_lig_hatasi_kuponu_durdurmaz(self):
        u = s.muhafiz({'Lig': dict(ok=False, mesaj='x'), 'Veri': dict(ok=True, mesaj='')}, dict(alindi=AN.isoformat()), [], {}, None, AN, 0, []); self.assertEqual([x['d'] for x in u], ['sari'])

    def test_arsiv_sifreleme(self):
        import sifre; from pathlib import Path; p = 'deneme-parolasi-uzun'
        with tempfile.TemporaryDirectory() as t, tempfile.TemporaryDirectory() as t2, unittest.mock.patch.object(sifre, 'TUR', 1000):
            r, r2 = Path(t), Path(t2); (r/'data/sistem').mkdir(parents=True); (r/'panel').mkdir(); (r/'panel/veri.js').write_text('window.VERI={};', encoding='utf-8'); (r/'data/sistem/kuponlar.json').write_text('[]', encoding='utf-8'); a = '{"ad":"Beşiktaş"}'; [(r/'data/sistem'/x).write_text(a, encoding='utf-8') for x in sifre.ARSIV]
            sifre.kapat(p, r); x = (r/'arsiv.enc').read_text(); sifre.kapat(p, r); self.assertEqual((r/'arsiv.enc').read_text(), x); self.assertNotIn('arsiv.json', json.loads(sifre.coz((r/'kayit.enc').read_text(), p)))      # icerik ayniysa dosya yeniden yazilmaz
            for f in ('kayit.enc', 'arsiv.enc'): (r2/f).write_bytes((r/f).read_bytes())
            sifre.ac(p, r2); self.assertEqual([(r2/'data/sistem'/x).read_text(encoding='utf-8') for x in sifre.ARSIV], [a, a]); (r2/'arsiv.enc').unlink(); sifre.ac(p, r2)

    def test_haber(self):
        """Yalniz dogru takima, dogru konuya; bozuk ya da tehlikeli akis kabul edilmez."""
        g = s.gozcu; rss = lambda *L: ('<rss><channel>' + ''.join(f'<item><title>{b}</title><description>{o}</description><link>{u}</link><pubDate>{t}</pubDate></item>' for b, o, u, t in L) + '</channel></rss>').encode(); z = 'Fri, 25 Dec 2026 08:00:00 GMT'
        H = g.ayikla(rss(('Arsenal striker ruled out for three weeks with hamstring injury', '', 'https://x/1', z), ('Arsenal women injury blow', '', 'https://x/2', z), ('Chelsea win', 'No injuries.', 'https://x/3', z), ('Leeds beat Fulham', '', 'javascript:alert(1)', z), ('Arsenal eski', '', 'https://x/4', 'Fri, 04 Dec 2026 08:00:00 GMT')), 'BBC', 'en', AN); self.assertEqual([h['u'][-1] for h in H], ['1', '2', '3'])
        M = {'a': ('Arsenal', 'Chelsea', AN + timedelta(days=1)), 'uzak': ('Arsenal', 'Lyon', AN + timedelta(days=9)), 'basladi': ('Arsenal', 'Lyon', AN - timedelta(hours=1))}; C = g.isle({}, H, M, AN); self.assertEqual(set(C), {'a'}); self.assertEqual([(x['ta'], x['ko'], x['kesin']) for x in C['a']], [('e', 'sakat', True), ('d', 'genel', False)])
        self.assertEqual(g.isle(C, [], M, AN + timedelta(hours=3)), C); self.assertEqual(g.isle(C, [], M, AN + timedelta(hours=23, days=5)), {}); self.assertEqual(g.isle(C, H, M, AN), C)      # akistan dusen haber kalir, tekrar etmez, mac baslayinca silinir
        H = g.ayikla(rss(('Arsenal and Chelsea draw after red card', '', 'https://x/5', z), ('Aldershot sack player', 'Arsenal have sacked their coach. Lyon too.', 'https://x/6', z)), 'BBC', 'en', AN); self.assertEqual([(x['ta'], x['ko'], x['kesin'], x['u'][-1]) for x in g.isle({}, H, M, AN)['a']], [('?', 'ceza', False, '5')])      # iki takima yazilan tek satir; basligi ilgisiz haber atilir
        with self.assertRaises(ValueError): g.ayikla(b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', 'x', 'en', AN)
        def ac(q, timeout): raise OSError('x')
        H, h = HABER_TARA(AN, ac); self.assertEqual(H, []); self.assertTrue(all(h.values())); self.assertNotIn('Google', ' '.join(g.KAYNAK))

    def test_kadro(self):
        kd = s.kadro; o = lambda i, st, kir=0: dict(starter=st, athlete=dict(id=i, displayName=f'O{i}'), stats=[dict(name='redCards', value=kir)]); T_ = lambda t, ilk, yedek=(), kir=(): dict(team=dict(id=t), roster=[o(i, True, i in kir) for i in ilk] + [o(i, False) for i in yedek]); D_ = dict(rosters=[]); q = []
        B = list(range(100, 111)); ars = s.lig.bos(2026); ars['mac'] = {f'm{n}': ['eng.1', f'2026-12-{10 + n}T15:00', '1', '2', 1, 0, *[None]*8] for n in range(6)}; K = {f'm{n}': dict(rosters=[T_('1', list(range(1, 12))), T_('2', B)]) for n in range(6)}
        K['m5'] = dict(rosters=[T_('1', [*range(3, 12), 20, 21], [2], [3]), T_('2', B)]); k = kd.bos(); g = lambda lig, i: q.append(i) or K[i]; M = [(AN + timedelta(days=1), ['1', None]), (AN + timedelta(days=9), ['3', '4'])]
        self.assertEqual(kd.topla(k, ars, M, AN, g, en_cok=2), (2, 3, None)); self.assertEqual(kd.topla(k, ars, M, AN, g), (3, 0, None)); self.assertEqual(kd.topla(k, ars, M, AN, g)[0], 0); self.assertEqual(sorted(q), ['m1', 'm2', 'm3', 'm4', 'm5'])      # mac basina bir istek, yalniz son 5
        x = kd.takim(k, ars, '1', 'eng.1'); self.assertEqual((x['n'], x['y'], x['k'], len(x['d'])), (5, ['O1'], ['O3'], 11)); self.assertEqual(kd.takim(k, ars, '1', 'uefa.champions')['k'], []); self.assertIsNone(kd.takim(k, ars, '9', 'eng.1'))      # O2 yedekte: eksik sayilmaz
        ars['mac']['m6'] = ['eng.1', '2026-12-24T15:00', '1', '2', 1, 0, *[None]*8]; self.assertEqual(kd.takim(k, ars, '1', 'eng.1')['y'], [])      # en yeni macin kadrosu bilinmiyor
        def red(lig, i): q.append(i); raise s.skor.urllib.error.HTTPError('', 403, '', None, None)
        q.clear(); n, kalan, h = kd.topla(kd.bos(), ars, M, AN, red); self.assertEqual((n, len(q), kalan), (1, 1, 5)); self.assertIn('403', h); self.assertEqual(kd.cevir(D_), ({}, {}))
        kd.eskit(k, ars, AN + timedelta(days=48)); self.assertEqual(set(k['m']), {'m3', 'm4', 'm5'}); self.assertNotIn('?', [a for a in k['ad'].values()])
        e = dict(id='77', date='2026-12-26T12:00Z', status=dict(type=dict(name='STATUS_SCHEDULED', completed=False)), competitions=[dict(competitors=[dict(homeAway='home', team=dict(displayName='Fulham')), dict(homeAway='away', team=dict(displayName='Arsenal'))])]); A = [dict(id='x', lig=17, t='2026-12-26T12:00:00', ev='Fulham FC', dep='Arsenal FC')]; k = kd.bos(); q.clear(); f = lambda l, a: q.append(a) or [e]
        kd.kimlik(k, A, AN, f); kd.kimlik(k, A + [dict(A[0], id='y', ev='Yok')], AN, f); self.assertEqual((k['e'], q), ({'x': ['eng.1', '77']}, ['202612'])); kd.kimlik(k, [], AN, f); self.assertEqual(k['e'], {})      # ayni gun ikinci kez sorulmaz
        k['e'] = {'x': ['eng.1', '77'], 'z': ['eng.1', '78']}; q.clear(); K['m5']['rosters'][0].update(homeAway='away', formation='4-4-2'); K['m5']['rosters'][1]['homeAway'] = 'home'; A2 = [dict(A[0], t=(AN + timedelta(minutes=60)).isoformat()[:19]), dict(A[0], id='z', t=(AN + timedelta(minutes=95)).isoformat()[:19])]
        z = kd.ilk11(k, A2, AN, lambda l, i: q.append(i) or K['m5'], ara=0); self.assertEqual((set(z), q), ({'x'}, ['77'])); self.assertEqual((z['x']['dep']['diz'], z['x']['dep']['O'][0], z['x']['dep']['O'][-1], len(z['x']['ev']['O'])), ('4-4-2', ['3', 'O3', True], ['2', 'O2', False], 11)); self.assertEqual((kd.ilk11(k, A2, AN, lambda l, i: {}, ara=0), kd.ilk11(k, A2, AN, red, ara=0)), ({}, {}))      # yalniz son 80 dakika; aciklanmadiysa ya da kaynak kapaliysa bos

    def test_kapanis(self):
        kp = s.kapanis; t = AN - timedelta(hours=4); z = lambda dk, o, ak=True: dict(createdAt=(t + timedelta(minutes=dk)).isoformat()[:19] + '.123Z', price=o, active=ak); v = lambda *L: dict(bookmakers=dict(pinnacle=dict(markets={'101': dict(outcomes={k: dict(players={'0': x}) for k, x in zip(('101', '102', '103'), L)})})))
        iyi = v([z(-600, 2.), z(-2, 1.5), z(1, 9.), z(-1, 7., False)], [z(-5, 4.4)], [z(-3, 6.8)]); C = kp.coz(iyi, t, s.PAZAR, s.CS); self.assertAlmostEqual(C['101'] + C['102'] + C['103'], 1, 3); self.assertGreater(C['101'], .6); self.assertAlmostEqual(C['101902'], C['101'] + C['102'], 3)      # mac ici ve kapali fiyat kullanilmaz
        self.assertEqual(kp.coz(v([z(-600, 1.5)], [z(-600, 4.4)], [z(-600, 6.8)]), t, s.PAZAR, s.CS), {}); self.assertEqual(kp.coz(None, t, s.PAZAR, s.CS), {})
        a = lambda i, o=1.2: dict(mac=i, t=t.isoformat()[:19], k='101', p=.6, o=o); K = [dict(tur='tek', ayak=[a('a')]), dict(tur='guvenli', ayak=[a('a', 1.3), a('b')]), dict(tur='kiyas', ayak=[a('c')])]; q = []; KP = {}
        g = lambda i: q.append(i) or (iyi if i != 'b' else None)
        for _ in range(5): kp.topla(KP, K, AN, g, s.PAZAR, s.CS)
        self.assertEqual((q.count('a'), q.count('b')), (1, 3)); O = kp.ozet(K, KP); self.assertEqual((O['hepsi']['n'], O['tek']['n'], O['kiyas']['n']), (1, 1, 1)); self.assertAlmostEqual(O['hepsi']['har'], C['101'] - .6, 3); self.assertAlmostEqual(O['hepsi']['deg'], 1.2*C['101'] - 1, 3); self.assertIsNone(O['hepsi']['hp'])
        def hata(i): q.append(i); raise RuntimeError('OddsPapi 429')
        q.clear(); self.assertEqual(kp.topla({}, K, AN, hata, s.PAZAR, s.CS)[:2], (0, 3)); self.assertEqual(len(q), 1); self.assertEqual(kp.topla({}, [dict(ayak=[dict(a('d'), t=(AN + timedelta(hours=1)).isoformat()[:19])])], AN, hata, s.PAZAR, s.CS), (0, 0, None))
        def kisit(i):       # ucretsiz plan: bitmemis macin gecmisi kapali
            q.append(i)
            if i == 'u': raise RuntimeError('OddsPapi 403: {"error":{"code":"RESTRICTED_ACCESS"}}')
            return iyi
        m = lambda i, saat: dict(ayak=[dict(a(i), t=(AN - timedelta(hours=saat)).isoformat()[:19])]); q.clear(); KP = {}; self.assertEqual(kp.topla(KP, [m('u', 2.5), m('a', 4), m('y', 1)], AN, kisit, s.PAZAR, s.CS), (1, 1, None)); self.assertEqual((q, set(KP)), (['u', 'a'], {'a'}))      # oynanan mac istenmez, uzayan mac bitenleri engellemez ve hakki yanmaz
        q.clear(); KP = {}; r = kp.topla(KP, [m('u', 30)], AN, kisit, s.PAZAR, s.CS); self.assertIn('alınamadı', r[2]); self.assertEqual(KP, {'u': {'n': 1}})      # bir gun sonra hala kapaliysa soylenir
        T_ = lambda n, net: dict(verilen=n, biten=n, kazanan=5, tutar=1, net=net, bek=0, bekk=4.); r = kp.karar({'tek': T_(99, -9), 'guvenli': T_(100, -9), 'dengeli': T_(130, 9), 'guvenli-2-eski': T_(200, -9), 'kiyas': T_(200, -9)}, s.TUR); self.assertEqual({k: x['durum'] for k, x in r.items()}, dict(tek='bekle', guvenli='zarar', dengeli='surer'))
        E_ = [dict(tur='guvenli', ayak=[a('a'), a('b')]), dict(tur='guvenli', ayak=[a('a')])]; z = kp.ozet(E_, {'a': {'101': .7}, 'b': {'101': .5}}, s.TUR); self.assertEqual((z['guvenli']['n'], z['guvenli-2-eski']['n'], z['hepsi']['n']), (1, 2, 2))      # eski ikili yeni tek macin satirina karismaz

    def test_toto_kupon_hesabi(self):
        """Kupon secimi ve tutma ihtimali, butun birlesimleri tek tek deneyen ayri hesapla ayni."""
        import itertools; t = s.toto; r = np.random.default_rng(3)
        for en in (1, 6, 12, 32):
            P = r.dirichlet((2, 1.5, 1.5), 5); H = [k for n in (1, 2, 3) for k in itertools.combinations(range(3), n)]; en_iyi = max(np.prod([P[j][list(k)].sum() for j, k in enumerate(L)]) for L in itertools.product(H, repeat=5) if np.prod([len(k) for k in L]) <= en)
            self.assertAlmostEqual(np.prod([P[j][list(k)].sum() for j, k in enumerate(t.sec(P, en))]), en_iyi, 9)
        P = r.dirichlet((3, 2, 2), 15); L = t.sec(P, 32); self.assertAlmostEqual(t.olc(P, L)['p15'], np.prod([P[j][list(k)].sum() for j, k in enumerate(L)]), 9)
        S = [int(x) for x in r.integers(0, 3, 15)]; S = [k[0] if j < 13 else x for j, (k, x) in enumerate(zip(L, S))]; say = {}
        for k in itertools.product(*L): n = sum(a == b for a, b in zip(k, S)); say[n] = say.get(n, 0) + 1
        self.assertEqual(t.tutan(L, S), {n: say[n] for n in (15, 14, 13, 12) if n in say})
        self.assertEqual(t.sec([[.9, .05, .05]], 2, {0: {0}}), [(0, 1)])                                  # haberi olan taraf tek basina yazilmaz
        self.assertEqual(t.kazanc({14: 1, 12: 2}, {'14': [3, 100000.], '12': [98, 500.]}), round(75000 - .2*(75000 - 66935) + 2*490))

    def test_toto_parcali_kupon(self):
        """Ayni kolonla dort kucuk kupon tek buyuk kupondan daha sik 12+ bilmeli; sinir, haber kurali, 15 hesabi ve eski kupon bicimi."""
        import itertools; t = s.toto; r = np.random.default_rng(5); P = r.dirichlet((5, 2.5, 3), 15); L = t.parcala(P, 32, {0: {0, 2}}); self.assertEqual(L, t.parcala(P, 32, {0: {0, 2}})); self.assertEqual(len(L), t.PARCA)
        self.assertTrue(all(np.prod([len(k) for k in b]) <= 32//t.PARCA and b[0] not in ((0,), (2,)) for b in L)); L = t.parcala(P, 32); a, b = t.olc_hepsi(P, L), t.olc_hepsi(P, [t.sec(P, 32)]); self.assertGreater(a['p12'], b['p12']); self.assertAlmostEqual(b['p12'], t.olc(P, t.sec(P, 32))['p12'], 2)
        K_ = {k for x in L for k in itertools.product(*x)}; self.assertAlmostEqual(a['p15'], sum(np.prod([P[j][i] for j, i in enumerate(k)]) for k in K_), 9); self.assertEqual(a['kolon'], sum(np.prod([len(k) for k in x]) for x in L))      # ayni kolon iki kuponda olsa da ihtimal bir kez sayilir
        S = [x[0] for x in L[0]]; self.assertEqual(t.tutan_hepsi(L, S)[15], sum(all(i in k for i, k in zip(S, x)) for x in L)); self.assertEqual(t.parcalar(dict(s=['1', '10'])), [[(0,), (0, 1)]])
        M = [dict(e=str(j), d='x', p=[round(float(v), 4) for v in p], ky='guc') for j, p in enumerate(P)]; C, _ = t.kuponla(M)
        with mock.patch.object(t, 'parcala', side_effect=AssertionError): self.assertIs(t.kuponla(M, dict(mac=M, kupon=C))[0], C)      # ihtimal degismediyse yeniden hesaplanmaz

    def test_toto_akisi(self):
        """Taslak tazelenir, kapanisa 30 saat kala kilitlenir, sonra degismez; sonuc ve ikramiye bir kez yazilir; kaynak bozulursa eldeki kalir."""
        t = s.toto; AN = datetime(2026, 12, 30, 9, tzinfo=timezone.utc); E = [f'Takim{chr(65 + i)}lar' for i in range(15)]; D_ = [f'{chr(65 + i)*2}spor {chr(90 - i)*3}' for i in range(15)]; son = [None]; istek = []; od = dict(fifteenWinCount=0, fifteenWinPrize=0, fourteenWinCount=2, fourteenWinPrize=9000, thirteenWinCount=9, thirteenWinPrize=900, twelveWinCount=99, twelveWinPrize=90)
        sayfa = lambda y: ''.join(f'<div class="match tr"><div class="names"><span>{e}</span><span class="vs">-</span><span>{d}</span></div>' + ''.join(f'<div class="pick s{k} " style="x"><span class="s">{k}</span><span class="p">{v}%</span></div>' for k, v in zip('1X2', y)) + '</div>' for e, d in zip(E, D_))
        kal = [sayfa((60, 25, 15))]
        def ac(u):
            istek.append(u)
            if 'sportotokazan' in u: return kal[0]
            if 'GameRound?' in u: return json.dumps(dict(object=[dict(id=7, name='26. Oyun Programı', roundCloseDate='2027-01-01T22:55:00')]))
            if 'GetGameMatches' in u: return json.dumps(dict(object=[dict(match=dict(homeTeam=dict(name=e), awayTeam=dict(name=d), date='2027-01-02T18:00:00', fullTimeWin=son[0])) for e, d in zip(E, D_)]))
            return json.dumps(dict(object=od))
        pin = [dict(id='m0', t='2027-01-02T15:00:00', ev=E[0], dep=D_[0], p=np.array([.5, .3, .2]))]; T = {}; g = lambda an, haber={}: t.guncelle(T, pin, None, haber, AN.isoformat(), an, {'m0'}, ac)
        self.assertIsNone(g(AN)); r = T['7']; self.assertFalse(r['kesin']); self.assertEqual([x['ky'] for x in r['mac'][:2]], ['pinnacle', 'kalabalik']); self.assertEqual((r['mac'][0]['id'], r['mac'][0]['p'], r['mac'][0]['k'], len(r['kupon'])), ('m0', [.5, .3, .2], [.6, .25, .15], 3)); json.dumps(T)
        n = len(istek); kal[0] = '<html>'; self.assertIn('Kalabalık', g(AN + timedelta(hours=1))); self.assertEqual((len(istek) - n, len(T['7']['kupon']), T['7']['mac'][1]['ky']), (3, 3, 'kalabalik'))      # sayfa acilmadi: son bilinen yuzdeler kalir
        T.clear(); g(AN + timedelta(hours=1)); self.assertEqual((T['7']['kupon'], T['7']['mac'][1]['ky']), (None, 'yok')); self.assertIn('14 maç', T['7']['neden'])      # 1 taninan mac yetmez: kupon yok
        kal[0] = sayfa((60, 25, 15)); hb = {'m0': [dict(ta='e', ko='sakat', kesin=True, t=(AN + timedelta(hours=1)).isoformat())]}; self.assertIsNone(g(AN + timedelta(hours=35), hb)); r = T['7']; self.assertTrue(r['kesin']); self.assertEqual(r['mac'][0]['uy'], ['1']); self.assertTrue(all(len(x[0]) > 1 or x[0] != '1' for x in r['kupon']['kucuk']['l']))
        a = json.dumps(T); kal[0] = sayfa((10, 25, 65)); g(AN + timedelta(hours=40)); self.assertEqual(json.dumps(T), a)      # kilitli kupon degismez
        son[0] = 1; self.assertIsNone(g(AN + timedelta(days=5))); r = T['7']; self.assertEqual((r['odul']['14'], r['mac'][0]['s']), ([2, 9000.], 0)); z = t.ozet(T, AN + timedelta(days=5)); self.assertEqual((z['acik'], len(z['biten']), z['biten'][0]['dogru']['kucuk'][0]), ([], 1, 15)); self.assertGreater(z['biten'][0]['kaz']['kucuk'], 0)
        n = len(istek); g(AN + timedelta(days=6)); self.assertEqual(len(istek) - n, 1)                                        # bitmis hafta yeniden sorulmaz
        def kapali(u): raise OSError('kapali')
        a = json.dumps(T); self.assertIn('alınamadı', t.guncelle(T, [], None, {}, None, AN, (), kapali)); self.assertEqual(json.dumps(T), a)

    def test_toto_kaynak_denetimi(self):
        t = s.toto; L = [dict(e=f'{chr(65 + i)*5}', d=f'{chr(90 - i)*5}', t='2027-01-02T18:00:00+03:00', s=None, noter=False) for i in range(15)]; pin = [dict(id=str(i), t='2027-01-02T15:00:00', ev=x['e'], dep=x['d'], p=np.array([.7, .2, .1])) for i, x in enumerate(L)]
        ters = [(x['e'], x['d'], np.array([.1, .2, .7])) for x in L]; self.assertTrue(all('k' not in x for x in t.tahta(L, pin, None, {}, None, ters))); self.assertTrue(all('k' in x for x in t.tahta(L, pin, None, {}, None, [(e, d, q[::-1]) for e, d, q in ters])))      # karismis yuzdeler atilir
        self.assertEqual(t.kalabalik_esle(L, [('Baska', 'Hafta', 0)]*15), {})
        p = t.uclu(1.6, 1.1); self.assertAlmostEqual(p.sum(), 1); self.assertGreater(p[0], p[2])

    def test_sure_siniri(self):      # kaynak cok yavassa ajan kendini durdurur, kalan is sonraki calismaya kalir
        import kadro as kd, kapanis as kp, lig; from unittest import mock; AN = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        def yavas():
            s = [0.]
            def f(*a): s[0] += 50; return s[0]
            return f
        q = []; ars = dict(yil=2026, ay={}, mac={}, tk={})
        with mock.patch.object(lig.time, 'monotonic', yavas()): self.assertEqual((lig.topla(ars, AN, lambda l, a: q.append(a) or [], ara=0)[0], len(q)), (2, 2))
        q = []; K = [dict(tur='g', ayak=[dict(mac=str(i), t='2026-12-30T12:00:00', k='ms1', p=.5, o=2.) for i in range(9)])]
        with mock.patch.object(kp.time, 'monotonic', yavas()): self.assertEqual((kp.topla({}, K, AN, lambda i: q.append(i) or {}, {}, {})[1], len(q)), (7, 2))
        q = []; M = [(AN + timedelta(days=1), ['1', '2'])]
        with mock.patch.object(kd.time, 'monotonic', yavas()), mock.patch.object(kd, 'son_maclar', lambda a, x: [(f'{x}{i}', ['eng.1', '2026-12-20T12:00']) for i in range(4)]): self.assertEqual((kd.topla(kd.bos(), {}, M, AN, lambda l, i: q.append(i) or {}, ara=0)[1], len(q)), (6, 2))

    def test_yeni_ajanlar_kuponu_degistirmez(self):
        """Haber, Kadro ve Kapanis tumden bozulsa da ayni kuponlar cikar ve yayin durmaz."""
        import contextlib, io; from pathlib import Path; from unittest import mock
        O = lambda S, L: dict(outcomes={k: {'players': {'0': dict(price=x, active=True)}} for k, x in zip(S, L)}); b = lambda *x: dict(markets={'101': O(('101', '102', '103'), x)}); t0 = (datetime.now(timezone.utc) + timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        F = lambda w: [dict(fixtureId=f'm{i}', tournamentId=52, startTime=t0, participant1Id=2*i, participant2Id=2*i + 1, bookmakerOdds={w: b(1.32, 4., 5.4) if w == 'iddaa' else b(1.33 + i/100, 5.4, 9.8)}) for i in range(4)]
        al = lambda uc, **q: [] if uc != 'odds-by-tournaments' or q['tournamentIds'] != s.GRUP[0] else F(q['bookmaker']); C = []
        for boz in (0, 1):
            with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()), contextlib.ExitStack() as x:
                for a in (mock.patch.object(s, 'R', Path(t)), mock.patch.object(s, 'D', Path(t)/'d'), mock.patch.object(s, 'al', al), mock.patch.object(s, 'kota', lambda: (79, 250)), mock.patch.object(s, 'time', types.SimpleNamespace(monotonic=time.monotonic, sleep=lambda x: None, time=lambda: 0))): x.enter_context(a)
                if boz:
                    for m, a in ((s.gozcu, 'tara'), (s.kadro, 'kimlik'), (s.kapanis, 'topla'), (s.toto, 'guncelle')): x.enter_context(mock.patch.object(m, a, mock.Mock(side_effect=ValueError('bozuk'))))
                s.yaz(s.D/'takimlar.json', {str(i): f'T{i}' for i in range(8)}); kod = s.main(); v = json.loads((s.R/'panel/veri.js').read_text(encoding='utf-8')[12:-1]); self.assertEqual(kod, 0, v['uyari']); C.append([(k['id'], [(a['mac'], a['k'], a['p'], a['o']) for a in k['ayak']]) for k in v['kupon']]); self.assertEqual([a for a, y in v['ajan'].items() if not y['ok']], ['Haber', 'Kadro', 'Kapanış', 'Toto'] if boz else [])
        self.assertTrue(C[0]); self.assertEqual(C[0], C[1])

    def test_kapi_ve_muhafiz(self):
        o = lambda a, b: dict(pinnacle={'101': dict(zip(('101', '102', '103'), a))}, iddaa={'101': dict(zip(('101', '102', '103'), b))}); m = dict(id='x', lig=17, t='2026-12-26T12:00:00', ev='A', dep='B')
        v = dict(alindi=AN.isoformat(), maclar=[dict(m, oran=o((1.5, 4.4, 6.8), (1.32, 4.0, 5.4)))]); A = s.analiz(v, {}); self.assertEqual(s.saglam(v, A), []); self.assertAlmostEqual(sum(x['p'] for x in A[0]['sec']), 1, 3)
        k = dict(v, maclar=[dict(m, oran=o((1.5, 4.4, 6.8), (5.4, 4.0, 1.32)))]); self.assertTrue(s.saglam(k, s.analiz(k, {}))); self.assertTrue(s.saglam(dict(v, maclar=[]), []))
        d = dict(Veri=dict(ok=True, mesaj='')); g = lambda dr, an: [x['d'] for x in s.muhafiz(dr, v, [], {}, (10, 250), an, 0, [])]
        self.assertEqual(g(d, AN), []); self.assertIn('kirmizi', g(d, AN + timedelta(hours=30))); self.assertIn('kirmizi', g(dict(Veri=dict(ok=False, mesaj='x')), AN))

    def test_cifte_sans(self):
        o = lambda c: dict(pinnacle={'101': {'101': 1.5, '102': 4.4, '103': 6.8}}, iddaa={'101': {'101': 1.32, '102': 4.0, '103': 5.4}, '101902': c}); f = lambda c: {x['k']: x for x in s.analiz(dict(alindi=AN.isoformat(), maclar=[dict(id='x', lig=17, t='2026-12-26T12:00:00', ev='A', dep='B', oran=o(c))]), {})[0]['sec']}
        r = f({'101902': 1.05, '101903': 1.10, '101904': 2.2}); self.assertAlmostEqual(r['101902']['p'], r['101']['p'] + r['102']['p'], 3); self.assertAlmostEqual(r['101903']['p'], r['101']['p'] + r['103']['p'], 3); self.assertAlmostEqual(r['101904']['p'], r['102']['p'] + r['103']['p'], 3)
        self.assertNotIn('101902', f({'101902': 1.6})); self.assertNotIn('101902', f({})); self.assertEqual(s.grup('101902'), 'sonuc')           # karismis oran kullanilmaz

    def test_en_yuksek_ihtimal(self):
        M = [mac(i, 3 + i/10, [se('101', .70, 1.30), se('101902', .82 - i/100, 1.10)] if i < 3 else [se('1010', .70, 1.30)] if i < 6 else [se('1013', .81, 1.10), se('104', .80, 1.11)]) for i in range(12)]
        K, *_ = ver(M); k = next(k for k in K if k['tur'] == 'tek'); self.assertEqual(k['ayak'][0]['p'], .82); self.assertEqual(k['kural'], 10)
        K, *_ = ver([mac(i, 3 + 11*i, [se('101902', .50, 1.9), se('1010', .45, 1.9)]) for i in range(8)], True); self.assertIn('sistem1', [k['tur'] for k in K]); self.assertFalse([a for k in K for a in k['ayak'] if a['k'] in s.CS and k['tur'] not in s.ISABET])      # sistem kuponuna cifte sans girmez

    def test_zayif_gunde_kupon_yok(self):
        t = [k['tur'] for k in ver([mac(i, 3 + 11*i, [se('101', .67, 1.3), se('1010', .67, 1.3)]) for i in range(8)] + [mac(20 + i, 4, [se('101', .67, 1.3), se('1010', .67, 1.3)]) for i in range(6)])[0]]; self.assertFalse(set(s.ISABET) & set(t))

    def test_ana_calisma(self):
        import contextlib, io, tempfile, json
        from pathlib import Path
        eski = {x: getattr(s, x) for x in ('R', 'D', 'al', 'kota')}; q = []
        def al(uc, **z): q.append(uc); return []
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            try:
                s.R = Path(t); s.D = s.R/'data/sistem'; s.al = al; s.kota = lambda: (10, 250); oku = lambda: json.loads((s.R/'panel/veri.js').read_text(encoding='utf-8')[12:-1])
                self.assertEqual(s.main(son=True), 0); v = oku(); self.assertEqual((v['calisma'], [x['d'] for x in v['uyari']]), ('tam', ['sari'])); self.assertTrue(q)      # sabah atlanmis: son kontrol tam calismaya doner; mac yoklugu kirmizi degil
                q.clear(); self.assertEqual(s.main(son=True), 0); self.assertEqual((oku()['calisma'], q), ('son', []))
            finally: [setattr(s, x, y) for x, y in eski.items()]

    def test_bos_liste_yeniden_istenir(self):
        """Gece bos gelen oran listesi ayni gun yeniden istenir; dolu liste, 4 saatten yeni deneme ve azalan hak istek harcamaz."""
        import contextlib, io, json, tempfile
        from pathlib import Path
        from unittest import mock
        q = []; saat = [None]; hak = [95]; dolu = [False]
        class Saat(datetime):
            @classmethod
            def now(cls, tz=None): return saat[0]
        def veri(onbellek=False): q.append(1); return dict(alindi=saat[0].isoformat(timespec='seconds'), maclar=[dict(id='m1')] if dolu[0] else [], atlanan=0, pin=[])
        g0 = datetime(2026, 12, 9, 22, 23, tzinfo=timezone.utc)      # Turkiye'de 10 Aralik 01.23
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(s, 'R', Path(t)), mock.patch.object(s, 'D', Path(t)/'d'), mock.patch.object(s, 'veri', veri), mock.patch.object(s, 'analiz', lambda v, H: []), mock.patch.object(s, 'saglam', lambda v, A: []), mock.patch.object(s, 'al', mock.Mock(side_effect=RuntimeError())), mock.patch.object(s.skor, 'al', mock.Mock(side_effect=OSError())), mock.patch.object(s, 'kota', lambda: (hak[0], 250)), mock.patch.object(s, 'datetime', Saat):
            def git(saat_, **z): saat[0] = g0 + timedelta(hours=saat_); q.clear(); s.main(**{'son': True, **z}); return len(q), json.loads((Path(t)/'panel/veri.js').read_text(encoding='utf-8')[12:-1])['calisma']
            self.assertEqual(git(0), (1, 'tam')); self.assertEqual(git(3), (0, 'son'))                       # 4 saat dolmadi
            e = s.oku('anlik.json', None); s.yaz(s.D/'anlik.json', {**e, 'sorulan': ['x']})
            hak[0] = 170; self.assertEqual(git(8), (0, 'son')); hak[0] = 95                                  # kalan hak ay sonuna ancak yeter
            self.assertEqual(git(8), (1, 'tam')); self.assertEqual(s.oku('anlik.json', None)['sorulan'], ['x'])      # gunluk skor siniri sifirlanmaz
            dolu[0] = True; self.assertEqual(git(12), (1, 'tam')); self.assertEqual(git(18), (0, 'son'))     # liste doldu: bir daha istenmez
            self.assertEqual(git(24), (1, 'tam'))                                                            # ertesi gun her zamanki gibi

    def test_baglanti_yeniden(self):
        import papi, io, tempfile
        from pathlib import Path
        from unittest import mock
        n = []
        def ac(u, timeout):
            n.append(1)
            if len(n) < 3: raise TimeoutError()
            return io.BytesIO(b'[1]')
        with tempfile.TemporaryDirectory() as t, mock.patch.object(papi, 'C', Path(t)), mock.patch.object(papi, 'anahtar', lambda: 'GIZLI'), mock.patch.object(papi.urllib.request, 'urlopen', ac), mock.patch.object(papi.time, 'sleep', lambda x: None):
            self.assertEqual(papi.al('x'), [1]); n[:] = [-9]*0
            with mock.patch.object(papi.urllib.request, 'urlopen', mock.Mock(side_effect=OSError('GIZLI'))), self.assertRaises(RuntimeError) as h: papi.al('y')
            self.assertNotIn('GIZLI', str(h.exception))

    def test_son_izni(self):
        """Cok calismali gunlerde son kontrol, oran isteklerinin ve yeniden denemelerin payini yiyemez."""
        an = lambda g: datetime(2027, 1, g, 12, tzinfo=timezone.utc); self.assertTrue(s.son_izni(250, an(1))); self.assertTrue(s.son_izni(8, an(31))); self.assertFalse(s.son_izni(7, an(31)))
        for g in range(1, 32):
            n = 31 - g + 1; kalan = 250
            while s.son_izni(kalan, an(g)): kalan -= 2      # en pahali son kontrol 2 istek
            self.assertGreaterEqual(kalan, s.ORAN_ISTEK*n + min(s.SON_PAY, 3*n) + n - 2, g)      # sinirda yapilan son kontrol en cok 2 eksiltir
            if s.son_izni(kalan + 2, an(g)): self.assertTrue(s.butce(kalan + 2, an(g))[1], g)      # eski sinirdan gevsek olamaz

    def test_butce(self):
        self.assertEqual(s.butce(225, AN), (12, True)); self.assertEqual(s.butce(41, AN), (1, False)); self.assertEqual(s.butce(38, AN), (0, False)); self.assertEqual(s.butce(8, AN), (0, False))
        self.assertEqual(s.butce(8, datetime(2026, 12, 31, 6, tzinfo=timezone.utc)), (4, True))      # ayin son gunu: oran istekleri ayrilir
        kalan = 250                                                                       # en yogun ay: her gun oranlar + izin verilen tum skorlar + 2 son kontrol; hak ay sonuna yetmeli
        for g in range(1, 32):
            b, i = s.butce(kalan, datetime(2026, 12, g, 6, tzinfo=timezone.utc)); self.assertGreaterEqual(kalan, s.ORAN_ISTEK, g); kalan -= s.ORAN_ISTEK + b + 2*i; self.assertGreaterEqual(kalan, 0, g)

    def test_son_kontrol(self):
        K, *_ = ver([mac(i, 3, [se('101', .75, 1.17)]) for i in range(3)]); AN = globals()['AN'] + timedelta(hours=1.5); ilk = copy.deepcopy(K); o = lambda x: {'players': {'0': dict(price=x, active=True)}}; q = []
        def g(l): q.append(l); return [dict(fixtureId=f'm{i}', bookmakerOdds=dict(pinnacle=dict(markets={'101': dict(outcomes={'101': o(1.6), '102': o(4.), '103': o(5.5)})}))) for i in range(3)]
        Sn = {}; n, z, _ = s.son_kontrol(Sn, K, {}, AN, True, g); self.assertEqual(len(q), 1); self.assertEqual((n, z), (len(Sn), len(Sn))); self.assertGreater(n, 0); self.assertLess(next(iter(Sn.values()))['p'], .65)
        self.assertEqual(s.son_isle({}, K, {}, [dict(id='m0', sec=[dict(k='101', p=.6)])], AN - timedelta(hours=1)), (0, 0))      # kupon verilirken gorulen oran 'son kontrol' sayilmaz
        self.assertEqual(K, ilk); self.assertEqual(s.son_kontrol({}, K, {}, AN, False, g)[0], 0); self.assertEqual(s.son_kontrol({}, K, {}, AN + timedelta(hours=9), True, g)[0], 0); self.assertEqual(len(q), 1)
        V = dict(uyari=[], son=Sn, skor={}, uretildi=AN.isoformat(), kupon=[dict(k, sonuc=dict(durum='acik')) for k in K]); self.assertIn('Zayıflayan', bildir.metin(V, True)); self.assertIn('pas geçmek', bildir.metin(dict(V, uretildi=K[0]['verildi']))); self.assertIsNone(bildir.metin(dict(V, son={}), True))

    def test_bildirim_yalniz_yeni(self):
        K, *_ = ver([mac(i, 3, [se('101', .75, 1.17)]) for i in range(3)]); e = dict(K[0], id='onceki', verildi=(AN - timedelta(hours=9)).isoformat()); V = lambda L, t: dict(uyari=[], son={}, skor={}, uretildi=t.isoformat(), kupon=[dict(k, sonuc=dict(durum='acik')) for k in L])
        n = sum(k['tur'] != 'kiyas' for k in K); self.assertEqual(e['verildi'][:10], AN.isoformat()[:10]); self.assertIn(f'{n} yeni', bildir.metin(V([e] + K, AN + timedelta(minutes=1)))); self.assertIsNone(bildir.metin(V(K, AN + timedelta(hours=2))))      # ayni UTC gunundeki onceki kupon yeni sayilmaz

    def test_bildirim_sonuc(self):
        """Biten kuponlar bir kez, tutarlariyla yazilir; kiyas kuponu ve bu calismada bitmeyenler yazilmaz."""
        import contextlib, io, json, tempfile
        from pathlib import Path
        from unittest import mock
        class Saat(datetime):
            @classmethod
            def now(cls, tz=None): return datetime(2026, 12, 26, 6, tzinfo=timezone.utc)
        a = lambda m, k, ad, o: dict(mac=m, lig=17, t='2026-12-25T19:30:00', ev='Ev' + m, dep='Dep' + m, k=k, ad=ad, p=.7, o=o, h=None); K = []
        for i, (tur, ayak, kk) in enumerate([('tek', [a('1', '101', 'MS 1', 1.2)], 1), ('guvenli', [a('1', '101', 'MS 1', 1.2), a('2', '101', 'MS 1', 1.3)], 2), ('kiyas', [a('1', '101', 'MS 1', 1.2), a('2', '101', 'MS 1', 1.3)], 2), ('tek', [a('9', '101', 'MS 1', 1.2)], 1)]):
            k = dict(id=f'k{i}', tur=tur, kural=6, gun='2026-12-25', verildi='2026-12-25T01:00:00+00:00', k=kk, guven='B', ayak=ayak, hesap=s.hesap([.7]*len(ayak), [x['o'] for x in ayak], kk), onceki=K[-1]['kilit'] if K else ''); k['kilit'] = s.ozet(k); K.append(k)
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(s, 'R', Path(t)), mock.patch.object(s, 'D', Path(t)/'d'), mock.patch.object(s, 'al', lambda uc, **z: []), mock.patch.object(s.skor, 'al', mock.Mock(side_effect=OSError())), mock.patch.object(s, 'kota', lambda: (10, 250)), mock.patch.object(s, 'datetime', Saat):
            def git(S): s.yaz(s.D/'sonuclar.json', S); s.main(); return json.loads((Path(t)/'panel/veri.js').read_text(encoding='utf-8')[12:-1])
            s.yaz(s.D/'kuponlar.json', K); s.yaz(s.D/'sonuclar.json', {})
            with mock.patch.object(s.skor, 'isle', lambda K_, S, an, al, **_: (S.update({'1': [2, 0], '2': [1, 1]}) or (2, set(), None)) if K_ and K_[0].get('id') == 'k0' else (0, set(), None)): s.main(); V = json.loads((Path(t)/'panel/veri.js').read_text(encoding='utf-8')[12:-1])
            self.assertEqual(V['biten'], ['k0', 'k1', 'k2']); m = bildir.metin(V, True).split('\n')
            self.assertEqual(m[-3:], ['2 sanal kupon sonuçlandı, toplam -80 TL:', '✅ Günün tek maçı (25.12): tuttu, +20 TL', '❌ Günlük ikili (25.12): yattı, -100 TL. Yatan: Ev2 - Dep2 (MS 1, skor 1-1)'])
            V = git({'1': [2, 0], '2': [1, 1]}); self.assertEqual((V['biten'], bildir.sonuclar(V)), ([], []))      # ayni sonuc ikinci kez yazilmaz
            cok = dict(V, biten=[f'x{i}' for i in range(40)], kupon=[dict(V['kupon'][1], id=f'x{i}') for i in range(40)]); self.assertLess(len(bildir.metin(cok, True)), 4000)      # Telegram siniri 4096 harf
            self.assertIn('ve 28 kupon daha', bildir.metin(cok, True)); self.assertEqual(bildir.sonuclar({k: x for k, x in V.items() if k != 'biten'}), [])

    def test_yedek(self):
        """Gunde bir yedek, son 14 kalir; bozuk, yanlis parolali ya da kupon kaybetmis kayit yedeklenmez ve eskileri silmez."""
        import json, tempfile, sifre, yedek
        from pathlib import Path
        from unittest import mock
        K, *_ = ver(); p = 'deneme-parolasi-uzun'; kapali = lambda K_, q=p: sifre.sifrele(json.dumps({'kuponlar.json': json.dumps(K_), 'sonuclar.json': '{}'}), q)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(sifre, 'TUR', 1000):
            y = Path(t)/'yedek'; ad = lambda: [f.name for f in yedek.liste(y)]; m = kapali(K[:2])
            for i in range(20): yedek.ekle(m if i < 19 else kapali(K), y, p, AN + timedelta(days=i))
            self.assertEqual(len(ad()), 14); son = ad(); self.assertEqual(son[-1], f'kayit-{s.gun((AN + timedelta(days=19)).isoformat())}.enc'); self.assertIn('zaten', yedek.ekle('bozuk', y, p, AN + timedelta(days=19)))
            zincir = copy.deepcopy(K); zincir[0]['ayak'][0]['o'] = 9.9
            for kotu in ('bozuk', kapali(K, 'baska-bir-parola-uzun'), kapali(zincir), kapali(K[:1]), sifre.sifrele('{}', p)):
                with self.assertRaises(RuntimeError): yedek.ekle(kotu, y, p, AN + timedelta(days=20))
            self.assertEqual(ad(), son); (y/'baska.txt').write_text('x'); yedek.ekle(kapali(K), y, p, AN + timedelta(days=21)); self.assertTrue((y/'baska.txt').exists()); self.assertEqual(len(ad()), 14)
            sifre.ac(p, Path(t)) if (Path(t)/'kayit.enc').write_text((y/ad()[-1]).read_text()) else None; self.assertEqual(json.loads((Path(t)/'data/sistem/kuponlar.json').read_text(encoding='utf-8')), K)      # yedekten geri donus

    def test_dene(self):
        n = []; dr = {}
        def f():
            n.append(1)
            if len(n) == 1: raise RuntimeError('x')
            return 5, 'ok'
        self.assertEqual(s.dene(dr, 'a', f), 5); self.assertEqual((dr['a']['ok'], dr['a']['deneme']), (True, 2))

    def test_karne_eski_kural_ayri(self):
        K, *_ = ver(eski=True); E_ = []
        for t, n in (('guvenli', 3), ('guvenli', 2), ('dengeli', 4), ('dengeli', 3)): e = copy.deepcopy(next(k for k in K if k['tur'] == 'kombo')); e.update(id=f'{t}{n}', tur=t, ayak=e['ayak'][:n], k=n); E_.append(e)
        S = {a['mac']: [2, 1] for k in K for a in k['ayak']}; T_ = s.karne(K + E_, S)[1]['tur']      # eski kurallarin cok macli gunluk kuponlari yeni tek maclarla toplanmaz
        self.assertEqual({t: x['verilen'] for t, x in T_.items() if t[:7] in ('guvenli', 'dengeli')}, {'guvenli': 1, 'dengeli': 1, 'guvenli-3-eski': 1, 'guvenli-2-eski': 1, 'dengeli-4-eski': 1, 'dengeli-3-eski': 1}); self.assertEqual(sum(x['verilen'] for x in T_.values()), len(K) + 4)

    def test_ders_uzaklik_ve_yorum(self):
        u = lambda k, h, a: ders.uzaklik(k, [h, a], s.tuttu)
        self.assertEqual([u('101', 1, 1), u('101', 0, 2), u('102', 3, 0), u('104', 0, 0), u('104', 2, 0), u('105', 2, 1), u('1012', 1, 0), u('1013', 3, 2), u('101903', 1, 1), u('101902', 0, 2)], [1, 3, 3, 2, 1, 1, 3, 2, 1, 2])
        a = lambda m, k, p, o=1.3: dict(mac=m, lig=17, t='2026-12-25T19:30:00', ev='E' + m, dep='D' + m, k=k, ad=k, p=p, o=o, h=None); S = {'1': [2, 2], '2': [3, 0], '3': 'iptal'}
        def yap(ayak, kk=None): k = dict(id='x', tur='kombo', k=kk or len(ayak), ayak=ayak, hesap=s.hesap([x['p'] for x in ayak], [x['o'] for x in ayak], kk or len(ayak))); return ders.yorum(k, s.degerlendir(k, S), S, {'1': {'101': .55, '1013': .76}}, s.tuttu)
        y = yap([a('1', '101', .65)]); self.assertEqual((y['et'], y['l']), ('Kıl payı', [dict(u=1, h=-.1)])); self.assertIn('%65 iken maç başında %55', ' '.join(y['c'])); self.assertIn('Oran aleyhimize', ' '.join(y['c'])); self.assertIn('yaklaşık 4 tanesi yatar', ' '.join(y['c']))
        y = yap([a('1', '1013', .75), a('2', '101', .8)]); self.assertIn('işaret yoktu', ' '.join(y['c'])); self.assertNotIn('aleyhimize', ' '.join(y['c'])); self.assertEqual(yap([a('1', '101', .6), a('2', '103', .6)])['et'], '2 seçim yattı')
        self.assertNotIn('işaret yoktu', ' '.join(yap([a('2', '103', .6)])['c']))      # kapanisi bilinmeyen mac icin hukum verilmez
        self.assertEqual(yap([a('2', '101', .8)])['c'][0], 'Seçim tuttu.'); self.assertIn('Şansın payı', yap([a('2', '101', .1, 9)])['c'][1]); self.assertEqual(yap([a('3', '101', .8)])['et'], 'Maç iptal')
        self.assertIn('ödeme yatırılanın altında', ' '.join(yap([a('1', '101', .5, 1.5), a('2', '101', .5, 1.5), a('2', '1010', .5, 1.5)], 2)['c'])) ; self.assertIn('2 tane gerekiyordu', ' '.join(yap([a('1', '101', .5, 1.5), a('2', '103', .5, 1.5), a('2', '101', .5, 1.5)], 2)['c']))

    def test_ders_izleme(self):
        X = lambda n, t, lig=17: [(dict(mac=f'm{i}', k='101', p=.7, o=1.3, lig=lig), i < t) for i in range(n)]; d = lambda *z: {x['ad']: x['d'] for x in ders.izle(X(*z), s.LIG)}['Maç sonucu']
        self.assertEqual([d(20, 0), d(60, 42), d(60, 33), d(120, 84), d(120, 76), d(120, 60)], ['erken', 'olagan', 'izle', 'olagan', 'izle', 'oneri'])      # az sonucta hukum yok; belirgin sapma ancak 100 secimde oneri olur
        ayni = [(dict(a, mac=f'm{i//4}'), r) for i, (a, r) in enumerate(X(120, 66))]; self.assertEqual(({x['ad']: x['d'] for x in ders.izle(X(120, 66), s.LIG)}['Maç sonucu'], {x['ad']: x['d'] for x in ders.izle(ayni, s.LIG)}['Maç sonucu']), ('oneri', 'izle'))      # ayni mactaki secimler ayri kanit sayilmaz
        D = dict(tek=dict(n=100, hedef=100, durum='zarar'), kombo=dict(n=7, hedef=100, durum='bekle'), yuksek=dict(n=9, hedef=100, durum='bekle')); r = ders.kararlar(ders.izle(X(120, 60), s.LIG), D, s.TUR); self.assertTrue(any('sınayalım mı' in x for x in r['l'])); self.assertIn('Günün tek maçı 100 sonuçta zararda', r['l'][-1]); self.assertIn('Yüksek oran: 9 / 100', r['not_'])

    def test_ders_butun(self):
        K, *_ = ver(); S = {a['mac']: [2, 1] for k in K[:-1] for a in k['ayak']}; E, Kr = s.karne(K, S); once = copy.deepcopy((K, E, S)); r = ders.degerlendir(K, E, S, {}, s.TUR, s.LIG, s.kapanis.karar(Kr['tur'], s.TUR), AN + timedelta(days=3), s.tuttu)
        self.assertEqual((K, E, S), once); self.assertEqual(set(r['k']), {i for i, x in E.items() if x['durum'] != 'acik'}); self.assertEqual(r['gen']['sec'], len({(a['mac'], a['k']) for k in K if k['tur'] != 'kiyas' for a in k['ayak'] if a['mac'] in S})); self.assertEqual(sum(h['n'] for h in r['hafta']), r['gen']['n']); self.assertEqual(r['gen']['don'], [0, 0, 0, 0]); json.dumps(r)
        self.assertEqual([h['h'] for h in r['hafta']], sorted({h['h'] for h in r['hafta']}, reverse=True)); self.assertEqual(ders.pazartesi('2026-12-27T22:30:00').isoformat(), '2026-12-28')      # Turkiye saatiyle pazartesi 01.30
        b = ders.degerlendir([], {}, {}, {}, s.TUR, s.LIG, {}, AN, s.tuttu); self.assertEqual((b['hafta'], b['izle'], b['karar']), ([], [], dict(l=[], not_=None)))

    def test_ders_hatasi_yayini_durdurmaz(self):
        self.assertIn('Değerlendirme', s.BILGI); dr = {}; s.dene(dr, 'Değerlendirme', lambda: 1/0); u = s.muhafiz(dr, dict(alindi=AN.isoformat()), [], {}, None, AN, 0, []); self.assertEqual([x['d'] for x in u], ['sari'])

    def test_karne_tekrar_saymaz(self):
        K, *_ = ver(); S = {a['mac']: [2, 1] for k in K for a in k['ayak']}; E, r = s.karne(K, S); self.assertEqual(r['mac'], len({a['mac'] for k in K if k['tur'] != 'kiyas' for a in k['ayak']})); self.assertTrue(all(e['durum'] != 'acik' for e in E.values()))


if __name__ == '__main__': unittest.main()
