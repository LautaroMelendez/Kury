"""Prepara el proyecto Android generado por Capacitor durante el build de GitHub Actions:
1. Ajusta versionCode (incremental con GITHUB_RUN_NUMBER), versionName e inyecta
   androidx.biometric:biometric en app/build.gradle.
2. Parchea repositorios Gradle para priorizar el espejo Maven Central de Google Cloud
   (evita HTTP 429 en runners compartidos de GitHub Actions) y ajusta gradle.properties.
3. Agrega permisos de audio, notificaciones (POST_NOTIFICATIONS), biometria (USE_BIOMETRIC),
   servicio en primer plano para Keep-Alive de IA (FOREGROUND_SERVICE_DATA_SYNC / WAKE_LOCK),
   boot receiver y autoinstalacion OTA (REQUEST_INSTALL_PACKAGES); registra FileProvider,
   intent-filters de Compartir y los dos Widgets nativos (4x1 Acciones + 4x2 Resumen).
4. Genera las clases Java nativas:
   - MainActivity.java (KuryShareNative, KuryUpdateNative, KuryBiometricNative,
     KuryNotifyNative, KuryWidgetNative, KuryActionNative)
   - KuryKeepAliveService.java (mantiene viva la peticion a la IA en segundo plano)
   - KuryReminderReceiver.java + KuryBootReceiver.java (recordatorios locales)
   - KuryWidgetHelper.java + KuryQuickWidgetProvider.java + KurySummaryWidgetProvider.java
5. Genera layouts, drawables vectoriales (incluido icono monocromo de notificacion) y XMLs
   de configuracion de los widgets.
6. Asegura que native-features.js, share-bridge.js y update-bridge.js esten enlazados en
   index.html (tanto en www/ como en assets/public/).
7. Configura barra de estado y navegacion en negro humo (#070709) en styles.xml.
8. Extrae el emblema real de ../logo.ico y genera iconos adaptativos (mdpi..xxxhdpi).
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
ANDROID_DIR = os.path.join(MOBILE_DIR, 'android')
ANDROID_APP_DIR = os.path.join(ANDROID_DIR, 'app')

BRIDGE_SCRIPTS = ('native-features.js', 'share-bridge.js', 'update-bridge.js')
MAVEN_MIRROR_URL = 'https://maven-central.storage-download.googleapis.com/maven2/'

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

EXTRA_COMPONENTS_XML = """        <service
            android:name=".KuryKeepAliveService"
            android:exported="false"
            android:foregroundServiceType="dataSync" />

        <service
            android:name=".KuryMediaListenerService"
            android:label="Kury · Control de música"
            android:permission="android.permission.BIND_NOTIFICATION_LISTENER_SERVICE"
            android:exported="true">
            <intent-filter>
                <action android:name="android.service.notification.NotificationListenerService" />
            </intent-filter>
        </service>

        <receiver
            android:name=".KuryReminderReceiver"
            android:exported="false" />

        <receiver
            android:name=".KuryWidgetActionReceiver"
            android:exported="false" />

        <receiver
            android:name=".KuryBootReceiver"
            android:exported="false">
            <intent-filter>
                <action android:name="android.intent.action.BOOT_COMPLETED" />
                <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
            </intent-filter>
        </receiver>

        <!-- 1x1 Widgets -->
        <receiver
            android:name=".KuryMiniOrbWidgetProvider"
            android:exported="true"
            android:label="@string/widget_mini_orb_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_mini_orb_info" />
        </receiver>

        <receiver
            android:name=".KuryMiniRingWidgetProvider"
            android:exported="true"
            android:label="@string/widget_mini_ring_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_mini_ring_info" />
        </receiver>

        <!-- 2x1 Widgets -->
        <receiver
            android:name=".KuryClockPillWidgetProvider"
            android:exported="true"
            android:label="@string/widget_clock_pill_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_clock_pill_info" />
        </receiver>

        <receiver
            android:name=".KuryBalancePillWidgetProvider"
            android:exported="true"
            android:label="@string/widget_balance_pill_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_balance_pill_info" />
        </receiver>

        <receiver
            android:name=".KuryTimerPillWidgetProvider"
            android:exported="true"
            android:label="@string/widget_timer_pill_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_timer_pill_info" />
        </receiver>

        <!-- 2x2 Widgets -->
        <receiver
            android:name=".KuryOrbWidgetProvider"
            android:exported="true"
            android:label="@string/widget_orb_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_orb_info" />
        </receiver>

        <receiver
            android:name=".KuryPulseWidgetProvider"
            android:exported="true"
            android:label="@string/widget_pulse_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_pulse_info" />
        </receiver>

        <receiver
            android:name=".KuryRingWidgetProvider"
            android:exported="true"
            android:label="@string/widget_ring_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_ring_info" />
        </receiver>

        <receiver
            android:name=".KuryQuadWidgetProvider"
            android:exported="true"
            android:label="@string/widget_quad_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_quad_info" />
        </receiver>

        <receiver
            android:name=".KuryCalendarWidgetProvider"
            android:exported="true"
            android:label="@string/widget_calendar_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_calendar_info" />
        </receiver>

        <receiver
            android:name=".KuryWeatherWidgetProvider"
            android:exported="true"
            android:label="@string/widget_weather_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_weather_info" />
        </receiver>

        <receiver
            android:name=".KuryNoteWidgetProvider"
            android:exported="true"
            android:label="@string/widget_note_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_note_info" />
        </receiver>

        <!-- 4x2 Widgets -->
        <receiver
            android:name=".KuryClockHeroWidgetProvider"
            android:exported="true"
            android:label="@string/widget_clock_hero_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_clock_hero_info" />
        </receiver>

        <receiver
            android:name=".KuryMusicWidgetProvider"
            android:exported="true"
            android:label="@string/widget_music_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_music_info" />
        </receiver>

        <receiver
            android:name=".KuryTasksListWidgetProvider"
            android:exported="true"
            android:label="@string/widget_tasks_list_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_tasks_list_info" />
        </receiver>
"""

# ═══════════════════════════════════════════════════════════════════════════
# PLANTILLAS JAVA NATIVAS
# ═══════════════════════════════════════════════════════════════════════════

KURY_KEEP_ALIVE_SERVICE_JAVA = r"""package __PACKAGE_NAME__;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;

import androidx.core.app.NotificationCompat;

public class KuryKeepAliveService extends Service {

    public static final String CHANNEL_AI_PROGRESS = "kury_ai_progress";
    public static final String CHANNEL_AI_RESPONSES = "kury_ai_responses";
    public static final String CHANNEL_REMINDERS = "kury_reminders";
    public static final String EXTRA_LABEL = "label";
    private static final int FOREGROUND_NOTIF_ID = 41001;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private PowerManager.WakeLock wakeLock;
    private final Runnable autoStopRunnable = new Runnable() {
        @Override
        public void run() {
            stopSelf();
        }
    };

    public static void ensureChannels(Context ctx) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;

        NotificationChannel chResp = new NotificationChannel(
            CHANNEL_AI_RESPONSES,
            "Respuestas de Kury IA",
            NotificationManager.IMPORTANCE_HIGH
        );
        chResp.setDescription("Avisos cuando el Agente Kury responde un comprobante, audio o consulta.");
        chResp.enableVibration(true);
        nm.createNotificationChannel(chResp);

        NotificationChannel chProg = new NotificationChannel(
            CHANNEL_AI_PROGRESS,
            "Kury procesando en segundo plano",
            NotificationManager.IMPORTANCE_LOW
        );
        chProg.setDescription("Mantiene activa la consulta al Agente Kury si cambiás de app.");
        chProg.setSound(null, null);
        chProg.enableVibration(false);
        nm.createNotificationChannel(chProg);

        NotificationChannel chRem = new NotificationChannel(
            CHANNEL_REMINDERS,
            "Recordatorios de Kury",
            NotificationManager.IMPORTANCE_DEFAULT
        );
        chRem.setDescription("Recordatorios de itinerario, tareas y jornada activa.");
        nm.createNotificationChannel(chRem);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        ensureChannels(this);
        String label = (intent != null && intent.getStringExtra(EXTRA_LABEL) != null)
            ? intent.getStringExtra(EXTRA_LABEL)
            : "Analizando tu consulta...";

        Intent openIntent = new Intent(this, MainActivity.class);
        openIntent.putExtra("kury_action", "open_chat");
        openIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            piFlags |= PendingIntent.FLAG_IMMUTABLE;
        }
        PendingIntent pi = PendingIntent.getActivity(this, 41001, openIntent, piFlags);

        Notification notif = new NotificationCompat.Builder(this, CHANNEL_AI_PROGRESS)
            .setSmallIcon(R.drawable.ic_kury_notify)
            .setContentTitle("Kury IA trabajando")
            .setContentText(label)
            .setOngoing(true)
            .setSilent(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setCategory(NotificationCompat.CATEGORY_PROGRESS)
            .setContentIntent(pi)
            .build();

        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(FOREGROUND_NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
            } else {
                startForeground(FOREGROUND_NOTIF_ID, notif);
            }
        } catch (Throwable ignored) {
            stopSelf();
            return START_NOT_STICKY;
        }

        acquireWakeLock();
        handler.removeCallbacks(autoStopRunnable);
        handler.postDelayed(autoStopRunnable, 110_000L);
        return START_NOT_STICKY;
    }

    private void acquireWakeLock() {
        try {
            if (wakeLock == null) {
                PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
                if (pm != null) {
                    wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, getPackageName() + ":KuryAiKeepAlive");
                    wakeLock.setReferenceCounted(false);
                }
            }
            if (wakeLock != null && !wakeLock.isHeld()) {
                wakeLock.acquire(120_000L);
            }
        } catch (Throwable ignored) {
        }
    }

    private void releaseWakeLock() {
        try {
            if (wakeLock != null && wakeLock.isHeld()) {
                wakeLock.release();
            }
        } catch (Throwable ignored) {
        }
    }

    @Override
    public void onDestroy() {
        handler.removeCallbacks(autoStopRunnable);
        releaseWakeLock();
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
                stopForeground(STOP_FOREGROUND_REMOVE);
            } else {
                stopForeground(true);
            }
        } catch (Throwable ignored) {
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
"""

KURY_REMINDER_RECEIVER_JAVA = r"""package __PACKAGE_NAME__;

import android.app.AlarmManager;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import androidx.core.app.NotificationCompat;

import org.json.JSONObject;

import java.util.Iterator;

public class KuryReminderReceiver extends BroadcastReceiver {

    public static final String PREFS_NAME = "kury_reminders_prefs";
    public static final String KEY_ITEMS = "items_json";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (context == null || intent == null) return;
        KuryKeepAliveService.ensureChannels(context);

        int id = intent.getIntExtra("rem_id", 50001);
        String title = intent.getStringExtra("rem_title");
        String body = intent.getStringExtra("rem_body");
        String deepAction = intent.getStringExtra("rem_action");
        if (title == null || title.trim().isEmpty()) title = "Recordatorio de Kury";
        if (body == null) body = "";
        if (deepAction == null || deepAction.trim().isEmpty()) deepAction = "open_itinerario";

        Intent openIntent = new Intent(context, MainActivity.class);
        openIntent.putExtra("kury_action", deepAction);
        openIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            piFlags |= PendingIntent.FLAG_IMMUTABLE;
        }
        PendingIntent pi = PendingIntent.getActivity(context, id, openIntent, piFlags);

        NotificationCompat.Builder nb = new NotificationCompat.Builder(context, KuryKeepAliveService.CHANNEL_REMINDERS)
            .setSmallIcon(R.drawable.ic_kury_notify)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(new NotificationCompat.BigTextStyle().bigText(body))
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setContentIntent(pi);

        NotificationManager nm = (NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            try {
                nm.notify(id, nb.build());
            } catch (Throwable ignored) {
            }
        }
        removeStored(context, id);
    }

    public static void schedule(Context ctx, int id, long triggerAtMs, String title, String body, String deepAction) {
        if (ctx == null || triggerAtMs <= System.currentTimeMillis()) return;
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;

        Intent i = new Intent(ctx, KuryReminderReceiver.class);
        i.putExtra("rem_id", id);
        i.putExtra("rem_title", title);
        i.putExtra("rem_body", body);
        i.putExtra("rem_action", deepAction);

        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        PendingIntent pi = PendingIntent.getBroadcast(ctx, id, i, flags);

        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMs, pi);
            } else {
                am.set(AlarmManager.RTC_WAKEUP, triggerAtMs, pi);
            }
            saveStored(ctx, id, triggerAtMs, title, body, deepAction);
        } catch (Throwable ignored) {
        }
    }

    public static void cancel(Context ctx, int id) {
        if (ctx == null) return;
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        Intent i = new Intent(ctx, KuryReminderReceiver.class);
        int flags = PendingIntent.FLAG_NO_CREATE;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        PendingIntent pi = PendingIntent.getBroadcast(ctx, id, i, flags);
        if (pi != null && am != null) {
            am.cancel(pi);
            pi.cancel();
        }
        removeStored(ctx, id);
    }

    public static void cancelAll(Context ctx) {
        if (ctx == null) return;
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            String raw = sp.getString(KEY_ITEMS, "{}");
            JSONObject obj = new JSONObject(raw);
            Iterator<String> keys = obj.keys();
            while (keys.hasNext()) {
                String k = keys.next();
                try {
                    cancelOnlyAlarm(ctx, Integer.parseInt(k));
                } catch (Exception ignored) {
                }
            }
            sp.edit().putString(KEY_ITEMS, "{}").apply();
        } catch (Exception ignored) {
        }
    }

    private static void cancelOnlyAlarm(Context ctx, int id) {
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        Intent i = new Intent(ctx, KuryReminderReceiver.class);
        int flags = PendingIntent.FLAG_NO_CREATE;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        PendingIntent pi = PendingIntent.getBroadcast(ctx, id, i, flags);
        if (pi != null && am != null) {
            am.cancel(pi);
            pi.cancel();
        }
    }

    public static void rescheduleAll(Context ctx) {
        if (ctx == null) return;
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            String raw = sp.getString(KEY_ITEMS, "{}");
            JSONObject obj = new JSONObject(raw);
            JSONObject kept = new JSONObject();
            long now = System.currentTimeMillis();
            Iterator<String> keys = obj.keys();
            while (keys.hasNext()) {
                String k = keys.next();
                JSONObject item = obj.optJSONObject(k);
                if (item == null) continue;
                long ts = item.optLong("ts", 0L);
                if (ts > now + 5000L) {
                    int id = Integer.parseInt(k);
                    schedule(ctx, id, ts, item.optString("title", "Kury"), item.optString("body", ""), item.optString("action", "open_itinerario"));
                    kept.put(k, item);
                }
            }
            sp.edit().putString(KEY_ITEMS, kept.toString()).apply();
        } catch (Exception ignored) {
        }
    }

    private static void saveStored(Context ctx, int id, long ts, String title, String body, String action) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            JSONObject obj = new JSONObject(sp.getString(KEY_ITEMS, "{}"));
            JSONObject item = new JSONObject();
            item.put("ts", ts);
            item.put("title", title != null ? title : "");
            item.put("body", body != null ? body : "");
            item.put("action", action != null ? action : "open_itinerario");
            obj.put(String.valueOf(id), item);
            sp.edit().putString(KEY_ITEMS, obj.toString()).apply();
        } catch (Exception ignored) {
        }
    }

    private static void removeStored(Context ctx, int id) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            JSONObject obj = new JSONObject(sp.getString(KEY_ITEMS, "{}"));
            obj.remove(String.valueOf(id));
            sp.edit().putString(KEY_ITEMS, obj.toString()).apply();
        } catch (Exception ignored) {
        }
    }
}
"""

KURY_BOOT_RECEIVER_JAVA = r"""package __PACKAGE_NAME__;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public class KuryBootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (context == null || intent == null) return;
        String act = intent.getAction();
        if (Intent.ACTION_BOOT_COMPLETED.equals(act) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(act)) {
            KuryReminderReceiver.rescheduleAll(context);
            KuryWidgetHelper.updateAllWidgets(context);
        }
    }
}
"""

KURY_WIDGET_HELPER_JAVA = r"""package __PACKAGE_NAME__;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

public class KuryWidgetHelper {

    public static final String PREFS_NAME = "kury_widget_prefs";
    public static final String KEY_SNAPSHOT = "snapshot_json";
    public static final String KEY_WEATHER_CFG = "weather_cfg_json";
    public static final String KEY_WEATHER_DATA = "weather_data_json";
    public static final String KEY_MEDIA_STATE = "media_state_json";
    public static final String KEY_MUTATIONS = "mutations_json";

    public static volatile Bitmap CURRENT_ALBUM_ART = null;

    public static void saveSnapshot(Context ctx, String json) {
        if (ctx == null || json == null) return;
        SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        sp.edit().putString(KEY_SNAPSHOT, json).apply();
        updateAllWidgets(ctx);
    }

    public static JSONObject readSnapshot(Context ctx) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            String raw = sp.getString(KEY_SNAPSHOT, "{}");
            return new JSONObject(raw);
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    public static void saveWeatherConfig(Context ctx, String city, double lat, double lon) {
        if (ctx == null) return;
        try {
            JSONObject obj = new JSONObject();
            obj.put("city", city != null ? city.trim() : "");
            obj.put("lat", lat);
            obj.put("lon", lon);
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            sp.edit().putString(KEY_WEATHER_CFG, obj.toString()).apply();
        } catch (Exception ignored) {
        }
    }

    public static JSONObject readWeatherConfig(Context ctx) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            return new JSONObject(sp.getString(KEY_WEATHER_CFG, "{}"));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    public static void saveWeatherData(Context ctx, JSONObject data) {
        if (ctx == null || data == null) return;
        SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        sp.edit().putString(KEY_WEATHER_DATA, data.toString()).apply();
        updateAllWidgets(ctx);
    }

