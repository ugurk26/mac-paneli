package mac.paneli;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.SystemClock;
import android.webkit.*;

/** Yayindaki paneli tam ekran acar. Parola ve kasa ayarlari yalniz telefonda, uygulamanin kendi alaninda kalir. */
public class Panel extends Activity {
    static final String SITE = "ugurk26.github.io", YOL = "/mac-paneli/", ADRES = "https://" + SITE + YOL;
    static final int GECE = Color.rgb(5, 11, 34);
    static final int SEC = 1, YAZ = 2;
    WebView w; long yuklendi; ValueCallback<Uri[]> secim; String yedek;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().setStatusBarColor(GECE); getWindow().setNavigationBarColor(GECE);
        w = new WebView(this); w.setBackgroundColor(GECE); setContentView(w);
        WebSettings s = w.getSettings(); s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false);
        w.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> c, FileChooserParams p) {
                if (secim != null) secim.onReceiveValue(null);
                secim = c;
                try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), SEC); } catch (android.content.ActivityNotFoundException e) { secim = null; return false; }
                return true;
            }
        });
        // paneldeki tek indirme kasa yedegidir
        w.setDownloadListener((a, b1, c, d, e) -> w.evaluateJavascript("JSON.stringify(kasa.oku())", j -> {
            try { yedek = (String) new org.json.JSONTokener(j).nextValue(); startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/json").putExtra(Intent.EXTRA_TITLE, "kasa-yedek.json"), YAZ); }
            catch (Exception x) { bilgi("Yedek alınamadı"); }
        }));
        w.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if ("https".equals(u.getScheme()) && SITE.equals(u.getHost()) && u.getPath() != null && u.getPath().startsWith(YOL)) return false;
                if ("https".equals(u.getScheme())) try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (android.content.ActivityNotFoundException e) { }
                return true;
            }
            @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) { yuklendi = 0; v.loadDataWithBaseURL(null, "<meta name=viewport content='width=device-width'><body style='background:#050B22;color:#fff;font:18px sans-serif;padding:30px'><h2>Panel açılamadı</h2><p>İnternet bağlantını kontrol et.</p><p><a style='color:#5ADCFF' href='" + ADRES + "'>Yeniden dene</a></p>", "text/html", "utf-8", null); }
            }
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) { recreate(); return true; }
        });
        ac();
    }

    @Override protected void onActivityResult(int kod, int sonuc, Intent i) {
        Uri u = sonuc == RESULT_OK && i != null ? i.getData() : null;
        if (kod == SEC && secim != null) { secim.onReceiveValue(u == null ? null : new Uri[]{u}); secim = null; }
        if (kod == YAZ && u != null && yedek != null) {
            try (java.io.OutputStream o = getContentResolver().openOutputStream(u)) { o.write(yedek.getBytes("UTF-8")); bilgi("Yedek kaydedildi"); } catch (Exception e) { bilgi("Yedek kaydedilemedi"); }
        }
    }

    void bilgi(String m) { android.widget.Toast.makeText(this, m, android.widget.Toast.LENGTH_LONG).show(); }

    void ac() { yuklendi = SystemClock.elapsedRealtime(); w.loadUrl(ADRES); }

    // uygulama arka planda kaldiysa eski oran gosterilmesin
    @Override protected void onStart() { super.onStart(); if (SystemClock.elapsedRealtime() - yuklendi > 15 * 60_000) ac(); }

    @Override public void onBackPressed() { if (w.canGoBack()) w.goBack(); else super.onBackPressed(); }

    @Override protected void onDestroy() { w.destroy(); super.onDestroy(); }
}
