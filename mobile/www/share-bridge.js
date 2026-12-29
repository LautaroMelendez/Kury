/* ═══════════════════════════════════════════════════════════════════════════
   Kury Mobile v1.1 — Puente Nativo de "Compartir" (Android ACTION_SEND / MULTIPLE)
   Recibe capturas, comprobantes (imagen/PDF) o texto compartidos desde otras
   apps, respeta el bloqueo biométrico y los envía al Agente Kury con vista
   previa en el chat expandido y notificación al responder.
   ═══════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const FIN_CFG_KEY = 'kury_mobile_fin_cfg_v1';
  let processingChain = Promise.resolve();
  let bridgeReady = false;

  function isFinConfiguredLocal() {
    try {
      const raw = global.localStorage.getItem(FIN_CFG_KEY);
      if (!raw) return false;
      const c = JSON.parse(raw);
      const url = String((c && c.url) || '').trim();
      const token = String((c && c.token) || '').trim();
      return !!(url && url.toLowerCase().startsWith('https://') && token);
    } catch (_) {
      return false;
    }
  }

  function showShareNotice(msg) {
    if (global.App && typeof global.App.showToast === 'function') {
      global.App.showToast(msg);
      return;
    }
    const t = document.getElementById('m-toast');
    if (t) {
      t.textContent = msg;
      t.hidden = false;
      setTimeout(() => { t.hidden = true; }, 3200);
    }
  }

  function closeAnyOpenSheets() {
    const openSheets = document.querySelectorAll('.m-sheet-backdrop:not([hidden])');
    openSheets.forEach(el => {
      if (el.id && global.App && typeof global.App.closeSheet === 'function') {
        try { global.App.closeSheet(el.id); } catch (_) { el.hidden = true; }
      } else {
        el.hidden = true;
      }
    });
  }

  function base64ToFile(b64, fileName, mimeType) {
    const bin = atob(b64);
    const len = bin.length;
    const bytes = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
      bytes[i] = bin.charCodeAt(i);
    }
    const mime = mimeType || 'image/jpeg';
    const safeName = fileName || (mime === 'application/pdf' ? 'comprobante.pdf' : 'captura.jpg');
    try {
      return new File([bytes], safeName, { type: mime });
    } catch (_) {
      const blob = new Blob([bytes], { type: mime });
      blob.name = safeName;
      return blob;
    }
  }

  async function processOneSharedItem(item) {
    if (!item || typeof item !== 'object') return;

    closeAnyOpenSheets();
    if (global.App && typeof global.App.switchTab === 'function') {
      global.App.switchTab('dashboard');
    }

    if (item.kind === 'error') {
      showShareNotice(item.error || 'No se pudo leer el archivo compartido.');
      return;
    }

    if (item.kind === 'file' && item.base64) {
      if (!isFinConfiguredLocal()) {
        showShareNotice('Configurá primero Apps Script para enviar comprobantes');
        if (global.App && typeof global.App.openFinConfigSheet === 'function') {
          global.App.openFinConfigSheet();
          const fb = document.getElementById('sh-fc-feedback');
          if (fb) {
            fb.textContent = 'Pegá tu URL /exec y tu TOKEN para analizar comprobantes compartidos.';
          }
        }
        return;
      }

      const inp = document.getElementById('bot-input');
      if (inp) inp.value = '';

      const fileObj = base64ToFile(item.base64, item.name, item.mime);
      if (global.App && typeof global.App.botHandleSharedFile === 'function') {
        await global.App.botHandleSharedFile(fileObj);
      } else if (global.App && typeof global.App.botHandleFile === 'function') {
        await global.App.botHandleFile({ files: [fileObj] });
      }
      return;
    }

    if (item.kind === 'text') {
      const txt = String(item.text || '').trim();
      if (!txt) return;
      if (global.App && typeof global.App.botQuickPrompt === 'function') {
        await global.App.botQuickPrompt(txt);
      }
    }
  }

  function enqueueSharedPayload(rawOrObj) {
    if (!rawOrObj) return;
    let parsed = rawOrObj;
    if (typeof rawOrObj === 'string') {
      try {
        parsed = JSON.parse(rawOrObj);
      } catch (_) {
        return;
      }
    }
    const runTask = () => {
      processingChain = processingChain
        .then(() => processOneSharedItem(parsed))
        .catch(err => {
          console.error('Error procesando elemento compartido:', err);
          showShareNotice('No se pudo enviar el comprobante compartido.');
        });
    };

    if (global.KuryBioLock && typeof global.KuryBioLock.runWhenUnlocked === 'function') {
      global.KuryBioLock.runWhenUnlocked(runTask);
    } else {
      runTask();
    }
  }

  function pullPendingFromNative() {
    if (!bridgeReady) return;
    const nativeBridge = global.KuryShareNative;
    if (!nativeBridge || typeof nativeBridge.consumePendingShare !== 'function') return;
    while (true) {
      let raw = '';
      try {
        raw = nativeBridge.consumePendingShare();
      } catch (e) {
        console.error('Error leyendo KuryShareNative:', e);
        break;
      }
      if (!raw) break;
      enqueueSharedPayload(raw);
    }
  }

  global.__kuryReceiveShare = enqueueSharedPayload;
  global.__kuryCheckNativeShare = pullPendingFromNative;

  function tryActivateBridge(attempt) {
    const appOk = !!(global.App && typeof global.App.botHandleFile === 'function' && typeof global.App.switchTab === 'function');
    if (!appOk) {
      if (attempt < 40) {
        setTimeout(() => tryActivateBridge(attempt + 1), 100);
      }
      return;
    }
    bridgeReady = true;
    global.__kuryShareBridgeReady = true;
    pullPendingFromNative();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => setTimeout(() => tryActivateBridge(0), 120));
  } else {
    setTimeout(() => tryActivateBridge(0), 120);
  }

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') pullPendingFromNative();
  });
  global.addEventListener('focus', pullPendingFromNative);
})(window);
