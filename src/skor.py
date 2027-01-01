"""Biten kupon maclarinin 90 dakika skorunu ESPN'in herkese acik skor servisinden alir (ucretsiz, OddsPapi hakki harcamaz).
Lig ve ay basina 1 istek, tek tek ve aralikli; ilk redde durur (400 ve 404 yalniz o ligi atlar). Emin olunmayan mac yazilmaz, OddsPapi yedegine birakilir."""
import json, re, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from kalibre import ad
URL = 'https://site.api.espn.com/apis/site/v2/sports/soccer/{}/scoreboard?dates={}&limit=300'
LIG = {52: 'tur.1', 7: 'uefa.champions', 17: 'eng.1', 8: 'esp.1', 35: 'ger.1', 23: 'ita.1', 34: 'fra.1', 37: 'ned.1', 238: 'por.1'}
BITIS = timedelta(minutes=110); GERI = timedelta(days=12)      # mac en erken ne zaman sorulur; bundan eski mac artik sorulmaz
ESIK, KESIN = .75, .85                                         # ad benzerligi: ayni saatte / saat kaymissa
BEKLE = ('STATUS_SCHEDULED', 'STATUS_POSTPONED', 'STATUS_CANCELED', 'STATUS_ABANDONED', 'STATUS_SUSPENDED')      # ertelenen mac OddsPapi kuralina kalir

TAKMA = {'inter milano': 'internazionale', 'nacional da madeira': 'nacional', 'amed sportif faaliyetler': 'amed', 'copenhagen': 'kbenhavn', 'erzurumspor': 'erzurum', 'espanyol barcelona': 'espanyol', 'deportivo alaves': 'alaves'}      # iki kaynakta cok farkli yazilan takimlar (2.891 macta tarandi)


def zaman(s): return datetime.fromisoformat(s.replace('Z', '+00:00')[:16] + ':00').replace(tzinfo=timezone.utc)


def benzer(a, adlar):
    """Takim adi benzerligi, 0-1. Bir ad otekinin butun kelimelerini iceriyorsa (Santa Clara / Santa Clara Azores) en az .85."""
    x = ad(a); x = TAKMA.get(x, x); en = 0.
    for b in adlar:
        y = ad(b)
        if not x or not y: continue
        r = SequenceMatcher(None, x, y).ratio(); p, q = set(x.split()), set(y.split())
        en = max(en, r, .85 if p <= q or q <= p else 0)
    return en


def al(lig, ay):
    """Bir ligin bir aydaki maclari (ay: YYYYAA; tarih araligi kabul edilmiyor)."""
    with urllib.request.urlopen(urllib.request.Request(URL.format(lig, ay), headers={'User-Agent': 'Mozilla/5.0'}), timeout=20) as h: return json.loads(h.read()).get('events', [])


def ilk_yari(c, s):
    """Gol olaylarindan ilk yari skoru [ev, dep]; olaylar mac skorunu tutturmuyorsa None (tahmin edilmez). 782 macin 781'inde bulundu, ikinci kaynakla karsilastirilan 570 macin hepsi ayni (1 Ocak 2027)."""
    try:
        i = [str(next(x for x in c['competitors'] if x['homeAway'] == k)['team']['id']) for k in ('home', 'away')]; s = [int(x) for x in s]; G = []
        for d in c.get('details') or []:
            if not d.get('scoringPlay') or d.get('shootout'): continue
            G.append((int(re.match(r'\d+', d['clock']['displayValue'])[0]), i.index(str(d['team']['id'])), bool(d.get('ownGoal'))))
    except (KeyError, TypeError, ValueError, StopIteration, AttributeError): return None
    for ters in (False, True):                                            # kendi kalesine gol hangi takima yazilmis? skoru tutturan yorum alinir
        g = [(dk, 1 - q if ters and kk else q) for dk, q, kk in G]
        if [sum(q == z for _, q in g) for z in (0, 1)] == s: return [sum(q == z and dk <= 45 for dk, q in g) for z in (0, 1)]
    return None