    public static JSONObject readWeatherData(Context ctx) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            return new JSONObject(sp.getString(KEY_WEATHER_DATA, "{}"));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    public static void saveMediaState(Context ctx, JSONObject data, Bitmap art) {
        if (ctx == null || data == null) return;
        if (art != null) {
            try {
                CURRENT_ALBUM_ART = KuryWidgetArt.renderAlbumArtBitmap(art);
            } catch (Throwable ignored) {
                CURRENT_ALBUM_ART = null;
            }
        } else if (data.optBoolean("clearArt", false)) {
            CURRENT_ALBUM_ART = null;
        }
        SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
        sp.edit().putString(KEY_MEDIA_STATE, data.toString()).apply();
        updateMusicWidgets(ctx);
    }

    public static JSONObject readMediaState(Context ctx) {
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            return new JSONObject(sp.getString(KEY_MEDIA_STATE, "{}"));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    public static synchronized void appendMutation(Context ctx, JSONObject mut) {
        if (ctx == null || mut == null) return;
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            JSONArray arr = new JSONArray(sp.getString(KEY_MUTATIONS, "[]"));
            arr.put(mut);
            sp.edit().putString(KEY_MUTATIONS, arr.toString()).apply();
        } catch (Exception ignored) {
        }
    }

    public static synchronized String consumeMutations(Context ctx) {
        if (ctx == null) return "[]";
        try {
            SharedPreferences sp = ctx.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE);
            String raw = sp.getString(KEY_MUTATIONS, "[]");
            if (!"[]".equals(raw)) {
                sp.edit().putString(KEY_MUTATIONS, "[]").apply();
            }
            return raw;
        } catch (Exception e) {
            return "[]";
        }
    }

    public static PendingIntent actionPendingIntent(Context ctx, String action, int requestCode) {
        Intent i = new Intent(ctx, MainActivity.class);
        i.setAction("com.kury.app.WIDGET_ACTION_" + action + "_" + requestCode);
        i.putExtra("kury_action", action);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getActivity(ctx, requestCode, i, flags);
    }

    public static PendingIntent broadcastPendingIntent(Context ctx, String broadcastAction, String extraKey, String extraVal, int requestCode) {
        Intent i = new Intent(ctx, KuryWidgetActionReceiver.class);
        i.setAction(broadcastAction);
        if (extraKey != null && extraVal != null) {
            i.putExtra(extraKey, extraVal);
        }
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getBroadcast(ctx, requestCode, i, flags);
    }

    public static void updateMusicWidgets(Context ctx) {
        if (ctx == null) return;
        try {
            AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
            int[] ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryMusicWidgetProvider.class));
            if (ids != null && ids.length > 0) {
                KuryMusicWidgetProvider.updateWidgets(ctx, mgr, ids);
            }
        } catch (Throwable ignored) {
        }
    }

    public static void updateAllWidgets(Context ctx) {
        if (ctx == null) return;
        try {
            AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
            int[] ids;
            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryMiniOrbWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryMiniOrbWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryMiniRingWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryMiniRingWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryClockPillWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryClockPillWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryBalancePillWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryBalancePillWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryTimerPillWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryTimerPillWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryOrbWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryOrbWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryPulseWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryPulseWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryRingWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryRingWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryQuadWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryQuadWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryCalendarWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryCalendarWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryWeatherWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryWeatherWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryNoteWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryNoteWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryClockHeroWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryClockHeroWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryMusicWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryMusicWidgetProvider.updateWidgets(ctx, mgr, ids);

            ids = mgr.getAppWidgetIds(new ComponentName(ctx, KuryTasksListWidgetProvider.class));
            if (ids != null && ids.length > 0) KuryTasksListWidgetProvider.updateWidgets(ctx, mgr, ids);
        } catch (Throwable ignored) {
        }
    }
}
"""

KURY_WIDGET_ART_JAVA = r"""package __PACKAGE_NAME__;

import android.graphics.Bitmap;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.SweepGradient;
import android.graphics.Typeface;

import java.util.Calendar;
import java.util.Set;

public class KuryWidgetArt {

    private static final String[] MONTHS_ES = {
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    };
    private static final String[] DAYS_HDR = {"L", "M", "X", "J", "V", "S", "D"};

    public static Bitmap renderOrbBitmap(int size) {
        int sz = Math.max(96, Math.min(240, size));
        float cx = sz / 2f;
        float cy = sz / 2f;
        Bitmap bmp = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);

        Paint glow = new Paint(Paint.ANTI_ALIAS_FLAG);
        glow.setShader(new RadialGradient(
            cx, cy, sz * 0.49f,
            new int[]{
                Color.argb(132, 162, 28, 224),
                Color.argb(72, 222, 42, 118),
                Color.argb(0, 14, 14, 20)
            },
            new float[]{0f, 0.52f, 1f},
            Shader.TileMode.CLAMP
        ));
        c.drawCircle(cx, cy, sz * 0.49f, glow);

        Paint halo = new Paint(Paint.ANTI_ALIAS_FLAG);
        halo.setStyle(Paint.Style.STROKE);
        halo.setStrokeWidth(Math.max(1.8f, sz * 0.011f));
        halo.setColor(Color.argb(46, 255, 255, 255));
        c.drawCircle(cx, cy, sz * 0.40f, halo);

        float rOrb = sz * 0.32f;
        Paint orbFill = new Paint(Paint.ANTI_ALIAS_FLAG);
        orbFill.setShader(new RadialGradient(
            cx - rOrb * 0.25f, cy - rOrb * 0.3f, rOrb * 1.3f,
            Color.argb(248, 36, 34, 48),
            Color.argb(250, 13, 13, 19),
            Shader.TileMode.CLAMP
        ));
        c.drawCircle(cx, cy, rOrb, orbFill);

        Paint orbStroke = new Paint(Paint.ANTI_ALIAS_FLAG);
        orbStroke.setStyle(Paint.Style.STROKE);
        orbStroke.setStrokeWidth(Math.max(2.2f, sz * 0.013f));
        orbStroke.setShader(new LinearGradient(
            cx - rOrb, cy - rOrb, cx + rOrb, cy + rOrb,
            Color.argb(190, 158, 42, 252),
            Color.argb(185, 238, 66, 92),
            Shader.TileMode.CLAMP
        ));
        c.drawCircle(cx, cy, rOrb, orbStroke);

        float eSize = sz * 0.41f;
        float ox = cx - eSize / 2f;
        float oy = cy - eSize / 2f - sz * 0.01f;
        float s = eSize / 256f;
        Path emblem = new Path();
        emblem.moveTo(ox + 127.5f * s, oy + 46f * s);
        emblem.lineTo(ox + 214f * s, oy + 202f * s);
        emblem.lineTo(ox + 159f * s, oy + 152f * s);
        emblem.lineTo(ox + 41f * s, oy + 202f * s);
        emblem.close();

        Paint emPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        emPaint.setStyle(Paint.Style.FILL);
        emPaint.setShader(new LinearGradient(
            cx, oy + 46f * s, cx, oy + 202f * s,
            new int[]{Color.parseColor("#A855F7"), Color.parseColor("#D946EF"), Color.parseColor("#F43F5E")},
            new float[]{0f, 0.52f, 1f},
            Shader.TileMode.CLAMP
        ));
        c.drawPath(emblem, emPaint);
        return bmp;
    }

    public static Bitmap renderRingBitmap(int pct, int size, float stroke) {
        int clamped = Math.max(0, Math.min(100, pct));
        int sz = Math.max(96, Math.min(240, size));
        float cx = sz / 2f;
        float cy = sz / 2f;
        float pad = stroke / 2f + sz * 0.055f;
        RectF rect = new RectF(pad, pad, sz - pad, sz - pad);

        Bitmap bmp = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);

        if (clamped > 0) {
            Paint aura = new Paint(Paint.ANTI_ALIAS_FLAG);
            aura.setShader(new RadialGradient(
                cx, cy, sz * 0.45f,
                Color.argb(46, 168, 85, 247),
                Color.argb(0, 14, 14, 20),
                Shader.TileMode.CLAMP
            ));
            c.drawCircle(cx, cy, sz * 0.45f, aura);
        }

        Paint track = new Paint(Paint.ANTI_ALIAS_FLAG);
        track.setStyle(Paint.Style.STROKE);
        track.setStrokeWidth(stroke);
        track.setColor(Color.argb(34, 255, 255, 255));
        c.drawArc(rect, 0f, 360f, false, track);

        if (clamped > 0) {
            float sweep = Math.max(10f, (clamped / 100f) * 360f);
            Paint arc = new Paint(Paint.ANTI_ALIAS_FLAG);
            arc.setStyle(Paint.Style.STROKE);
            arc.setStrokeWidth(stroke);
            arc.setStrokeCap(Paint.Cap.ROUND);
            arc.setShader(new SweepGradient(
                cx, cy,
                new int[]{
                    Color.parseColor("#9201FC"),
                    Color.parseColor("#C61C96"),
                    Color.parseColor("#EE3342"),
                    Color.parseColor("#9201FC")
                },
                new float[]{0f, 0.38f, 0.78f, 1f}
            ));
            c.save();
            c.rotate(-90f, cx, cy);
            c.drawArc(rect, 0f, sweep, false, arc);
            c.restore();
        }
        return bmp;
    }

    public static Bitmap renderFinanceBarBitmap(int incomeRatio, boolean hasData) {
        int w = 260;
        int h = 14;
        float r = h / 2f;
        Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);

        Paint bg = new Paint(Paint.ANTI_ALIAS_FLAG);
        bg.setColor(Color.argb(32, 255, 255, 255));
        c.drawRoundRect(new RectF(0f, 0f, w, h), r, r, bg);

        if (!hasData) return bmp;

        int clamped = Math.max(5, Math.min(95, incomeRatio));
        float gap = 5f;
        float split = (w * clamped) / 100f;

        Paint incP = new Paint(Paint.ANTI_ALIAS_FLAG);
        incP.setColor(Color.parseColor("#34D399"));
        c.drawRoundRect(new RectF(0f, 0f, Math.max(h, split - gap / 2f), h), r, r, incP);

        Paint expP = new Paint(Paint.ANTI_ALIAS_FLAG);
        expP.setColor(Color.parseColor("#F87171"));
        c.drawRoundRect(new RectF(Math.min(w - h, split + gap / 2f), 0f, w, h), r, r, expP);
        return bmp;
    }

    public static Bitmap renderCalendarBitmap(int year, int month0, int todayDay, Set<Integer> eventDays) {
        int w = 310;
        int h = 290;
        Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);

        // Month title
        Paint titleP = new Paint(Paint.ANTI_ALIAS_FLAG);
        titleP.setColor(Color.parseColor("#F3F3F6"));
        titleP.setTextSize(23f);
        titleP.setTypeface(Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD));
        String monthName = MONTHS_ES[Math.max(0, Math.min(11, month0))];
        c.drawText(monthName, 10f, 28f, titleP);

        Paint yearP = new Paint(Paint.ANTI_ALIAS_FLAG);
        yearP.setColor(Color.parseColor("#71717A"));
        yearP.setTextSize(17f);
        yearP.setTextAlign(Paint.Align.RIGHT);
        c.drawText(String.valueOf(year), w - 10f, 27f, yearP);

        // Weekday headers
        float padX = 12f;
        float colW = (w - padX * 2f) / 7f;
        Paint dowP = new Paint(Paint.ANTI_ALIAS_FLAG);
        dowP.setColor(Color.parseColor("#8E8E9A"));
        dowP.setTextSize(15f);
        dowP.setTypeface(Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD));
        dowP.setTextAlign(Paint.Align.CENTER);
        for (int i = 0; i < 7; i++) {
            c.drawText(DAYS_HDR[i], padX + colW * (i + 0.5f), 58f, dowP);
        }

        // Compute month calendar layout (Monday = 0 .. Sunday = 6)
        Calendar cal = Calendar.getInstance();
        cal.set(year, month0, 1);
        int daysInMonth = cal.getActualMaximum(Calendar.DAY_OF_MONTH);
        int firstDow = (cal.get(Calendar.DAY_OF_WEEK) + 5) % 7;
        int totalSlots = firstDow + daysInMonth;
        int rows = Math.max(5, (totalSlots + 6) / 7);
        float startY = 82f;
        float rowH = (h - startY - 6f) / rows;

        Paint dayP = new Paint(Paint.ANTI_ALIAS_FLAG);
        dayP.setTextSize(17f);
        dayP.setTextAlign(Paint.Align.CENTER);

        Paint todayBg = new Paint(Paint.ANTI_ALIAS_FLAG);
        todayBg.setShader(new LinearGradient(
            0f, 0f, w, h,
            Color.parseColor("#A855F7"),
            Color.parseColor("#F43F5E"),
            Shader.TileMode.CLAMP
        ));

        Paint dotP = new Paint(Paint.ANTI_ALIAS_FLAG);
        dotP.setColor(Color.parseColor("#A5B4FC"));

        for (int day = 1; day <= daysInMonth; day++) {
            int slot = firstDow + (day - 1);
            int col = slot % 7;
            int row = slot / 7;
            float cx = padX + colW * (col + 0.5f);
            float cy = startY + rowH * (row + 0.45f);
            boolean isToday = (day == todayDay);

            if (isToday) {
                float rad = Math.min(colW, rowH) * 0.44f;
                c.drawCircle(cx, cy - 5f, rad, todayBg);
                dayP.setColor(Color.WHITE);
                dayP.setTypeface(Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD));
            } else {
                dayP.setColor(col >= 5 ? Color.parseColor("#9A9AA8") : Color.parseColor("#E4E4E7"));
                dayP.setTypeface(Typeface.create(Typeface.SANS_SERIF, Typeface.NORMAL));
            }

            c.drawText(String.valueOf(day), cx, cy + 1f, dayP);

            if (!isToday && eventDays != null && eventDays.contains(day)) {
                c.drawCircle(cx, cy + 9.5f, 2.6f, dotP);
            }
        }
        return bmp;
    }

    public static Bitmap renderWeatherIconBitmap(int code, boolean isDay) {
        int sz = 112;
        Bitmap bmp = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(bmp);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);

        boolean clear = (code == 0);
        boolean partly = (code == 1 || code == 2);
        boolean rain = (code >= 51 && code <= 67) || (code >= 80 && code <= 82);
        boolean storm = (code >= 95);

        if (clear || partly) {
            float sx = partly ? 40f : 56f;
            float sy = partly ? 40f : 56f;
            float sr = partly ? 20f : 27f;
            if (isDay) {
                Paint glow = new Paint(Paint.ANTI_ALIAS_FLAG);
                glow.setShader(new RadialGradient(
                    sx, sy, sr * 1.9f,
                    Color.argb(120, 251, 191, 36),
                    Color.argb(0, 251, 191, 36),
                    Shader.TileMode.CLAMP
                ));
                c.drawCircle(sx, sy, sr * 1.9f, glow);
                p.setColor(Color.parseColor("#FBBF24"));
                c.drawCircle(sx, sy, sr, p);
            } else {
                p.setColor(Color.parseColor("#C7D2FE"));
                c.drawCircle(sx, sy, sr * 0.92f, p);
                Paint cut = new Paint(Paint.ANTI_ALIAS_FLAG);
                cut.setColor(Color.parseColor("#111117"));
                c.drawCircle(sx + sr * 0.42f, sy - sr * 0.28f, sr * 0.82f, cut);
            }
        }

        if (!clear) {
            Paint cloud = new Paint(Paint.ANTI_ALIAS_FLAG);
            cloud.setShader(new LinearGradient(
                24f, 38f, 92f, 82f,
                Color.parseColor("#F3F3F6"),
                Color.parseColor("#A1A1AA"),
                Shader.TileMode.CLAMP
            ));
            c.drawCircle(42f, 60f, 18f, cloud);
            c.drawCircle(64f, 52f, 22f, cloud);
            c.drawCircle(80f, 62f, 15f, cloud);
            c.drawRoundRect(new RectF(28f, 60f, 92f, 78f), 10f, 10f, cloud);
        }

        if (rain) {
            Paint drop = new Paint(Paint.ANTI_ALIAS_FLAG);
            drop.setColor(Color.parseColor("#38BDF8"));
            drop.setStrokeWidth(4.5f);
            drop.setStrokeCap(Paint.Cap.ROUND);
            c.drawLine(40f, 85f, 35f, 98f, drop);
            c.drawLine(58f, 85f, 53f, 98f, drop);
            c.drawLine(76f, 85f, 71f, 98f, drop);
        } else if (storm) {
            Paint bolt = new Paint(Paint.ANTI_ALIAS_FLAG);
            bolt.setColor(Color.parseColor("#FBBF24"));
            Path bp = new Path();
            bp.moveTo(60f, 78f);
            bp.lineTo(48f, 93f);
            bp.lineTo(58f, 93f);
            bp.lineTo(52f, 107f);
            bp.lineTo(70f, 89f);
            bp.lineTo(60f, 89f);
            bp.close();
            c.drawPath(bp, bolt);
        }
        return bmp;
    }

    public static Bitmap renderAlbumArtBitmap(Bitmap src) {
        int sz = 144;
        float rad = 24f;
        Bitmap out = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(out);

        if (src == null || src.getWidth() <= 0 || src.getHeight() <= 0) {
            Paint bg = new Paint(Paint.ANTI_ALIAS_FLAG);
            bg.setShader(new LinearGradient(
                0f, 0f, sz, sz,
                Color.parseColor("#2A1B3D"),
                Color.parseColor("#14141C"),
                Shader.TileMode.CLAMP
            ));
            c.drawRoundRect(new RectF(0f, 0f, sz, sz), rad, rad, bg);

            Paint ring = new Paint(Paint.ANTI_ALIAS_FLAG);
            ring.setStyle(Paint.Style.STROKE);
            ring.setStrokeWidth(3f);
            ring.setColor(Color.argb(80, 255, 255, 255));
            c.drawCircle(sz / 2f, sz / 2f, 34f, ring);
            c.drawCircle(sz / 2f, sz / 2f, 12f, ring);
            return out;
        }

        float scale = Math.max((float) sz / src.getWidth(), (float) sz / src.getHeight());
        float dx = (sz - src.getWidth() * scale) / 2f;
        float dy = (sz - src.getHeight() * scale) / 2f;

        BitmapShader shader = new BitmapShader(src, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP);
        Matrix m = new Matrix();
        m.setScale(scale, scale);
        m.postTranslate(dx, dy);
        shader.setLocalMatrix(m);

        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        p.setShader(shader);
        c.drawRoundRect(new RectF(0f, 0f, sz, sz), rad, rad, p);
        return out;
    }
}
"""

KURY_WEATHER_FETCHER_JAVA = r"""package __PACKAGE_NAME__;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;

