"""Ajanlarin cevrimdisi testleri: python src/test_sistem.py"""
import copy, unittest
from datetime import datetime, timedelta, timezone
import bildir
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

    def test_kural5_mac_sayisi(self):
        K, *_ = ver(); self.assertEqual({k['tur']: (len(k['ayak']), k['k']) for k in K if k['tur'] in s.ISABET}, dict(tek=(1, 1), guvenli=(2, 2), dengeli=(3, 3), kombo=(4, 4)))

    def test_en_dusuk_oran(self):
        f = lambda o: {k['tur'] for k in ver([mac(i, 3 + 8*i, [se('101902', .84, o)]) for i in range(2)] + [mac(5 + i, 3, [se('101902', .84, o)]) for i in range(3)])[0]}; self.assertLessEqual(set(s.ISABET), f(1.05)); self.assertFalse(set(s.ISABET) & f(1.04))

    def test_cesit(self):
        M = [mac(i, 3 + i/10, [se('101', .72, 1.20), se('104', .72, 1.19), se('108', .72, 1.22), se('1013', .72, 1.21)]) for i in range(9)]; K, *_ = ver(M)
        for k in K:
            if k['tur'] in ('guvenli', 'dengeli'): g = [s.grup(a['k']) for a in k['ayak']]; self.assertLessEqual(max(map(g.count, g)), 2); self.assertGreaterEqual(len(set(g)), 2)
        z = [(a['mac'], a['k']) for k in K if k['tur'] in ('guvenli', 'dengeli') for a in k['ayak']]; self.assertEqual(len(z), len(set(z)))
        self.assertIn('guvenli', [k['tur'] for k in ver([mac(i, 3, [se('108', .72, 1.2)]) for i in range(3)])[0]])          # tek bahis turu varsa kural gevser

    def test_zorla_doldurmaz_ve_baslamis_mac(self):
        K, yeni, bos = ver([mac(1, 3, [se('101', .75, 1.17)])]); self.assertEqual([k['tur'] for k in K], ['tek']); self.assertIn('guvenli', bos)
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
            self.assertEqual({k for S in (*s.PAZAR.values(), s.CS) for k in S if s.tuttu(k, sk)}, set(d.split()), sk)

    def test_sonuc(self):
        K = [dict(k=1, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t=t, k='102', p=.5, o=2.) for m, t in (('a', '2026-12-25T05:00:00'), ('b', '2026-12-25T09:00:00'), ('c', '2026-12-20T09:00:00'), ('d', '2026-12-25T06:00:00'))])]; S = {}; q = []
        p = lambda a, b: dict(participant1Score=a, participant2Score=b)
        def g(i): q.append(i); return dict(scores=dict(periods=dict(p1=p(1, 0), p2=p(0, 1), fulltime=p(1, 1), result=p(2, 1)))) if i == 'a' else None
        self.assertEqual(s.sonuc(K, S, AN, 9, g), (3, 1)); self.assertEqual(S, dict(a=[1, 1], c='iptal')); self.assertNotIn('b', q)     # b hala oynaniyor
        self.assertEqual(s.sonuc(K, {}, AN, 1, g)[0], 1)
        q.clear(); t = '2026-12-25T05:00:00'; K = [dict(k=2, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t=t, k='103', p=p_, o=1.2) for m, p_ in (('z', .9), ('a', .6))])]; self.assertEqual(s.sonuc(K, {}, AN, 9, g)[0], 1); self.assertEqual(q, ['a'])      # once zayif secim; kupon yatti, 'z' icin hak harcanmaz

    def test_bozuk_skor_digerlerini_durdurmaz(self):
        p = lambda a, b: dict(participant1Score=a, participant2Score=b); K = [dict(k=1, hesap=dict(tutar=100, misli=100), ayak=[dict(mac=m, t='2026-12-20T09:00:00', k='101', p=p_, o=1.2)]) for m, p_ in (('celiski', .5), ('eksik', .6), ('hata', .7), ('iyi', .8))]
        def g(i):
            if i == 'hata': raise RuntimeError('OddsPapi 400')
            return dict(scores=dict(periods=dict(p1=p(1, 0) if i != 'eksik' else {}, p2=p(0, 0), fulltime=p(2, 0) if i == 'celiski' else p(1, 0))))
        S = {}; L = []; self.assertEqual(s.sonuc(K, S, AN, 9, g, L), (4, 3)); self.assertEqual(S, dict(iyi=[1, 0])); self.assertEqual([x[0] for x in L], ['celiski', 'eksik', 'hata'])
        with self.assertRaises(RuntimeError): s.sonuc(K, {}, AN, 9, lambda i: g('hata'))      # her istek basarisizsa sorun geneldir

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
        v = ver_(3, lambda m: m.pop('startTime')); self.assertIn('okunamadı', ' '.join(s.saglam(v, s.analiz(v, {})))); self.assertEqual(ver_(0, None)['atlanan'], 0)      # cogu bozuksa kupon verilmez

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
        K, *_ = ver(M); k = next(k for k in K if k['tur'] == 'guvenli'); self.assertGreaterEqual(min(a['p'] for a in k['ayak']), .79); self.assertEqual(k['kural'], 6)
        K, *_ = ver([mac(i, 3 + 11*i, [se('101902', .50, 1.9), se('1010', .45, 1.9)]) for i in range(8)]); self.assertIn('sistem1', [k['tur'] for k in K]); self.assertFalse([a for k in K for a in k['ayak'] if a['k'] in s.CS])      # sistem kuponuna cifte sans girmez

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

    def test_dene(self):
        n = []; dr = {}
        def f():
            n.append(1)
            if len(n) == 1: raise RuntimeError('x')
            return 5, 'ok'
        self.assertEqual(s.dene(dr, 'a', f), 5); self.assertEqual((dr['a']['ok'], dr['a']['deneme']), (True, 2))

    def test_karne_eski_kural_ayri(self):
        K, *_ = ver(); e = copy.deepcopy(next(k for k in K if k['tur'] == 'dengeli')); e.update(id='eski', tur='guvenli'); S = {a['mac']: [2, 1] for k in K for a in k['ayak']}; T_ = s.karne(K + [e], S)[1]['tur']      # eski kuralda gunluk uclu 3 macliydi
        self.assertEqual((T_['guvenli']['verilen'], T_['guvenli-eski']['verilen'], T_['dengeli']['verilen']), (1, 1, 1)); self.assertNotIn('dengeli-eski', T_); self.assertEqual(sum(x['verilen'] for x in T_.values()), len(K) + 1)

    def test_karne_tekrar_saymaz(self):
        K, *_ = ver(); S = {a['mac']: [2, 1] for k in K for a in k['ayak']}; E, r = s.karne(K, S); self.assertEqual(r['mac'], len({a['mac'] for k in K if k['tur'] != 'kiyas' for a in k['ayak']})); self.assertTrue(all(e['durum'] != 'acik' for e in E.values()))


if __name__ == '__main__': unittest.main()
