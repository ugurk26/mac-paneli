"""Ajanlarin cevrimdisi testleri: python src/test_sistem.py"""
import copy, unittest
from datetime import datetime, timedelta, timezone
import sistem as s
AN = datetime(2026, 12, 25, 10, tzinfo=timezone.utc)


def mac(i, saat, sec, lig=17): return dict(id=f'm{i}', lig=lig, t=(AN + timedelta(hours=saat)).isoformat()[:19], ev=f'E{i}', dep=f'D{i}', sec=sec)
def se(k, p, o, h=None): return dict(k=k, ad=k, p=p, o=o, b=round(p*o - 1, 4), h=h)
def havuz(): return [mac(i, 3 + 11*i, [se('101', .75 - .005*i, 1.17), se('1010', .44, 2.0 + .02*i), se('104', .55, 1.6)]) for i in range(8)] + [mac(i, 4 + i/10, [se('101', .74, 1.18), se('104', .64, 1.35)]) for i in range(10, 16)]
def ver(m=None): K = []; return K, *s.kupon(m or havuz(), K, set(), AN.isoformat(), AN)


class T(unittest.TestCase):
    def test_hesap_elle(self):
        h = s.hesap([.4]*4, [2.2]*4, 2); self.assertEqual((h['kolon'], h['misli'], h['tutar']), (6, 17, 102)); self.assertAlmostEqual(h['p_oder'], 1 - .6**4 - 4*.4*.6**3, 3)
        self.assertAlmostEqual(h['p_kar'], 4*.4**3*.6 + .4**4, 3); self.assertAlmostEqual(h['bek'], .88**2 - 1, 3); self.assertAlmostEqual(h['hepsi'], 17*6*2.2**2, 1)
        d = s.hesap([.7, .8], [1.25, 1.1], 2); self.assertAlmostEqual(d['p_oder'], .56, 4); self.assertAlmostEqual(d['bek'], .56*1.375 - 1, 4); self.assertEqual(d['tutar'], 100)

    def test_kurallar(self):
        K, yeni, bos = ver(); self.assertEqual(len(K), len(s.TUR), bos); self.assertGreaterEqual(min(k['hesap']['tutar'] for k in K), 100)
        for k in K:
            T_ = s.TUR[k['tur']]; self.assertEqual(len({a['mac'] for a in k['ayak']}), T_['n']); self.assertTrue(all(s.zaman(a['t']) > AN for a in k['ayak']))
            if T_['gun']: self.assertEqual({s.gun(a['t']) for a in k['ayak']}, {k['gun']})
            if T_['p']: self.assertTrue(all(T_['p'][0] <= a['p'] <= T_['p'][1] and T_['o'][0] <= a['o'] <= T_['o'][1] for a in k['ayak']))
        self.assertGreaterEqual(len({s.gun(a['t']) for a in next(k for k in K if k['tur'] == 'kombo')['ayak']}), 2)
        self.assertTrue(all(len(k['ayak']) >= 4 for k in K if k['tur'].startswith('sistem')))

    def test_zorla_doldurmaz_ve_baslamis_mac(self):
        K, yeni, bos = ver([mac(1, 3, [se('101', .75, 1.17)])]); self.assertEqual([k['tur'] for k in K], ['tek']); self.assertIn('guvenli', bos)
        self.assertEqual(ver([mac(1, -1, [se('101', .75, 1.17)])])[0], []); self.assertEqual(ver([mac(1, .2, [se('101', .75, 1.17)])])[0], [])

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
        for sk, d in (((3, 1), '101 104 108 1010 1012'), ((0, 0), '102 105 109 1011 1013'), ((0, 2), '103 105 108 1011 1013'), ((2, 1), '101 104 108 1010 1013')):
            self.assertEqual({k for S in s.PAZAR.values() for k in S if s.tuttu(k, sk)}, set(d.split()), sk)

    def test_sonuc(self):
        K = [dict(ayak=[dict(mac='a', t='2026-12-25T05:00:00'), dict(mac='b', t='2026-12-25T09:00:00'), dict(mac='c', t='2026-12-20T09:00:00'), dict(mac='d', t='2026-12-25T06:00:00')])]; S = {}; q = []
        p = lambda a, b: dict(participant1Score=a, participant2Score=b)
        def g(i): q.append(i); return dict(scores=dict(periods=dict(p1=p(1, 0), p2=p(0, 1), fulltime=p(1, 1), result=p(2, 1)))) if i == 'a' else None
        self.assertEqual(s.sonuc(K, S, AN, 9, g), (3, 1)); self.assertEqual(S, dict(a=[1, 1], c='iptal')); self.assertNotIn('b', q)     # b hala oynaniyor
        self.assertEqual(s.sonuc(K, {}, AN, 1, g)[0], 1)

    def test_kapi_ve_muhafiz(self):
        o = lambda a, b: dict(pinnacle={'101': dict(zip(('101', '102', '103'), a))}, iddaa={'101': dict(zip(('101', '102', '103'), b))}); m = dict(id='x', lig=17, t='2026-12-26T12:00:00', ev='A', dep='B')
        v = dict(alindi=AN.isoformat(), maclar=[dict(m, oran=o((1.5, 4.4, 6.8), (1.32, 4.0, 5.4)))]); A = s.analiz(v, {}); self.assertEqual(s.saglam(v, A), []); self.assertAlmostEqual(sum(x['p'] for x in A[0]['sec']), 1, 3)
        k = dict(v, maclar=[dict(m, oran=o((1.5, 4.4, 6.8), (5.4, 4.0, 1.32)))]); self.assertTrue(s.saglam(k, s.analiz(k, {}))); self.assertTrue(s.saglam(dict(v, maclar=[]), []))
        d = dict(Veri=dict(ok=True, mesaj='')); g = lambda dr, an: [x['d'] for x in s.muhafiz(dr, v, [], {}, (10, 250), an, 0, [])]
        self.assertEqual(g(d, AN), []); self.assertIn('kirmizi', g(d, AN + timedelta(hours=30))); self.assertIn('kirmizi', g(dict(Veri=dict(ok=False, mesaj='x')), AN))

    def test_dene(self):
        n = []; dr = {}
        def f():
            n.append(1)
            if len(n) == 1: raise RuntimeError('x')
            return 5, 'ok'
        self.assertEqual(s.dene(dr, 'a', f), 5); self.assertEqual((dr['a']['ok'], dr['a']['deneme']), (True, 2))

    def test_karne_tekrar_saymaz(self):
        K, *_ = ver(); S = {a['mac']: [2, 1] for k in K for a in k['ayak']}; E, r = s.karne(K, S); self.assertEqual(r['mac'], len({a['mac'] for k in K if k['tur'] != 'kiyas' for a in k['ayak']})); self.assertTrue(all(e['durum'] != 'acik' for e in E.values()))


if __name__ == '__main__': unittest.main()