public class KuryWeatherFetcher {

    private static final long STALE_MS = 45L * 60L * 1000L;
    private static volatile boolean fetching = false;

    public static void fetchIfStale(Context ctx) {
        if (ctx == null) return;
        JSONObject cfg = KuryWidgetHelper.readWeatherConfig(ctx);
        if (!cfg.has("lat") || !cfg.has("lon")) return;
        JSONObject cur = KuryWidgetHelper.readWeatherData(ctx);
        long ts = cur.optLong("fetchedAt", 0L);
        if (System.currentTimeMillis() - ts > STALE_MS) {
            fetchAsync(ctx);
        }
    }

    public static void fetchAsync(final Context ctx) {
        if (ctx == null || fetching) return;
        final Context appCtx = ctx.getApplicationContext();
        final JSONObject cfg = KuryWidgetHelper.readWeatherConfig(appCtx);
        if (!cfg.has("lat") || !cfg.has("lon")) return;

        final String city = cfg.optString("city", "Mi ubicación");
        final double lat = cfg.optDouble("lat", 0.0);
        final double lon = cfg.optDouble("lon", 0.0);
        fetching = true;

        new Thread(new Runnable() {
            @Override
            public void run() {
                HttpURLConnection conn = null;
                try {
                    String apiUrl = String.format(
                        Locale.US,
                        "https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
                            + "&current=temperature_2m,apparent_temperature,weather_code,is_day"
                            + "&daily=temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=1",
                        lat, lon
                    );
                    conn = (HttpURLConnection) new URL(apiUrl).openConnection();
                    conn.setConnectTimeout(12000);
                    conn.setReadTimeout(12000);
                    conn.setRequestProperty("User-Agent", "KuryMobile/1.2");
                    if (conn.getResponseCode() != 200) return;

                    BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), "UTF-8"));
                    StringBuilder sb = new StringBuilder();
                    String line;
                    while ((line = br.readLine()) != null) sb.append(line);
                    br.close();

                    JSONObject root = new JSONObject(sb.toString());
                    JSONObject current = root.optJSONObject("current");
                    JSONObject daily = root.optJSONObject("daily");
                    if (current == null) return;

                    int temp = (int) Math.round(current.optDouble("temperature_2m", 0.0));
                    int feels = (int) Math.round(current.optDouble("apparent_temperature", temp));
                    int code = current.optInt("weather_code", 0);
                    boolean isDay = current.optInt("is_day", 1) == 1;

                    int maxT = temp;
                    int minT = temp;
                    if (daily != null) {
                        JSONArray arrMax = daily.optJSONArray("temperature_2m_max");
                        JSONArray arrMin = daily.optJSONArray("temperature_2m_min");
                        if (arrMax != null && arrMax.length() > 0) maxT = (int) Math.round(arrMax.optDouble(0, temp));
                        if (arrMin != null && arrMin.length() > 0) minT = (int) Math.round(arrMin.optDouble(0, temp));
                    }

                    JSONObject out = new JSONObject();
                    out.put("city", city);
                    out.put("temp", temp);
                    out.put("feels", feels);
                    out.put("max", maxT);
                    out.put("min", minT);
                    out.put("code", code);
                    out.put("isDay", isDay);
                    out.put("desc", describeWmo(code));
                    out.put("fetchedAt", System.currentTimeMillis());
                    KuryWidgetHelper.saveWeatherData(appCtx, out);
                } catch (Throwable ignored) {
                } finally {
                    fetching = false;
                    if (conn != null) {
                        try { conn.disconnect(); } catch (Exception ignored) {}
                    }
                }
            }
        }).start();
    }

    public static String describeWmo(int code) {
        if (code == 0) return "Despejado";
        if (code == 1) return "Mayormente claro";
        if (code == 2) return "Algo nublado";
        if (code == 3) return "Nublado";
        if (code == 45 || code == 48) return "Neblina";
        if (code >= 51 && code <= 57) return "Llovizna";
        if (code >= 61 && code <= 67) return "Lluvia";
        if (code >= 71 && code <= 77) return "Nieve";
        if (code >= 80 && code <= 82) return "Chaparrones";
        if (code >= 95) return "Tormenta";
        return "Variable";
    }
}
"""

KURY_MEDIA_LISTENER_SERVICE_JAVA = r"""package __PACKAGE_NAME__;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.media.AudioManager;
import android.media.MediaMetadata;
import android.media.session.MediaController;
import android.media.session.MediaSessionManager;
import android.media.session.PlaybackState;
import android.os.SystemClock;
import android.provider.Settings;
import android.service.notification.NotificationListenerService;
import android.view.KeyEvent;

import org.json.JSONObject;

import java.util.List;

public class KuryMediaListenerService extends NotificationListenerService {

    private MediaSessionManager sessionManager;
    private MediaController activeController;

    private final MediaController.Callback controllerCallback = new MediaController.Callback() {
        @Override
        public void onPlaybackStateChanged(PlaybackState state) {
            publishController(KuryMediaListenerService.this, activeController);
        }

        @Override
        public void onMetadataChanged(MediaMetadata metadata) {
            publishController(KuryMediaListenerService.this, activeController);
        }
    };

    private final MediaSessionManager.OnActiveSessionsChangedListener sessionsListener =
        new MediaSessionManager.OnActiveSessionsChangedListener() {
            @Override
            public void onActiveSessionsChanged(List<MediaController> controllers) {
                bindBestController(controllers);
            }
        };

    @Override
    public void onListenerConnected() {
        super.onListenerConnected();
        attachSessionListener();
    }

    @Override
    public void onDestroy() {
        detachSessionListener();
        super.onDestroy();
    }

    private void attachSessionListener() {
        try {
            sessionManager = (MediaSessionManager) getSystemService(Context.MEDIA_SESSION_SERVICE);
            if (sessionManager == null) return;
            ComponentName cn = new ComponentName(this, KuryMediaListenerService.class);
            sessionManager.addOnActiveSessionsChangedListener(sessionsListener, cn);
            bindBestController(sessionManager.getActiveSessions(cn));
        } catch (Throwable ignored) {
        }
    }

    private void detachSessionListener() {
        try {
            if (activeController != null) {
                activeController.unregisterCallback(controllerCallback);
                activeController = null;
            }
            if (sessionManager != null) {
                sessionManager.removeOnActiveSessionsChangedListener(sessionsListener);
            }
        } catch (Throwable ignored) {
        }
    }

    private void bindBestController(List<MediaController> list) {
        MediaController best = pickBestController(list);
        if (activeController != null && activeController != best) {
            try { activeController.unregisterCallback(controllerCallback); } catch (Throwable ignored) {}
        }
        activeController = best;
        if (activeController != null) {
            try { activeController.registerCallback(controllerCallback); } catch (Throwable ignored) {}
        }
        publishController(this, activeController);
    }

    private static MediaController pickBestController(List<MediaController> list) {
        if (list == null || list.isEmpty()) return null;
        for (MediaController mc : list) {
            PlaybackState ps = mc.getPlaybackState();
            if (ps != null && ps.getState() == PlaybackState.STATE_PLAYING) {
                return mc;
            }
        }
        return list.get(0);
    }

    private static String resolveAppLabel(Context ctx, String pkg) {
        if (pkg == null || pkg.isEmpty()) return "Música";
        try {
            PackageManager pm = ctx.getPackageManager();
            ApplicationInfo ai = pm.getApplicationInfo(pkg, 0);
            CharSequence lbl = pm.getApplicationLabel(ai);
            if (lbl != null && lbl.length() > 0) return lbl.toString();
        } catch (Throwable ignored) {
        }
        return "Música";
    }

    public static void publishController(Context ctx, MediaController mc) {
        try {
            JSONObject obj = new JSONObject();
            Bitmap art = null;
            if (mc == null) {
                obj.put("hasMedia", false);
                obj.put("playing", false);
                obj.put("title", "Nada reproduciendo");
                obj.put("artist", "Abrí Spotify o YouTube Music");
                obj.put("app", "Música");
                obj.put("clearArt", true);
            } else {
                MediaMetadata md = mc.getMetadata();
                PlaybackState ps = mc.getPlaybackState();
                boolean playing = (ps != null && ps.getState() == PlaybackState.STATE_PLAYING);
                String title = md != null ? md.getString(MediaMetadata.METADATA_KEY_TITLE) : "";
                String artist = md != null ? md.getString(MediaMetadata.METADATA_KEY_ARTIST) : "";
                if (artist == null || artist.trim().isEmpty()) {
                    artist = md != null ? md.getString(MediaMetadata.METADATA_KEY_ALBUM_ARTIST) : "";
                }
                if (md != null) {
                    art = md.getBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART);
                    if (art == null) art = md.getBitmap(MediaMetadata.METADATA_KEY_ART);
                }
                obj.put("hasMedia", true);
                obj.put("playing", playing);
                obj.put("title", (title != null && !title.trim().isEmpty()) ? title.trim() : "Reproduciendo");
                obj.put("artist", (artist != null && !artist.trim().isEmpty()) ? artist.trim() : resolveAppLabel(ctx, mc.getPackageName()));
                obj.put("app", resolveAppLabel(ctx, mc.getPackageName()));
                obj.put("clearArt", art == null);
            }
            KuryWidgetHelper.saveMediaState(ctx, obj, art);
        } catch (Throwable ignored) {
        }
    }

    public static boolean isNotificationAccessEnabled(Context ctx) {
        if (ctx == null) return false;
        try {
            String flat = Settings.Secure.getString(ctx.getContentResolver(), "enabled_notification_listeners");
            return flat != null && flat.contains(ctx.getPackageName());
        } catch (Throwable t) {
            return false;
        }
    }

    public static void syncActiveSession(Context ctx) {
        if (ctx == null || !isNotificationAccessEnabled(ctx)) return;
        try {
            MediaSessionManager msm = (MediaSessionManager) ctx.getSystemService(Context.MEDIA_SESSION_SERVICE);
            if (msm == null) return;
            List<MediaController> list = msm.getActiveSessions(new ComponentName(ctx, KuryMediaListenerService.class));
            publishController(ctx, pickBestController(list));
        } catch (Throwable ignored) {
        }
    }

    public static void dispatchControl(Context ctx, String cmd) {
        if (ctx == null || cmd == null) return;
        try {
            if (isNotificationAccessEnabled(ctx)) {
                MediaSessionManager msm = (MediaSessionManager) ctx.getSystemService(Context.MEDIA_SESSION_SERVICE);
                if (msm != null) {
                    MediaController mc = pickBestController(
                        msm.getActiveSessions(new ComponentName(ctx, KuryMediaListenerService.class))
                    );
                    if (mc != null) {
                        MediaController.TransportControls tc = mc.getTransportControls();
                        if ("prev".equals(cmd)) {
                            tc.skipToPrevious();
                        } else if ("next".equals(cmd)) {
                            tc.skipToNext();
                        } else if ("play_pause".equals(cmd)) {
                            PlaybackState ps = mc.getPlaybackState();
                            if (ps != null && ps.getState() == PlaybackState.STATE_PLAYING) {
                                tc.pause();
                            } else {
                                tc.play();
                            }
                        }
                        publishController(ctx, mc);
                        return;
                    }
                }
            }
        } catch (Throwable ignored) {
        }

        // Fallback via AudioManager media key events (funciona incluso sin permiso de notificaciones)
        try {
            AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
            if (am == null) return;
            int keyCode = KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
            if ("prev".equals(cmd)) keyCode = KeyEvent.KEYCODE_MEDIA_PREVIOUS;
            else if ("next".equals(cmd)) keyCode = KeyEvent.KEYCODE_MEDIA_NEXT;
            long now = SystemClock.uptimeMillis();
            am.dispatchMediaKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_DOWN, keyCode, 0));
            am.dispatchMediaKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_UP, keyCode, 0));
        } catch (Throwable ignored) {
        }
    }
}
"""

KURY_WIDGET_ACTION_RECEIVER_JAVA = r"""package __PACKAGE_NAME__;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.provider.Settings;

import org.json.JSONArray;
import org.json.JSONObject;

public class KuryWidgetActionReceiver extends BroadcastReceiver {

    public static final String ACTION_TIMER_TOGGLE = "com.kury.app.WIDGET_TIMER_TOGGLE";
    public static final String ACTION_TASK_COMPLETE = "com.kury.app.WIDGET_TASK_COMPLETE";
    public static final String ACTION_WEATHER_REFRESH = "com.kury.app.WIDGET_WEATHER_REFRESH";
    public static final String ACTION_MEDIA_PREV = "com.kury.app.WIDGET_MEDIA_PREV";
    public static final String ACTION_MEDIA_PLAY_PAUSE = "com.kury.app.WIDGET_MEDIA_PLAY_PAUSE";
    public static final String ACTION_MEDIA_NEXT = "com.kury.app.WIDGET_MEDIA_NEXT";
    public static final String ACTION_OPEN_MUSIC_SETTINGS = "com.kury.app.WIDGET_OPEN_MUSIC_SETTINGS";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (context == null || intent == null || intent.getAction() == null) return;
        String act = intent.getAction();

