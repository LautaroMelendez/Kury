/* ═══════════════════════════════════════════════════════════════════════════
   Kury Mobile v1.1 — Puente de Funciones Nativas (Biometría, Notificaciones, Widgets)
   Conecta la interfaz web con KuryBiometricNative, KuryNotifyNative,
   KuryWidgetNative y KuryActionNative inyectados en MainActivity.java.
   ═══════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const BIO_CFG_KEY = 'kury_mobile_bio_cfg_v1';
  const NOTIFY_CFG_KEY = 'kury_mobile_notify_cfg_v1';
  const NOTIFY_ASKED_KEY = 'kury_mobile_notify_asked_v1';

  const $ = id => document.getElementById(id);

  function toast(msg) {
    if (global.App && typeof global.App.showToast === 'function') {
      global.App.showToast(msg);
      return;
    }
    const el = $('m-toast');
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    setTimeout(() => { el.hidden = true; }, 2600);
  }

  // ── 1. DESBLOQUEO BIOMÉTRICO A TODA LA APP ─────────────────────────────
  let bioCfg = { enabled: false, graceSec: 0, secureScreen: false };
  let appLocked = false;
  let bioPromptOpen = false;
  let bioPendingCb = null;
  let backgroundedAt = 0;
  let suppressLockUntil = 0;
  const unlockQueue = [];

  function loadBioCfg() {
    try {
      const raw = global.localStorage.getItem(BIO_CFG_KEY);
      if (raw) {
        const p = JSON.parse(raw);
        bioCfg = {
          enabled: !!p.enabled,
          graceSec: [0, 60, 300].includes(Number(p.graceSec)) ? Number(p.graceSec) : 0,
          secureScreen: !!p.secureScreen,
        };
      }
    } catch (_) {}
  }

  function saveBioCfg() {
    try {
      global.localStorage.setItem(BIO_CFG_KEY, JSON.stringify(bioCfg));
    } catch (_) {}
  }

  function hasNativeBio() {
    try {
      return !!(global.KuryBiometricNative && typeof global.KuryBiometricNative.isAvailable === 'function' && global.KuryBiometricNative.isAvailable());
    } catch (_) {
      return false;
    }
  }

  function applySecureScreenFlag() {
    try {
      if (global.KuryBiometricNative && typeof global.KuryBiometricNative.setSecureScreen === 'function') {
        global.KuryBiometricNative.setSecureScreen(!!bioCfg.secureScreen);
      }
    } catch (_) {}
  }

  function showLockOverlay(autoPrompt) {
    appLocked = true;
    const el = $('bio-lock-screen');
    if (el) el.hidden = false;
    if ($('bio-lock-err')) $('bio-lock-err').textContent = '';
    if (autoPrompt) {
      setTimeout(() => promptUnlock(), 180);
    }
  }

  function hideLockOverlay() {
    appLocked = false;
    const el = $('bio-lock-screen');
    if (el) el.hidden = true;
    if ($('bio-lock-err')) $('bio-lock-err').textContent = '';
    flushUnlockQueue();
  }

  function flushUnlockQueue() {
    while (unlockQueue.length > 0) {
      const fn = unlockQueue.shift();
      try { fn(); } catch (e) { console.error(e); }
    }
  }

  function runWhenUnlocked(fn) {
    if (typeof fn !== 'function') return;
    if (!appLocked) {
      fn();
    } else {
      unlockQueue.push(fn);
    }
  }

  function suppressNextLockOnce(ms) {
    suppressLockUntil = Date.now() + (Number(ms) || 120000);
  }

  function requestNativeAuth(title, subtitle, cb) {
    if (!global.KuryBiometricNative || typeof global.KuryBiometricNative.authenticate !== 'function') {
      cb(false, 'Biometría disponible solo en la app de Android.');
      return;
    }
    if (bioPromptOpen) return;
    bioPromptOpen = true;
    bioPendingCb = cb;
    try {
      global.KuryBiometricNative.authenticate(title, subtitle);
    } catch (e) {
      bioPromptOpen = false;
      bioPendingCb = null;
      cb(false, String(e.message || e));
    }
  }

  function promptUnlock() {
    if (!appLocked) return;
    if (!global.KuryBiometricNative) {
      // Fallback para pruebas en navegador de escritorio
      hideLockOverlay();
      return;
    }
    if ($('bio-lock-err')) $('bio-lock-err').textContent = '';
    requestNativeAuth('Desbloquear Kury', 'Usá tu huella, rostro o PIN del teléfono', (ok, errMsg) => {
      if (ok) {
        hideLockOverlay();
      } else {
        if ($('bio-lock-err')) $('bio-lock-err').textContent = errMsg || 'Verificación cancelada. Tocá Desbloquear para reintentar.';
      }
    });
  }

  global.__kuryOnBiometricResult = function (ok, errMsg) {
    bioPromptOpen = false;
    const cb = bioPendingCb;
    bioPendingCb = null;
    if (typeof cb === 'function') {
      cb(!!ok, errMsg || '');
    } else if (ok && appLocked) {
      hideLockOverlay();
    }
  };

  function handleLifecycle(state) {
    if (state === 'background') {
      backgroundedAt = Date.now();
      return;
    }
    if (state === 'foreground') {
      if (bioCfg.enabled && !appLocked && backgroundedAt > 0) {
        const now = Date.now();
        if (now < suppressLockUntil) {
          suppressLockUntil = 0;
        } else {
          const elapsedSec = (now - backgroundedAt) / 1000;
          if (elapsedSec >= (bioCfg.graceSec || 0)) {
            showLockOverlay(true);
          }
        }
      }
      backgroundedAt = 0;
      consumeWidgetMutations();
      checkPendingNativeActions();
    }
  }

  global.__kuryAppLifecycle = handleLifecycle;

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') {
      if (!backgroundedAt) backgroundedAt = Date.now();
    } else if (document.visibilityState === 'visible') {
      // Si el puente nativo no disparó onResume (ej. pruebas web), aplicamos igual
      if (!global.KuryBiometricNative) handleLifecycle('foreground');
    }
  });

  // ── 2. NOTIFICACIONES IA + KEEP-ALIVE + RECORDATORIOS ──────────────────
  let notifyCfg = {
    aiEnabled: true,
    aiAlways: false,
    itinReminders: true,
    jornadaReminder: true,
  };
  let notifyPermCb = null;

  function loadNotifyCfg() {
    try {
      const raw = global.localStorage.getItem(NOTIFY_CFG_KEY);
      if (raw) {
        const p = JSON.parse(raw);
        notifyCfg = {
          aiEnabled: p.aiEnabled !== false,
          aiAlways: !!p.aiAlways,
          itinReminders: p.itinReminders !== false,
          jornadaReminder: p.jornadaReminder !== false,
        };
      }
    } catch (_) {}
  }

  function saveNotifyCfg() {
    try {
      global.localStorage.setItem(NOTIFY_CFG_KEY, JSON.stringify(notifyCfg));
    } catch (_) {}
  }

  function hasNotifyPermission() {
    try {
      if (global.KuryNotifyNative && typeof global.KuryNotifyNative.hasPermission === 'function') {
        return !!global.KuryNotifyNative.hasPermission();
      }
    } catch (_) {}
    return true;
  }

  function requestNotifyPermission(cb) {
    if (!global.KuryNotifyNative || typeof global.KuryNotifyNative.requestPermission !== 'function') {
      if (typeof cb === 'function') cb(false);
      return;
    }
    notifyPermCb = cb || null;
    try {
      global.localStorage.setItem(NOTIFY_ASKED_KEY, '1');
      global.KuryNotifyNative.requestPermission();
    } catch (_) {
      notifyPermCb = null;
      if (typeof cb === 'function') cb(false);
    }
  }

  global.__kuryOnNotifyPermResult = function (granted) {
    const cb = notifyPermCb;
    notifyPermCb = null;
    if (typeof cb === 'function') cb(!!granted);
    renderCuentaCards();
  };

  function maybeAskNotifyPermOnce() {
    if (!notifyCfg.aiEnabled) return;
    if (!global.KuryNotifyNative) return;
    if (hasNotifyPermission()) return;
    try {
      if (global.localStorage.getItem(NOTIFY_ASKED_KEY) === '1') return;
    } catch (_) {}
    requestNotifyPermission();
  }

  function beginAi(label) {
    if (!notifyCfg.aiEnabled) return;
    maybeAskNotifyPermOnce();
    try {
      if (global.KuryNotifyNative && typeof global.KuryNotifyNative.beginAiProcessing === 'function') {
        global.KuryNotifyNative.beginAiProcessing(label || 'Kury IA procesando...');
      }
    } catch (_) {}
  }

  function endAi() {
    try {
      if (global.KuryNotifyNative && typeof global.KuryNotifyNative.endAiProcessing === 'function') {
        global.KuryNotifyNative.endAiProcessing();
      }
    } catch (_) {}
  }

  function notifyAiResult(title, body, deepAction, isReceiptOrTask) {
    if (!notifyCfg.aiEnabled) {
      endAi();
      return;
    }
    const forceFg = !!notifyCfg.aiAlways;
    try {
      if (global.KuryNotifyNative && typeof global.KuryNotifyNative.notifyAiResult === 'function') {
        global.KuryNotifyNative.notifyAiResult(
          title || 'Kury IA respondió',
          body || 'Tocá para ver la respuesta.',
          deepAction || 'open_chat',
          forceFg
        );
      }
    } catch (_) {}
  }

  function dateKeyLocal(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function syncReminders(itinerario, getActivitiesFn, enEstado, enStartMs) {
    if (!global.KuryNotifyNative || typeof global.KuryNotifyNative.cancelAllReminders !== 'function') return;
    try {
      global.KuryNotifyNative.cancelAllReminders();
    } catch (_) {
      return;
    }
    if (!hasNotifyPermission()) return;

    const nowMs = Date.now();
    let remId = 51000;

    // 1) Recordatorios de actividades del Itinerario con horario (10 min antes, hoy y mañana)
    if (notifyCfg.itinReminders && itinerario && typeof getActivitiesFn === 'function') {
      for (let offset = 0; offset <= 1; offset++) {
        const d = new Date();
        d.setHours(0, 0, 0, 0);
        d.setDate(d.getDate() + offset);
        const key = dateKeyLocal(d);
        const hechos = new Set((itinerario.checks && itinerario.checks[key]) || []);
        const acts = getActivitiesFn(key) || [];
        acts.forEach(a => {
          if (!a || !a.hora || hechos.has(a.id)) return;
          const parts = String(a.hora).split(':').map(Number);
          if (parts.length < 2 || isNaN(parts[0]) || isNaN(parts[1])) return;
          const actDate = new Date(d.getFullYear(), d.getMonth(), d.getDate(), parts[0], parts[1], 0);
          const triggerMs = actDate.getTime() - 10 * 60 * 1000;
          if (triggerMs > nowMs + 15000) {
            try {
              global.KuryNotifyNative.scheduleReminder(
                remId++,
                triggerMs,
                `En 10 min · ${a.texto}`,
                `Programado para las ${a.hora}${a.fin ? ' – ' + a.fin : ''}`,
                'open_itinerario'
              );
            } catch (_) {}
          }
        });
      }
    }

    // 2) Recordatorio de Jornada activa (a las 2 horas si quedó corriendo)
    if (notifyCfg.jornadaReminder && enEstado === 'corriendo' && enStartMs) {
      const twoHoursMs = Number(enStartMs) + 2 * 60 * 60 * 1000;
      const triggerMs = twoHoursMs > nowMs + 60000 ? twoHoursMs : (nowMs + 2 * 60 * 60 * 1000);
      try {
        global.KuryNotifyNative.scheduleReminder(
          59001,
          triggerMs,
          'Jornada de trabajo activa',
          'Tu cronómetro sigue corriendo en Kury. Tocá para pausar o finalizar.',
          'open_entrada'
        );
      } catch (_) {}
    }
  }

  // ── 3. WIDGETS Y ACCIONES PROFUNDAS (WIDGET / NOTIFICACIÓN -> APP) ─────
  function pushSnapshot(snapshotObj) {
    if (!snapshotObj || !global.KuryWidgetNative || typeof global.KuryWidgetNative.updateWidgetData !== 'function') return;
    try {
      global.KuryWidgetNative.updateWidgetData(JSON.stringify(snapshotObj));
    } catch (_) {}
  }

  function executeNativeAction(action) {
    if (!action || !global.App) return;
    const App = global.App;
    const act = String(action).trim();

    if (act === 'open_chat') {
      App.switchTab('dashboard');
      if (typeof App.enterBotExpanded === 'function') App.enterBotExpanded(true);
      return;
    }
    if (act === 'open_receipt') {
      App.switchTab('dashboard');
      if (typeof App.enterBotExpanded === 'function') App.enterBotExpanded(false);
      setTimeout(() => { if (typeof App.botPickFile === 'function') App.botPickFile(); }, 180);
      return;
    }
    if (act === 'open_voice') {
      App.switchTab('dashboard');
      if (typeof App.enterBotExpanded === 'function') App.enterBotExpanded(false);
      setTimeout(() => { if (typeof App.botToggleMic === 'function') App.botToggleMic(); }, 260);
      return;
    }
    if (act === 'open_new_mov') {
      App.switchTab('finanzas');
      setTimeout(() => { if (typeof App.openFinMovSheet === 'function') App.openFinMovSheet(null); }, 150);
      return;
    }
    if (act === 'open_new_task') {
      App.openSub('tareas');
      setTimeout(() => { if (typeof App.openTaskSheet === 'function') App.openTaskSheet(null); }, 150);
      return;
    }
    if (act === 'open_finanzas') {
      App.switchTab('finanzas');
      return;
    }
    if (act === 'open_itinerario') {
      App.switchTab('itinerario');
      return;
    }
    if (act === 'open_tareas') {
      App.openSub('tareas');
      return;
    }
    if (act === 'open_entrada') {
      App.openSub('entrada');
      return;
    }
    if (act === 'open_pinned_note') {
      if (typeof App.openPinnedNote === 'function') App.openPinnedNote();
      else App.switchTab('notas');
      return;
    }
    if (act === 'open_cuenta') {
      App.openSub('cuenta');
      return;
    }
    if (act === 'open_dashboard') {
      App.switchTab('dashboard');
    }
  }

  function consumeWidgetMutations() {
    if (!global.KuryWidgetNative || typeof global.KuryWidgetNative.consumePendingWidgetMutations !== 'function') return;
    try {
      const raw = global.KuryWidgetNative.consumePendingWidgetMutations();
      if (!raw || raw === '[]') return;
      const list = JSON.parse(raw);
      if (Array.isArray(list) && list.length && global.App && typeof global.App.applyNativeWidgetMutations === 'function') {
        global.App.applyNativeWidgetMutations(list);
      }
    } catch (_) {}
  }

  function checkPendingNativeActions() {
    if (!global.KuryActionNative || typeof global.KuryActionNative.consumePendingAction !== 'function') return;
    while (true) {
      let act = '';
      try { act = global.KuryActionNative.consumePendingAction(); } catch (_) { break; }
      if (!act) break;
      runWhenUnlocked(() => executeNativeAction(act));
    }
  }

  global.__kuryCheckNativeActions = checkPendingNativeActions;

  // ── 4. TARJETAS DE CONFIGURACIÓN EN CUENTA ─────────────────────────────
  function renderCuentaCards() {
    const mount = $('cfg-native-cards');
    if (!mount) return;

    const bioAvail = hasNativeBio();
    const isAndroid = !!global.KuryBiometricNative;
    const permOk = hasNotifyPermission();

    mount.innerHTML = [
      // Card A: Seguridad y desbloqueo biométrico
      '<div class="m-card" id="cfg-bio-card">',
      '  <div>',
      '    <div class="m-card-title">Seguridad y biometría</div>',
      '    <div class="m-card-sub">Protegé toda la app con huella, rostro o PIN del celular</div>',
      '  </div>',
      '  <div class="m-switch-row">',
      '    <div class="m-switch-txt"><b>Desbloqueo biométrico</b><span>' + (isAndroid ? (bioAvail ? 'Pide verificación al abrir o volver a Kury' : 'Configurá huella o PIN en Ajustes de Android') : 'Disponible en la app Android') + '</span></div>',
      '    <label class="m-switch"><input type="checkbox" id="cfg-bio-toggle" ' + (bioCfg.enabled ? 'checked' : '') + '><span class="m-switch-track"></span></label>',
      '  </div>',
      '  <div class="m-field" id="cfg-bio-grace-wrap"' + (bioCfg.enabled ? '' : ' hidden') + '>',
      '    <label for="cfg-bio-grace">Volver a bloquear tras salir de la app</label>',
      '    <select class="m-select" id="cfg-bio-grace">',
      '      <option value="0"' + (bioCfg.graceSec === 0 ? ' selected' : '') + '>Inmediatamente</option>',
      '      <option value="60"' + (bioCfg.graceSec === 60 ? ' selected' : '') + '>Después de 1 minuto</option>',
      '      <option value="300"' + (bioCfg.graceSec === 300 ? ' selected' : '') + '>Después de 5 minutos</option>',
      '    </select>',
      '  </div>',
      '  <div class="m-switch-row">',
      '    <div class="m-switch-txt"><b>Ocultar en Apps recientes</b><span>Bloquea capturas y la vista previa al cambiar de app</span></div>',
      '    <label class="m-switch"><input type="checkbox" id="cfg-bio-secure" ' + (bioCfg.secureScreen ? 'checked' : '') + '><span class="m-switch-track"></span></label>',
      '  </div>',
      '</div>',

      // Card B: Notificaciones
      '<div class="m-card" id="cfg-notify-card">',
      '  <div class="m-row-between">',
      '    <div>',
      '      <div class="m-card-title">Notificaciones</div>',
      '      <div class="m-card-sub">Respuestas de la IA, comprobantes y recordatorios</div>',
      '    </div>',
      (!permOk && global.KuryNotifyNative) ? '<button type="button" class="m-btn m-btn-primary m-btn-sm" id="cfg-notify-perm-btn">Permitir</button>' : '',
      '  </div>',
      '  <div class="m-switch-row">',
      '    <div class="m-switch-txt"><b>Avisar cuando responde la IA</b><span>Notifica al terminar un comprobante, audio o acción si cambiaste de app</span></div>',
      '    <label class="m-switch"><input type="checkbox" id="cfg-nt-ai" ' + (notifyCfg.aiEnabled ? 'checked' : '') + '><span class="m-switch-track"></span></label>',
      '  </div>',
      '  <div class="m-switch-row">',
      '    <div class="m-switch-txt"><b>Notificar incluso con la app abierta</b><span>Muestra el aviso superior aunque estés mirando Kury</span></div>',
      '    <label class="m-switch"><input type="checkbox" id="cfg-nt-always" ' + (notifyCfg.aiAlways ? 'checked' : '') + '><span class="m-switch-track"></span></label>',
      '  </div>',
      '  <div class="m-switch-row">',
      '    <div class="m-switch-txt"><b>Recordatorios del Itinerario</b><span>Avisa 10 minutos antes de actividades con horario</span></div>',
      '    <label class="m-switch"><input type="checkbox" id="cfg-nt-itin" ' + (notifyCfg.itinReminders ? 'checked' : '') + '><span class="m-switch-track"></span></label>',
      '  </div>',
      '  <div class="m-switch-row">',
      '    <div class="m-switch-txt"><b>Aviso de Jornada abierta</b><span>Recordatorio a las 2 h si el cronómetro sigue corriendo</span></div>',
      '    <label class="m-switch"><input type="checkbox" id="cfg-nt-jornada" ' + (notifyCfg.jornadaReminder ? 'checked' : '') + '><span class="m-switch-track"></span></label>',
      '  </div>',
      '  <div class="m-row" style="justify-content:flex-end;margin-top:2px">',
      '    <button type="button" class="m-btn m-btn-sm" id="cfg-nt-test-btn">Probar aviso</button>',
      '  </div>',
      '</div>',

      // Card C: Widgets (Clima y Música)
      '<div class="m-card" id="cfg-widgets-card">',
      '  <div>',
      '    <div class="m-card-title">Widgets (Clima y Música)</div>',
      '    <div class="m-card-sub">Configurá tu ciudad para el clima y el acceso a Spotify / YouTube Music</div>',
      '  </div>',
      '  <div class="m-field">',
      '    <label for="cfg-weather-city">Ciudad para widgets de Clima y Reloj</label>',
      '    <div class="m-row">',
      '      <input type="text" class="m-input" id="cfg-weather-city" placeholder="ej: Colón, Entre Ríos">',
      '      <button type="button" class="m-btn m-btn-primary m-btn-sm" id="cfg-weather-save-btn">Guardar</button>',
      '    </div>',
      '  </div>',
      '  <div class="m-feedback" id="cfg-weather-fb"></div>',
      '  <div class="m-row-between" style="padding-top:6px;border-top:1px solid var(--line)">',
      '    <div class="m-switch-txt"><b>Control de Música (4×2)</b><span id="cfg-music-status">Verificando permiso...</span></div>',
      '    <button type="button" class="m-btn m-btn-sm" id="cfg-music-perm-btn">Configurar</button>',
      '  </div>',
      '</div>',
    ].join('\n');

    const bioToggle = $('cfg-bio-toggle');
    if (bioToggle) {
      bioToggle.onchange = function () {
        const wantOn = bioToggle.checked;
        if (!wantOn) {
          bioCfg.enabled = false;
          saveBioCfg();
          renderCuentaCards();
          toast('Desbloqueo biométrico desactivado');
          return;
        }
        if (!global.KuryBiometricNative) {
          bioToggle.checked = false;
          toast('Disponible solo dentro del APK de Android');
          return;
        }
        if (!hasNativeBio()) {
          bioToggle.checked = false;
          toast('Configurá primero huella, rostro o PIN en Android');
          return;
        }
        requestNativeAuth('Activar bloqueo biométrico', 'Confirmá tu identidad para proteger Kury', (ok, errMsg) => {
          if (ok) {
            bioCfg.enabled = true;
            saveBioCfg();
            toast('Bloqueo biométrico activado');
          } else {
            toast(errMsg || 'No se activó el bloqueo');
          }
          renderCuentaCards();
        });
      };
    }

    const graceSel = $('cfg-bio-grace');
    if (graceSel) {
      graceSel.onchange = function () {
        bioCfg.graceSec = Number(graceSel.value) || 0;
        saveBioCfg();
        toast('Tiempo de bloqueo actualizado');
      };
    }

    const secToggle = $('cfg-bio-secure');
    if (secToggle) {
      secToggle.onchange = function () {
        bioCfg.secureScreen = !!secToggle.checked;
        saveBioCfg();
        applySecureScreenFlag();
        toast(bioCfg.secureScreen ? 'Pantalla oculta en Apps recientes' : 'Vista previa normal restaurada');
      };
    }

    const permBtn = $('cfg-notify-perm-btn');
    if (permBtn) {
      permBtn.onclick = () => requestNotifyPermission(ok => toast(ok ? 'Notificaciones permitidas' : 'Permiso denegado en Android'));
    }

    const bindNt = (id, key) => {
      const el = $(id);
      if (!el) return;
      el.onchange = () => {
        notifyCfg[key] = !!el.checked;
        saveNotifyCfg();
        if (el.checked && !hasNotifyPermission()) requestNotifyPermission();
        if (global.App && typeof global.App.syncWidgetsAndReminders === 'function') {
          global.App.syncWidgetsAndReminders();
        }
      };
    };
    bindNt('cfg-nt-ai', 'aiEnabled');
    bindNt('cfg-nt-always', 'aiAlways');
    bindNt('cfg-nt-itin', 'itinReminders');
    bindNt('cfg-nt-jornada', 'jornadaReminder');

    const testBtn = $('cfg-nt-test-btn');
    if (testBtn) {
      testBtn.onclick = () => {
        if (!global.KuryNotifyNative) {
          toast('Las notificaciones nativas funcionan en Android');
          return;
        }
        const fire = () => {
          global.KuryNotifyNative.notifyAiResult(
            'Kury IA · Prueba',
            'Así te vamos a avisar cuando termine un comprobante o consulta.',
            'open_chat',
            true
          );
          toast('Notificación enviada');
        };
        if (!hasNotifyPermission()) {
          requestNotifyPermission(ok => { if (ok) fire(); else toast('Habilitá el permiso de notificaciones'); });
        } else {
          fire();
        }
      };
    }

    // Clima: leer ciudad actual
    const wInp = $('cfg-weather-city');
    const wFb = $('cfg-weather-fb');
    const wBtn = $('cfg-weather-save-btn');
    try {
      const savedW = global.localStorage.getItem('kury_mobile_weather_city_v1') || '';
      if (wInp && savedW) wInp.value = savedW;
    } catch (_) {}

    if (wBtn && wInp) {
      wBtn.onclick = async () => {
        const q = wInp.value.trim();
        if (!q) { toast('Escribí una ciudad'); return; }
        wBtn.disabled = true;
        wBtn.textContent = 'Buscando...';
        if (wFb) { wFb.className = 'm-feedback'; wFb.textContent = 'Buscando coordenadas en Open-Meteo...'; }
        try {
          const r = await fetch('https://geocoding-api.open-meteo.com/v1/search?name=' + encodeURIComponent(q) + '&count=1&language=es&format=json');
          const d = await r.json();
          const hit = d && Array.isArray(d.results) && d.results[0];
          if (!hit) throw new Error('No encontré esa ciudad. Probá con nombre y provincia/país.');
          const label = hit.name + (hit.admin1 ? ', ' + hit.admin1 : '');
          global.localStorage.setItem('kury_mobile_weather_city_v1', label);
          wInp.value = label;
          if (global.KuryWidgetNative && typeof global.KuryWidgetNative.setWeatherConfig === 'function') {
            global.KuryWidgetNative.setWeatherConfig(label, Number(hit.latitude), Number(hit.longitude));
          }
          if (wFb) { wFb.className = 'm-feedback ok'; wFb.textContent = 'Clima configurado para ' + label + '.'; }
          toast('Clima actualizado');
        } catch (err) {
          if (wFb) { wFb.className = 'm-feedback err'; wFb.textContent = String(err.message || err); }
        } finally {
          wBtn.disabled = false;
          wBtn.textContent = 'Guardar';
        }
      };
    }

    // Música: estado de acceso a notificaciones
    const mStat = $('cfg-music-status');
    const mBtn = $('cfg-music-perm-btn');
    let mediaOk = false;
    try {
      if (global.KuryWidgetNative && typeof global.KuryWidgetNative.isMediaAccessEnabled === 'function') {
        mediaOk = !!global.KuryWidgetNative.isMediaAccessEnabled();
      }
    } catch (_) {}
    if (mStat) {
      mStat.textContent = !global.KuryWidgetNative
        ? 'Disponible en la app Android'
        : (mediaOk ? 'Activo · lee Spotify, YouTube Music y más' : 'Activá Kury en Acceso a notificaciones (Android 13+: Permitir config. restringida)');
    }
    if (mBtn) {
      mBtn.textContent = mediaOk ? 'Ajustes' : 'Activar';
      mBtn.className = mediaOk ? 'm-btn m-btn-sm' : 'm-btn m-btn-primary m-btn-sm';
      mBtn.onclick = () => {
        if (global.KuryWidgetNative && typeof global.KuryWidgetNative.openMediaAccessSettings === 'function') {
          suppressNextLockOnce();
          global.KuryWidgetNative.openMediaAccessSettings();
        } else {
          toast('Disponible solo en Android');
        }
      };
    }
  }

  // ── EXPORTS & BOOT ─────────────────────────────────────────────────────
  global.KuryBioLock = {
    isLocked: () => appLocked,
    isEnabled: () => !!bioCfg.enabled,
    promptUnlock,
    runWhenUnlocked,
    suppressNextLockOnce,
  };

  global.KuryNotify = {
    beginAi,
    endAi,
    notifyAiResult,
    syncReminders,
    requestPermission: requestNotifyPermission,
    hasPermission: hasNotifyPermission,
  };

  global.KuryWidgets = {
    pushSnapshot,
    executeNativeAction,
  };

  global.KuryNativeUI = {
    renderCuentaCards,
  };

  function boot() {
    loadBioCfg();
    loadNotifyCfg();
    applySecureScreenFlag();
    renderCuentaCards();

    if (bioCfg.enabled) {
      showLockOverlay(true);
    } else {
      hideLockOverlay();
    }

    global.__kuryNativeFeaturesReady = true;
    setTimeout(() => {
      consumeWidgetMutations();
      checkPendingNativeActions();
    }, 220);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})(window);
