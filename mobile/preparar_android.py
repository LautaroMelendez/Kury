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

        <receiver
            android:name=".KuryReminderReceiver"
            android:exported="false" />

        <receiver
            android:name=".KuryBootReceiver"
            android:exported="false">
            <intent-filter>
                <action android:name="android.intent.action.BOOT_COMPLETED" />
                <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
            </intent-filter>
        </receiver>

        <receiver
            android:name=".KuryQuickWidgetProvider"
            android:exported="true"
            android:label="@string/widget_quick_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_quick_info" />
        </receiver>

        <receiver
            android:name=".KurySummaryWidgetProvider"
            android:exported="true"
            android:label="@string/widget_summary_label">
            <intent-filter>
                <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
            </intent-filter>
            <meta-data
                android:name="android.appwidget.provider"
                android:resource="@xml/widget_kury_summary_info" />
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
import android.os.Build;

import org.json.JSONObject;

public class KuryWidgetHelper {

    public static final String PREFS_NAME = "kury_widget_prefs";
    public static final String KEY_SNAPSHOT = "snapshot_json";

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

    public static PendingIntent actionPendingIntent(Context ctx, String action, int requestCode) {
        Intent i = new Intent(ctx, MainActivity.class);
        i.setAction("com.kury.app.WIDGET_ACTION_" + action);
        i.putExtra("kury_action", action);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            flags |= PendingIntent.FLAG_IMMUTABLE;
        }
        return PendingIntent.getActivity(ctx, requestCode, i, flags);
    }

    public static void updateAllWidgets(Context ctx) {
        if (ctx == null) return;
        try {
            AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
            int[] quickIds = mgr.getAppWidgetIds(new ComponentName(ctx, KuryQuickWidgetProvider.class));
            if (quickIds != null && quickIds.length > 0) {
                KuryQuickWidgetProvider.updateWidgets(ctx, mgr, quickIds);
            }
            int[] sumIds = mgr.getAppWidgetIds(new ComponentName(ctx, KurySummaryWidgetProvider.class));
            if (sumIds != null && sumIds.length > 0) {
                KurySummaryWidgetProvider.updateWidgets(ctx, mgr, sumIds);
            }
        } catch (Throwable ignored) {
        }
    }
}
"""

KURY_QUICK_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.widget.RemoteViews;

public class KuryQuickWidgetProvider extends AppWidgetProvider {

    @Override
    public void onUpdate(Context context, AppWidgetManager appWidgetManager, int[] appWidgetIds) {
        updateWidgets(context, appWidgetManager, appWidgetIds);
    }

    public static void updateWidgets(Context context, AppWidgetManager manager, int[] ids) {
        if (context == null || manager == null || ids == null) return;
        for (int widgetId : ids) {
            RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_kury_quick);
            views.setOnClickPendingIntent(R.id.wq_btn_chat, KuryWidgetHelper.actionPendingIntent(context, "open_chat", 7101));
            views.setOnClickPendingIntent(R.id.wq_btn_receipt, KuryWidgetHelper.actionPendingIntent(context, "open_receipt", 7102));
            views.setOnClickPendingIntent(R.id.wq_btn_mov, KuryWidgetHelper.actionPendingIntent(context, "open_new_mov", 7103));
            views.setOnClickPendingIntent(R.id.wq_btn_task, KuryWidgetHelper.actionPendingIntent(context, "open_new_task", 7104));
            manager.updateAppWidget(widgetId, views);
        }
    }
}
"""