        if (ACTION_TIMER_TOGGLE.equals(act)) {
            handleTimerToggle(context);
        } else if (ACTION_TASK_COMPLETE.equals(act)) {
            handleTaskComplete(context, intent.getStringExtra("task_id"));
        } else if (ACTION_WEATHER_REFRESH.equals(act)) {
            KuryWeatherFetcher.fetchAsync(context);
        } else if (ACTION_MEDIA_PREV.equals(act)) {
            KuryMediaListenerService.dispatchControl(context, "prev");
        } else if (ACTION_MEDIA_PLAY_PAUSE.equals(act)) {
            KuryMediaListenerService.dispatchControl(context, "play_pause");
        } else if (ACTION_MEDIA_NEXT.equals(act)) {
            KuryMediaListenerService.dispatchControl(context, "next");
        } else if (ACTION_OPEN_MUSIC_SETTINGS.equals(act)) {
            try {
                Intent i = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(i);
            } catch (Throwable ignored) {
            }
        }
    }

    private void handleTimerToggle(Context ctx) {
        try {
            JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
            String state = snap.optString("jornadaState", "detenido");
            long baseSeg = snap.optLong("jornadaBaseSeg", 0L);
            long startMs = snap.optLong("jornadaStartMs", 0L);
            long nowMs = System.currentTimeMillis();

            String nextState;
            long nextBase = baseSeg;
            long nextStart = 0L;

            if ("corriendo".equals(state)) {
                long elapsed = (startMs > 0L) ? Math.max(0L, (nowMs - startMs) / 1000L) : 0L;
                nextBase = baseSeg + elapsed;
                nextState = "pausado";
                nextStart = 0L;
            } else if ("pausado".equals(state)) {
                nextState = "corriendo";
                nextStart = nowMs;
            } else {
                nextState = "corriendo";
                nextBase = 0L;
                nextStart = nowMs;
            }

            snap.put("jornadaState", nextState);
            snap.put("jornadaBaseSeg", nextBase);
            snap.put("jornadaStartMs", nextStart);
            snap.put("jornadaActive", !"detenido".equals(nextState));
            snap.put("jornadaText", "corriendo".equals(nextState) ? "● Trabajando" : ("pausado".equals(nextState) ? "● En pausa" : "Sin jornada"));

            JSONObject mut = new JSONObject();
            mut.put("type", "timer_sync");
            mut.put("state", nextState);
            mut.put("baseSeg", nextBase);
            mut.put("startMs", nextStart);
            mut.put("ts", nowMs);
            KuryWidgetHelper.appendMutation(ctx, mut);
            KuryWidgetHelper.saveSnapshot(ctx, snap.toString());
        } catch (Throwable ignored) {
        }
    }

    private void handleTaskComplete(Context ctx, String taskId) {
        if (taskId == null || taskId.trim().isEmpty()) return;
        try {
            JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
            JSONArray oldArr = snap.optJSONArray("pendingTasks");
            if (oldArr == null) return;
            JSONArray newArr = new JSONArray();
            boolean removed = false;
            for (int i = 0; i < oldArr.length(); i++) {
                JSONObject t = oldArr.optJSONObject(i);
                if (t == null) continue;
                if (taskId.equals(t.optString("id", ""))) {
                    removed = true;
                    continue;
                }
                newArr.put(t);
            }
            if (!removed) return;

            snap.put("pendingTasks", newArr);
            int prevCnt = snap.optInt("tasksCount", newArr.length() + 1);
            int nextCnt = Math.max(0, prevCnt - 1);
            snap.put("tasksCount", nextCnt);
            snap.put("tasksText", nextCnt + (nextCnt == 1 ? " tarea" : " tareas"));
            snap.put("orbBadge", nextCnt > 0 ? (nextCnt + (nextCnt == 1 ? " pendiente" : " pendientes")) : "Todo al día");

            JSONObject mut = new JSONObject();
            mut.put("type", "complete_task");
            mut.put("id", taskId);
            mut.put("ts", System.currentTimeMillis());
            KuryWidgetHelper.appendMutation(ctx, mut);
            KuryWidgetHelper.saveSnapshot(ctx, snap.toString());
        } catch (Throwable ignored) {
        }
    }
}
"""

# ── 15 WIDGET PROVIDERS (1x1, 2x1, 2x2, 4x2) ─────────────────────────────

KURY_MINI_ORB_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

public class KuryMiniOrbWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_mini_orb);
            try {
                v.setImageViewBitmap(R.id.wmo_orb_img, KuryWidgetArt.renderOrbBitmap(168));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(R.id.wmo_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8101));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_MINI_RING_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryMiniRingWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        int pct = snap.optInt("itinPct", 0);
        int total = snap.optInt("itinTotal", 0);
        String pctStr = total > 0 ? (pct + "%") : "—";

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_mini_ring);
            v.setTextViewText(R.id.wmr_pct_txt, pctStr);
            try {
                v.setImageViewBitmap(R.id.wmr_ring_img, KuryWidgetArt.renderRingBitmap(total > 0 ? pct : 0, 156, 15f));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(R.id.wmr_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_itinerario", 8102));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_CLOCK_PILL_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryClockPillWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        String nextTxt = snap.optString("nextItinShort", "Día libre");

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_clock_pill);
            v.setTextViewText(R.id.wcp_sub_txt, nextTxt);
            v.setOnClickPendingIntent(R.id.wcp_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_dashboard", 8201));
            v.setOnClickPendingIntent(R.id.wcp_btn_chat, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8202));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_BALANCE_PILL_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryBalancePillWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        String bal = snap.optString("finBalanceShort", "$ 0");
        boolean neg = snap.optBoolean("finNegative", false);
        String sub = snap.optString("finSub", "Balance");

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_balance_pill);
            v.setTextViewText(R.id.wbp_bal_txt, bal);
            v.setTextColor(R.id.wbp_bal_txt, Color.parseColor(neg ? "#F87171" : "#34D399"));
            v.setTextViewText(R.id.wbp_sub_txt, sub);
            v.setOnClickPendingIntent(R.id.wbp_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_finanzas", 8211));
            v.setOnClickPendingIntent(R.id.wbp_btn_receipt, KuryWidgetHelper.actionPendingIntent(ctx, "open_receipt", 8212));
            v.setOnClickPendingIntent(R.id.wbp_btn_mov, KuryWidgetHelper.actionPendingIntent(ctx, "open_new_mov", 8213));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_TIMER_PILL_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.os.SystemClock;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryTimerPillWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        String state = snap.optString("jornadaState", "detenido");
        long baseSeg = snap.optLong("jornadaBaseSeg", 0L);
        long startMs = snap.optLong("jornadaStartMs", 0L);

        boolean running = "corriendo".equals(state);
        boolean paused = "pausado".equals(state);
        long totalElapsedMs = baseSeg * 1000L;
        if (running && startMs > 0L) {
            totalElapsedMs += Math.max(0L, System.currentTimeMillis() - startMs);
        }
        long chronoBase = SystemClock.elapsedRealtime() - totalElapsedMs;
        String statusLbl = running ? "● Trabajando" : (paused ? "● En pausa" : "Jornada");
        int statusColor = running ? Color.parseColor("#34D399") : (paused ? Color.parseColor("#FBBF24") : Color.parseColor("#9A9AA6"));

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_timer_pill);
            v.setTextViewText(R.id.wtp_status_txt, statusLbl);
            v.setTextColor(R.id.wtp_status_txt, statusColor);
            v.setChronometer(R.id.wtp_chrono, chronoBase, null, running);
            v.setImageViewResource(R.id.wtp_toggle_icon, running ? R.drawable.ic_w_pause_dark : R.drawable.ic_w_play_dark);
            v.setOnClickPendingIntent(R.id.wtp_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_entrada", 8221));
            v.setOnClickPendingIntent(
                R.id.wtp_toggle_btn,
                KuryWidgetHelper.broadcastPendingIntent(ctx, KuryWidgetActionReceiver.ACTION_TIMER_TOGGLE, null, null, 8222)
            );
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_ORB_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryOrbWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        String badge = snap.optString("orbBadge", "Kury IA");

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_orb);
            v.setTextViewText(R.id.wo_badge_txt, badge);
            try {
                v.setImageViewBitmap(R.id.wo_orb_img, KuryWidgetArt.renderOrbBitmap(216));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(R.id.wo_badge_pill, KuryWidgetHelper.actionPendingIntent(ctx, "open_dashboard", 8301));
            v.setOnClickPendingIntent(R.id.wo_orb_wrap, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8302));
            v.setOnClickPendingIntent(R.id.wo_btn_receipt, KuryWidgetHelper.actionPendingIntent(ctx, "open_receipt", 8303));
            v.setOnClickPendingIntent(R.id.wo_btn_voice, KuryWidgetHelper.actionPendingIntent(ctx, "open_voice", 8304));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_PULSE_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryPulseWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);

        String bal = snap.optString("finBalanceShort", snap.optString("finBalance", "$ 0"));
        boolean finNeg = snap.optBoolean("finNegative", false);
        String finSub = snap.optString("finSub", "Balance del mes");
        String incShort = snap.optString("finIncomeShort", "↑ —");
        String expShort = snap.optString("finExpenseShort", "↓ —");
        int ratio = snap.optInt("finIncomeRatio", 50);
        boolean hasData = snap.optBoolean("finHasData", false);
        String footer = snap.optString("pulseFooter", "0 tareas · Día libre");

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_pulse);
            v.setTextViewText(R.id.wp_bal_val, bal);
            v.setTextColor(R.id.wp_bal_val, Color.parseColor(finNeg ? "#F87171" : "#34D399"));
            v.setTextViewText(R.id.wp_bal_sub, finSub);
            v.setTextViewText(R.id.wp_inc_txt, incShort);
            v.setTextViewText(R.id.wp_exp_txt, expShort);
            v.setTextViewText(R.id.wp_footer_txt, footer);
            try {
                v.setImageViewBitmap(R.id.wp_flow_bar, KuryWidgetArt.renderFinanceBarBitmap(ratio, hasData));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(R.id.wp_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_finanzas", 8311));
            v.setOnClickPendingIntent(R.id.wp_btn_chat, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8312));
            v.setOnClickPendingIntent(R.id.wp_footer_row, KuryWidgetHelper.actionPendingIntent(ctx, "open_tareas", 8313));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_RING_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryRingWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);

        int pct = snap.optInt("itinPct", 0);
        int done = snap.optInt("itinDone", 0);
        int total = snap.optInt("itinTotal", 0);
        String todayLbl = snap.optString("todayLabel", "Hoy");
        String nextShort = snap.optString("nextItinShort", "Día libre");
        String pctStr = total > 0 ? (pct + "%") : "—";
        String fracStr = total > 0 ? (done + "/" + total) : "Libre";

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_ring);
            v.setTextViewText(R.id.wr_day_lbl, todayLbl);
            v.setTextViewText(R.id.wr_pct_val, pctStr);
            v.setTextViewText(R.id.wr_frac_txt, fracStr);
            v.setTextViewText(R.id.wr_next_txt, nextShort);
            try {
                v.setImageViewBitmap(R.id.wr_ring_img, KuryWidgetArt.renderRingBitmap(total > 0 ? pct : 0, 216, 17f));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(R.id.wr_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_itinerario", 8321));
            v.setOnClickPendingIntent(R.id.wr_btn_chat, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8322));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_QUAD_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

public class KuryQuadWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_quad);
            v.setOnClickPendingIntent(R.id.wqd_btn_chat, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8331));
            v.setOnClickPendingIntent(R.id.wqd_btn_receipt, KuryWidgetHelper.actionPendingIntent(ctx, "open_receipt", 8332));
            v.setOnClickPendingIntent(R.id.wqd_btn_mov, KuryWidgetHelper.actionPendingIntent(ctx, "open_new_mov", 8333));
            v.setOnClickPendingIntent(R.id.wqd_btn_task, KuryWidgetHelper.actionPendingIntent(ctx, "open_new_task", 8334));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_CALENDAR_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Calendar;
import java.util.HashSet;
import java.util.Set;

public class KuryCalendarWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        Calendar now = Calendar.getInstance();
        int year = now.get(Calendar.YEAR);
        int month0 = now.get(Calendar.MONTH);
        int today = now.get(Calendar.DAY_OF_MONTH);

        Set<Integer> eventDays = new HashSet<>();
        try {
            JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
            JSONArray arr = snap.optJSONArray("calendarEventDays");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) {
                    eventDays.add(arr.optInt(i, -1));
                }
            }
        } catch (Throwable ignored) {}

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_calendar);
            try {
                v.setImageViewBitmap(R.id.wcal_img, KuryWidgetArt.renderCalendarBitmap(year, month0, today, eventDays));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(R.id.wcal_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_itinerario", 8341));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_WEATHER_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryWeatherWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        KuryWeatherFetcher.fetchIfStale(context);
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject data = KuryWidgetHelper.readWeatherData(ctx);
        boolean hasTemp = data.has("temp");
        String city = data.optString("city", "Configurar ciudad");
        String tempTxt = hasTemp ? (data.optInt("temp", 0) + "°") : "--°";
        String descTxt = hasTemp ? data.optString("desc", "") : "Tocá para elegir ciudad";
        String rangeTxt = hasTemp ? ("Máx " + data.optInt("max", 0) + "° · Mín " + data.optInt("min", 0) + "°") : "Open-Meteo gratis";
        int code = data.optInt("code", 0);
        boolean isDay = data.optBoolean("isDay", true);

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_weather);
            v.setTextViewText(R.id.ww_city_txt, city);
            v.setTextViewText(R.id.ww_temp_txt, tempTxt);
            v.setTextViewText(R.id.ww_desc_txt, descTxt);
            v.setTextViewText(R.id.ww_range_txt, rangeTxt);
            try {
                v.setImageViewBitmap(R.id.ww_icon_img, KuryWidgetArt.renderWeatherIconBitmap(code, isDay));
            } catch (Throwable ignored) {}
            v.setOnClickPendingIntent(
                R.id.ww_root,
                KuryWidgetHelper.actionPendingIntent(ctx, hasTemp ? "open_dashboard" : "open_cuenta", 8351)
            );
            v.setOnClickPendingIntent(
                R.id.ww_refresh_btn,
                hasTemp
                    ? KuryWidgetHelper.broadcastPendingIntent(ctx, KuryWidgetActionReceiver.ACTION_WEATHER_REFRESH, null, null, 8352)
                    : KuryWidgetHelper.actionPendingIntent(ctx, "open_cuenta", 8353)
            );
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_NOTE_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryNoteWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        String title = snap.optString("pinnedNoteTitle", "Sin nota fijada");
        String body = snap.optString("pinnedNoteBody", "Fijá una nota en Kury para verla directo en tu escritorio.");
        String tag = snap.optString("pinnedNoteTag", "Nota");

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_note);
            v.setTextViewText(R.id.wn_tag_txt, tag);
            v.setTextViewText(R.id.wn_title_txt, title);
            v.setTextViewText(R.id.wn_body_txt, body);
            v.setOnClickPendingIntent(R.id.wn_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_pinned_note", 8361));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_CLOCK_HERO_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryClockHeroWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        KuryWeatherFetcher.fetchIfStale(context);
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        JSONObject wData = KuryWidgetHelper.readWeatherData(ctx);

        String weatherPill = wData.has("temp")
            ? (wData.optInt("temp", 0) + "° · " + wData.optString("desc", ""))
            : snap.optString("jornadaText", "Sin jornada");
        String finBal = snap.optString("finBalanceShort", "$ 0");
        boolean finNeg = snap.optBoolean("finNegative", false);
        String tasksTxt = snap.optString("tasksText", "0 tareas");
        String nextTxt = snap.optString("nextItinShort", "Día libre");

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_clock_hero);
            v.setTextViewText(R.id.wch_weather_txt, weatherPill);
            v.setTextViewText(R.id.wch_fin_txt, finBal);
            v.setTextColor(R.id.wch_fin_txt, Color.parseColor(finNeg ? "#F87171" : "#34D399"));
            v.setTextViewText(R.id.wch_tasks_txt, tasksTxt);
            v.setTextViewText(R.id.wch_next_txt, nextTxt);

            v.setOnClickPendingIntent(R.id.wch_root, KuryWidgetHelper.actionPendingIntent(ctx, "open_dashboard", 8401));
            v.setOnClickPendingIntent(R.id.wch_btn_chat, KuryWidgetHelper.actionPendingIntent(ctx, "open_chat", 8402));
            v.setOnClickPendingIntent(R.id.wch_pill_fin, KuryWidgetHelper.actionPendingIntent(ctx, "open_finanzas", 8403));
            v.setOnClickPendingIntent(R.id.wch_pill_tasks, KuryWidgetHelper.actionPendingIntent(ctx, "open_tareas", 8404));
            v.setOnClickPendingIntent(R.id.wch_pill_next, KuryWidgetHelper.actionPendingIntent(ctx, "open_itinerario", 8405));
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_MUSIC_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KuryMusicWidgetProvider extends AppWidgetProvider {
    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        KuryMediaListenerService.syncActiveSession(context);
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        boolean permOk = KuryMediaListenerService.isNotificationAccessEnabled(ctx);
        JSONObject m = KuryWidgetHelper.readMediaState(ctx);
        boolean playing = m.optBoolean("playing", false);
        String title = permOk ? m.optString("title", "Nada reproduciendo") : "Activar control de música";
        String artist = permOk ? m.optString("artist", "Abrí Spotify o YouTube Music") : "Tocá aquí para habilitar acceso";
        String appLbl = permOk ? m.optString("app", "Música") : "Permiso requerido";

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_music);
            v.setTextViewText(R.id.wmu_app_txt, appLbl);
            v.setTextViewText(R.id.wmu_title_txt, title);
            v.setTextViewText(R.id.wmu_artist_txt, artist);
            v.setImageViewResource(R.id.wmu_play_icon, playing ? R.drawable.ic_w_pause_dark : R.drawable.ic_w_play_dark);
            try {
                if (KuryWidgetHelper.CURRENT_ALBUM_ART != null) {
                    v.setImageViewBitmap(R.id.wmu_art_img, KuryWidgetHelper.CURRENT_ALBUM_ART);
                } else {
                    v.setImageViewBitmap(R.id.wmu_art_img, KuryWidgetArt.renderAlbumArtBitmap(null));
                }
            } catch (Throwable ignored) {}

            v.setOnClickPendingIntent(
                R.id.wmu_info_area,
                permOk
                    ? KuryWidgetHelper.actionPendingIntent(ctx, "open_dashboard", 8411)
                    : KuryWidgetHelper.broadcastPendingIntent(ctx, KuryWidgetActionReceiver.ACTION_OPEN_MUSIC_SETTINGS, null, null, 8415)
            );
            v.setOnClickPendingIntent(
                R.id.wmu_btn_prev,
                KuryWidgetHelper.broadcastPendingIntent(ctx, KuryWidgetActionReceiver.ACTION_MEDIA_PREV, null, null, 8412)
            );
            v.setOnClickPendingIntent(
                R.id.wmu_btn_play,
                KuryWidgetHelper.broadcastPendingIntent(ctx, KuryWidgetActionReceiver.ACTION_MEDIA_PLAY_PAUSE, null, null, 8413)
            );
            v.setOnClickPendingIntent(
                R.id.wmu_btn_next,
                KuryWidgetHelper.broadcastPendingIntent(ctx, KuryWidgetActionReceiver.ACTION_MEDIA_NEXT, null, null, 8414)
            );
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

KURY_TASKS_LIST_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONObject;

public class KuryTasksListWidgetProvider extends AppWidgetProvider {

    private static final int[] ROW_IDS = { R.id.wtl_row_0, R.id.wtl_row_1, R.id.wtl_row_2, R.id.wtl_row_3, R.id.wtl_row_4 };
    private static final int[] CHK_IDS = { R.id.wtl_chk_0, R.id.wtl_chk_1, R.id.wtl_chk_2, R.id.wtl_chk_3, R.id.wtl_chk_4 };
    private static final int[] DOT_IDS = { R.id.wtl_dot_0, R.id.wtl_dot_1, R.id.wtl_dot_2, R.id.wtl_dot_3, R.id.wtl_dot_4 };
    private static final int[] TXT_IDS = { R.id.wtl_txt_0, R.id.wtl_txt_1, R.id.wtl_txt_2, R.id.wtl_txt_3, R.id.wtl_txt_4 };
    private static final int[] DUE_IDS = { R.id.wtl_due_0, R.id.wtl_due_1, R.id.wtl_due_2, R.id.wtl_due_3, R.id.wtl_due_4 };

    @Override
    public void onUpdate(Context context, AppWidgetManager mgr, int[] ids) {
        updateWidgets(context, mgr, ids);
    }

    public static void updateWidgets(Context ctx, AppWidgetManager mgr, int[] ids) {
        if (ctx == null || mgr == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(ctx);
        JSONArray tasks = snap.optJSONArray("pendingTasks");
        int count = snap.optInt("tasksCount", tasks != null ? tasks.length() : 0);

        for (int id : ids) {
            RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.widget_kury_tasks_list);
            v.setTextViewText(R.id.wtl_count_txt, count + (count == 1 ? " pendiente" : " pendientes"));
            v.setOnClickPendingIntent(R.id.wtl_hdr, KuryWidgetHelper.actionPendingIntent(ctx, "open_tareas", 8420));
            v.setOnClickPendingIntent(R.id.wtl_btn_add, KuryWidgetHelper.actionPendingIntent(ctx, "open_new_task", 8421));

            int shown = (tasks != null) ? Math.min(5, tasks.length()) : 0;
            v.setViewVisibility(R.id.wtl_empty_txt, shown == 0 ? View.VISIBLE : View.GONE);

            for (int i = 0; i < 5; i++) {
                if (i < shown) {
                    JSONObject t = tasks.optJSONObject(i);
                    String tid = t != null ? t.optString("id", "") : "";
                    String title = t != null ? t.optString("title", "") : "";
                    String prio = t != null ? t.optString("priority", "med") : "med";
                    String due = t != null ? t.optString("dueText", "") : "";

                    int dotColor = "high".equals(prio)
                        ? Color.parseColor("#EF4444")
                        : ("low".equals(prio) ? Color.parseColor("#22C55E") : Color.parseColor("#F59E0B"));

                    v.setViewVisibility(ROW_IDS[i], View.VISIBLE);
                    v.setTextViewText(TXT_IDS[i], title);
                    v.setTextColor(DOT_IDS[i], dotColor);
                    if (due != null && !due.isEmpty()) {
                        v.setViewVisibility(DUE_IDS[i], View.VISIBLE);
                        v.setTextViewText(DUE_IDS[i], due);
                    } else {
                        v.setViewVisibility(DUE_IDS[i], View.GONE);
                    }
                    v.setOnClickPendingIntent(
                        CHK_IDS[i],
                        KuryWidgetHelper.broadcastPendingIntent(
                            ctx,
                            KuryWidgetActionReceiver.ACTION_TASK_COMPLETE,
                            "task_id",
                            tid,
                            8430 + i
                        )
                    );
                    v.setOnClickPendingIntent(TXT_IDS[i], KuryWidgetHelper.actionPendingIntent(ctx, "open_tareas", 8440 + i));
                } else {
                    v.setViewVisibility(ROW_IDS[i], View.GONE);
                }
            }
            mgr.updateAppWidget(id, v);
        }
    }
}
"""

