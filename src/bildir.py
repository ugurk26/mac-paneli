"""Telefona kisa bildirim (Telegram). TELEGRAM_TOKEN ve TELEGRAM_SOHBET yoksa sessizce atlar. Kullanim: bildir.py [--son]"""
import json, os, sys, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
R = Path(__file__).resolve().parent.parent; DUSUS = -.02


def metin(V, son=False):
    """Gonderilecek yazi; soylenecek bir sey yoksa None."""
    y = [f"Muhafız: {u['m']}" for u in V['uyari'] if u['d'] == 'kirmizi']; acik = [k for k in V['kupon'] if k['sonuc'] and k['sonuc']['durum'] == 'acik' and k['tur'] != 'kiyas']
    zayif = sorted({(a['t'], f"{a['ev']} - {a['dep']}: {a['ad']}, ihtimal %{a['p']*100:.0f} iken %{x['p']*100:.0f} oldu") for k in acik for a in k['ayak']
                    if (x := (V.get('son') or {}).get(f"{a['mac']}:{a['k']}")) and x['p'] - a['p'] < DUSUS and a['mac'] not in V['skor'] and a['t'] > V['uretildi'][:19]})
    if zayif: y += ['Zayıflayan seçimler:'] + ['- ' + z for _, z in zayif]
    if not son:
        yeni = [k for k in acik if timedelta(0) <= datetime.fromisoformat(V['uretildi']) - datetime.fromisoformat(k['verildi']) < timedelta(minutes=30)]      # yalniz bu calismada verilenler; gun karsilastirmasi gece yarisinda onceki gunu de sayiyordu
        if yeni: y += [f'{len(yeni)} yeni sanal kupon hazır. ' + ('Değerli kupon var, panele bak.' if any(k['hesap']['bek'] >= 0 for k in yeni) else 'Hiçbirinin hesabı artıda değil; pas geçmek en doğrusu.')]
    return '\n'.join(y) or None


if __name__ == '__main__':
    t, s = (os.environ.get(x, '').strip() for x in ('TELEGRAM_TOKEN', 'TELEGRAM_SOHBET'))
    if not t or not s: print('bildirim kurulu degil, atlandi'); sys.exit()
    V = json.loads((R/'panel/veri.js').read_text(encoding='utf-8').removeprefix('window.VERI=').removesuffix(';')); m = metin(V, V['calisma'] == 'son' if 'calisma' in V else '--son' in sys.argv)
    if not m: print('bildirilecek bir sey yok'); sys.exit()
    try:
        q = urllib.request.Request(f'https://api.telegram.org/bot{t}/sendMessage', json.dumps(dict(chat_id=s, text='Maç Paneli\n' + m)).encode(), {'Content-Type': 'application/json'})
        with urllib.request.urlopen(q, timeout=20) as r: print('bildirildi', r.status)
    except Exception as e: print('bildirim gonderilemedi:', type(e).__name__, getattr(e, 'code', ''))      # adres gizli deger icerir: yazdirilmaz