def cevir(e):
    """ESPN kaydi -> sade mac; bicimi bozuksa None."""
    try:
        t = {x['homeAway']: x for x in e['competitions'][0]['competitors']}; st = e['status']['type']
        a = lambda k: [t[k]['team'][x] for x in ('displayName', 'shortDisplayName', 'name') if t[k]['team'].get(x)]
        s = [t['home'].get('score'), t['away'].get('score')]; return dict(id=str(e['id']), t=zaman(e['date']), ev=a('home'), dep=a('away'), durum=st['name'], bitti=bool(st['completed']), skor=s, iy=ilk_yari(e['competitions'][0], s))
    except (KeyError, TypeError, IndexError, ValueError, AttributeError): return None


def bul(m, L):
    """Kupondaki macin ESPN karsiligi. Iki aday birbirine yakinsa ya da benzerlik zayifsa None."""
    t = zaman(m['t']); A = []
    for x in L:
        s = min(benzer(m['ev'], x['ev']), benzer(m['dep'], x['dep'])); fark = abs(x['t'] - t)
        if s >= (ESIK if fark <= timedelta(minutes=15) else KESIN) and fark <= timedelta(hours=12): A.append((s, x))
    A.sort(key=lambda z: -z[0])
    return A[0][1] if A and (len(A) == 1 or A[0][0] - A[1][0] >= .1) else None


def isle(K, S, an, getir=None, ara=1.2, IY=()):
    """S'ye yeni skorlari ekler; yazilmis skora dokunmaz. Yatmis kuponlarin maclari da islenir (karne eksik kalmasin).
    Doner: (yazilan, suren, sorun). suren: ESPN'e gore henuz bitmemis maclar; OddsPapi hakki bunlara harcanmaz.
    IY: ilk yari skoru isteyen secim kodlari. Boyle bir secimin macinda ilk yari skoru cikarilamazsa mac yazilmaz, yedek kaynaga birakilir."""
    getir = getir or al; G = {}; n = 0; suren = set(); sorun = None; gerek = {a['mac'] for k in K for a in k['ayak'] if a.get('k') in IY}
    for a in (a for k in K for a in k['ayak']):
        if a['mac'] not in S and a.get('lig') in LIG and BITIS <= an - zaman(a['t']) <= GERI: G.setdefault(a['lig'], {})[a['mac']] = a
    ilk = True
    for lig, M in sorted(G.items()):
        L = {}; dur = False
        for ay in sorted({(zaman(a['t']) - timedelta(hours=h)).strftime('%Y%m') for a in M.values() for h in (0, 8)}):      # ESPN gunu Amerika saatine gore: ayin ilk saatleri onceki ayda olabilir
            if not ilk and ara: time.sleep(ara)
            ilk = False
            try: L |= {x['id']: x for e in getir(LIG[lig], ay) or [] if (x := cevir(e))}
            except (OSError, ValueError, AttributeError, TypeError) as e:
                kod = getattr(e, 'code', None); sorun = f'ESPN skorları alınamadı ({type(e).__name__}{f" {kod}" if kod else ""}), yedek kaynak kullanıldı'; dur = kod not in (400, 404); break
        if dur: break
        L = list(L.values())
        for mac, a in M.items():
            x = bul(a, L)
            if not x: continue
            if x['bitti'] and x['durum'] == 'STATUS_FULL_TIME':      # uzatmali ve penaltili macin skoru 90 dakika degildir: yedek kaynak yazar
                try: s = [int(z) for z in x['skor']]
                except (TypeError, ValueError): continue
                if min(s) >= 0 and (x['iy'] or mac not in gerek): S[mac] = s + (x['iy'] or []); n += 1
            elif not x['bitti'] and x['durum'] not in BEKLE and an - zaman(a['t']) < timedelta(hours=5): suren.add(mac)
    return n, suren, sorun