MAIN_ACTIVITY_JAVA_TEMPLATE = r"""package __PACKAGE_NAME__;

import android.Manifest;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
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
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.ValueCallback;
import android.webkit.WebView;

import androidx.annotation.NonNull;
import androidx.biometric.BiometricManager;
import androidx.biometric.BiometricPrompt;
import androidx.core.app.ActivityCompat;
import androidx.core.app.NotificationCompat;
import androidx.core.content.ContextCompat;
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
import java.util.concurrent.Executor;

public class MainActivity extends BridgeActivity {

    private static final int MAX_SHARE_BYTES = 15 * 1024 * 1024;
    private static final int REQ_NOTIFY_PERM = 9201;
    private static final String CONSUMED_KEY = "__kury_share_consumed";
    private static final String ACTION_CONSUMED_KEY = "__kury_action_consumed";
    private static final String ALLOWED_REPO_PREFIX = "https://github.com/lautaromelendez/kury/";
    private static final String ALLOWED_CDN_PREFIX = "https://objects.githubusercontent.com/";

    private static final List<String> SHARE_QUEUE = new ArrayList<>();
    private static final List<String> ACTION_QUEUE = new ArrayList<>();

    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private boolean jsBridgeAdded = false;
    private boolean deliverScheduled = false;
    private long lastScheduleTs = 0L;
    private boolean actionDeliverScheduled = false;

    private volatile boolean activityInForeground = false;
    private volatile boolean updateDownloading = false;
    private volatile boolean cancelUpdateFlag = false;
    private volatile boolean waitingInstallPermission = false;

    // ── Bridge 1: Compartir ────────────────────────────────────────────────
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

    // ── Bridge 2: Actualizador OTA ─────────────────────────────────────────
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

    // ── Bridge 3: Biometría + Pantalla Segura ──────────────────────────────
    public class KuryBiometricJsBridge {
        @JavascriptInterface
        public boolean isAvailable() {
            try {
                BiometricManager bm = BiometricManager.from(MainActivity.this);
                int flags = BiometricManager.Authenticators.BIOMETRIC_WEAK
                    | BiometricManager.Authenticators.DEVICE_CREDENTIAL;
                return bm.canAuthenticate(flags) == BiometricManager.BIOMETRIC_SUCCESS;
            } catch (Throwable t) {
                return false;
            }
        }

        @JavascriptInterface
        public void authenticate(final String title, final String subtitle) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    launchBiometricPrompt(
                        (title != null && !title.trim().isEmpty()) ? title.trim() : "Desbloquear Kury",
                        (subtitle != null && !subtitle.trim().isEmpty()) ? subtitle.trim() : "Usá tu huella, rostro o PIN"
                    );
                }
            });
        }

        @JavascriptInterface
        public void setSecureScreen(final boolean secure) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        if (secure) {
                            getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
                        } else {
                            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
                        }
                    } catch (Throwable ignored) {
                    }
                }
            });
        }
    }

    // ── Bridge 4: Notificaciones IA + Keep-Alive + Recordatorios ───────────
    public class KuryNotifyJsBridge {
        @JavascriptInterface
        public boolean hasPermission() {
            return hasPostNotificationsPerm();
        }

        @JavascriptInterface
        public void requestPermission() {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    if (Build.VERSION.SDK_INT >= 33 && !hasPostNotificationsPerm()) {
                        ActivityCompat.requestPermissions(
                            MainActivity.this,
                            new String[]{Manifest.permission.POST_NOTIFICATIONS},
                            REQ_NOTIFY_PERM
                        );
                    } else {
                        evalJs("if(typeof window.__kuryOnNotifyPermResult==='function')window.__kuryOnNotifyPermResult(true);");
                    }
                }
            });
        }

        @JavascriptInterface
        public boolean isForeground() {
            return activityInForeground;
        }

        @JavascriptInterface
        public void beginAiProcessing(final String label) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        KuryKeepAliveService.ensureChannels(MainActivity.this);
                        Intent svc = new Intent(MainActivity.this, KuryKeepAliveService.class);
                        svc.putExtra(KuryKeepAliveService.EXTRA_LABEL, label != null ? label : "Analizando consulta...");
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                            startForegroundService(svc);
                        } else {
                            startService(svc);
                        }
                    } catch (Throwable ignored) {
                    }
                }
            });
        }

        @JavascriptInterface
        public void endAiProcessing() {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        stopService(new Intent(MainActivity.this, KuryKeepAliveService.class));
                    } catch (Throwable ignored) {
                    }
                }
            });
        }

        @JavascriptInterface
        public void notifyAiResult(final String title, final String body, final String deepAction, final boolean forceInForeground) {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        stopService(new Intent(MainActivity.this, KuryKeepAliveService.class));
                    } catch (Throwable ignored) {
                    }
                    if (activityInForeground && !forceInForeground) {
                        return;
                    }
                    postAiNotification(title, body, deepAction);
                }
            });
        }

        @JavascriptInterface
        public void scheduleReminder(final int id, final double triggerAtMs, final String title, final String body, final String deepAction) {
            KuryReminderReceiver.schedule(
                MainActivity.this,
                id,
                (long) triggerAtMs,
                title,
                body,
                deepAction
            );
        }

        @JavascriptInterface
        public void cancelReminder(final int id) {
            KuryReminderReceiver.cancel(MainActivity.this, id);
        }

        @JavascriptInterface
        public void cancelAllReminders() {
            KuryReminderReceiver.cancelAll(MainActivity.this);
        }
    }

    // ── Bridge 5: Widgets + Clima + Música + Mutaciones Nativas ────────────
    public class KuryWidgetJsBridge {
        @JavascriptInterface
        public void updateWidgetData(final String snapshotJson) {
            KuryWidgetHelper.saveSnapshot(MainActivity.this, snapshotJson);
        }

        @JavascriptInterface
        public String consumePendingWidgetMutations() {
            return KuryWidgetHelper.consumeMutations(MainActivity.this);
        }

        @JavascriptInterface
        public void setWeatherConfig(final String city, final double lat, final double lon) {
            KuryWidgetHelper.saveWeatherConfig(MainActivity.this, city, lat, lon);
            KuryWeatherFetcher.fetchAsync(MainActivity.this);
        }

        @JavascriptInterface
        public String getWeatherConfig() {
            return KuryWidgetHelper.readWeatherConfig(MainActivity.this).toString();
        }

        @JavascriptInterface
        public void refreshWeatherNow() {
            KuryWeatherFetcher.fetchAsync(MainActivity.this);
        }

        @JavascriptInterface
        public boolean isMediaAccessEnabled() {
            return KuryMediaListenerService.isNotificationAccessEnabled(MainActivity.this);
        }

        @JavascriptInterface
        public void openMediaAccessSettings() {
            mainHandler.post(new Runnable() {
                @Override
                public void run() {
                    try {
                        Intent i = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS);
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        startActivity(i);
                    } catch (Throwable ignored) {
                    }
                }
            });
        }
    }

    public class KuryActionJsBridge {
        @JavascriptInterface
        public String consumePendingAction() {
            synchronized (ACTION_QUEUE) {
                if (ACTION_QUEUE.isEmpty()) return "";
                return ACTION_QUEUE.remove(0);
            }
        }
    }

    // ── Ciclo de vida ──────────────────────────────────────────────────────
    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        KuryKeepAliveService.ensureChannels(this);
        ensureJsBridge();
        captureActionIntent(getIntent());
        captureShareIntent(getIntent());
    }

    @Override
    public void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        ensureJsBridge();
        captureActionIntent(intent);
        captureShareIntent(intent);
    }

    @Override
    public void onResume() {
        super.onResume();
        activityInForeground = true;
        ensureJsBridge();
        publishVersionFallbackToJs();
        KuryMediaListenerService.syncActiveSession(this);
        KuryWeatherFetcher.fetchIfStale(this);
        evalJs("if(typeof window.__kuryAppLifecycle==='function')window.__kuryAppLifecycle('foreground');");

        boolean pendingShare;
        synchronized (SHARE_QUEUE) {
            pendingShare = !SHARE_QUEUE.isEmpty();
        }
        if (pendingShare) {
            scheduleDeliver(0);
        }

        boolean pendingAction;
        synchronized (ACTION_QUEUE) {
            pendingAction = !ACTION_QUEUE.isEmpty();
        }
        if (pendingAction) {
            scheduleActionDeliver(0);
        }

        if (waitingInstallPermission && canInstallApks()) {
            waitingInstallPermission = false;
            File ready = getReadyApkFile();
            if (ready.exists() && ready.length() >= 102400L) {
                launchPackageInstaller(ready);
            }
        }
    }

    @Override
    public void onPause() {
        activityInForeground = false;
        evalJs("if(typeof window.__kuryAppLifecycle==='function')window.__kuryAppLifecycle('background');");
        super.onPause();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions, @NonNull int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_NOTIFY_PERM) {
            boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
            evalJs("if(typeof window.__kuryOnNotifyPermResult==='function')window.__kuryOnNotifyPermResult(" + granted + ");");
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
            wv.addJavascriptInterface(new KuryBiometricJsBridge(), "KuryBiometricNative");
            wv.addJavascriptInterface(new KuryNotifyJsBridge(), "KuryNotifyNative");
            wv.addJavascriptInterface(new KuryWidgetJsBridge(), "KuryWidgetNative");
            wv.addJavascriptInterface(new KuryActionJsBridge(), "KuryActionNative");
            jsBridgeAdded = true;
        } catch (Exception ignored) {
        }
    }

    private void evalJs(final String script) {
        mainHandler.post(new Runnable() {
            @Override
            public void run() {
                Bridge b = getBridge();
                WebView wv = (b != null) ? b.getWebView() : null;
                if (wv != null) {
                    try {
                        wv.evaluateJavascript(script, null);
                    } catch (Throwable ignored) {
                    }
                }
            }
        });
    }

    private void publishVersionFallbackToJs() {
        final String ver = readVersionName();
        evalJs("window.__kuryNativeVersion=" + JSONObject.quote(ver) + ";");
    }

    private boolean hasPostNotificationsPerm() {
        if (Build.VERSION.SDK_INT < 33) return true;
        return ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            == PackageManager.PERMISSION_GRANTED;
    }

    private void postAiNotification(String title, String body, String deepAction) {
        if (!hasPostNotificationsPerm()) return;
        KuryKeepAliveService.ensureChannels(this);
        String safeTitle = (title != null && !title.trim().isEmpty()) ? title.trim() : "Kury IA respondió";
        String safeBody = (body != null && !body.trim().isEmpty()) ? body.trim() : "Tocá para ver la respuesta.";
        String safeAct = (deepAction != null && !deepAction.trim().isEmpty()) ? deepAction.trim() : "open_chat";

        Intent openIntent = new Intent(this, MainActivity.class);
        openIntent.putExtra("kury_action", safeAct);
        openIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            piFlags |= PendingIntent.FLAG_IMMUTABLE;
        }
        int notifId = 42000 + (int) (System.currentTimeMillis() % 1000);
        PendingIntent pi = PendingIntent.getActivity(this, notifId, openIntent, piFlags);

        NotificationCompat.Builder nb = new NotificationCompat.Builder(this, KuryKeepAliveService.CHANNEL_AI_RESPONSES)
            .setSmallIcon(R.drawable.ic_kury_notify)
            .setContentTitle(safeTitle)
            .setContentText(safeBody)
            .setStyle(new NotificationCompat.BigTextStyle().bigText(safeBody))
            .setAutoCancel(true)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pi);

        NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm != null) {
            try {
                nm.notify(notifId, nb.build());
            } catch (Throwable ignored) {
            }
        }
    }

    private void launchBiometricPrompt(String title, String subtitle) {
        try {
            Executor executor = ContextCompat.getMainExecutor(this);
            BiometricPrompt prompt = new BiometricPrompt(this, executor, new BiometricPrompt.AuthenticationCallback() {
                @Override
                public void onAuthenticationSucceeded(@NonNull BiometricPrompt.AuthenticationResult result) {
                    super.onAuthenticationSucceeded(result);
                    emitBiometricResult(true, "");
                }

                @Override
                public void onAuthenticationError(int errorCode, @NonNull CharSequence errString) {
                    super.onAuthenticationError(errorCode, errString);
                    emitBiometricResult(false, errString.toString());
                }

                @Override
                public void onAuthenticationFailed() {
                    super.onAuthenticationFailed();
                    // El sistema deja reintentar dentro del diálogo
                }
            });

            BiometricPrompt.PromptInfo promptInfo;
            try {
                promptInfo = new BiometricPrompt.PromptInfo.Builder()
                    .setTitle(title)
                    .setSubtitle(subtitle)
                    .setAllowedAuthenticators(
                        BiometricManager.Authenticators.BIOMETRIC_WEAK
                            | BiometricManager.Authenticators.DEVICE_CREDENTIAL
                    )
                    .build();
            } catch (Throwable fallbackErr) {
                promptInfo = new BiometricPrompt.PromptInfo.Builder()
                    .setTitle(title)
                    .setSubtitle(subtitle)
                    .setNegativeButtonText("Cancelar")
                    .build();
            }
            prompt.authenticate(promptInfo);
        } catch (Throwable e) {
            emitBiometricResult(false, "Biometría no disponible: " + e.getMessage());
        }
    }

    private void emitBiometricResult(boolean ok, String errMsg) {
        evalJs(
            "if(typeof window.__kuryOnBiometricResult==='function')window.__kuryOnBiometricResult("
                + ok + "," + JSONObject.quote(errMsg != null ? errMsg : "") + ");"
        );
    }

    private void captureActionIntent(Intent intent) {
        if (intent == null) return;
        if (intent.getBooleanExtra(ACTION_CONSUMED_KEY, false)) return;
        String act = intent.getStringExtra("kury_action");
        if (act == null || act.trim().isEmpty()) return;
        intent.putExtra(ACTION_CONSUMED_KEY, true);
        intent.removeExtra("kury_action");

        synchronized (ACTION_QUEUE) {
            ACTION_QUEUE.add(act.trim());
        }
        scheduleActionDeliver(0);
    }

    private void scheduleActionDeliver(final int attempt) {
        if (attempt > 30) {
            actionDeliverScheduled = false;
            return;
        }
        actionDeliverScheduled = true;
        long delayMs = (attempt == 0) ? 80L : 260L;
        mainHandler.postDelayed(new Runnable() {
            @Override
            public void run() {
                boolean hasItems;
                synchronized (ACTION_QUEUE) {
                    hasItems = !ACTION_QUEUE.isEmpty();
                }
                if (!hasItems) {
                    actionDeliverScheduled = false;
                    return;
                }
                ensureJsBridge();
                Bridge b = getBridge();
                final WebView wv = (b != null) ? b.getWebView() : null;
                if (wv == null) {
                    scheduleActionDeliver(attempt + 1);
                    return;
                }
                String probe = "(function(){if(!window.__kuryNativeFeaturesReady)return 'WAIT';"
                    + "if(typeof window.__kuryCheckNativeActions==='function'){window.__kuryCheckNativeActions();return 'OK';}"
                    + "return 'WAIT';})()";
                wv.evaluateJavascript(probe, new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String val) {
                        String clean = val != null ? val.replace("\"", "").trim() : "";
                        if ("OK".equals(clean)) {
                            actionDeliverScheduled = false;
                        } else {
                            scheduleActionDeliver(attempt + 1);
                        }
                    }
                });
            }
        }, delayMs);
    }

    // ── Versión y Actualizador OTA ─────────────────────────────────────────
    private String readVersionName() {
        try {
            PackageInfo pi = getPackageManager().getPackageInfo(getPackageName(), 0);
            if (pi != null && pi.versionName != null && !pi.versionName.trim().isEmpty()) {
                return pi.versionName.trim();
            }
        } catch (Exception ignored) {
        }
        return "1.2.1";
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
            evalJs("if(typeof window.__kuryOnUpdateEvent==='function')window.__kuryOnUpdateEvent(" + JSONObject.quote(payload) + ");");
        } catch (Exception ignored) {
        }
    }

    // ── Compartir (ACTION_SEND / ACTION_SEND_MULTIPLE) ─────────────────────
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

# ═══════════════════════════════════════════════════════════════════════════
# RECURSOS XML PARA NOTIFICACIONES Y PACK DE 15 WIDGETS NATIVOS (v1.2.0)
# ═══════════════════════════════════════════════════════════════════════════

DRAWABLE_IC_KURY_NOTIFY = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="24dp"
    android:height="24dp"
    android:viewportWidth="256"
    android:viewportHeight="256">
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M127.5,42 L216,204 L160,154 L40,204 Z" />
</vector>
"""