KURY_SUMMARY_WIDGET_JAVA = r"""package __PACKAGE_NAME__;

import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.Context;
import android.graphics.Color;
import android.widget.RemoteViews;

import org.json.JSONObject;

public class KurySummaryWidgetProvider extends AppWidgetProvider {

    @Override
    public void onUpdate(Context context, AppWidgetManager appWidgetManager, int[] appWidgetIds) {
        updateWidgets(context, appWidgetManager, appWidgetIds);
    }

    public static void updateWidgets(Context context, AppWidgetManager manager, int[] ids) {
        if (context == null || manager == null || ids == null) return;
        JSONObject snap = KuryWidgetHelper.readSnapshot(context);

        String finBal = snap.optString("finBalance", "$ 0,00");
        boolean finNeg = snap.optBoolean("finNegative", false);
        String finSub = snap.optString("finSub", "Balance del mes");
        String tasksTxt = snap.optString("tasksText", "0 pendientes");
        String itinSub = snap.optString("itinSub", "Itinerario hoy");
        String nextItin = snap.optString("nextItin", "Abrí Kury para sincronizar");
        String jornadaTxt = snap.optString("jornadaText", "Sin jornada");
        boolean jornadaOn = snap.optBoolean("jornadaActive", false);
        String updatedAt = snap.optString("updatedAt", "");

        for (int widgetId : ids) {
            RemoteViews views = new RemoteViews(context.getPackageName(), R.layout.widget_kury_summary);

            views.setTextViewText(R.id.ws_fin_val, finBal);
            views.setTextColor(R.id.ws_fin_val, Color.parseColor(finNeg ? "#F87171" : "#34D399"));
            views.setTextViewText(R.id.ws_fin_sub, finSub);

            views.setTextViewText(R.id.ws_tasks_val, tasksTxt);
            views.setTextViewText(R.id.ws_itin_sub, itinSub);

            views.setTextViewText(R.id.ws_jornada_pill, jornadaTxt);
            views.setTextColor(R.id.ws_jornada_pill, Color.parseColor(jornadaOn ? "#6EE7B7" : "#9CA3AF"));

            views.setTextViewText(R.id.ws_next_txt, nextItin);
            views.setTextViewText(R.id.ws_updated_txt, updatedAt);

            views.setOnClickPendingIntent(R.id.ws_root, KuryWidgetHelper.actionPendingIntent(context, "open_dashboard", 7200));
            views.setOnClickPendingIntent(R.id.ws_jornada_pill, KuryWidgetHelper.actionPendingIntent(context, "open_entrada", 7201));
            views.setOnClickPendingIntent(R.id.ws_btn_chat, KuryWidgetHelper.actionPendingIntent(context, "open_chat", 7202));
            views.setOnClickPendingIntent(R.id.ws_btn_receipt, KuryWidgetHelper.actionPendingIntent(context, "open_receipt", 7203));
            views.setOnClickPendingIntent(R.id.ws_tile_fin, KuryWidgetHelper.actionPendingIntent(context, "open_finanzas", 7204));
            views.setOnClickPendingIntent(R.id.ws_tile_tasks, KuryWidgetHelper.actionPendingIntent(context, "open_tareas", 7205));
            views.setOnClickPendingIntent(R.id.ws_footer, KuryWidgetHelper.actionPendingIntent(context, "open_itinerario", 7206));

            manager.updateAppWidget(widgetId, views);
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

    // ── Bridge 5: Widgets + Acciones Nativas ───────────────────────────────
    public class KuryWidgetJsBridge {
        @JavascriptInterface
        public void updateWidgetData(final String snapshotJson) {
            KuryWidgetHelper.saveSnapshot(MainActivity.this, snapshotJson);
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
        return "1.1.0";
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
# RECURSOS XML PARA NOTIFICACIONES Y WIDGETS NATIVOS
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

DRAWABLE_WIDGET_BG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#EC0D0D12" />
    <stroke android:width="1dp" android:color="#26FFFFFF" />
    <corners android:radius="20dp" />
</shape>
"""

DRAWABLE_WIDGET_TILE_BG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#14FFFFFF" />
    <stroke android:width="1dp" android:color="#18FFFFFF" />
    <corners android:radius="14dp" />
</shape>
"""

DRAWABLE_WIDGET_BTN_BG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#18FFFFFF" />
    <stroke android:width="1dp" android:color="#22FFFFFF" />
    <corners android:radius="13dp" />
</shape>
"""

DRAWABLE_WIDGET_BTN_PRIMARY_BG = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#F4F4F6" />
    <corners android:radius="13dp" />
</shape>
"""

WIDGET_STRINGS_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="widget_quick_label">Kury · Acciones rápidas</string>
    <string name="widget_summary_label">Kury · Resumen del día</string>
    <string name="widget_quick_desc">Accesos directos al Agente IA, comprobantes, gastos y tareas</string>
    <string name="widget_summary_desc">Balance del mes, pendientes de tareas, itinerario y jornada</string>
</resources>
"""

WIDGET_QUICK_INFO_XML = """<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="250dp"
    android:minHeight="48dp"
    android:targetCellWidth="4"
    android:targetCellHeight="1"
    android:updatePeriodMillis="0"
    android:initialLayout="@layout/widget_kury_quick"
    android:resizeMode="horizontal"
    android:widgetCategory="home_screen"
    android:description="@string/widget_quick_desc" />
"""

WIDGET_SUMMARY_INFO_XML = """<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="250dp"
    android:minHeight="110dp"
    android:targetCellWidth="4"
    android:targetCellHeight="2"
    android:updatePeriodMillis="1800000"
    android:initialLayout="@layout/widget_kury_summary"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen"
    android:description="@string/widget_summary_desc" />
"""

