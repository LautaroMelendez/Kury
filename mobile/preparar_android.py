"""Prepara el proyecto Android generado por Capacitor durante el build de GitHub Actions:
1. Ajusta versionCode (incremental con GITHUB_RUN_NUMBER) y versionName en app/build.gradle.
2. Agrega permisos de audio y de autoinstalacion de actualizaciones (REQUEST_INSTALL_PACKAGES),
   verifica FileProvider + file_paths.xml para cache de APKs, y registra Kury en el menu
   Compartir de Android (ACTION_SEND / ACTION_SEND_MULTIPLE) en AndroidManifest.xml.
3. Inyecta en MainActivity.java el lector nativo de archivos compartidos (KuryShareNative) y el
   descargador/instalador nativo de actualizaciones OTA desde GitHub Releases (KuryUpdateNative).
4. Asegura que share-bridge.js y update-bridge.js esten enlazados en index.html (tanto en www/
   como en assets/public/).
5. Configura barra de estado y navegacion en negro humo (#070709) en styles.xml.
6. Extrae el emblema real de ../logo.ico (sin su cuadrado negro) y genera iconos adaptativos
   con fondo grafito sutil para mantener la silueta redonda/squircle sobre fondos oscuros.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
MOBILE_DIR = os.path.abspath(os.path.dirname(__file__))
WWW_DIR = os.path.join(MOBILE_DIR, 'www')
ANDROID_APP_DIR = os.path.join(MOBILE_DIR, 'android', 'app')

SHARE_INTENT_FILTERS_XML = """            <intent-filter>
                <action android:name="android.intent.action.SEND" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:mimeType="image/*" />
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.SEND" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:mimeType="application/pdf" />
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.SEND" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:mimeType="text/plain" />
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.SEND_MULTIPLE" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:mimeType="image/*" />
                <data android:mimeType="application/pdf" />
            </intent-filter>
"""

FALLBACK_PROVIDER_XML = """        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="${applicationId}.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/file_paths" />
        </provider>
"""

MAIN_ACTIVITY_JAVA_TEMPLATE = r"""package __PACKAGE_NAME__;

import android.content.ClipData;
import android.content.ContentResolver;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.OpenableColumns;
import android.provider.Settings;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.ValueCallback;
import android.webkit.WebView;

import androidx.core.content.FileProvider;

import com.getcapacitor.Bridge;
import com.getcapacitor.BridgeActivity;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class MainActivity extends BridgeActivity {

    private static final int MAX_SHARE_BYTES = 15 * 1024 * 1024;
    private static final String CONSUMED_KEY = "__kury_share_consumed";
    private static final String ALLOWED_REPO_PREFIX = "https://github.com/lautaromelendez/kury/";
    private static final String ALLOWED_CDN_PREFIX = "https://objects.githubusercontent.com/";
    private static final List<String> SHARE_QUEUE = new ArrayList<>();

    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private boolean jsBridgeAdded = false;
    private boolean deliverScheduled = false;
    private long lastScheduleTs = 0L;

    private volatile boolean updateDownloading = false;
    private volatile boolean cancelUpdateFlag = false;
    private volatile boolean waitingInstallPermission = false;

    public class KuryShareJsBridge {
        @JavascriptInterface
        public String consumePendingShare() {
            synchronized (SHARE_QUEUE) {
                if (SHARE_QUEUE.isEmpty()) return "";
                return SHARE_QUEUE.remove(0);
            }
        }

        @JavascriptInterface
        public boolean hasPendingShare() {
            synchronized (SHARE_QUEUE) {
                return !SHARE_QUEUE.isEmpty();
            }
        }
    }

    public class KuryUpdateJsBridge {
        @JavascriptInterface
        public String getAppVersion() {
            return readVersionName();
        }

        @JavascriptInterface
        public int getAppVersionCode() {
            return readVersionCode();
        }

        @JavascriptInterface
        public boolean canInstallPackages() {
            return canInstallApks();
        }

        @JavascriptInterface
        public void startUpdateDownload(final String downloadUrl, final String targetVersion) {
            if (updateDownloading) return;
            final String cleanUrl = downloadUrl != null ? downloadUrl.trim() : "";
            String lower = cleanUrl.toLowerCase(Locale.US);
            if (!lower.startsWith(ALLOWED_REPO_PREFIX) && !lower.startsWith(ALLOWED_CDN_PREFIX)) {
                emitUpdateEvent("error", 0L, 0L, 0, "URL de actualización no autorizada.");
                return;
            }
            updateDownloading = true;
            cancelUpdateFlag = false;
            waitingInstallPermission = false;
            new Thread(new Runnable() {
                @Override
                public void run() {
                    downloadApkWorker(cleanUrl);
                }
            }).start();
        }

        @JavascriptInterface
        public void cancelUpdateDownload() {
            cancelUpdateFlag = true;
        }

        @JavascriptInterface
        public void installReadyApk() {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    File apkFile = getReadyApkFile();
                    if (!apkFile.exists() || apkFile.length() < 102400L) {
                        emitUpdateEvent("error", 0L, 0L, 0, "El APK descargado ya no está en caché. Volvé a descargarlo.");
                        return;
                    }
                    promptInstallOrPermission(apkFile);
                }
            });
        }
    }

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        ensureJsBridge();
        captureShareIntent(getIntent());
    }

    @Override
    public void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        ensureJsBridge();
        captureShareIntent(intent);
    }

    @Override
    public void onResume() {
        super.onResume();
        ensureJsBridge();
        publishVersionFallbackToJs();

        boolean pendingShare;
        synchronized (SHARE_QUEUE) {
            pendingShare = !SHARE_QUEUE.isEmpty();
        }
        if (pendingShare) {
            scheduleDeliver(0);
        }

        if (waitingInstallPermission && canInstallApks()) {
            waitingInstallPermission = false;
            File ready = getReadyApkFile();
            if (ready.exists() && ready.length() >= 102400L) {
                launchPackageInstaller(ready);
            }
        }
    }

    private void ensureJsBridge() {
        if (jsBridgeAdded) return;
        Bridge b = getBridge();
        if (b == null) return;
        WebView wv = b.getWebView();
        if (wv == null) return;
        try {
            wv.addJavascriptInterface(new KuryShareJsBridge(), "KuryShareNative");
            wv.addJavascriptInterface(new KuryUpdateJsBridge(), "KuryUpdateNative");
            jsBridgeAdded = true;
        } catch (Exception ignored) {
        }
    }

    private void publishVersionFallbackToJs() {
        Bridge b = getBridge();
        WebView wv = (b != null) ? b.getWebView() : null;
        if (wv == null) return;
        final String ver = readVersionName();
        wv.evaluateJavascript("window.__kuryNativeVersion=" + JSONObject.quote(ver) + ";", null);
    }

    private String readVersionName() {
        try {
            PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);
            if (pi != null && pi.versionName != null && !pi.versionName.trim().isEmpty()) {
                return pi.versionName.trim();
            }
        } catch (Exception ignored) {
        }
        return "1.0.3";
    }

    private int readVersionCode() {
        try {
            PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);
            if (pi != null) {
                if (Build.VERSION.SDK_INT >= 28) {
                    return (int) pi.getLongVersionCode();
                }
                return pi.versionCode;
            }
        } catch (Exception ignored) {
        }
        return 0;
    }

    private boolean canInstallApks() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            try {
                return getPackageManager().canRequestPackageInstalls();
            } catch (Exception e) {
                return false;
            }
        }
        return true;
    }

    private File getUpdatesDir() {
        File dir = new File(getCacheDir(), "updates");
        if (!dir.exists()) {
            //noinspection ResultOfMethodCallIgnored
            dir.mkdirs();
        }
        return dir;
    }

    private File getReadyApkFile() {
        return new File(getUpdatesDir(), "kury-update.apk");
    }

    private String resolveProviderAuthority() {
        String tpl = "__PROVIDER_AUTHORITY_TEMPLATE__";
        return tpl.replace("${applicationId}", getPackageName());
    }

    private void downloadApkWorker(String initialUrl) {
        File dir = getUpdatesDir();
        File partFile = new File(dir, "kury-update.apk.part");
        File finalFile = getReadyApkFile();
        if (partFile.exists()) {
            //noinspection ResultOfMethodCallIgnored
            partFile.delete();
        }

        HttpURLConnection conn = null;
        InputStream in = null;
        FileOutputStream out = null;
        try {
            URL currentUrl = new URL(initialUrl);
            for (int hop = 0; hop < 6; hop++) {
                if (!"https".equalsIgnoreCase(currentUrl.getProtocol())) {
                    throw new Exception("Solo se permiten descargas HTTPS.");
                }
                conn = (HttpURLConnection) currentUrl.openConnection();
                conn.setInstanceFollowRedirects(false);
                conn.setConnectTimeout(20000);
                conn.setReadTimeout(45000);
                conn.setRequestProperty("User-Agent", "KuryMobile/" + readVersionName());
                conn.setRequestProperty("Accept", "application/octet-stream,*/*");

                int code = conn.getResponseCode();
                if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                    String loc = conn.getHeaderField("Location");
                    conn.disconnect();
                    conn = null;
                    if (loc == null || loc.trim().isEmpty()) {
                        throw new Exception("Redirección de descarga inválida.");
                    }
                    currentUrl = new URL(currentUrl, loc.trim());
                    continue;
                }
                break;
            }

            if (conn == null) {
                throw new Exception("Demasiadas redirecciones al descargar el APK.");
            }
            int status = conn.getResponseCode();
            if (status != 200) {
                throw new Exception("GitHub devolvió HTTP " + status + " al bajar el APK.");
            }

            long totalBytes = -1L;
            String clHeader = conn.getHeaderField("Content-Length");
            if (clHeader != null && !clHeader.trim().isEmpty()) {
                try {
                    totalBytes = Long.parseLong(clHeader.trim());
                } catch (Exception ignored) {
                }
            }

            in = conn.getInputStream();
            out = new FileOutputStream(partFile);
            byte[] buf = new byte[32768];
            long downloaded = 0L;
            long lastEmit = 0L;
            int n;

            emitUpdateEvent("progress", 0L, totalBytes > 0 ? totalBytes : 0L, 0, "");

            while ((n = in.read(buf)) != -1) {
                if (cancelUpdateFlag) {
                    try { out.close(); } catch (Exception ignored) {}
                    out = null;
                    //noinspection ResultOfMethodCallIgnored
                    partFile.delete();
                    emitUpdateEvent("cancelled", 0L, 0L, 0, "");
                    return;
                }
                out.write(buf, 0, n);
                downloaded += n;

                long now = System.currentTimeMillis();
                if (now - lastEmit >= 150L) {
                    lastEmit = now;
                    int pct = (totalBytes > 0) ? (int) Math.min(99L, (downloaded * 100L) / totalBytes) : 0;
                    emitUpdateEvent("progress", downloaded, totalBytes > 0 ? totalBytes : 0L, pct, "");
                }
            }
            out.flush();
            out.close();
            out = null;

            if (downloaded < 102400L || !hasValidZipMagic(partFile)) {
                //noinspection ResultOfMethodCallIgnored
                partFile.delete();
                throw new Exception("El archivo descargado está incompleto o no es un APK válido.");
            }

            if (finalFile.exists()) {
                //noinspection ResultOfMethodCallIgnored
                finalFile.delete();
            }
            if (!partFile.renameTo(finalFile)) {
                copyFileFallback(partFile, finalFile);
                //noinspection ResultOfMethodCallIgnored
                partFile.delete();
            }

            emitUpdateEvent("progress", downloaded, downloaded, 100, "");
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    promptInstallOrPermission(finalFile);
                }
            });
        } catch (Exception e) {
            //noinspection ResultOfMethodCallIgnored
            partFile.delete();
            emitUpdateEvent("error", 0L, 0L, 0, "Falló la descarga: " + e.getMessage());
        } finally {
            updateDownloading = false;
            if (out != null) {
                try { out.close(); } catch (Exception ignored) {}
            }
            if (in != null) {
                try { in.close(); } catch (Exception ignored) {}
            }
            if (conn != null) {
                try { conn.disconnect(); } catch (Exception ignored) {}
            }
        }
    }

    private boolean hasValidZipMagic(File f) {
        FileInputStream fis = null;
        try {
            fis = new FileInputStream(f);
            byte[] hdr = new byte[4];
            if (fis.read(hdr) != 4) return false;
            return hdr[0] == 0x50 && hdr[1] == 0x4B && hdr[2] == 0x03 && hdr[3] == 0x04;
        } catch (Exception e) {
            return false;
        } finally {
            if (fis != null) {
                try { fis.close(); } catch (Exception ignored) {}
            }
        }
    }

    private void copyFileFallback(File src, File dst) throws Exception {
        FileInputStream fis = null;
        FileOutputStream fos = null;
        try {
            fis = new FileInputStream(src);
            fos = new FileOutputStream(dst);
            byte[] buf = new byte[32768];
            int n;
            while ((n = fis.read(buf)) != -1) {
                fos.write(buf, 0, n);
            }
            fos.flush();
        } finally {
            if (fos != null) try { fos.close(); } catch (Exception ignored) {}
            if (fis != null) try { fis.close(); } catch (Exception ignored) {}
        }
    }

    private void promptInstallOrPermission(File apkFile) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !canInstallApks()) {
            waitingInstallPermission = true;
            emitUpdateEvent("permission", apkFile.length(), apkFile.length(), 100, "");
            try {
                Intent permIntent = new Intent(
                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:" + getPackageName())
                );
                permIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(permIntent);
            } catch (Exception e) {
                launchPackageInstaller(apkFile);
            }
            return;
        }
        launchPackageInstaller(apkFile);
    }

    private void launchPackageInstaller(File apkFile) {
        try {
            Uri apkUri = FileProvider.getUriForFile(this, resolveProviderAuthority(), apkFile);
            Intent install = new Intent(Intent.ACTION_VIEW);
            install.setDataAndType(apkUri, "application/vnd.android.package-archive");
            install.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            emitUpdateEvent("installing", apkFile.length(), apkFile.length(), 100, "");
            startActivity(install);
        } catch (Exception e) {
            emitUpdateEvent("error", 0L, 0L, 0, "No se pudo abrir el instalador de Android: " + e.getMessage());
        }
    }

    private void emitUpdateEvent(String state, long downloaded, long total, int percent, String errorMsg) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("state", state);
            obj.put("downloaded", downloaded);
            obj.put("total", total);
            obj.put("percent", percent);
            if (errorMsg != null && !errorMsg.isEmpty()) {
                obj.put("error", errorMsg);
            }
            final String payload = obj.toString();
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    Bridge b = getBridge();
                    WebView wv = (b != null) ? b.getWebView() : null;
                    if (wv != null) {
                        wv.evaluateJavascript(
                            "if(typeof window.__kuryOnUpdateEvent==='function')window.__kuryOnUpdateEvent(" + JSONObject.quote(payload) + ");",
                            null
                        );
                    }
                }
            });
        } catch (Exception ignored) {
        }
    }

    private void captureShareIntent(Intent intent) {
        if (intent == null) return;
        String action = intent.getAction();
        if (!Intent.ACTION_SEND.equals(action) && !Intent.ACTION_SEND_MULTIPLE.equals(action)) {
            return;
        }
        if (intent.getBooleanExtra(CONSUMED_KEY, false)) {
            return;
        }
        intent.putExtra(CONSUMED_KEY, true);

        final String intentType = intent.getType() != null ? intent.getType() : "";
        final CharSequence extraTextCs = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
        final String extraText = extraTextCs != null ? extraTextCs.toString().trim() : "";
        final CharSequence extraSubjCs = intent.getCharSequenceExtra(Intent.EXTRA_SUBJECT);
        final String extraSubj = extraSubjCs != null ? extraSubjCs.toString().trim() : "";

        final List<Uri> uris = new ArrayList<>();
        if (Intent.ACTION_SEND.equals(action)) {
            Uri single = intent.getParcelableExtra(Intent.EXTRA_STREAM);
            if (single == null && intent.getClipData() != null && intent.getClipData().getItemCount() > 0) {
                single = intent.getClipData().getItemAt(0).getUri();
            }
            if (single != null) {
                uris.add(single);
            }
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(action)) {
            ArrayList<Uri> multi = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (multi != null) {
                for (Uri u : multi) {
                    if (u != null) uris.add(u);
                }
            }
            if (uris.isEmpty() && intent.getClipData() != null) {
                ClipData cd = intent.getClipData();
                for (int i = 0; i < cd.getItemCount(); i++) {
                    Uri u = cd.getItemAt(i).getUri();
                    if (u != null) uris.add(u);
                }
            }
        }

        Intent clean = new Intent(Intent.ACTION_MAIN);
        clean.putExtra(CONSUMED_KEY, true);
        setIntent(clean);

        if (uris.isEmpty()) {
            String combinedText = extraText;
            if (!extraSubj.isEmpty() && !combinedText.contains(extraSubj)) {
                combinedText = combinedText.isEmpty() ? extraSubj : (extraSubj + "\n" + combinedText);
            }
            if (!combinedText.isEmpty()) {
                enqueueShareJson(buildTextJson(combinedText));
                scheduleDeliver(0);
            }
            return;
        }

        final ContentResolver resolver = getContentResolver();
        new Thread(new Runnable() {
            @Override
            public void run() {
                for (Uri u : uris) {
                    String itemJson = readUriAsJson(resolver, u, intentType);
                    if (itemJson != null && !itemJson.isEmpty()) {
                        enqueueShareJson(itemJson);
                    }
                }
                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        scheduleDeliver(0);
                    }
                });
            }
        }).start();
    }

    private String readUriAsJson(ContentResolver resolver, Uri uri, String fallbackMime) {
        try {
            String mime = resolver.getType(uri);
            if (mime == null || mime.trim().isEmpty() || mime.contains("*")) {
                mime = fallbackMime != null ? fallbackMime.trim() : "";
            }
            mime = mime.toLowerCase(Locale.US);

            String displayName = "";
            Cursor cursor = null;
            try {
                cursor = resolver.query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null);
                if (cursor != null && cursor.moveToFirst()) {
                    int idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                    if (idx >= 0 && !cursor.isNull(idx)) {
                        displayName = cursor.getString(idx);
                    }
                }
            } catch (Exception ignored) {
            } finally {
                if (cursor != null) {
                    try { cursor.close(); } catch (Exception ignored) {}
                }
            }

            if (displayName == null) displayName = "";
            displayName = displayName.trim();

            if (displayName.isEmpty()) {
                String lastSeg = uri.getLastPathSegment();
                if (lastSeg != null && lastSeg.contains(".")) {
                    int slash = lastSeg.lastIndexOf('/');
                    displayName = slash >= 0 ? lastSeg.substring(slash + 1) : lastSeg;
                }
            }

            String lowerName = displayName.toLowerCase(Locale.US);
            if (mime.isEmpty() || mime.contains("*") || "application/octet-stream".equals(mime)) {
                if (lowerName.endsWith(".pdf")) mime = "application/pdf";
                else if (lowerName.endsWith(".png")) mime = "image/png";
                else if (lowerName.endsWith(".webp")) mime = "image/webp";
                else if (lowerName.endsWith(".heic") || lowerName.endsWith(".heif")) mime = "image/heic";
                else mime = "image/jpeg";
            }
            if ("image/jpg".equals(mime)) mime = "image/jpeg";

            if (displayName.isEmpty()) {
                String ext = MimeTypeMap.getSingleton().getExtensionFromMimeType(mime);
                if (ext == null || ext.isEmpty()) {
                    ext = "application/pdf".equals(mime) ? "pdf" : ("image/png".equals(mime) ? "png" : "jpg");
                }
                displayName = ("application/pdf".equals(mime) ? "comprobante." : "captura.") + ext;
            }

            InputStream in = resolver.openInputStream(uri);
            if (in == null) {
                return buildErrorJson("No se pudo abrir el archivo compartido.");
            }
            byte[] rawBytes;
            try {
                ByteArrayOutputStream bos = new ByteArrayOutputStream();
                byte[] buf = new byte[16384];
                int total = 0;
                int n;
                while ((n = in.read(buf)) != -1) {
                    total += n;
                    if (total > MAX_SHARE_BYTES) {
                        return buildErrorJson("El archivo compartido supera el límite de 15 MB.");
                    }
                    bos.write(buf, 0, n);
                }
                rawBytes = bos.toByteArray();
            } finally {
                try { in.close(); } catch (Exception ignored) {}
            }

            if (rawBytes.length == 0) {
                return buildErrorJson("El archivo compartido está vacío.");
            }

            if (mime.contains("heic") || mime.contains("heif")) {
                try {
                    Bitmap bmp = BitmapFactory.decodeByteArray(rawBytes, 0, rawBytes.length);
                    if (bmp != null) {
                        ByteArrayOutputStream jpgOut = new ByteArrayOutputStream();
                        bmp.compress(Bitmap.CompressFormat.JPEG, 86, jpgOut);
                        bmp.recycle();
                        rawBytes = jpgOut.toByteArray();
                        mime = "image/jpeg";
                        if (!displayName.toLowerCase(Locale.US).endsWith(".jpg")) {
                            displayName = displayName + ".jpg";
                        }
                    }
                } catch (Exception ignored) {}
            }

            String b64 = Base64.encodeToString(rawBytes, Base64.NO_WRAP);
            JSONObject obj = new JSONObject();
            obj.put("kind", "file");
            obj.put("name", displayName);
            obj.put("mime", mime);
            obj.put("base64", b64);
            return obj.toString();
        } catch (Exception e) {
            return buildErrorJson("No se pudo leer el comprobante compartido: " + e.getMessage());
        }
    }

    private void enqueueShareJson(String json) {
        if (json == null || json.isEmpty()) return;
        synchronized (SHARE_QUEUE) {
            SHARE_QUEUE.add(json);
        }
    }

    private String buildTextJson(String text) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("kind", "text");
            obj.put("text", text);
            return obj.toString();
        } catch (Exception e) {
            return "";
        }
    }

    private String buildErrorJson(String msg) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("kind", "error");
            obj.put("error", msg);
            return obj.toString();
        } catch (Exception e) {
            return "";
        }
    }

    private void scheduleDeliver(final int attempt) {
        long now = System.currentTimeMillis();
        if (attempt == 0 && deliverScheduled && (now - lastScheduleTs < 4000L)) return;
        if (attempt > 30) {
            deliverScheduled = false;
            return;
        }
        deliverScheduled = true;
        lastScheduleTs = now;
        long delayMs = (attempt == 0) ? 60L : 320L;
        mainHandler.postDelayed(new Runnable() {
            @Override
            public void run() {
                boolean hasItems;
                synchronized (SHARE_QUEUE) {
                    hasItems = !SHARE_QUEUE.isEmpty();
                }
                if (!hasItems) {
                    deliverScheduled = false;
                    return;
                }
                ensureJsBridge();
                Bridge b = getBridge();
                final WebView wv = (b != null) ? b.getWebView() : null;
                if (wv == null) {
                    scheduleDeliver(attempt + 1);
                    return;
                }
                String probeJs = "(function(){"
                    + "if(!window.__kuryShareBridgeReady) return 'WAIT';"
                    + "if(window.KuryShareNative && typeof window.__kuryCheckNativeShare==='function'){"
                    + "window.__kuryCheckNativeShare(); return 'PULLED';}"
                    + "if(typeof window.__kuryReceiveShare==='function') return 'PUSH';"
                    + "return 'WAIT';"
                    + "})()";
                wv.evaluateJavascript(probeJs, new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String val) {
                        String clean = val != null ? val.replace("\"", "").trim() : "";
                        if ("PULLED".equals(clean)) {
                            boolean stillPending;
                            synchronized (SHARE_QUEUE) {
                                stillPending = !SHARE_QUEUE.isEmpty();
                            }
                            if (stillPending) {
                                scheduleDeliver(attempt + 1);
                            } else {
                                deliverScheduled = false;
                            }
                        } else if ("PUSH".equals(clean)) {
                            String nextItem = null;
                            boolean more;
                            synchronized (SHARE_QUEUE) {
                                if (!SHARE_QUEUE.isEmpty()) {
                                    nextItem = SHARE_QUEUE.remove(0);
                                }
                                more = !SHARE_QUEUE.isEmpty();
                            }
                            if (nextItem != null) {
                                wv.evaluateJavascript("window.__kuryReceiveShare(" + JSONObject.quote(nextItem) + ");", null);
                            }
                            if (more) {
                                scheduleDeliver(attempt + 1);
                            } else {
                                deliverScheduled = false;
                            }
                        } else {
                            scheduleDeliver(attempt + 1);
                        }
                    }
                });
            }
        }, delayMs);
    }
}
"""


def patch_build_gradle(version_name, version_code):
    gradle_path = os.path.join(ANDROID_APP_DIR, 'build.gradle')
    if not os.path.isfile(gradle_path):
        raise FileNotFoundError(f'No se encontro {gradle_path}')
    with open(gradle_path, 'r', encoding='utf-8') as f:
        txt = f.read()

    txt, n1 = re.subn(r'\bversionCode\s+\d+', f'versionCode {version_code}', txt, count=1)
    txt, n2 = re.subn(r'\bversionName\s+"[^"]*"', f'versionName "{version_name}"', txt, count=1)
    print(f'build.gradle actualizado: versionName={version_name} (n={n2}), versionCode={version_code} (n={n1})')

    with open(gradle_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(txt)


def _ensure_cache_path_in_xml(xml_res_name):
    res_xml_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res', 'xml')
    os.makedirs(res_xml_dir, exist_ok=True)
    fp_path = os.path.join(res_xml_dir, f'{xml_res_name}.xml')
    if not os.path.isfile(fp_path):
        content = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<paths xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '    <external-path name="my_images" path="." />\n'
            '    <cache-path name="kury_cache" path="." />\n'
            '    <files-path name="kury_files" path="." />\n'
            '</paths>\n'
        )
        with open(fp_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
        print(f'res/xml/{xml_res_name}.xml creado con cache-path para actualizaciones.')
        return

    with open(fp_path, 'r', encoding='utf-8') as f:
        txt = f.read()
    has_root_cache = bool(re.search(r'<cache-path\b[^>]*path="(\.|/|)"', txt))
    has_upd_cache = 'path="updates"' in txt or 'path="updates/"' in txt
    if not has_root_cache and not has_upd_cache:
        idx = txt.rfind('</paths>')
        if idx != -1:
            txt = txt[:idx] + '    <cache-path name="kury_updates_cache" path="." />\n' + txt[idx:]
            with open(fp_path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(txt)
            print(f'res/xml/{xml_res_name}.xml actualizado con cache-path.')


def patch_manifest_permissions():
    manifest_path = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'AndroidManifest.xml')
    authority_tpl = '${applicationId}.fileprovider'
    if not os.path.isfile(manifest_path):
        return authority_tpl

    with open(manifest_path, 'r', encoding='utf-8') as f:
        xml = f.read()

    changed = False
    needed = [
        'android.permission.INTERNET',
        'android.permission.RECORD_AUDIO',
        'android.permission.MODIFY_AUDIO_SETTINGS',
        'android.permission.REQUEST_INSTALL_PACKAGES',
    ]
    to_add = [p for p in needed if p not in xml]
    if to_add:
        lines = ''.join(f'    <uses-permission android:name="{p}" />\n' for p in to_add)
        idx = xml.find('<application')
        if idx != -1:
            xml = xml[:idx] + lines + xml[idx:]
            changed = True
            print(f'AndroidManifest.xml actualizado con permisos: {", ".join(to_add)}')

    if 'android.intent.action.SEND' not in xml:
        pattern = re.compile(
            r'(<activity\b[^>]*android:name="[^"]*MainActivity"[^>]*>.*?)(\s*</activity>)',
            re.DOTALL,
        )
        m = pattern.search(xml)
        if m:
            xml = xml[:m.start(2)] + '\n' + SHARE_INTENT_FILTERS_XML + m.group(2) + xml[m.end(2):]
            changed = True
            print('AndroidManifest.xml actualizado con intent-filters de Compartir (ACTION_SEND / SEND_MULTIPLE).')

    prov_match = re.search(
        r'<provider\b[^>]*android:name="androidx\.core\.content\.FileProvider"[^>]*>(.*?)</provider>',
        xml,
        re.DOTALL,
    )
    if prov_match:
        prov_block = prov_match.group(0)
        m_auth = re.search(r'android:authorities="([^"]+)"', prov_block)
        if m_auth:
            authority_tpl = m_auth.group(1).strip()
        m_res = re.search(r'android:resource="@xml/([A-Za-z0-9_]+)"', prov_block)
        xml_res_name = m_res.group(1) if m_res else 'file_paths'
        _ensure_cache_path_in_xml(xml_res_name)
    else:
        app_end = xml.rfind('</application>')
        if app_end != -1:
            xml = xml[:app_end] + '\n' + FALLBACK_PROVIDER_XML + xml[app_end:]
            changed = True
            print('AndroidManifest.xml actualizado con FileProvider para actualizaciones.')
        _ensure_cache_path_in_xml('file_paths')

    if changed:
        with open(manifest_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(xml)

    return authority_tpl


def patch_main_activity(provider_authority_tpl):
    java_root = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'java')
    if not os.path.isdir(java_root):
        return

    candidates = glob.glob(os.path.join(java_root, '**', 'MainActivity.*'), recursive=True)
    if not candidates:
        print('No se encontro MainActivity en', java_root)
        return

    src_file = candidates[0]
    with open(src_file, 'r', encoding='utf-8') as f:
        orig = f.read()

    m_pkg = re.search(r'^\s*package\s+([A-Za-z0-9_.]+)\s*;?', orig, re.MULTILINE)
    if not m_pkg:
        raise RuntimeError(f'No se pudo detectar el package en {src_file}')
    pkg_name = m_pkg.group(1)

    target_dir = os.path.dirname(src_file)
    for c in candidates:
        if c.endswith('.kt') and os.path.isfile(c):
            os.remove(c)
            print('MainActivity.kt reemplazado por MainActivity.java con soporte Compartir + Actualizador.')

    java_out_path = os.path.join(target_dir, 'MainActivity.java')
    java_code = (
        MAIN_ACTIVITY_JAVA_TEMPLATE
        .replace('__PACKAGE_NAME__', pkg_name)
        .replace('__PROVIDER_AUTHORITY_TEMPLATE__', provider_authority_tpl)
    )
    with open(java_out_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(java_code)
    print(f'MainActivity.java actualizado con Compartir + Actualizador OTA ({pkg_name}).')


def _inject_bridge_script_tags(html_path):
    if not os.path.isfile(html_path):
        return []
    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()

    added = []
    for script_name in ('share-bridge.js', 'update-bridge.js'):
        if script_name in html:
            continue
        tag = f'  <script src="{script_name}"></script>\n'
        idx = html.rfind('</body>')
        if idx != -1:
            html = html[:idx] + tag + html[idx:]
        else:
            html = html.rstrip() + '\n' + tag
        added.append(script_name)

    if added:
        with open(html_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(html)
    return added


def patch_web_bridges(only_local=False):
    local_html = os.path.join(WWW_DIR, 'index.html')
    added_local = _inject_bridge_script_tags(local_html)
    if added_local:
        print(f'mobile/www/index.html actualizado con: {", ".join(added_local)}.')
    else:
        print('mobile/www/index.html ya incluye share-bridge.js y update-bridge.js (listo).')

    if only_local:
        return

    public_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'assets', 'public')
    if os.path.isdir(public_dir):
        for script_name in ('share-bridge.js', 'update-bridge.js'):
            src_js = os.path.join(WWW_DIR, script_name)
            dst_js = os.path.join(public_dir, script_name)
            if os.path.isfile(src_js):
                shutil.copyfile(src_js, dst_js)
        pub_html = os.path.join(public_dir, 'index.html')
        added_pub = _inject_bridge_script_tags(pub_html)
        if added_pub:
            print(f'assets/public/index.html actualizado con: {", ".join(added_pub)}.')


def patch_styles_and_colors():
    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    res_values = os.path.join(res_dir, 'values')
    os.makedirs(res_values, exist_ok=True)

    bg_hex = '#1E1F28'
    found_bg_color = False
    for xml_file in glob.glob(os.path.join(res_values, '*.xml')):
        with open(xml_file, 'r', encoding='utf-8') as f:
            content = f.read()
        if 'name="ic_launcher_background"' in content:
            found_bg_color = True
            nuevo = re.sub(
                r'(<color\s+name="ic_launcher_background">\s*)#[0-9A-Fa-f]{3,8}(\s*</color>)',
                r'\1' + bg_hex + r'\2',
                content,
            )
            with open(xml_file, 'w', encoding='utf-8', newline='\n') as f:
                f.write(nuevo)

    if not found_bg_color:
        ic_bg_xml = os.path.join(res_values, 'ic_launcher_background.xml')
        with open(ic_bg_xml, 'w', encoding='utf-8', newline='\n') as f:
            f.write(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<resources>\n'
                f'    <color name="ic_launcher_background">{bg_hex}</color>\n'
                '</resources>\n'
            )

    anydpi_dir = os.path.join(res_dir, 'mipmap-anydpi-v26')
    os.makedirs(anydpi_dir, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@mipmap/ic_launcher_background"/>\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
        '</adaptive-icon>\n'
    )
    for fname in ('ic_launcher.xml', 'ic_launcher_round.xml'):
        with open(os.path.join(anydpi_dir, fname), 'w', encoding='utf-8', newline='\n') as f:
            f.write(adaptive_xml)

    styles_path = os.path.join(res_values, 'styles.xml')
    if os.path.isfile(styles_path):
        with open(styles_path, 'r', encoding='utf-8') as f:
            st = f.read()
        dark_items = (
            '        <item name="android:statusBarColor">#070709</item>\n'
            '        <item name="android:navigationBarColor">#070709</item>\n'
            '        <item name="android:windowBackground">#070709</item>\n'
            '        <item name="android:windowLightStatusBar">false</item>\n'
        )
        if 'android:statusBarColor' not in st and 'AppTheme.NoActionBar"' in st:
            idx = st.find('</style>', st.find('AppTheme.NoActionBar"'))
            if idx != -1:
                st = st[:idx] + dark_items + st[idx:]
                with open(styles_path, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(st)
                print('styles.xml actualizado con barras negro humo #070709.')


def _build_vector_emblem(Image, ImageDraw, out_size=512):
    out = Image.new('RGBA', (out_size, out_size), (0, 0, 0, 0))
    mask = Image.new('L', (out_size, out_size), 0)
    s = out_size / 256.0
    ImageDraw.Draw(mask).polygon([
        (127.5 * s, 52.0 * s),
        (213.5 * s, 200.5 * s),
        (159.0 * s, 152.0 * s),
        (41.0 * s, 201.0 * s),
    ], fill=255)
    grad = Image.new('RGBA', (1, out_size))
    gpx = grad.load()
    y0, y1 = 52.0 * s, 201.0 * s
    for y in range(out_size):
        u = max(0.0, min(1.0, (y - y0) / max(1.0, y1 - y0)))
        gr = int(round(146 + (238 - 146) * u))
        gg = int(round(1 + (51 - 1) * u))
        gb = int(round(252 + (66 - 252) * u))
        gpx[0, y] = (gr, gg, gb, 255)
    grad_full = grad.resize((out_size, out_size), Image.Resampling.BILINEAR)
    out.paste(grad_full, (0, 0), mask)
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def _extract_emblem_from_ico(Image, ImageDraw, src_rgba, out_size=512):
    im = src_rgba.resize((out_size, out_size), Image.Resampling.LANCZOS)
    px = im.load()
    out = Image.new('RGBA', (out_size, out_size), (0, 0, 0, 0))
    opx = out.load()
    colored_count = 0
    for y in range(out_size):
        for x in range(out_size):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            chroma = max(abs(r - g), abs(b - g))
            if chroma <= 14:
                continue
            t = 1.0 if chroma >= 36 else (chroma - 14.0) / 22.0
            na = int(round(a * t))
            if na > 0:
                boost = 1.0 / max(0.38, t) if t < 0.92 else 1.0
                opx[x, y] = (
                    min(255, int(round(r * boost))),
                    min(255, int(round(g * boost))),
                    min(255, int(round(b * boost))),
                    na,
                )
                colored_count += 1
    if colored_count < 400:
        return _build_vector_emblem(Image, ImageDraw, out_size)
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def _make_graphite_bg(Image, sz):
    base = 108
    im = Image.new('RGBA', (base, base))
    px = im.load()
    for y in range(base):
        fy = y / (base - 1)
        for x in range(base):
            fx = x / (base - 1)
            diag = 1.0 - (0.55 * fx + 0.45 * fy)
            rad = math.hypot(fx - 0.46, fy - 0.38)
            glow = max(0.0, 1.0 - rad * 1.35)
            val = 25.0 + 21.0 * diag + 9.0 * glow
            r = min(255, int(round(val * 0.98)))
            g = min(255, int(round(val * 1.00)))
            b = min(255, int(round(val * 1.18)))
            px[x, y] = (r, g, b, 255)
    return im if sz == base else im.resize((sz, sz), Image.Resampling.BILINEAR)


def _paste_centered_contain(canvas, emblem, max_dim, y_bias=0):
    from PIL import Image
    ew, eh = emblem.size
    scale = max_dim / max(ew, eh)
    nw = max(8, int(round(ew * scale)))
    nh = max(8, int(round(eh * scale)))
    resized = emblem.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = (canvas.size[0] - nw) // 2
    oy = (canvas.size[1] - nh) // 2 + y_bias
    canvas.paste(resized, (ox, oy), resized)


def generate_icons():
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print('Pillow no disponible; se mantienen iconos por defecto.')
        return

    ico_path = os.path.join(ROOT_DIR, 'logo.ico')
    emblem = None
    if os.path.isfile(ico_path):
        try:
            im = Image.open(ico_path)
            best = im.copy()
            best_area = im.size[0] * im.size[1]
            for i in range(getattr(im, 'n_frames', 1)):
                im.seek(i)
                area = im.size[0] * im.size[1]
                if area >= best_area:
                    best_area = area
                    best = im.copy()
            emblem = _extract_emblem_from_ico(Image, ImageDraw, best.convert('RGBA'), 512)
            print(f'Emblema puro extraido desde logo.ico ({emblem.size[0]}x{emblem.size[1]})')
        except Exception as e:
            print(f'No se pudo abrir logo.ico ({e}); usando emblema vectorial exacto.')

    if emblem is None:
        emblem = _build_vector_emblem(Image, ImageDraw, 512)

    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    densities = [
        ('mipmap-mdpi',    48,  108),
        ('mipmap-hdpi',    72,  162),
        ('mipmap-xhdpi',   96,  216),
        ('mipmap-xxhdpi',  144, 324),
        ('mipmap-xxxhdpi', 192, 432),
    ]

    for folder, leg_sz, adp_sz in densities:
        out_dir = os.path.join(res_dir, folder)
        os.makedirs(out_dir, exist_ok=True)

        for old_ext in (
            'ic_launcher.webp',
            'ic_launcher_round.webp',
            'ic_launcher_foreground.webp',
            'ic_launcher_background.webp',
        ):
            p_old = os.path.join(out_dir, old_ext)
            if os.path.isfile(p_old):
                os.remove(p_old)

        adp_bg = _make_graphite_bg(Image, adp_sz)
        adp_bg.save(os.path.join(out_dir, 'ic_launcher_background.png'), format='PNG')

        fg_canvas = Image.new('RGBA', (adp_sz, adp_sz), (0, 0, 0, 0))
        _paste_centered_contain(fg_canvas, emblem, int(adp_sz * 0.44), y_bias=-int(adp_sz * 0.015))
        fg_canvas.save(os.path.join(out_dir, 'ic_launcher_foreground.png'), format='PNG')

        leg_bg = _make_graphite_bg(Image, leg_sz)
        _paste_centered_contain(leg_bg, emblem, int(leg_sz * 0.62), y_bias=-int(leg_sz * 0.02))

        sq_img = Image.new('RGBA', (leg_sz, leg_sz), (0, 0, 0, 0))
        sq_mask = Image.new('L', (leg_sz, leg_sz), 0)
        rad = max(8, int(leg_sz * 0.24))
        ImageDraw.Draw(sq_mask).rounded_rectangle((1, 1, leg_sz - 2, leg_sz - 2), radius=rad, fill=255)
        sq_img.paste(leg_bg, (0, 0), sq_mask)
        ImageDraw.Draw(sq_img).rounded_rectangle(
            (1, 1, leg_sz - 2, leg_sz - 2), radius=rad, outline=(255, 255, 255, 34), width=max(1, leg_sz // 64)
        )
        sq_img.save(os.path.join(out_dir, 'ic_launcher.png'), format='PNG')

        rnd_img = Image.new('RGBA', (leg_sz, leg_sz), (0, 0, 0, 0))
        rnd_mask = Image.new('L', (leg_sz, leg_sz), 0)
        ImageDraw.Draw(rnd_mask).ellipse((1, 1, leg_sz - 2, leg_sz - 2), fill=255)
        rnd_img.paste(leg_bg, (0, 0), rnd_mask)
        ImageDraw.Draw(rnd_img).ellipse(
            (1, 1, leg_sz - 2, leg_sz - 2), outline=(255, 255, 255, 38), width=max(1, leg_sz // 64)
        )
        rnd_img.save(os.path.join(out_dir, 'ic_launcher_round.png'), format='PNG')

    print('Iconos Android adaptativos y redondos (mdpi..xxxhdpi) generados correctamente.')


def main():
    if '--preparar-web' in sys.argv:
        patch_web_bridges(only_local=True)
        return

    ver_name = (os.environ.get('MOBILE_VERSION') or '1.0.3').strip()
    run_num = int(os.environ.get('GITHUB_RUN_NUMBER') or '3')
    ver_code = 10000 + run_num
    patch_build_gradle(ver_name, ver_code)
    authority_tpl = patch_manifest_permissions()
    patch_main_activity(authority_tpl)
    patch_web_bridges(only_local=False)
    patch_styles_and_colors()
    generate_icons()


if __name__ == '__main__':
    main()
