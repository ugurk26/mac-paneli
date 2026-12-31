"""Biten kupon maclarinin 90 dakika skorunu ESPN'in herkese acik skor servisinden alir (ucretsiz, OddsPapi hakki harcamaz).
Lig ve ay basina 1 istek, tek tek ve aralikli; ilk redde durur (400 ve 404 yalniz o ligi atlar). Emin olunmayan mac yazilmaz, OddsPapi yedegine birakilir."""
import json, time, urllib.error, urllib.request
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


def cevir(e):
    """ESPN kaydi -> sade mac; bicimi bozuksa None."""
    try:
        t = {x['homeAway']: x for x in e['competitions'][0]['competitors']}; st = e['status']['type']
        a = lambda k: [t[k]['team'][x] for x in ('displayName', 'shortDisplayName', 'name') if t[k]['team'].get(x)]
        return dict(id=str(e['id']), t=zaman(e['date']), ev=a('home'), dep=a('away'), durum=st['name'], bitti=bool(st['completed']), skor=[t['home'].get('score'), t['away'].get('score')])
    except (KeyError, TypeError, IndexError, ValueError, AttributeError): return None


def bul(m, L):
    """Kupondaki macin ESPN karsiligi. Iki aday birbirine yakinsa ya da benzerlik zayifsa None."""
    t = zaman(m['t']); A = []
    for x in L:
        s = min(benzer(m['ev'], x['ev']), benzer(m['dep'], x['dep'])); fark = abs(x['t'] - t)
        if s >= (ESIK if fark <= timedelta(minutes=15) else KESIN) and fark <= timedelta(hours=12): A.append((s, x))
    A.sort(key=lambda z: -z[0])
    return A[0][1] if A and (len(A) == 1 or A[0][0] - A[1][0] >= .1) else None


def isle(K, S, an, getir=None, ara=1.2):
    """S'ye yeni skorlari ekler; yazilmis skora dokunmaz. Yatmis kuponlarin maclari da islenir (karne eksik kalmasin).
    Doner: (yazilan, suren, sorun). suren: ESPN'e gore henuz bitmemis maclar; OddsPapi hakki bunlara harcanmaz."""
    getir = getir or al; G = {}; n = 0; suren = set(); sorun = None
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
                if min(s) >= 0: S[mac] = s; n += 1
            elif not x['bitti'] and x['durum'] not in BEKLE and an - zaman(a['t']) < timedelta(hours=5): suren.add(mac)
    return n, suren, sorun