DRAWABLE_IC_W_SPARK = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="20dp"
    android:height="20dp"
    android:viewportWidth="256"
    android:viewportHeight="256">
    <path
        android:fillColor="#09090B"
        android:pathData="M127.5,44 L214,202 L159,153 L42,202 Z" />
</vector>
"""

DRAWABLE_IC_W_KURY_LIGHT = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="256"
    android:viewportHeight="256">
    <path
        android:fillColor="#E4E4E7"
        android:pathData="M127.5,44 L214,202 L159,153 L42,202 Z" />
</vector>
"""

DRAWABLE_IC_W_RECEIPT = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="20dp"
    android:height="20dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#F3F3F6"
        android:strokeWidth="1.9"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M23,19a2,2 0 0,1 -2,2H3a2,2 0 0,1 -2,-2V8a2,2 0 0,1 2,-2h4l2,-3h6l2,3h4a2,2 0 0,1 2,2z" />
    <path
        android:fillColor="#00000000"
        android:strokeColor="#F3F3F6"
        android:strokeWidth="1.9"
        android:pathData="M12,9a4,4 0 1,0 0,8a4,4 0 1,0 0,-8z" />
</vector>
"""

DRAWABLE_IC_W_MONEY = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="20dp"
    android:height="20dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#F3F3F6"
        android:strokeWidth="1.9"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M2.5,6.5C2.5,5.4 3.4,4.5 4.5,4.5h15c1.1,0 2,0.9 2,2v11c0,1.1 -0.9,2 -2,2h-15c-1.1,0 -2,-0.9 -2,-2zM2.5,9.5h19" />
</vector>
"""

DRAWABLE_IC_W_TASK = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="20dp"
    android:height="20dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#F3F3F6"
        android:strokeWidth="2"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M9,11l3,3L22,4M21,12v7a2,2 0 0,1 -2,2H5a2,2 0 0,1 -2,-2V5a2,2 0 0,1 2,-2h11" />
</vector>
"""

DRAWABLE_IC_W_MIC = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#F3F3F6"
        android:strokeWidth="1.9"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M12,1a3,3 0 0,0 -3,3v8a3,3 0 0,0 6,0V4a3,3 0 0,0 -3,-3zM19,10v2a7,7 0 0,1 -14,0v-2M12,19v4M8,23h8" />
</vector>
"""

DRAWABLE_IC_W_PLAY_DARK = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#09090B"
        android:pathData="M8,5v14l11,-7z" />
</vector>
"""

DRAWABLE_IC_W_PAUSE_DARK = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#09090B"
        android:pathData="M6,5h4v14H6zM14,5h4v14h-4z" />
</vector>
"""

DRAWABLE_IC_W_PREV = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#F3F3F6"
        android:pathData="M6,6h2v12H6zM9.5,12l8.5,6V6z" />
</vector>
"""

DRAWABLE_IC_W_NEXT = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#F3F3F6"
        android:pathData="M16,6h2v12h-2zM6,18l8.5,-6L6,6z" />
</vector>
"""

DRAWABLE_IC_W_REFRESH = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="16dp"
    android:height="16dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#D4D4D8"
        android:strokeWidth="2"
        android:strokeLineCap="round"
        android:strokeLineJoin="round"
        android:pathData="M21,12a9,9 0 1,1 -2.64,-6.36M21,3v6h-6" />
</vector>
"""

DRAWABLE_IC_W_PLUS_DARK = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="16dp"
    android:height="16dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#09090B"
        android:strokeWidth="2.4"
        android:strokeLineCap="round"
        android:pathData="M12,5v14M5,12h14" />
</vector>
"""

DRAWABLE_IC_W_CHECK_CIRCLE = """<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="18dp"
    android:height="18dp"
    android:viewportWidth="24"
    android:viewportHeight="24">
    <path
        android:fillColor="#00000000"
        android:strokeColor="#71717A"
        android:strokeWidth="2"
        android:pathData="M12,3a9,9 0 1,0 0,18a9,9 0 1,0 0,-18z" />
</vector>
"""

DRAWABLE_WIDGET_BG_2X2 = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient
        android:angle="135"
        android:startColor="#F214141C"
        android:centerColor="#F00B0B10"
        android:endColor="#F408080B"
        android:type="linear" />
    <stroke android:width="1dp" android:color="#28FFFFFF" />
    <corners android:radius="24dp" />
</shape>
"""

DRAWABLE_WIDGET_BG_1X1 = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient
        android:angle="135"
        android:startColor="#F215151E"
        android:endColor="#F408080B"
        android:type="linear" />
    <stroke android:width="1dp" android:color="#28FFFFFF" />
    <corners android:radius="22dp" />
</shape>
"""

DRAWABLE_WIDGET_BG_PILL = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient
        android:angle="135"
        android:startColor="#F215151E"
        android:endColor="#F408080B"
        android:type="linear" />
    <stroke android:width="1dp" android:color="#28FFFFFF" />
    <corners android:radius="20dp" />
</shape>
"""

DRAWABLE_WIDGET_PILL_BG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#19FFFFFF" />
    <stroke android:width="1dp" android:color="#22FFFFFF" />
    <corners android:radius="999dp" />
</shape>
"""

DRAWABLE_WIDGET_CIRCLE_WHITE = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="oval">
    <solid android:color="#F4F4F6" />
</shape>
"""

DRAWABLE_WIDGET_CIRCLE_DARK = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="oval">
    <solid android:color="#1CFFFFFF" />
    <stroke android:width="1dp" android:color="#24FFFFFF" />
</shape>
"""

DRAWABLE_WIDGET_QUAD_TILE = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#14FFFFFF" />
    <stroke android:width="1dp" android:color="#1EFFFFFF" />
    <corners android:radius="16dp" />
</shape>
"""

DRAWABLE_WIDGET_QUAD_PRIMARY = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#F4F4F6" />
    <corners android:radius="16dp" />
</shape>
"""

DRAWABLE_WIDGET_ROW_BG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#0FFFFFFF" />
    <corners android:radius="10dp" />
</shape>
"""

WIDGET_STRINGS_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="widget_mini_orb_label">Kury · Orbe IA (1×1)</string>
    <string name="widget_mini_ring_label">Kury · Progreso (1×1)</string>
    <string name="widget_clock_pill_label">Kury · Reloj (2×1)</string>
    <string name="widget_balance_pill_label">Kury · Balance (2×1)</string>
    <string name="widget_timer_pill_label">Kury · Jornada (2×1)</string>
    <string name="widget_orb_label">Kury · Orbe IA (2×2)</string>
    <string name="widget_pulse_label">Kury · Pulso Financiero (2×2)</string>
    <string name="widget_ring_label">Kury · Anillo del Día (2×2)</string>
    <string name="widget_quad_label">Kury · 4 Accesos (2×2)</string>
    <string name="widget_calendar_label">Kury · Calendario (2×2)</string>
    <string name="widget_weather_label">Kury · Clima (2×2)</string>
    <string name="widget_note_label">Kury · Nota Fijada (2×2)</string>
    <string name="widget_clock_hero_label">Kury · Reloj &amp; Día (4×2)</string>
    <string name="widget_music_label">Kury · Música (4×2)</string>
    <string name="widget_tasks_list_label">Kury · Lista de Tareas (4×2)</string>

    <string name="widget_mini_orb_desc">Acceso directo 1×1 al chat expandido del Agente Kury</string>
    <string name="widget_mini_ring_desc">Mini anillo circular con el avance de tu itinerario de hoy</string>
    <string name="widget_clock_pill_desc">Hora en vivo, fecha y próxima actividad en píldora 2×1</string>
    <string name="widget_balance_pill_desc">Balance mensual compacto con accesos a Recibo y Gasto</string>
    <string name="widget_timer_pill_desc">Cronómetro de Jornada en vivo con Iniciar y Pausar sin abrir la app</string>
    <string name="widget_orb_desc">Orbe luminoso del Agente Kury con accesos rápidos a Recibo y Voz</string>
    <string name="widget_pulse_desc">Balance del mes con barra de ingresos/gastos y resumen de pendientes</string>
    <string name="widget_ring_desc">Anillo de progreso de tu itinerario de hoy y próxima actividad</string>
    <string name="widget_quad_desc">Cuadrícula 2×2 táctil para Kury IA, Recibo, Gasto y Tarea</string>
    <string name="widget_calendar_desc">Calendario del mes resaltando hoy y días con actividades</string>
    <string name="widget_weather_desc">Temperatura actual, máxima/mínima y estado del tiempo vía Open-Meteo</string>
    <string name="widget_note_desc">Tu nota fijada siempre visible en la pantalla de inicio</string>
    <string name="widget_clock_hero_desc">Reloj grande estilo Kury, clima, balance, tareas e itinerario</string>
    <string name="widget_music_desc">Carátula y controles multimedia para Spotify, YouTube Music y más</string>
    <string name="widget_tasks_list_desc">Tus tareas pendientes con tilde interactivo para completar desde el escritorio</string>
</resources>
"""

def _make_provider_info(min_w, min_h, cell_w, cell_h, layout_name, desc_name, update_ms=1800000, resize="horizontal|vertical"):
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"\n'
        f'    android:minWidth="{min_w}dp"\n'
        f'    android:minHeight="{min_h}dp"\n'
        f'    android:targetCellWidth="{cell_w}"\n'
        f'    android:targetCellHeight="{cell_h}"\n'
        f'    android:updatePeriodMillis="{update_ms}"\n'
        f'    android:initialLayout="@layout/{layout_name}"\n'
        f'    android:resizeMode="{resize}"\n'
        '    android:widgetCategory="home_screen"\n'
        f'    android:description="@string/{desc_name}" />\n'
    )

# ── LAYOUTS 1×1 ────────────────────────────────────────────────────────────
WIDGET_MINI_ORB_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wmo_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_1x1"
    android:padding="5dp">
    <ImageView
        android:id="@+id/wmo_orb_img"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:scaleType="fitCenter"
        android:contentDescription="Kury IA" />
</FrameLayout>
"""

WIDGET_MINI_RING_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wmr_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_1x1"
    android:padding="6dp">
    <ImageView
        android:id="@+id/wmr_ring_img"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:scaleType="fitCenter"
        android:contentDescription="Progreso del día" />
    <TextView
        android:id="@+id/wmr_pct_txt"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:layout_gravity="center"
        android:text="0%"
        android:textColor="#F3F3F6"
        android:textSize="13sp"
        android:textStyle="bold"
        android:singleLine="true" />
</FrameLayout>
"""

# ── LAYOUTS 2×1 ────────────────────────────────────────────────────────────
WIDGET_CLOCK_PILL_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wcp_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_pill"
    android:gravity="center_vertical"
    android:orientation="horizontal"
    android:paddingStart="13dp"
    android:paddingEnd="10dp"
    android:paddingTop="8dp"
    android:paddingBottom="8dp">

    <LinearLayout
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_weight="1"
        android:orientation="vertical">
        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:gravity="bottom"
            android:orientation="horizontal">
            <TextClock
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:format24Hour="HH:mm"
                android:format12Hour="h:mm"
                android:textColor="#F3F3F6"
                android:textSize="22sp"
                android:textStyle="bold"
                android:singleLine="true" />
            <TextClock
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginStart="6dp"
                android:format24Hour="EEE d"
                android:format12Hour="EEE d"
                android:textColor="#9A9AA6"
                android:textSize="11sp"
                android:singleLine="true" />
        </LinearLayout>
        <TextView
            android:id="@+id/wcp_sub_txt"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="Día libre"
            android:textColor="#A1A1AA"
            android:textSize="10.5sp"
            android:singleLine="true"
            android:ellipsize="end" />
    </LinearLayout>

    <FrameLayout
        android:id="@+id/wcp_btn_chat"
        android:layout_width="32dp"
        android:layout_height="32dp"
        android:layout_marginStart="8dp"
        android:background="@drawable/widget_kury_circle_white">
        <ImageView
            android:layout_width="16dp"
            android:layout_height="16dp"
            android:layout_gravity="center"
            android:src="@drawable/ic_w_spark"
            android:contentDescription="Kury IA" />
    </FrameLayout>
</LinearLayout>
"""

WIDGET_BALANCE_PILL_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wbp_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_pill"
    android:gravity="center_vertical"
    android:orientation="horizontal"
    android:paddingStart="13dp"
    android:paddingEnd="10dp"
    android:paddingTop="8dp"
    android:paddingBottom="8dp">

    <LinearLayout
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_weight="1"
        android:orientation="vertical">
        <TextView
            android:id="@+id/wbp_bal_txt"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="$ 0"
            android:textColor="#34D399"
            android:textSize="18sp"
            android:textStyle="bold"
            android:singleLine="true"
            android:ellipsize="end" />
        <TextView
            android:id="@+id/wbp_sub_txt"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="Balance del mes"
            android:textColor="#8E8E9A"
            android:textSize="10sp"
            android:singleLine="true"
            android:ellipsize="end" />
    </LinearLayout>

    <FrameLayout
        android:id="@+id/wbp_btn_receipt"
        android:layout_width="32dp"
        android:layout_height="32dp"
        android:layout_marginStart="6dp"
        android:background="@drawable/widget_kury_circle_dark">
        <ImageView
            android:layout_width="15dp"
            android:layout_height="15dp"
            android:layout_gravity="center"
            android:src="@drawable/ic_w_receipt"
            android:contentDescription="Recibo" />
    </FrameLayout>

    <FrameLayout
        android:id="@+id/wbp_btn_mov"
        android:layout_width="32dp"
        android:layout_height="32dp"
        android:layout_marginStart="6dp"
        android:background="@drawable/widget_kury_circle_white">
        <ImageView
            android:layout_width="15dp"
            android:layout_height="15dp"
            android:layout_gravity="center"
            android:src="@drawable/ic_w_plus_dark"
            android:contentDescription="Nuevo gasto" />
    </FrameLayout>
</LinearLayout>
"""

WIDGET_TIMER_PILL_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wtp_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_pill"
    android:gravity="center_vertical"
    android:orientation="horizontal"
    android:paddingStart="13dp"
    android:paddingEnd="10dp"
    android:paddingTop="8dp"
    android:paddingBottom="8dp">

    <LinearLayout
        android:layout_width="0dp"
        android:layout_height="wrap_content"
        android:layout_weight="1"
        android:orientation="vertical">
        <TextView
            android:id="@+id/wtp_status_txt"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="Jornada"
            android:textColor="#9A9AA6"
            android:textSize="10.5sp"
            android:textStyle="bold"
            android:singleLine="true" />
        <Chronometer
            android:id="@+id/wtp_chrono"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:textColor="#F3F3F6"
            android:textSize="20sp"
            android:textStyle="bold"
            android:singleLine="true" />
    </LinearLayout>

    <FrameLayout
        android:id="@+id/wtp_toggle_btn"
        android:layout_width="36dp"
        android:layout_height="36dp"
        android:layout_marginStart="8dp"
        android:background="@drawable/widget_kury_circle_white">
        <ImageView
            android:id="@+id/wtp_toggle_icon"
            android:layout_width="17dp"
            android:layout_height="17dp"
            android:layout_gravity="center"
            android:src="@drawable/ic_w_play_dark"
            android:contentDescription="Iniciar o pausar jornada" />
    </FrameLayout>
</LinearLayout>
"""

# ── LAYOUTS 2×2 ────────────────────────────────────────────────────────────
WIDGET_ORB_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:gravity="center_horizontal"
    android:orientation="vertical"
    android:padding="11dp">

    <LinearLayout
        android:id="@+id/wo_badge_pill"
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:background="@drawable/widget_kury_pill_bg"
        android:gravity="center"
        android:paddingStart="10dp"
        android:paddingEnd="10dp"
        android:paddingTop="3dp"
        android:paddingBottom="3dp">
        <TextView
            android:id="@+id/wo_badge_txt"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="Kury IA"
            android:textColor="#E4E4E7"
            android:textSize="10.5sp"
            android:textStyle="bold"
            android:singleLine="true"
            android:ellipsize="end" />
    </LinearLayout>

    <FrameLayout
        android:id="@+id/wo_orb_wrap"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:padding="2dp">
        <ImageView
            android:id="@+id/wo_orb_img"
            android:layout_width="match_parent"
            android:layout_height="match_parent"
            android:scaleType="fitCenter"
            android:contentDescription="Abrir Kury IA" />
    </FrameLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:gravity="center_vertical">

        <LinearLayout
            android:id="@+id/wo_btn_receipt"
            android:layout_width="0dp"
            android:layout_height="30dp"
            android:layout_weight="1"
            android:layout_marginEnd="6dp"
            android:background="@drawable/widget_kury_pill_bg"
            android:gravity="center"
            android:orientation="horizontal"
            android:paddingStart="6dp"
            android:paddingEnd="6dp">
            <ImageView
                android:layout_width="13dp"
                android:layout_height="13dp"
                android:src="@drawable/ic_w_receipt"
                android:contentDescription="Recibo" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginStart="4dp"
                android:text="Recibo"
                android:textColor="#E4E4E7"
                android:textSize="10.5sp"
                android:singleLine="true" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/wo_btn_voice"
            android:layout_width="0dp"
            android:layout_height="30dp"
            android:layout_weight="1"
            android:background="@drawable/widget_kury_pill_bg"
            android:gravity="center"
            android:orientation="horizontal"
            android:paddingStart="6dp"
            android:paddingEnd="6dp">
            <ImageView
                android:layout_width="13dp"
                android:layout_height="13dp"
                android:src="@drawable/ic_w_mic"
                android:contentDescription="Voz" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginStart="4dp"
                android:text="Voz"
                android:textColor="#E4E4E7"
                android:textSize="10.5sp"
                android:singleLine="true" />
        </LinearLayout>
    </LinearLayout>
</LinearLayout>
"""

