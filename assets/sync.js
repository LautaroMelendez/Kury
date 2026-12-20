/* ═════════════════════════════════════════════════════════════════════════
   KURY — assets/sync.js (Fase 2)
   Interfaz de Cuenta y sincronización con Supabase (Ajustes + auto-sync)
   ═════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const DEFAULT_URL = 'https://wtxqxpvhjhnwyksqgxfr.supabase.co';
  let _lastStatus = null;
  let _busy = false;
  let _lastAutoAttempt = 0;
  let _autoStarted = false;
  let _pendingStats = '';

  function $(id) {
    return document.getElementById(id);
  }

  function _api() {
    return (global.pywebview && global.pywebview.api) ? global.pywebview.api : null;
  }

  function _fmtFechaSync(iso) {
    if (!iso) return 'Nunca';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return 'Nunca';
    const hoy = new Date();
    const ayer = new Date(hoy);
    ayer.setDate(ayer.getDate() - 1);
    const sameDay = (a, b) =>
      a.getFullYear() === b.getFullYear() &&
      a.getMonth() === b.getMonth() &&
      a.getDate() === b.getDate();
    const hora = d.toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' });
    if (sameDay(d, hoy)) return `Hoy ${hora}`;
    if (sameDay(d, ayer)) return `Ayer ${hora}`;
    return `${d.toLocaleDateString('es-AR', { day: 'numeric', month: 'short' })} ${hora}`;
  }

  function _fmtStats(stats) {
    if (!stats || typeof stats !== 'object') return 'Todo al día';
    const p = [];
    if (stats.pushed > 0) p.push(`${stats.pushed} subido${stats.pushed === 1 ? '' : 's'}`);
    if (stats.pulled > 0) p.push(`${stats.pulled} bajado${stats.pulled === 1 ? '' : 's'}`);
    const delTot = (stats.deleted_local || 0) + (stats.deleted_remote || 0);
    if (delTot > 0) p.push(`${delTot} borrado${delTot === 1 ? '' : 's'}`);
    return p.length ? p.join(' · ') : 'Todo al día';
  }

  function _setFeedback(msg, tipo) {
    const el = $('sync-feedback');
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'aj-feedback' + (tipo ? ' ' + tipo : '');
  }

  function _setBadge(mode, text) {
    const pill = $('sync-badge');
    const txt = $('sync-badge-txt');
    if (pill) pill.dataset.estado = mode || 'off';
    if (txt) txt.textContent = text || 'Sin conectar';
  }

  function _pintarEstado(st) {
    if (!st || typeof st !== 'object') return;
    _lastStatus = st;

    const formWrap = $('sync-form-wrap');
    const connWrap = $('sync-connected-wrap');
    const urlInp = $('sync-url');
    const keyInp = $('sync-anon-key');
    const emailEl = $('sync-user-email');
    const lastEl = $('sync-last-time');
    const statsEl = $('sync-last-stats');
    const btnNow = $('sync-btn-now');

    const conectado = !!st.conectado;
    if (formWrap) formWrap.hidden = conectado;
    if (connWrap) connWrap.hidden = !conectado;

    if (urlInp && !urlInp.value.trim()) {
      urlInp.value = st.url || DEFAULT_URL;
    }
    if (keyInp) {
      keyInp.placeholder = st.tiene_anon_key
        ? 'Ya guardada (dejala vacía para mantenerla)'
        : 'eyJhbGci... (API Keys → Legacy anon)';
    }

    if (conectado) {
      if (emailEl) emailEl.textContent = st.email || 'Cuenta conectada';
      if (lastEl) lastEl.textContent = _fmtFechaSync(st.last_sync);
      if (statsEl && _pendingStats) statsEl.textContent = _pendingStats;
      if (btnNow) btnNow.disabled = _busy || !!st.sincronizando;

      if (_busy || st.sincronizando) {
        _setBadge('syncing', 'Sincronizando…');
      } else if (st.ultimo_error) {
        const esOffline = /sin conexi[oó]n/i.test(st.ultimo_error);
        _setBadge(esOffline ? 'warn' : 'err', esOffline ? 'Sin conexión' : 'Revisar error');
      } else {
        _setBadge('ok', 'Conectado');
      }
    } else {
      _setBadge('off', st.ultimo_error && /venci[oó]/i.test(st.ultimo_error) ? 'Sesión vencida' : 'Sin conectar');
    }

    if (!st.keyring_ok && !conectado) {
      _setFeedback('Aviso: keyring no está disponible; no se podrá guardar la sesión de forma segura.', 'err');
    }
  }

  function _manejarResultado(res, { manual = false, esLogin = false } = {}) {
    if (!res) {
      if (manual || esLogin) _setFeedback('No se recibió respuesta del módulo de sincronización.', 'err');
      return;
    }
    if (res.estado) _pintarEstado(res.estado);

    if (res.ok) {
      if (res.reintentar) {
        if (manual) _setFeedback('Se detectaron cambios locales recientes; reintentando en un momento…', '');
        return;
      }
      const resumen = _fmtStats(res.stats);
      _pendingStats = resumen;
      const statsEl = $('sync-last-stats');
      if (statsEl) statsEl.textContent = resumen;
      if (res.last_sync && $('sync-last-time')) {
        $('sync-last-time').textContent = _fmtFechaSync(res.last_sync);
      }
      if (res.changed && res.datos && typeof global.__aplicarDatosSync === 'function') {
        const aplicado = global.__aplicarDatosSync(res.datos);
        if (aplicado === false && (manual || esLogin)) {
          _setFeedback(`Sincronizado (${resumen}). Los cambios en la nota abierta se aplicarán al terminar de editar.`, 'ok');
          return;
        }
      }
      if (esLogin) {
        _setFeedback(`Cuenta conectada y sincronizada (${resumen}).`, 'ok');
      } else if (manual) {
        _setFeedback(`Sincronización completa: ${resumen}.`, 'ok');
      } else if ((res.estado && res.estado.ultimo_error === '') || !$('sync-feedback')?.classList.contains('err')) {
        if (res.changed) _setFeedback(`Actualizado desde la nube: ${resumen}.`, 'ok');
      }
    } else if (res.ocupado) {
      if (manual) _setFeedback('Ya hay una sincronización en curso.', '');
    } else if (res.offline) {
      _setBadge('warn', 'Sin conexión');
      if (manual || esLogin) _setFeedback(res.error || 'Sin conexión con Supabase (trabajando local).', 'err');
    } else if (res.reauth) {
      _setBadge('err', 'Sesión vencida');
      if (manual || esLogin) _setFeedback(res.error || 'Iniciá sesión nuevamente.', 'err');
      else _setFeedback(res.error || 'La sesión venció. Volvé a iniciar sesión en Ajustes.', 'err');
    } else {
      _setBadge('err', 'Error');
      _setFeedback(res.error || 'No se pudo sincronizar.', 'err');
    }
  }

  async function refrescarEstado() {
    const api = _api();
    if (!api || typeof api.sync_estado !== 'function') {
      _setBadge('off', 'Solo app');
      return null;
    }
    try {
      const st = await api.sync_estado();
      _pintarEstado(st);
      return st;
    } catch (e) {
      _setBadge('err', 'Error');
      return null;
    }
  }

  async function login() {
    const api = _api();
    if (!api || typeof api.sync_login !== 'function') {
      return _setFeedback('Disponible solo dentro de la app de escritorio.', 'err');
    }
    if (_busy) return;

    const url = ($('sync-url')?.value || '').trim();
    const anonKey = ($('sync-anon-key')?.value || '').trim();
    const email = ($('sync-email')?.value || '').trim();
    const password = $('sync-password')?.value || '';

    if (!url.startsWith('https://')) {
      return _setFeedback('Ingresá una Project URL válida (ej: https://xxxx.supabase.co).', 'err');
    }
    if (!anonKey && !(_lastStatus && _lastStatus.tiene_anon_key)) {
      return _setFeedback('Pegá tu clave pública anon de Supabase.', 'err');
    }
    if (!email || !password) {
      return _setFeedback('Completá tu email y contraseña de Supabase.', 'err');
    }

    const btn = $('sync-btn-login');
    _busy = true;
    if (btn) { btn.disabled = true; btn.textContent = 'Conectando…'; }
    _setBadge('syncing', 'Conectando…');
    _setFeedback('Iniciando sesión y sincronizando…', '');

    try {
      const res = await api.sync_login(url, anonKey, email, password);
      if (res && res.ok) {
        if ($('sync-password')) $('sync-password').value = '';
        if ($('sync-anon-key')) $('sync-anon-key').value = '';
      }
      _manejarResultado(res, { esLogin: true });
    } catch (e) {
      _setBadge('err', 'Error');
      _setFeedback('Error conectando con Supabase: ' + ((e && e.message) || e), 'err');
    } finally {
      _busy = false;
      if (btn) { btn.disabled = false; btn.textContent = 'Conectar y sincronizar'; }
      if (_lastStatus) _pintarEstado(_lastStatus);
    }
  }

  async function sincronizarAhora(silencioso) {
    const api = _api();
    if (!api || typeof api.sync_ahora !== 'function') {
      if (!silencioso) _setFeedback('Disponible solo dentro de la app de escritorio.', 'err');
      return;
    }
    if (_busy) return;

    _lastAutoAttempt = Date.now();
    _busy = true;
    const btn = $('sync-btn-now');
    if (btn) { btn.disabled = true; btn.textContent = 'Sincronizando…'; }
    if (!silencioso) {
      _setBadge('syncing', 'Sincronizando…');
      _setFeedback('Sincronizando con Supabase…', '');
    }

    try {
      const res = await api.sync_ahora();
      _manejarResultado(res, { manual: !silencioso });
    } catch (e) {
      _setBadge('err', 'Error');
      if (!silencioso) _setFeedback('Error al sincronizar: ' + ((e && e.message) || e), 'err');
    } finally {
      _busy = false;
      if (btn) { btn.disabled = false; btn.textContent = 'Sincronizar ahora'; }
      if (_lastStatus) _pintarEstado(_lastStatus);
    }
  }

  async function logout() {
    const api = _api();
    if (!api || typeof api.sync_logout !== 'function') return;
    if (!confirm('¿Cerrar la sesión de Supabase en este equipo?\n\nTus datos locales NO se borran, pero dejarán de sincronizarse hasta que vuelvas a conectarte.')) return;

    _busy = true;
    try {
      const res = await api.sync_logout();
      _pendingStats = '';
      if ($('sync-last-stats')) $('sync-last-stats').textContent = '—';
      if (res && res.estado) _pintarEstado(res.estado);
      _setFeedback('Sesión cerrada. Tus datos siguen guardados localmente.', '');
    } catch (e) {
      _setFeedback('No se pudo cerrar la sesión: ' + ((e && e.message) || e), 'err');
    } finally {
      _busy = false;
    }
  }

  function autoSyncInicio() {
    if (_autoStarted) return;
    _autoStarted = true;
    refrescarEstado().then(st => {
      if (st && st.conectado) {
        setTimeout(() => sincronizarAhora(true), 800);
      }
    });
  }

  // Re-sincronizar en segundo plano al volver a la ventana (máximo 1 vez cada 60 s)
  global.addEventListener('focus', () => {
    if (!_lastStatus || !_lastStatus.conectado || _busy) return;
    if (Date.now() - _lastAutoAttempt < 60000) return;
    sincronizarAhora(true);
  });

  // Callback que invoca main.py al terminar un sync automático con debounce
  global.__onSyncResult = function (res) {
    _manejarResultado(res, { manual: false });
  };

  global.SyncUI = {
    refrescarEstado,
    login,
    sincronizarAhora,
    logout,
    autoSyncInicio,
  };
})(window);