WIDGET_QUICK_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg"
    android:gravity="center_vertical"
    android:orientation="horizontal"
    android:padding="8dp">

    <LinearLayout
        android:id="@+id/wq_btn_chat"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:layout_marginEnd="6dp"
        android:background="@drawable/widget_kury_btn_primary_bg"
        android:gravity="center"
        android:orientation="vertical"
        android:padding="6dp">
        <ImageView
            android:layout_width="18dp"
            android:layout_height="18dp"
            android:src="@drawable/ic_w_spark"
            android:contentDescription="Chat IA" />
        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginTop="2dp"
            android:text="Kury IA"
            android:textColor="#09090B"
            android:textSize="10.5sp"
            android:textStyle="bold"
            android:singleLine="true" />
    </LinearLayout>

    <LinearLayout
        android:id="@+id/wq_btn_receipt"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:layout_marginEnd="6dp"
        android:background="@drawable/widget_kury_btn_bg"
        android:gravity="center"
        android:orientation="vertical"
        android:padding="6dp">
        <ImageView
            android:layout_width="18dp"
            android:layout_height="18dp"
            android:src="@drawable/ic_w_receipt"
            android:contentDescription="Recibo" />
        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginTop="2dp"
            android:text="Recibo"
            android:textColor="#E4E4E7"
            android:textSize="10.5sp"
            android:singleLine="true" />
    </LinearLayout>

    <LinearLayout
        android:id="@+id/wq_btn_mov"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:layout_marginEnd="6dp"
        android:background="@drawable/widget_kury_btn_bg"
        android:gravity="center"
        android:orientation="vertical"
        android:padding="6dp">
        <ImageView
            android:layout_width="18dp"
            android:layout_height="18dp"
            android:src="@drawable/ic_w_money"
            android:contentDescription="Gasto" />
        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginTop="2dp"
            android:text="Gasto"
            android:textColor="#E4E4E7"
            android:textSize="10.5sp"
            android:singleLine="true" />
    </LinearLayout>

    <LinearLayout
        android:id="@+id/wq_btn_task"
        android:layout_width="0dp"
        android:layout_height="match_parent"
        android:layout_weight="1"
        android:background="@drawable/widget_kury_btn_bg"
        android:gravity="center"
        android:orientation="vertical"
        android:padding="6dp">
        <ImageView
            android:layout_width="18dp"
            android:layout_height="18dp"
            android:src="@drawable/ic_w_task"
            android:contentDescription="Tarea" />
        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginTop="2dp"
            android:text="Tarea"
            android:textColor="#E4E4E7"
            android:textSize="10.5sp"
            android:singleLine="true" />
    </LinearLayout>
</LinearLayout>
"""

WIDGET_SUMMARY_LAYOUT_XML = """<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/ws_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_kury_bg"
    android:orientation="vertical"
    android:padding="12dp">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:gravity="center_vertical"
        android:orientation="horizontal">

        <ImageView
            android:layout_width="20dp"
            android:layout_height="20dp"
            android:src="@mipmap/ic_launcher_round"
            android:contentDescription="Kury" />

        <TextView
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="6dp"
            android:text="Kury"
            android:textColor="#F3F3F6"
            android:textSize="13sp"
            android:textStyle="bold" />

        <TextView
            android:id="@+id/ws_jornada_pill"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:layout_marginStart="8dp"
            android:layout_marginEnd="6dp"
            android:text="Sin jornada"
            android:textColor="#9CA3AF"
            android:textSize="11sp"
            android:singleLine="true"
            android:ellipsize="end" />

        <LinearLayout
            android:id="@+id/ws_btn_receipt"
            android:layout_width="30dp"
            android:layout_height="28dp"
            android:layout_marginEnd="5dp"
            android:background="@drawable/widget_kury_btn_bg"
            android:gravity="center">
            <ImageView
                android:layout_width="15dp"
                android:layout_height="15dp"
                android:src="@drawable/ic_w_receipt"
                android:contentDescription="Recibo" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/ws_btn_chat"
            android:layout_width="34dp"
            android:layout_height="28dp"
            android:background="@drawable/widget_kury_btn_primary_bg"
            android:gravity="center">
            <ImageView
                android:layout_width="15dp"
                android:layout_height="15dp"
                android:src="@drawable/ic_w_spark"
                android:contentDescription="Chat IA" />
        </LinearLayout>
    </LinearLayout>

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:layout_marginTop="9dp"
        android:orientation="horizontal">

        <LinearLayout
            android:id="@+id/ws_tile_fin"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:layout_marginEnd="6dp"
            android:background="@drawable/widget_kury_tile_bg"
            android:gravity="center_vertical"
            android:orientation="vertical"
            android:padding="9dp">
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="Finanzas"
                android:textColor="#9A9AA6"
                android:textSize="10.5sp" />
            <TextView
                android:id="@+id/ws_fin_val"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="2dp"
                android:text="$ 0,00"
                android:textColor="#34D399"
                android:textSize="15.5sp"
                android:textStyle="bold"
                android:singleLine="true"
                android:ellipsize="end" />
            <TextView
                android:id="@+id/ws_fin_sub"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="Balance del mes"
                android:textColor="#71717A"
                android:textSize="10sp"
                android:singleLine="true"
                android:ellipsize="end" />
        </LinearLayout>

        <LinearLayout
            android:id="@+id/ws_tile_tasks"
            android:layout_width="0dp"
            android:layout_height="match_parent"
            android:layout_weight="1"
            android:background="@drawable/widget_kury_tile_bg"
            android:gravity="center_vertical"
            android:orientation="vertical"
            android:padding="9dp">
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="Pendientes"
                android:textColor="#9A9AA6"
                android:textSize="10.5sp" />
            <TextView
                android:id="@+id/ws_tasks_val"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="2dp"
                android:text="0 tareas"
                android:textColor="#F3F3F6"
                android:textSize="15.5sp"
                android:textStyle="bold"
                android:singleLine="true"
                android:ellipsize="end" />
            <TextView
                android:id="@+id/ws_itin_sub"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="Itinerario hoy"
                android:textColor="#71717A"
                android:textSize="10sp"
                android:singleLine="true"
                android:ellipsize="end" />
        </LinearLayout>
    </LinearLayout>

    <LinearLayout
        android:id="@+id/ws_footer"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:layout_marginTop="7dp"
        android:gravity="center_vertical"
        android:orientation="horizontal">
        <TextView
            android:id="@+id/ws_next_txt"
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="Abrí Kury para sincronizar"
            android:textColor="#C4C4CE"
            android:textSize="11sp"
            android:singleLine="true"
            android:ellipsize="end" />
        <TextView
            android:id="@+id/ws_updated_txt"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_marginStart="8dp"
            android:text=""
            android:textColor="#71717A"
            android:textSize="10sp" />
    </LinearLayout>
