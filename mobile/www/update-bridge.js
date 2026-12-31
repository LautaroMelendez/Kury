/* ═══════════════════════════════════════════════════════════════════════════
   Kury Mobile — Sistema de Actualizaciones Automáticas (GitHub Releases)
   Detecta nuevas versiones `mobile-v*`, descarga el APK con progreso en vivo
   en caché privada y abre el instalador nativo de Android con un toque.
   ═══════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const GITHUB_REPO = 'LautaroMelendez/Kury';
  const RELEASES_API = 'https://api.github.com/repos/' + GITHUB_REPO + '/releases?per_page=20';
  const CACHE_KEY = 'kury_mobile_upd_cache_v1';
  const DISMISS_KEY = 'kury_mobile_upd_dismiss_v1';
  const AUTO_CHECK_TTL_MS = 30 * 60 * 1000;      // 30 min entre chequeos automáticos
  const DISMISS_TTL_MS = 12 * 60 * 60 * 1000;    // 12 h si toca "Más tarde"
  const SHEET_ID = 'sheet-kury-update';

  let currentUpdate = null;
  let downloadActive = false;
  let apkReadyToInstall = false;
  let checkingNow = false;

  function $(id) {
    return document.getElementById(id);
  }

  function showNotice(msg) {
    if (global.App && typeof global.App.showToast === 'function') {
      global.App.showToast(msg);
      return;
    }
    const t = $('m-toast');
    if (t) {
      t.textContent = msg;
      t.hidden = false;
      setTimeout(() => { t.hidden = true; }, 3200);
    }
  }

  function getInstalledVersion() {
    try {
      if (global.KuryUpdateNative && typeof global.KuryUpdateNative.getAppVersion === 'function') {
        const v = String(global.KuryUpdateNative.getAppVersion() || '').trim();
        if (v) return v.replace(/^v/i, '');
      }
    } catch (_) {}
    if (global.__kuryNativeVersion) {
      return String(global.__kuryNativeVersion).replace(/^v/i, '').trim();
    }
    return '1.2.1';
  }

  function parseSemver(verStr) {
    const clean = String(verStr || '')
      .trim()
      .replace(/^mobile[-_]?v?/i, '')
      .replace(/^v/i, '')
      .split(/[-+]/)[0];
    if (!/^\d+(\.\d+)*$/.test(clean)) return null;
    const parts = clean.split('.').map(n => parseInt(n, 10) || 0);
    while (parts.length < 3) parts.push(0);
    return parts;
  }

  function compareSemver(a, b) {
    const pa = parseSemver(a);
    const pb = parseSemver(b);
    if (!pa || !pb) return 0;
    const len = Math.max(pa.length, pb.length);
    for (let i = 0; i < len; i++) {
      const va = pa[i] || 0;
      const vb = pb[i] || 0;
      if (va > vb) return 1;
      if (va < vb) return -1;
    }
    return 0;
  }

  function formatMB(bytes) {
    const n = Number(bytes) || 0;
    if (n <= 0) return '';
    return (n / (1024 * 1024)).toFixed(1) + ' MB';
  }

  function injectStylesAndUI() {
    if (!$('kury-upd-styles')) {
      const st = document.createElement('style');
      st.id = 'kury-upd-styles';
      st.textContent = [
        '.kupd-body{display:flex;flex-direction:column;gap:12px;padding:4px 0 6px}',
        '.kupd-badge-row{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}',
        '.kupd-ver-pill{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;background:rgba(99,102,241,0.16);border:1px solid rgba(99,102,241,0.35);color:#c7d2fe;font-size:12.5px;font-weight:600}',
        '.kupd-size{font-size:12px;color:rgba(255,255,255,0.55)}',
        '.kupd-notes{max-height:150px;overflow-y:auto;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);font-size:13px;line-height:1.45;color:rgba(255,255,255,0.82);white-space:pre-wrap}',
        '.kupd-prog-box{display:flex;flex-direction:column;gap:6px;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid rgba(255,255,255,0.08)}',
        '.kupd-prog-box[hidden]{display:none!important}',
        '.kupd-prog-track{width:100%;height:7px;border-radius:999px;background:rgba(255,255,255,0.1);overflow:hidden}',
        '.kupd-prog-fill{height:100%;width:0%;border-radius:999px;background:linear-gradient(90deg,#6366f1,#8b5cf6);transition:width 0.18s ease}',
        '.kupd-prog-meta{display:flex;justify-content:space-between;font-size:12px;color:rgba(255,255,255,0.7)}',
        '.kupd-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:4px}',
        '.kupd-card-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#818cf8;margin-right:6px;vertical-align:middle}'
      ].join('\n');
      document.head.appendChild(st);
    }

    if (!$(SHEET_ID)) {
      const wrap = document.createElement('div');
      wrap.className = 'm-sheet-backdrop';
      wrap.id = SHEET_ID;
      wrap.hidden = true;
      wrap.onclick = function (ev) {
        if (ev.target === wrap && !downloadActive) closeUpdateSheet(true);
      };
      wrap.innerHTML = [
        '<div class="m-sheet">',
        '  <div class="m-sheet-handle"></div>',
        '  <div class="m-sheet-hdr">',
        '    <span class="m-sheet-title" id="kupd-title">Nueva versión disponible</span>',
        '    <button type="button" class="m-icon-btn sm" id="kupd-x-btn" aria-label="Cerrar">✕</button>',
        '  </div>',
        '  <div class="kupd-body">',
        '    <div class="kupd-badge-row">',
        '      <span class="kupd-ver-pill" id="kupd-ver-pill">v1.2.1 → v1.2.2</span>',
        '      <span class="kupd-size" id="kupd-size"></span>',
        '    </div>',
        '    <div class="kupd-notes" id="kupd-notes">Mejoras de rendimiento y nuevas funciones en Kury Mobile.</div>',
        '    <div class="kupd-prog-box" id="kupd-prog-box" hidden>',
        '      <div class="kupd-prog-track"><div class="kupd-prog-fill" id="kupd-prog-fill"></div></div>',
        '      <div class="kupd-prog-meta"><span id="kupd-prog-txt">Preparando descarga...</span><span id="kupd-prog-pct">0%</span></div>',
        '    </div>',
        '    <div class="m-feedback" id="kupd-feedback"></div>',
        '    <div class="kupd-actions">',
        '      <button type="button" class="m-btn m-btn-sm" id="kupd-btn-secondary">Más tarde</button>',
        '      <button type="button" class="m-btn m-btn-primary m-btn-sm" id="kupd-btn-primary">Actualizar ahora</button>',
        '    </div>',
        '  </div>',
        '</div>'
      ].join('\n');
      document.body.appendChild(wrap);

      $('kupd-x-btn').onclick = function () {
        if (downloadActive) return;
        closeUpdateSheet(true);
      };
      $('kupd-btn-secondary').onclick = function () {
        if (downloadActive) {
          cancelActiveDownload();
        } else {
          closeUpdateSheet(true);
        }
      };
      $('kupd-btn-primary').onclick = function () {
        onPrimaryActionClick();
      };
    }

    injectSettingsCard();
  }

  function injectSettingsCard() {
    if ($('cfg-kury-update-card')) {
      refreshSettingsCardUI();
      return;
    }
    const anchorCard = ($('cfg-sync-feedback') && $('cfg-sync-feedback').closest('.m-card'))
      || ($('cfg-nombre-inp') && $('cfg-nombre-inp').closest('.m-card'));
    const container = anchorCard ? anchorCard.parentElement : null;
    if (!container) return;

    const card = document.createElement('div');
    card.className = 'm-card';
    card.id = 'cfg-kury-update-card';
    card.innerHTML = [
      '<div class="m-card-head">',
      '  <div>',
      '    <div class="m-card-title">Actualizaciones de la app</div>',
      '    <div class="m-card-sub" id="cfg-upd-sub">Versión instalada: v' + getInstalledVersion() + '</div>',
      '  </div>',
      '  <button type="button" class="m-btn m-btn-sm" id="cfg-upd-btn">Buscar</button>',
      '</div>',
      '<div class="m-feedback" id="cfg-upd-feedback"></div>'
    ].join('\n');
    container.appendChild(card);

    $('cfg-upd-btn').onclick = function () {
      if (currentUpdate && compareSemver(currentUpdate.version, getInstalledVersion()) > 0) {
        openUpdateSheet(currentUpdate);
      } else {
        checkForUpdates(true);
      }
    };
    refreshSettingsCardUI();
  }

  function refreshSettingsCardUI() {
    const ver = getInstalledVersion();
    const sub = $('cfg-upd-sub');
    const btn = $('cfg-upd-btn');
    const fb = $('cfg-upd-feedback');
    if (!sub || !btn) return;

    if (currentUpdate && compareSemver(currentUpdate.version, ver) > 0) {
      sub.innerHTML = '<span class="kupd-card-dot"></span>Nueva versión <b>v' + currentUpdate.version + '</b> disponible (instalada: v' + ver + ')';
      btn.textContent = 'Actualizar';
      btn.className = 'm-btn m-btn-primary m-btn-sm';
    } else {
      sub.textContent = 'Versión instalada: v' + ver + ' · GitHub Releases';
      btn.textContent = checkingNow ? 'Buscando...' : 'Buscar';
      btn.className = 'm-btn m-btn-sm';
      btn.disabled = checkingNow;
      if (fb && !checkingNow && !fb.dataset.sticky) fb.textContent = '';
    }
  }

  function openUpdateSheet(info) {
    injectStylesAndUI();
    currentUpdate = info;
    const verActual = getInstalledVersion();
    $('kupd-title').textContent = 'Nueva versión disponible';
    $('kupd-ver-pill').textContent = 'v' + verActual + ' → v' + info.version;
    $('kupd-size').textContent = info.size ? formatMB(info.size) : '';
    const cleanNotes = String(info.notes || '').trim();
    $('kupd-notes').textContent = cleanNotes || ('Versión v' + info.version + ' lista para descargar e instalar.');

    if (!downloadActive) {
      $('kupd-prog-box').hidden = true;
      $('kupd-feedback').textContent = '';
      $('kupd-feedback').className = 'm-feedback';
      $('kupd-btn-secondary').textContent = 'Más tarde';
      $('kupd-btn-primary').disabled = false;
      $('kupd-btn-primary').textContent = apkReadyToInstall ? 'Instalar ahora' : 'Actualizar ahora';
    }

    if (global.App && typeof global.App.openSheet === 'function') {
      global.App.openSheet(SHEET_ID);
    } else {
      $(SHEET_ID).hidden = false;
    }
  }

  function closeUpdateSheet(markDismissed) {
    if (markDismissed && currentUpdate && currentUpdate.version) {
      try {
        global.localStorage.setItem(DISMISS_KEY, JSON.stringify({
          version: currentUpdate.version,
          ts: Date.now()
        }));
      } catch (_) {}
    }
    if (global.App && typeof global.App.closeSheet === 'function') {
      global.App.closeSheet(SHEET_ID);
    } else if ($(SHEET_ID)) {
      $(SHEET_ID).hidden = true;
    }
  }

  function wasRecentlyDismissed(version) {
    try {
      const raw = global.localStorage.getItem(DISMISS_KEY);
      if (!raw) return false;
      const d = JSON.parse(raw);
      return d && d.version === version && (Date.now() - (Number(d.ts) || 0) < DISMISS_TTL_MS);
    } catch (_) {
      return false;
    }
  }

  function selectBestMobileRelease(releases) {
    if (!Array.isArray(releases)) return null;
    let best = null;
    for (let i = 0; i < releases.length; i++) {
      const r = releases[i];
      if (!r || r.draft || r.prerelease) continue;
      const tag = String(r.tag_name || '').trim();
      if (!/^mobile[-_]?v?\d+/i.test(tag)) continue;
      const ver = tag.replace(/^mobile[-_]?v?/i, '').replace(/^v/i, '').trim();
      if (!parseSemver(ver)) continue;
      const assets = Array.isArray(r.assets) ? r.assets : [];
      const apk = assets.find(a => a && /\.apk$/i.test(String(a.name || '')) && a.browser_download_url);
      if (!apk) continue;

      if (!best || compareSemver(ver, best.version) > 0) {
        best = {
          version: ver,
          tag: tag,
          apkUrl: apk.browser_download_url,
          apkName: apk.name || ('Kury_Mobile_v' + ver + '.apk'),
          size: Number(apk.size) || 0,
          notes: String(r.body || '').trim().slice(0, 900),
          publishedAt: r.published_at || ''
        };
      }
    }
    return best;
  }

  async function fetchLatestMobileRelease(forceNetwork) {
    if (!forceNetwork) {
      try {
        const raw = global.localStorage.getItem(CACHE_KEY);
        if (raw) {
          const cached = JSON.parse(raw);
          if (cached && (Date.now() - (Number(cached.checkedAt) || 0) < AUTO_CHECK_TTL_MS)) {
            return cached.release || null;
          }
        }
      } catch (_) {}
    }

    const resp = await fetch(RELEASES_API, {
      method: 'GET',
      headers: { 'Accept': 'application/vnd.github+json' },
      cache: 'no-store'
    });
    if (!resp.ok) {
      throw new Error('GitHub respondió HTTP ' + resp.status);
    }
    const list = await resp.json();
    const best = selectBestMobileRelease(list);
    try {
      global.localStorage.setItem(CACHE_KEY, JSON.stringify({
        checkedAt: Date.now(),
        release: best
      }));
    } catch (_) {}
    return best;
  }

  async function checkForUpdates(manual) {
    if (checkingNow) return;
    injectStylesAndUI();
    checkingNow = true;
    const fb = $('cfg-upd-feedback');
    if (manual && fb) {
      fb.dataset.sticky = '1';
      fb.className = 'm-feedback';
      fb.textContent = 'Consultando GitHub Releases...';
    }
    refreshSettingsCardUI();

    try {
      const best = await fetchLatestMobileRelease(!!manual);
      const installed = getInstalledVersion();
      checkingNow = false;

      if (best && compareSemver(best.version, installed) > 0) {
        if (!currentUpdate || currentUpdate.version !== best.version) {
          apkReadyToInstall = false;
        }
        currentUpdate = best;
        if (fb) {
          fb.dataset.sticky = '1';
          fb.className = 'm-feedback ok';
          fb.textContent = 'Versión v' + best.version + ' disponible para instalar.';
        }
        refreshSettingsCardUI();
        if (manual || !wasRecentlyDismissed(best.version)) {
          openUpdateSheet(best);
        }
      } else {
        currentUpdate = null;
        refreshSettingsCardUI();
        if (manual) {
          if (fb) {
            fb.dataset.sticky = '1';
            fb.className = 'm-feedback ok';
            fb.textContent = 'Ya tenés la última versión instalada (v' + installed + ').';
          }
          showNotice('Kury Mobile está al día (v' + installed + ')');
        }
      }
    } catch (err) {
      checkingNow = false;
      refreshSettingsCardUI();
      if (manual) {
        const msg = 'No se pudo buscar actualizaciones: ' + (err && err.message ? err.message : err);
        if (fb) {
          fb.dataset.sticky = '1';
          fb.className = 'm-feedback err';
          fb.textContent = msg;
        }
        showNotice('Error al consultar actualizaciones');
      }
    }
  }

  function onPrimaryActionClick() {
    if (!currentUpdate || !currentUpdate.apkUrl) return;

    const nativeUpd = global.KuryUpdateNative;
    if (!nativeUpd || typeof nativeUpd.startUpdateDownload !== 'function') {
      global.open(currentUpdate.apkUrl, '_blank');
      return;
    }

    if (apkReadyToInstall && typeof nativeUpd.installReadyApk === 'function') {
      if (global.KuryBioLock && typeof global.KuryBioLock.suppressNextLockOnce === 'function') {
        global.KuryBioLock.suppressNextLockOnce();
      }
      $('kupd-feedback').className = 'm-feedback';
      $('kupd-feedback').textContent = 'Abriendo instalador de Android...';
      nativeUpd.installReadyApk();
      return;
    }

    downloadActive = true;
    apkReadyToInstall = false;
    $('kupd-prog-box').hidden = false;
    $('kupd-prog-fill').style.width = '2%';
    $('kupd-prog-txt').textContent = 'Conectando con GitHub...';
    $('kupd-prog-pct').textContent = '0%';
    $('kupd-feedback').textContent = '';
    $('kupd-feedback').className = 'm-feedback';
    $('kupd-btn-primary').disabled = true;
    $('kupd-btn-primary').textContent = 'Descargando...';
    $('kupd-btn-secondary').textContent = 'Cancelar';
    $('kupd-x-btn').disabled = true;

    try {
      nativeUpd.startUpdateDownload(currentUpdate.apkUrl, currentUpdate.version || '');
    } catch (e) {
      onNativeUpdateEvent({ state: 'error', error: String(e.message || e) });
    }
  }

  function cancelActiveDownload() {
    try {
      if (global.KuryUpdateNative && typeof global.KuryUpdateNative.cancelUpdateDownload === 'function') {
        global.KuryUpdateNative.cancelUpdateDownload();
      }
    } catch (_) {}
  }

  function onNativeUpdateEvent(payload) {
    let ev = payload;
    if (typeof ev === 'string') {
      try { ev = JSON.parse(ev); } catch (_) { return; }
    }
    if (!ev || typeof ev !== 'object') return;
    if (!$(SHEET_ID)) injectStylesAndUI();

    const state = ev.state || '';
    if (state === 'progress') {
      downloadActive = true;
      $('kupd-prog-box').hidden = false;
      const pct = Math.max(0, Math.min(100, Number(ev.percent) || 0));
      $('kupd-prog-fill').style.width = (pct > 0 ? pct : 4) + '%';
      const dlMb = formatMB(ev.downloaded);
      const totMb = ev.total > 0 ? formatMB(ev.total) : (currentUpdate && currentUpdate.size ? formatMB(currentUpdate.size) : '');
      $('kupd-prog-txt').textContent = totMb ? ('Descargando... ' + dlMb + ' / ' + totMb) : ('Descargando... ' + dlMb);
      $('kupd-prog-pct').textContent = pct > 0 ? (pct + '%') : '';
      return;
    }

    if (state === 'permission') {
      if (global.KuryBioLock && typeof global.KuryBioLock.suppressNextLockOnce === 'function') {
        global.KuryBioLock.suppressNextLockOnce();
      }
      downloadActive = false;
      apkReadyToInstall = true;
      $('kupd-prog-fill').style.width = '100%';
      $('kupd-prog-txt').textContent = 'APK descargado y verificado';
      $('kupd-prog-pct').textContent = '100%';
      $('kupd-feedback').className = 'm-feedback';
      $('kupd-feedback').textContent = 'Activá «Permitir desde esta fuente» en Android y volvé atrás (la instalación sigue sola, o tocá Instalar ahora).';
      $('kupd-btn-primary').disabled = false;
      $('kupd-btn-primary').textContent = 'Instalar ahora';
      $('kupd-btn-secondary').textContent = 'Cerrar';
      $('kupd-x-btn').disabled = false;
      return;
    }

    if (state === 'installing') {
      downloadActive = false;
      apkReadyToInstall = true;
      $('kupd-prog-box').hidden = false;
      $('kupd-prog-fill').style.width = '100%';
      $('kupd-prog-txt').textContent = 'Descarga completada';
      $('kupd-prog-pct').textContent = '100%';
      $('kupd-feedback').className = 'm-feedback ok';
      $('kupd-feedback').textContent = 'Confirmá «Actualizar» en el diálogo de Android.';
      $('kupd-btn-primary').disabled = false;
      $('kupd-btn-primary').textContent = 'Instalar ahora';
      $('kupd-btn-secondary').textContent = 'Cerrar';
      $('kupd-x-btn').disabled = false;
      return;
    }

    if (state === 'cancelled') {
      downloadActive = false;
      $('kupd-prog-box').hidden = true;
      $('kupd-feedback').className = 'm-feedback';
      $('kupd-feedback').textContent = 'Descarga cancelada.';
      $('kupd-btn-primary').disabled = false;
      $('kupd-btn-primary').textContent = 'Actualizar ahora';
      $('kupd-btn-secondary').textContent = 'Más tarde';
      $('kupd-x-btn').disabled = false;
      return;
    }

    if (state === 'error') {
      downloadActive = false;
      $('kupd-feedback').className = 'm-feedback err';
      $('kupd-feedback').textContent = ev.error || 'Error al descargar la actualización.';
      $('kupd-btn-primary').disabled = false;
      $('kupd-btn-primary').textContent = 'Reintentar';
      $('kupd-btn-secondary').textContent = 'Cerrar';
      $('kupd-x-btn').disabled = false;
    }
  }

  global.__kuryOnUpdateEvent = onNativeUpdateEvent;
  global.KuryUpdater = {
    check: function (manual) { return checkForUpdates(manual !== false); },
    getVersion: getInstalledVersion
  };

  function bootUpdater() {
    injectStylesAndUI();
    setTimeout(function () {
      checkForUpdates(false);
    }, 3500);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootUpdater);
  } else {
    setTimeout(bootUpdater, 200);
  }

  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible' && !downloadActive) {
      refreshSettingsCardUI();
      checkForUpdates(false);
    }
  });
})(window);