WIDGET_PULSE_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wp_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:orientation="vertical"
    android:padding="13dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <ImageView
            android:layout_width="18dp"
            android:layout_height="18dp"
            android:src="@mipmap/ic_launcher_round"
            android:contentDescription="Kury" />
        <TextView
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:layout_marginStart="6dp"
            android:text="Finanzas"
            android:textColor="#A1A1AA"
            android:textSize="11.5sp"
            android:textStyle="bold"
            android:singleLine="true" />
        <FrameLayout
            android:id="@+id/wp_btn_chat"
            android:layout_width="28dp"
            android:layout_height="28dp"
            android:background="@drawable/widget_kury_circle_white">
            <ImageView
                android:layout_width="14dp"
                android:layout_height="14dp"
                android:layout_gravity="center"
                android:src="@drawable/ic_w_spark"
                android:contentDescription="Abrir Kury IA" />
        </FrameLayout>
    </LinearLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:gravity="center_vertical"
        android:orientation="vertical">
        <TextView
            android:id="@+id/wp_bal_val"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="$ 0"
            android:textColor="#34D399"
            android:textSize="23sp"
            android:textStyle="bold"
            android:singleLine="true"
            android:ellipsize="end" />
        <TextView
            android:id="@+id/wp_bal_sub"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="Balance del mes"
            android:textColor="#71717A"
            android:textSize="10.5sp"
            android:singleLine="true"
            android:ellipsize="end" />
        <ImageView
            android:id="@+id/wp_flow_bar"
            android:layout_width="match_parent"
            android:layout_height="7dp"
            android:layout_marginTop="8dp"
            android:scaleType="fitXY"
            android:contentDescription="Flujo mensual" />
        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="5dp"
            android:orientation="horizontal">
            <TextView
                android:id="@+id/wp_inc_txt"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_weight="1"
                android:text="↑ —"
                android:textColor="#34D399"
                android:textSize="10.5sp"
                android:singleLine="true" />
            <TextView
                android:id="@+id/wp_exp_txt"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="↓ —"
                android:textColor="#F87171"
                android:textSize="10.5sp"
                android:singleLine="true" />
        </LinearLayout>
    </LinearLayout>

    <LinearLayout
        android:id="@+id/wp_footer_row"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:background="@drawable/widget_kury_pill_bg"
        android:gravity="center_vertical"
        android:paddingStart="9dp"
        android:paddingEnd="9dp"
        android:paddingTop="4dp"
        android:paddingBottom="4dp">
        <TextView
            android:id="@+id/wp_footer_txt"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="0 tareas · Día libre"
            android:textColor="#D4D4D8"
            android:textSize="10.5sp"
            android:singleLine="true"
            android:ellipsize="end" />
    </LinearLayout>
</LinearLayout>
"""

WIDGET_RING_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wr_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:orientation="vertical"
    android:padding="12dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <TextView
            android:id="@+id/wr_day_lbl"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="Hoy"
            android:textColor="#E4E4E7"
            android:textSize="12sp"
            android:textStyle="bold"
            android:singleLine="true" />
        <FrameLayout
            android:id="@+id/wr_btn_chat"
            android:layout_width="26dp"
            android:layout_height="26dp"
            android:background="@drawable/widget_kury_circle_dark">
            <ImageView
                android:layout_width="13dp"
                android:layout_height="13dp"
                android:layout_gravity="center"
                android:src="@drawable/ic_w_kury_light"
                android:contentDescription="Abrir Kury IA" />
        </FrameLayout>
    </LinearLayout>

    <FrameLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:padding="2dp">
        <ImageView
            android:id="@+id/wr_ring_img"
            android:layout_width="match_parent"
            android:layout_height="match_parent"
            android:scaleType="fitCenter"
            android:contentDescription="Progreso del día" />
        <LinearLayout
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_gravity="center"
            android:gravity="center"
            android:orientation="vertical">
            <TextView
                android:id="@+id/wr_pct_val"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="0%"
                android:textColor="#F3F3F6"
                android:textSize="20sp"
                android:textStyle="bold"
                android:singleLine="true" />
            <TextView
                android:id="@+id/wr_frac_txt"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="Libre"
                android:textColor="#8E8E9A"
                android:textSize="10sp"
                android:singleLine="true" />
        </LinearLayout>
    </FrameLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:background="@drawable/widget_kury_pill_bg"
        android:gravity="center"
        android:paddingStart="9dp"
        android:paddingEnd="9dp"
        android:paddingTop="4dp"
        android:paddingBottom="4dp">
        <TextView
            android:id="@+id/wr_next_txt"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:gravity="center"
            android:text="Día libre"
            android:textColor="#D4D4D8"
            android:textSize="10.5sp"
            android:singleLine="true"
            android:ellipsize="end" />
    </LinearLayout>
</LinearLayout>
"""

WIDGET_QUAD_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:orientation="vertical"
    android:padding="10dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:layout_marginBottom="7dp"
        android:orientation="horizontal">

        <LinearLayout
            android:id="@+id/wqd_btn_chat"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:layout_marginEnd="7dp"
            android:background="@drawable/widget_kury_quad_primary"
            android:gravity="center"
            android:orientation="vertical"
            android:padding="6dp">
            <ImageView
                android:layout_width="22dp"
                android:layout_height="22dp"
                android:src="@drawable/ic_w_spark"
                android:contentDescription="Kury IA" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="4dp"
                android:text="Kury IA"
                android:textColor="#09090B"
                android:textSize="11sp"
                android:textStyle="bold"
                android:singleLine="true" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/wqd_btn_receipt"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:background="@drawable/widget_kury_quad_tile"
            android:gravity="center"
            android:orientation="vertical"
            android:padding="6dp">
            <ImageView
                android:layout_width="21dp"
                android:layout_height="21dp"
                android:src="@drawable/ic_w_receipt"
                android:contentDescription="Recibo" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="4dp"
                android:text="Recibo"
                android:textColor="#E4E4E7"
                android:textSize="11sp"
                android:singleLine="true" />
        </LinearLayout>
    </LinearLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:orientation="horizontal">

        <LinearLayout
            android:id="@+id/wqd_btn_mov"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:layout_marginEnd="7dp"
            android:background="@drawable/widget_kury_quad_tile"
            android:gravity="center"
            android:orientation="vertical"
            android:padding="6dp">
            <ImageView
                android:layout_width="21dp"
                android:layout_height="21dp"
                android:src="@drawable/ic_w_money"
                android:contentDescription="Gasto" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="4dp"
                android:text="Gasto"
                android:textColor="#E4E4E7"
                android:textSize="11sp"
                android:singleLine="true" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/wqd_btn_task"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:background="@drawable/widget_kury_quad_tile"
            android:gravity="center"
            android:orientation="vertical"
            android:padding="6dp">
            <ImageView
                android:layout_width="21dp"
                android:layout_height="21dp"
                android:src="@drawable/ic_w_task"
                android:contentDescription="Tarea" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="4dp"
                android:text="Tarea"
                android:textColor="#E4E4E7"
                android:textSize="11sp"
                android:singleLine="true" />
        </LinearLayout>
    </LinearLayout>
</LinearLayout>
"""

WIDGET_CALENDAR_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wcal_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:padding="10dp">
    <ImageView
        android:id="@+id/wcal_img"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:scaleType="fitCenter"
        android:contentDescription="Calendario del mes" />
</FrameLayout>
"""

WIDGET_WEATHER_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/ww_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:orientation="vertical"
    android:padding="13dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <TextView
            android:id="@+id/ww_city_txt"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="Configurar ciudad"
            android:textColor="#D4D4D8"
            android:textSize="11.5sp"
            android:textStyle="bold"
            android:singleLine="true"
            android:ellipsize="end" />
        <FrameLayout
            android:id="@+id/ww_refresh_btn"
            android:layout_width="26dp"
            android:layout_height="26dp"
            android:background="@drawable/widget_kury_circle_dark">
            <ImageView
                android:layout_width="13dp"
                android:layout_height="13dp"
                android:layout_gravity="center"
                android:src="@drawable/ic_w_refresh"
                android:contentDescription="Actualizar clima" />
        </FrameLayout>
    </LinearLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <TextView
            android:id="@+id/ww_temp_txt"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="--°"
            android:textColor="#F3F3F6"
            android:textSize="36sp"
            android:textStyle="bold"
            android:singleLine="true" />
        <ImageView
            android:id="@+id/ww_icon_img"
            android:layout_width="50dp"
            android:layout_height="50dp"
            android:scaleType="fitCenter"
            android:contentDescription="Clima" />
    </LinearLayout>

    <TextView
        android:id="@+id/ww_desc_txt"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Tocá para elegir ciudad"
        android:textColor="#E4E4E7"
        android:textSize="12sp"
        android:textStyle="bold"
        android:singleLine="true"
        android:ellipsize="end" />

    <TextView
        android:id="@+id/ww_range_txt"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="2dp"
        android:text="Open-Meteo gratis"
        android:textColor="#8E8E9A"
        android:textSize="10.5sp"
        android:singleLine="true"
        android:ellipsize="end" />
</LinearLayout>
"""

WIDGET_NOTE_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wn_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:orientation="vertical"
    android:padding="13dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <TextView
            android:id="@+id/wn_tag_txt"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:background="@drawable/widget_kury_pill_bg"
            android:paddingStart="8dp"
            android:paddingEnd="8dp"
            android:paddingTop="2dp"
            android:paddingBottom="2dp"
            android:text="Nota"
            android:textColor="#C4B5FD"
            android:textSize="10sp"
            android:textStyle="bold"
            android:singleLine="true" />
    </LinearLayout>

    <TextView
        android:id="@+id/wn_title_txt"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="8dp"
        android:text="Sin nota fijada"
        android:textColor="#F3F3F6"
        android:textSize="14sp"
        android:textStyle="bold"
        android:maxLines="2"
        android:ellipsize="end" />

    <TextView
        android:id="@+id/wn_body_txt"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:layout_marginTop="5dp"
        android:text="Fijá una nota en Kury para verla aquí."
        android:textColor="#A1A1AA"
        android:textSize="11.5sp"
        android:lineSpacingExtra="2dp"
        android:maxLines="5"
        android:ellipsize="end" />
</LinearLayout>
"""

# ── LAYOUTS 4×2 ────────────────────────────────────────────────────────────
WIDGET_CLOCK_HERO_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/wch_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:orientation="vertical"
    android:padding="14dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:gravity="center_vertical"
        android:orientation="horizontal">

        <LinearLayout
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:orientation="vertical">
            <TextClock
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:format24Hour="HH:mm"
                android:format12Hour="h:mm a"
                android:textColor="#F3F3F6"
                android:textSize="38sp"
                android:textStyle="bold"
                android:singleLine="true" />
            <LinearLayout
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:orientation="horizontal">
                <TextClock
                    android:layout_width="wrap_content"
                    android:layout_height="wrap_content"
                    android:format24Hour="EEEE d 'de' MMMM"
                    android:format12Hour="EEEE d 'de' MMMM"
                    android:textColor="#A1A1AA"
                    android:textSize="12sp"
                    android:singleLine="true" />
            </LinearLayout>
        </LinearLayout>

        <LinearLayout
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:gravity="end"
            android:orientation="vertical">
            <FrameLayout
                android:id="@+id/wch_btn_chat"
                android:layout_width="38dp"
                android:layout_height="38dp"
                android:background="@drawable/widget_kury_circle_white">
                <ImageView
                    android:layout_width="18dp"
                    android:layout_height="18dp"
                    android:layout_gravity="center"
                    android:src="@drawable/ic_w_spark"
                    android:contentDescription="Kury IA" />
            </FrameLayout>
            <TextView
                android:id="@+id/wch_weather_txt"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="6dp"
                android:text="Sin jornada"
                android:textColor="#D4D4D8"
                android:textSize="11sp"
                android:singleLine="true" />
        </LinearLayout>
    </LinearLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="8dp"
        android:orientation="horizontal">

        <LinearLayout
            android:id="@+id/wch_pill_fin"
            android:layout_width="wrap_content"
            android:layout_height="30dp"
            android:layout_marginEnd="6dp"
            android:background="@drawable/widget_kury_pill_bg"
            android:gravity="center"
            android:paddingStart="10dp"
            android:paddingEnd="10dp">
            <TextView
                android:id="@+id/wch_fin_txt"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="$ 0"
                android:textColor="#34D399"
                android:textSize="11.5sp"
                android:textStyle="bold"
                android:singleLine="true" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/wch_pill_tasks"
            android:layout_width="wrap_content"
            android:layout_height="30dp"
            android:layout_marginEnd="6dp"
            android:background="@drawable/widget_kury_pill_bg"
            android:gravity="center"
            android:paddingStart="10dp"
            android:paddingEnd="10dp">
            <TextView
                android:id="@+id/wch_tasks_txt"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="0 tareas"
                android:textColor="#E4E4E7"
                android:textSize="11.5sp"
                android:singleLine="true" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/wch_pill_next"
            android:layout_width="0dp"
            android:layout_height="30dp"
            android:layout_weight="1"
            android:background="@drawable/widget_kury_pill_bg"
            android:gravity="center_vertical"
            android:paddingStart="10dp"
            android:paddingEnd="10dp">
            <TextView
                android:id="@+id/wch_next_txt"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="Día libre"
                android:textColor="#C4C4CE"
                android:textSize="11sp"
                android:singleLine="true"
                android:ellipsize="end" />
        </LinearLayout>
    </LinearLayout>
</LinearLayout>
"""

WIDGET_MUSIC_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg_2x2"
    android:gravity="center_vertical"
    android:orientation="horizontal"
    android:padding="13dp">

    <ImageView
        android:id="@+id/wmu_art_img"
        android:layout_width="86dp"
        android:layout_height="86dp"
        android:scaleType="centerCrop"
        android:contentDescription="Carátula" />

    <LinearLayout
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:layout_marginStart="13dp"
        android:gravity="center_vertical"
        android:orientation="vertical">

        <LinearLayout
            android:id="@+id/wmu_info_area"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:orientation="vertical">
            <TextView
                android:id="@+id/wmu_app_txt"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="Música"
                android:textColor="#A855F7"
                android:textSize="10.5sp"
                android:textStyle="bold"
                android:singleLine="true" />
            <TextView
                android:id="@+id/wmu_title_txt"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="2dp"
                android:text="Nada reproduciendo"
                android:textColor="#F3F3F6"
                android:textSize="15sp"
                android:textStyle="bold"
                android:singleLine="true"
                android:ellipsize="end" />
            <TextView
                android:id="@+id/wmu_artist_txt"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="Abrí Spotify o YouTube Music"
                android:textColor="#9A9AA6"
                android:textSize="12sp"
                android:singleLine="true"
                android:ellipsize="end" />
        </LinearLayout>

        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginTop="10dp"
            android:gravity="center_vertical"
            android:orientation="horizontal">

            <FrameLayout
                android:id="@+id/wmu_btn_prev"
                android:layout_width="36dp"
                android:layout_height="36dp"
                android:background="@drawable/widget_kury_circle_dark">
                <ImageView
                    android:layout_width="17dp"
                    android:layout_height="17dp"
                    android:layout_gravity="center"
                    android:src="@drawable/ic_w_prev"
                    android:contentDescription="Anterior" />
            </FrameLayout>

            <FrameLayout
                android:id="@+id/wmu_btn_play"
                android:layout_width="42dp"
                android:layout_height="42dp"
                android:layout_marginStart="12dp"
                android:layout_marginEnd="12dp"
                android:background="@drawable/widget_kury_circle_white">
                <ImageView
                    android:id="@+id/wmu_play_icon"
                    android:layout_width="19dp"
                    android:layout_height="19dp"
                    android:layout_gravity="center"
                    android:src="@drawable/ic_w_play_dark"
                    android:contentDescription="Reproducir o pausar" />
            </FrameLayout>

            <FrameLayout
                android:id="@+id/wmu_btn_next"
                android:layout_width="36dp"
                android:layout_height="36dp"
                android:background="@drawable/widget_kury_circle_dark">
                <ImageView
                    android:layout_width="17dp"
                    android:layout_height="17dp"
                    android:layout_gravity="center"
                    android:src="@drawable/ic_w_next"
                    android:contentDescription="Siguiente" />
            </FrameLayout>
        </LinearLayout>
    </LinearLayout>
</LinearLayout>
"""