</LinearLayout>
"""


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
        os.path.join(res_dir, 'drawable', 'ic_kury_notify.xml'): DRAWABLE_IC_KURY_NOTIFY,
        os.path.join(res_dir, 'drawable', 'ic_w_spark.xml'): DRAWABLE_IC_W_SPARK,
        os.path.join(res_dir, 'drawable', 'ic_w_receipt.xml'): DRAWABLE_IC_W_RECEIPT,
        os.path.join(res_dir, 'drawable', 'ic_w_money.xml'): DRAWABLE_IC_W_MONEY,
        os.path.join(res_dir, 'drawable', 'ic_w_task.xml'): DRAWABLE_IC_W_TASK,
        os.path.join(res_dir, 'drawable', 'widget_kury_bg.xml'): DRAWABLE_WIDGET_BG,
        os.path.join(res_dir, 'drawable', 'widget_kury_tile_bg.xml'): DRAWABLE_WIDGET_TILE_BG,
        os.path.join(res_dir, 'drawable', 'widget_kury_btn_bg.xml'): DRAWABLE_WIDGET_BTN_BG,
        os.path.join(res_dir, 'drawable', 'widget_kury_btn_primary_bg.xml'): DRAWABLE_WIDGET_BTN_PRIMARY_BG,
        os.path.join(res_dir, 'values', 'kury_widgets.xml'): WIDGET_STRINGS_XML,
        os.path.join(res_dir, 'xml', 'widget_kury_quick_info.xml'): WIDGET_QUICK_INFO_XML,
        os.path.join(res_dir, 'xml', 'widget_kury_summary_info.xml'): WIDGET_SUMMARY_INFO_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_quick.xml'): WIDGET_QUICK_LAYOUT_XML,
        os.path.join(res_dir, 'layout', 'widget_kury_summary.xml'): WIDGET_SUMMARY_LAYOUT_XML,
    }
    for path, content in files_map.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
    print(f'Recursos nativos generados: {len(files_map)} archivos XML (widgets + notificaciones).')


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

    java_files = {
        'MainActivity.java': MAIN_ACTIVITY_JAVA_TEMPLATE
            .replace('__PACKAGE_NAME__', pkg_name)
            .replace('__PROVIDER_AUTHORITY_TEMPLATE__', provider_authority_tpl),
        'KuryKeepAliveService.java': KURY_KEEP_ALIVE_SERVICE_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryReminderReceiver.java': KURY_REMINDER_RECEIVER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryBootReceiver.java': KURY_BOOT_RECEIVER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryWidgetHelper.java': KURY_WIDGET_HELPER_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KuryQuickWidgetProvider.java': KURY_QUICK_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
        'KurySummaryWidgetProvider.java': KURY_SUMMARY_WIDGET_JAVA.replace('__PACKAGE_NAME__', pkg_name),
    }
    for fname, code in java_files.items():
        with open(os.path.join(target_dir, fname), 'w', encoding='utf-8', newline='\n') as f:
            f.write(code)
    print(f'Clases nativas generadas en {pkg_name}: {", ".join(java_files.keys())}.')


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

    ver_name = (os.environ.get('MOBILE_VERSION') or '1.1.0').strip()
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