def _build_tasks_list_layout_xml():
    rows_xml = []
    for i in range(5):
        rows_xml.append(f"""        <LinearLayout
            android:id="@+id/wtl_row_{i}"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginBottom="4dp"
            android:background="@drawable/widget_kury_row_bg"
            android:gravity="center_vertical"
            android:orientation="horizontal"
            android:paddingStart="7dp"
            android:paddingEnd="8dp"
            android:paddingTop="5dp"
            android:paddingBottom="5dp"
            android:visibility="gone">
            <ImageView
                android:id="@+id/wtl_chk_{i}"
                android:layout_width="18dp"
                android:layout_height="18dp"
                android:src="@drawable/ic_w_check_circle"
                android:contentDescription="Completar tarea" />
            <TextView
                android:id="@+id/wtl_dot_{i}"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginStart="6dp"
                android:text="●"
                android:textColor="#F59E0B"
                android:textSize="9sp" />
            <TextView
                android:id="@+id/wtl_txt_{i}"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_weight="1"
                android:layout_marginStart="6dp"
                android:text=""
                android:textColor="#E4E4E7"
                android:textSize="12sp"
                android:singleLine="true"
                android:ellipsize="end" />
            <TextView
                android:id="@+id/wtl_due_{i}"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginStart="6dp"
                android:text=""
                android:textColor="#9A9AA6"
                android:textSize="10sp"
                android:singleLine="true"
                android:visibility="gone" />
        </LinearLayout>""")
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    android:layout_width="match_parent"\n'
        '    android:layout_height="match_parent"\n'
        '    android:background="@drawable/widget_kury_bg_2x2"\n'
        '    android:orientation="vertical"\n'
        '    android:padding="12dp">\n\n'
        '    <LinearLayout\n'
        '        android:id="@+id/wtl_hdr"\n'
        '        android:layout_width="match_parent"\n'
        '        android:layout_height="wrap_content"\n'
        '        android:layout_marginBottom="7dp"\n'
        '        android:gravity="center_vertical"\n'
        '        android:orientation="horizontal">\n'
        '        <TextView\n'
        '            android:layout_width="wrap_content"\n'
        '            android:layout_height="wrap_content"\n'
        '            android:text="Tareas"\n'
        '            android:textColor="#F3F3F6"\n'
        '            android:textSize="13.5sp"\n'
        '            android:textStyle="bold" />\n'
        '        <TextView\n'
        '            android:id="@+id/wtl_count_txt"\n'
        '            android:layout_width="0dp"\n'
        '            android:layout_height="wrap_content"\n'
        '            android:layout_weight="1"\n'
        '            android:layout_marginStart="8dp"\n'
        '            android:text="0 pendientes"\n'
        '            android:textColor="#8E8E9A"\n'
        '            android:textSize="11sp"\n'
        '            android:singleLine="true" />\n'
        '        <FrameLayout\n'
        '            android:id="@+id/wtl_btn_add"\n'
        '            android:layout_width="26dp"\n'
        '            android:layout_height="26dp"\n'
        '            android:background="@drawable/widget_kury_circle_white">\n'
        '            <ImageView\n'
        '                android:layout_width="14dp"\n'
        '                android:layout_height="14dp"\n'
        '                android:layout_gravity="center"\n'
        '                android:src="@drawable/ic_w_plus_dark"\n'
        '                android:contentDescription="Nueva tarea" />\n'
        '        </FrameLayout>\n'
        '    </LinearLayout>\n\n'
        '    <TextView\n'
        '        android:id="@+id/wtl_empty_txt"\n'
        '        android:layout_width="match_parent"\n'
        '        android:layout_height="0dp"\n'
        '        android:layout_weight="1"\n'
        '        android:gravity="center"\n'
        '        android:text="Todo al día · Sin tareas pendientes"\n'
        '        android:textColor="#71717A"\n'
        '        android:textSize="12sp" />\n\n'
        '    <LinearLayout\n'
        '        android:layout_width="match_parent"\n'
        '        android:layout_height="0dp"\n'
        '        android:layout_weight="1"\n'
        '        android:orientation="vertical">\n'
        + "\n".join(rows_xml)
        + '\n    </LinearLayout>\n'
        '</LinearLayout>\n'
    )

WIDGET_TASKS_LIST_LAYOUT_XML = _build_tasks_list_layout_xml()


def patch_gradle_maven_mirrors():
    """Prioriza el espejo de Maven Central en Google Cloud para evitar HTTP 429 en GitHub Actions."""
    mirror_line = f'maven {{ url "{MAVEN_MIRROR_URL}" }}'
    gradle_files = [
        os.path.join(ANDROID_DIR, 'build.gradle'),
        os.path.join(ANDROID_DIR, 'settings.gradle'),
        os.path.join(ANDROID_APP_DIR, 'build.gradle'),
        os.path.join(ANDROID_DIR, 'capacitor-cordova-android-plugins', 'build.gradle'),
    ]
    patched = 0
    for gf in gradle_files:
        if not os.path.isfile(gf):
            continue
        with open(gf, 'r', encoding='utf-8') as f:
            txt = f.read()
        if MAVEN_MIRROR_URL in txt:
            continue
        nuevo, n = re.subn(
            r'([ \t]*)(mavenCentral\s*\(\s*\))',
            r'\1' + mirror_line + '\n' + r'\1\2',
            txt,
        )
        if n > 0:
            with open(gf, 'w', encoding='utf-8', newline='\n') as f:
                f.write(nuevo)
            patched += 1

    props_path = os.path.join(ANDROID_DIR, 'gradle.properties')
    if os.path.isfile(props_path):
        with open(props_path, 'r', encoding='utf-8') as f:
            props = f.read()
    else:
        props = ''
    additions = [
        ('org.gradle.workers.max', 'org.gradle.workers.max=2'),
        ('org.gradle.parallel', 'org.gradle.parallel=false'),
        ('systemProp.org.gradle.internal.http.connectionTimeout', 'systemProp.org.gradle.internal.http.connectionTimeout=60000'),
        ('systemProp.org.gradle.internal.http.socketTimeout', 'systemProp.org.gradle.internal.http.socketTimeout=60000'),
    ]
    extra_lines = [line for key, line in additions if key not in props]
    if extra_lines:
        props = props.rstrip() + '\n' + '\n'.join(extra_lines) + '\n'
        with open(props_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(props)
    print(f'Espejo Maven Central de Google Cloud aplicado en {patched} archivo(s) Gradle.')


def patch_build_gradle(version_name, version_code):
    gradle_path = os.path.join(ANDROID_APP_DIR, 'build.gradle')
    if not os.path.isfile(gradle_path):
        raise FileNotFoundError(f'No se encontro {gradle_path}')
    with open(gradle_path, 'r', encoding='utf-8') as f:
        txt = f.read()

    txt, n1 = re.subn(r'\bversionCode\s+\d+', f'versionCode {version_code}', txt, count=1)
    txt, n2 = re.subn(r'\bversionName\s+"[^"]*"', f'versionName "{version_name}"', txt, count=1)

    biometric_dep = 'implementation "androidx.biometric:biometric:1.1.0"'
    if 'androidx.biometric:biometric' not in txt:
        m_dep = re.search(r'(dependencies\s*\{)', txt)
        if m_dep:
            idx = m_dep.end()
            txt = txt[:idx] + '\n    ' + biometric_dep + txt[idx:]
            print('Dependencia androidx.biometric:biometric:1.1.0 agregada a app/build.gradle.')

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
        'android.permission.POST_NOTIFICATIONS',
        'android.permission.USE_BIOMETRIC',
        'android.permission.WAKE_LOCK',
        'android.permission.FOREGROUND_SERVICE',
        'android.permission.FOREGROUND_SERVICE_DATA_SYNC',
        'android.permission.RECEIVE_BOOT_COMPLETED',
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
            print('AndroidManifest.xml actualizado con intent-filters de Compartir.')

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
            print('AndroidManifest.xml actualizado con FileProvider.')
        _ensure_cache_path_in_xml('file_paths')

    if 'KuryKeepAliveService' not in xml:
        app_end = xml.rfind('</application>')
        if app_end != -1:
            xml = xml[:app_end] + '\n' + EXTRA_COMPONENTS_XML + xml[app_end:]
            changed = True
            print('AndroidManifest.xml actualizado con KeepAliveService, Receivers y Widgets (4x1 + 4x2).')

    if changed:
        with open(manifest_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(xml)

    return authority_tpl


def patch_native_resources():
    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    files_map = {
        # Drawables
        os.path.join(res_dir, 'drawable', 'ic_kury_notify.xml'): DRAWABLE_IC_KURY_NOTIFY,
        os.path.join(res_dir, 'drawable', 'ic_w_spark.xml'): DRAWABLE_IC_W_SPARK,
        os.path.join(res_dir, 'drawable', 'ic_w_kury_light.xml'): DRAWABLE_IC_W_KURY_LIGHT,
        os.path.join(res_dir, 'drawable', 'ic_w_receipt.xml'): DRAWABLE_IC_W_RECEIPT,
        os.path.join(res_dir, 'drawable', 'ic_w_money.xml'): DRAWABLE_IC_W_MONEY,
        os.path.join(res_dir, 'drawable', 'ic_w_task.xml'): DRAWABLE_IC_W_TASK,
        os.path.join(res_dir, 'drawable', 'ic_w_mic.xml'): DRAWABLE_IC_W_MIC,
        os.path.join(res_dir, 'drawable', 'ic_w_play_dark.xml'): DRAWABLE_IC_W_PLAY_DARK,
        os.path.join(res_dir, 'drawable', 'ic_w_pause_dark.xml'): DRAWABLE_IC_W_PAUSE_DARK,
        os.path.join(res_dir, 'drawable', 'ic_w_prev.xml'): DRAWABLE_IC_W_PREV,
        os.path.join(res_dir, 'drawable', 'ic_w_next.xml'): DRAWABLE_IC_W_NEXT,
        os.path.join(res_dir, 'drawable', 'ic_w_refresh.xml'): DRAWABLE_IC_W_REFRESH,
        os.path.join(res_dir, 'drawable', 'ic_w_plus_dark.xml'): DRAWABLE_IC_W_PLUS_DARK,
        os.path.join(res_dir, 'drawable', 'ic_w_check_circle.xml'): DRAWABLE_IC_W_CHECK_CIRCLE,
        os.path.join(res_dir, 'drawable', 'widget_kury_bg_2x2.xml'): DRAWABLE_WIDGET_BG_2X2,
        os.path.join(res_dir, 'drawable', 'widget_kury_bg_1x1.xml'): DRAWABLE_WIDGET_BG_1X1,
        os.path.join(res_dir, 'drawable', 'widget_kury_bg_pill.xml'): DRAWABLE_WIDGET_BG_PILL,
        os.path.join(res_dir, 'drawable', 'widget_kury_pill_bg.xml'): DRAWABLE_WIDGET_PILL_BG,
        os.path.join(res_dir, 'drawable', 'widget_kury_circle_white.xml'): DRAWABLE_WIDGET_CIRCLE_WHITE,
        os.path.join(res_dir, 'drawable', 'widget_kury_circle_dark.xml'): DRAWABLE_WIDGET_CIRCLE_DARK,
        os.path.join(res_dir, 'drawable', 'widget_kury_quad_tile.xml'): DRAWABLE_WIDGET_QUAD_TILE,
        os.path.join(res_dir, 'drawable', 'widget_kury_quad_primary.xml'): DRAWABLE_WIDGET_QUAD_PRIMARY,
        os.path.join(res_dir, 'drawable', 'widget_kury_row_bg.xml'): DRAWABLE_WIDGET_ROW_BG,
        # Strings
        os.path.join(res_dir, 'values', 'kury_widgets.xml'): WIDGET_STRINGS_XML,
        # Provider Info XMLs (15 widgets: 1x1, 2x1, 2x2, 4x2)
        os.path.join(res_dir, 'xml', 'widget_kury_mini_orb_info.xml'): _make_provider_info(56, 56, 1, 1, 'widget_kury_mini_orb', 'widget_mini_orb_desc', 0, 'none'),
        os.path.join(res_dir, 'xml', 'widget_kury_mini_ring_info.xml'): _make_provider_info(56, 56, 1, 1, 'widget_kury_mini_ring', 'widget_mini_ring_desc', 1800000, 'none'),
        os.path.join(res_dir, 'xml', 'widget_kury_clock_pill_info.xml'): _make_provider_info(120, 56, 2, 1, 'widget_kury_clock_pill', 'widget_clock_pill_desc', 1800000, 'horizontal'),
        os.path.join(res_dir, 'xml', 'widget_kury_balance_pill_info.xml'): _make_provider_info(120, 56, 2, 1, 'widget_kury_balance_pill', 'widget_balance_pill_desc', 1800000, 'horizontal'),
        os.path.join(res_dir, 'xml', 'widget_kury_timer_pill_info.xml'): _make_provider_info(120, 56, 2, 1, 'widget_kury_timer_pill', 'widget_timer_pill_desc', 0, 'horizontal'),
        os.path.join(res_dir, 'xml', 'widget_kury_orb_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_orb', 'widget_orb_desc'),
        os.path.join(res_dir, 'xml', 'widget_kury_pulse_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_pulse', 'widget_pulse_desc'),
        os.path.join(res_dir, 'xml', 'widget_kury_ring_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_ring', 'widget_ring_desc'),
        os.path.join(res_dir, 'xml', 'widget_kury_quad_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_quad', 'widget_quad_desc', 0),
        os.path.join(res_dir, 'xml', 'widget_kury_calendar_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_calendar', 'widget_calendar_desc', 3600000),
        os.path.join(res_dir, 'xml', 'widget_kury_weather_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_weather', 'widget_weather_desc', 3600000),
        os.path.join(res_dir, 'xml', 'widget_kury_note_info.xml'): _make_provider_info(120, 120, 2, 2, 'widget_kury_note', 'widget_note_desc', 1800000),
        os.path.join(res_dir, 'xml', 'widget_kury_clock_hero_info.xml'): _make_provider_info(250, 115, 4, 2, 'widget_kury_clock_hero', 'widget_clock_hero_desc', 1800000),
        os.path.join(res_dir, 'xml', 'widget_kury_music_info.xml'): _make_provider_info(250, 110, 4, 2, 'widget_kury_music', 'widget_music_desc', 0),
        os.path.join(res_dir, 'xml', 'widget_kury_tasks_list_info.xml'): _make_provider_info(250, 120, 4, 2, 'widget_kury_tasks_list', 'widget_tasks_list_desc', 1800000),
        # Layouts (15 widgets)
        os.path.join(res_dir, 'layout', 'widget_kury_mini_orb.xml'): WIDGET_MINI_ORB_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_mini_ring.xml'): WIDGET_MINI_RING_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_clock_pill.xml'): WIDGET_CLOCK_PILL_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_balance_pill.xml'): WIDGET_BALANCE_PILL_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_timer_pill.xml'): WIDGET_TIMER_PILL_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_orb.xml'): WIDGET_ORB_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_pulse.xml'): WIDGET_PULSE_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_ring.xml'): WIDGET_RING_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_quad.xml'): WIDGET_QUAD_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_calendar.xml'): WIDGET_CALENDAR_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_weather.xml'): WIDGET_WEATHER_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_note.xml'): WIDGET_NOTE_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_clock_hero.xml'): WIDGET_CLOCK_HERO_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_music.xml'): WIDGET_MUSIC_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_tasks_list.xml'): WIDGET_TASKS_LIST_LAYOUT_XML,
    }
    for path, content in files_map.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
    print(f'Recursos nativos generados: {len(files_map)} archivos XML (notificaciones + 15 widgets).')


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
            print('MainActivity.kt reemplazado por clases Java nativas.')

    # Eliminar widgets antiguos si existieran de un build anterior
    for obsolete in ('KuryQuickWidgetProvider.java', 'KurySummaryWidgetProvider.java'):
        p_obs = os.path.join(target_dir, obsolete)
        if os.path.isfile(p_obs):
            os.remove(p_obs)

    java_files = {
        'MainActivity.java': MAIN_ACTIVITY_JAVA_TEMPLATE
            .replace('__PACKAGE_NAME__', pkg_name)
            .replace('__PROVIDER_AUTHORITY_TEMPLATE__', provider_authority_tpl),
        'KuryKeepAliveService.java': KURY_KEEP_ALIVE_SERVICE_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryReminderReceiver.java': KURY_REMINDER_RECEIVER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryBootReceiver.java': KURY_BOOT_RECEIVER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryWidgetHelper.java': KURY_WIDGET_HELPER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryWidgetArt.java': KURY_WIDGET_ART_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryWeatherFetcher.java': KURY_WEATHER_FETCHER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryMediaListenerService.java': KURY_MEDIA_LISTENER_SERVICE_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryWidgetActionReceiver.java': KURY_WIDGET_ACTION_RECEIVER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryMiniOrbWidgetProvider.java': KURY_MINI_ORB_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryMiniRingWidgetProvider.java': KURY_MINI_RING_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryClockPillWidgetProvider.java': KURY_CLOCK_PILL_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryBalancePillWidgetProvider.java': KURY_BALANCE_PILL_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryTimerPillWidgetProvider.java': KURY_TIMER_PILL_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryOrbWidgetProvider.java': KURY_ORB_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryPulseWidgetProvider.java': KURY_PULSE_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryRingWidgetProvider.java': KURY_RING_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryQuadWidgetProvider.java': KURY_QUAD_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryCalendarWidgetProvider.java': KURY_CALENDAR_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryWeatherWidgetProvider.java': KURY_WEATHER_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryNoteWidgetProvider.java': KURY_NOTE_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryClockHeroWidgetProvider.java': KURY_CLOCK_HERO_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryMusicWidgetProvider.java': KURY_MUSIC_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryTasksListWidgetProvider.java': KURY_TASKS_LIST_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
    }
    for fname, code in java_files.items():
        with open(os.path.join(target_dir, fname), 'w', encoding='utf-8', newline='\n') as f:
            f.write(code)
    print(f'Clases nativas generadas en {pkg_name}: {len(java_files)} archivos Java (15 widgets).')


def _inject_bridge_script_tags(html_path):
    if not os.path.isfile(html_path):
        return []
    with open(html_path, 'r', encoding='utf-8') as f:
        html = f.read()

    added = []
    for script_name in BRIDGE_SCRIPTS:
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
        print('mobile/www/index.html ya incluye todos los puentes nativos.')

    if only_local:
        return

    public_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'assets', 'public')
    if os.path.isdir(public_dir):
        for script_name in BRIDGE_SCRIPTS:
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

    ver_name = (os.environ.get('MOBILE_VERSION') or '1.2.1').strip()
    run_num = int(os.environ.get('GITHUB_RUN_NUMBER') or '10')
    ver_code = 10000 + run_num
    patch_gradle_maven_mirrors()
    patch_build_gradle(ver_name, ver_code)
    authority_tpl = patch_manifest_permissions()
    patch_native_resources()
    patch_main_activity(authority_tpl)
    patch_web_bridges(only_local=False)
    patch_styles_and_colors()
    generate_icons()


if __name__ == '__main__':
    main()
