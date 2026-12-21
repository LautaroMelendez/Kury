/* ═════════════════════════════════════════════════════════════════════════
   KURY MOBILE — sync-client.js (Fase 2B)
   Motor HTTPS + Auth + Merge de 3 vías 100% compatible con supabase_sync.py
   Funciona en navegador local (pruebas) y dentro del APK Android (Capacitor)
   ═════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const DEFAULT_SUPABASE_URL = 'https://wtxqxpvhjhnwyksqgxfr.supabase.co';
  const SYNC_MODULES = ['profile', 'notes', 'tasks', 'shortcuts', 'entradas', 'cursos', 'itinerario'];
  const CFG_STORAGE_KEY = 'kury_mobile_sync_cfg_v1';
  const TOKEN_STORAGE_KEY = 'kury_mobile_refresh_token_v1';
  const DATA_STORAGE_KEY = 'kury_mobile_datos_v1';
  const DATA_MTIME_KEY = 'kury_mobile_datos_mtime_v1';

  let _accessToken = null;
  let _expiresAt = 0;
  let _syncing = false;
  let _lastError = '';
  let _debounceTimer = null;
  let _statusListeners = new Set();
  let _dataListeners = new Set();

  function _nowIso() {
    return new Date().toISOString();
  }

  function _parseIsoSec(ts) {
    if (!ts || typeof ts !== 'string') return 0;
    const ms = Date.parse(ts.trim());
    return Number.isFinite(ms) ? ms / 1000 : 0;
  }

  function _genId(prefix) {
    const t = Date.now().toString(16);
    const r = Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, '0');
    return `${prefix}${t}_${r}`;
  }

  // Serialización JSON canónica con claves ordenadas (equivalente a json.dumps(..., sort_keys=True))
  function _canonicalJson(val) {
    if (val === null || val === undefined) return 'null';
    if (typeof val === 'boolean' || typeof val === 'number') {
      return Number.isFinite(val) || typeof val === 'boolean' ? JSON.stringify(val) : 'null';
    }
    if (typeof val === 'string') return JSON.stringify(val);
    if (Array.isArray(val)) {
      return '[' + val.map(v => _canonicalJson(v === undefined ? null : v)).join(',') + ']';
    }
    if (typeof val === 'object') {
      const keys = Object.keys(val).filter(k => val[k] !== undefined).sort();
      return '{' + keys.map(k => JSON.stringify(k) + ':' + _canonicalJson(val[k])).join(',') + '}';
    }
    return 'null';
  }

  // Hash determinístico rápido (FNV-1a 64-bit en hex + longitud) sobre el JSON canónico.
  // Solo se compara contra known_map local y entre L_hash y R_hash en la misma sesión/dispositivo.
  function _itemHash(obj) {
    const str = _canonicalJson(obj);
    let h1 = 0x811c9dc5 >>> 0;
    let h2 = 0xcbf29ce4 >>> 0;
    for (let i = 0; i < str.length; i++) {
      const c = str.charCodeAt(i);
      h1 ^= c;
      h1 = Math.imul(h1, 0x01000193) >>> 0;
      h2 ^= (c + ((i & 0xff) << 8));
      h2 = Math.imul(h2, 0x01000193) >>> 0;
    }
    return h1.toString(16).padStart(8, '0') + h2.toString(16).padStart(8, '0') + '_' + str.length.toString(16);
  }

  // ── Persistencia híbrida (Capacitor Preferences + localStorage) ─────────

  function _capPrefs() {
    return (global.Capacitor && global.Capacitor.Plugins && global.Capacitor.Plugins.Preferences)
      ? global.Capacitor.Plugins.Preferences
      : null;
  }

  async function _getSecureToken() {
    const prefs = _capPrefs();
    if (prefs) {
      try {
        const r = await prefs.get({ key: TOKEN_STORAGE_KEY });
        if (r && r.value) return r.value;
      } catch (_) {}
    }
    try {
      return global.localStorage.getItem(TOKEN_STORAGE_KEY) || '';
    } catch (_) {
      return '';
    }
  }

  async function _setSecureToken(token) {
    const prefs = _capPrefs();
    if (prefs) {
      try {
        if (token) await prefs.set({ key: TOKEN_STORAGE_KEY, value: String(token) });
        else await prefs.remove({ key: TOKEN_STORAGE_KEY });
      } catch (_) {}
    }
    try {
      if (token) global.localStorage.setItem(TOKEN_STORAGE_KEY, String(token));
      else global.localStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch (_) {}
  }

  function _readCfg() {
    try {
      const raw = global.localStorage.getItem(CFG_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : {};
      return (parsed && typeof parsed === 'object') ? parsed : {};
    } catch (_) {
      return {};
    }
  }

  function _writeCfg(cfg) {
    try {
      global.localStorage.setItem(CFG_STORAGE_KEY, JSON.stringify(cfg || {}));
    } catch (e) {
      console.error('No se pudo guardar config sync:', e);
    }
  }

  function loadLocalDatos() {
    try {
      const raw = global.localStorage.getItem(DATA_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : null;
      return (parsed && typeof parsed === 'object') ? parsed : null;
    } catch (_) {
      return null;
    }
  }

  function saveLocalDatos(datos, { schedule = true, touchMtime = true } = {}) {
    try {
      global.localStorage.setItem(DATA_STORAGE_KEY, JSON.stringify(datos || {}));
      if (touchMtime) {
        global.localStorage.setItem(DATA_MTIME_KEY, String(Date.now() / 1000));
      }
    } catch (e) {
      console.error('No se pudo guardar datos locales:', e);
    }
    if (schedule) scheduleSync(2500);
  }

  function _getLocalMtimeSec() {
    try {
      return parseFloat(global.localStorage.getItem(DATA_MTIME_KEY) || '0') || 0;
    } catch (_) {
      return 0;
    }
  }

  // ── Extracción y reconstrucción (espejo exacto de supabase_sync.py) ─────

  function extractItems(datos) {
    const items = new Map();
    let mutated = false;
    if (!datos || typeof datos !== 'object') return { items, mutated };

    if (typeof datos.nombre === 'string') {
      items.set('profile::nombre', { value: datos.nombre });
    }

    if (Array.isArray(datos.notes)) {
      datos.notes.forEach((n, idx) => {
        if (!n || typeof n !== 'object') return;
        let nid = String(n.id || '').trim();
        if (!nid) {
          nid = _genId('nt_');
          n.id = nid;
          mutated = true;
        }
        const payload = Object.assign({}, n, { _order: idx });
        items.set(`notes::${nid}`, payload);
      });
    }

    if (datos.tasks && typeof datos.tasks === 'object') {
      ['todo', 'doing', 'done'].forEach(col => {
        const list = datos.tasks[col];
        if (!Array.isArray(list)) return;
        list.forEach((t, idx) => {
          if (!t || typeof t !== 'object') return;
          let tid = String(t.id || '').trim();
          if (!tid) {
            tid = _genId('tk_');
            t.id = tid;
            mutated = true;
          }
          const payload = Object.assign({}, t, { _col: col, _order: idx });
          items.set(`tasks::${tid}`, payload);
        });
      });
    }

    if (datos.shortcuts && Array.isArray(datos.shortcuts.secciones)) {
      datos.shortcuts.secciones.forEach((sec, idx) => {
        if (!sec || typeof sec !== 'object') return;
        let sid = String(sec.id || '').trim();
        if (!sid) {
          sid = _genId('sec_');
          sec.id = sid;
          mutated = true;
        }
        const payload = Object.assign({}, sec, { _order: idx });
        items.set(`shortcuts::${sid}`, payload);
      });
    }

    if (Array.isArray(datos.entradas)) {
      datos.entradas.forEach(e => {
        if (!e || typeof e !== 'object') return;
        let eid = String(e.id || '').trim();
        if (!eid) {
          eid = _genId('en_');
          e.id = eid;
          mutated = true;
        }
        items.set(`entradas::${eid}`, Object.assign({}, e));
      });
    }

    if (datos.cursos && Array.isArray(datos.cursos.carpetas)) {
      datos.cursos.carpetas.forEach((carp, idx) => {
        if (!carp || typeof carp !== 'object') return;
        let cid = String(carp.id || '').trim();
        if (!cid) {
          cid = _genId('cur_');
          carp.id = cid;
          mutated = true;
        }
        const payload = Object.assign({}, carp, { _order: idx });
        items.set(`cursos::${cid}`, payload);
      });
    }

    if (datos.itinerario && typeof datos.itinerario === 'object') {
      items.set('itinerario::main', Object.assign({}, datos.itinerario));
    }

    return { items, mutated };
  }

  function applyItems(baseDatos, mergedMap) {
    const out = (baseDatos && typeof baseDatos === 'object') ? Object.assign({}, baseDatos) : {};

    const prof = mergedMap.get('profile::nombre');
    if (prof && typeof prof === 'object' && 'value' in prof) {
      out.nombre = String(prof.value || '');
    }

    const notesRaw = [];
    const tasksRaw = [];
    const scRaw = [];
    const entRaw = [];
    const curRaw = [];

    mergedMap.forEach((val, key) => {
      if (!val || typeof val !== 'object') return;
      const sep = key.indexOf('::');
      const mod = sep >= 0 ? key.slice(0, sep) : '';
      if (mod === 'notes') notesRaw.push(val);
      else if (mod === 'tasks') tasksRaw.push(val);
      else if (mod === 'shortcuts') scRaw.push(val);
      else if (mod === 'entradas') entRaw.push(val);
      else if (mod === 'cursos') curRaw.push(val);
    });

    if (notesRaw.length || 'notes' in out) {
      notesRaw.sort((a, b) => {
        const oa = Number.isFinite(a._order) ? a._order : 1e9;
        const ob = Number.isFinite(b._order) ? b._order : 1e9;
        if (oa !== ob) return oa - ob;
        return _parseIsoSec(b.updatedAt) - _parseIsoSec(a.updatedAt);
      });
      out.notes = notesRaw.map(n => {
        const copy = Object.assign({}, n);
        delete copy._order;
        return copy;
      });
    }

    if (tasksRaw.length || 'tasks' in out) {
      const cols = { todo: [], doing: [], done: [] };
      tasksRaw.forEach(t => {
        const col = (t._col === 'doing' || t._col === 'done') ? t._col : 'todo';
        cols[col].push(t);
      });
      ['todo', 'doing', 'done'].forEach(col => {
        cols[col].sort((a, b) => (Number.isFinite(a._order) ? a._order : 1e9) - (Number.isFinite(b._order) ? b._order : 1e9));
        cols[col] = cols[col].map(t => {
          const copy = Object.assign({}, t);
          delete copy._col;
          delete copy._order;
          return copy;
        });
      });
      out.tasks = cols;
    }

    if (scRaw.length || 'shortcuts' in out) {
      scRaw.sort((a, b) => (Number.isFinite(a._order) ? a._order : 1e9) - (Number.isFinite(b._order) ? b._order : 1e9));
      const scObj = (out.shortcuts && typeof out.shortcuts === 'object') ? Object.assign({}, out.shortcuts) : {};
      scObj.secciones = scRaw.map(s => {
        const copy = Object.assign({}, s);
        delete copy._order;
        return copy;
      });
      out.shortcuts = scObj;
    }

    if (entRaw.length || 'entradas' in out) {
      entRaw.sort((a, b) => _parseIsoSec(b.fecha) - _parseIsoSec(a.fecha));
      out.entradas = entRaw;
    }

    if (curRaw.length || 'cursos' in out) {
      curRaw.sort((a, b) => (Number.isFinite(a._order) ? a._order : 1e9) - (Number.isFinite(b._order) ? b._order : 1e9));
      const curObj = (out.cursos && typeof out.cursos === 'object') ? Object.assign({}, out.cursos) : {};
      curObj.carpetas = curRaw.map(c => {
        const copy = Object.assign({}, c);
        delete copy._order;
        return copy;
      });
      out.cursos = curObj;
    }

    const itin = mergedMap.get('itinerario::main');
    if (itin && typeof itin === 'object') {
      out.itinerario = itin;
    }

    out.updatedAt = _nowIso();
    return out;
  }

  function computeSyncPlan(localMap, remoteRows, knownObj, localMtimeSec) {
    const remoteByKey = new Map();
    (remoteRows || []).forEach(row => {
      if (!row) return;
      const mod = row.module;
      const iid = row.id != null ? String(row.id) : '';
      if (SYNC_MODULES.includes(mod) && iid) {
        remoteByKey.set(`${mod}::${iid}`, row);
      }
    });

    const knownKeys = Object.keys(knownObj || {});
    const allKeysSet = new Set([...localMap.keys(), ...remoteByKey.keys(), ...knownKeys]);
    const allKeys = Array.from(allKeysSet).sort();

    const merged = new Map();
    const toUpsert = [];
    const newKnown = {};
    const stats = { pushed: 0, pulled: 0, deleted_local: 0, deleted_remote: 0 };
    const nowIso = _nowIso();

    allKeys.forEach(key => {
      const sep = key.indexOf('::');
      if (sep < 0) return;
      const mod = key.slice(0, sep);
      const iid = key.slice(sep + 2);

      const L = localMap.has(key) ? localMap.get(key) : null;
      const R = remoteByKey.has(key) ? remoteByKey.get(key) : null;
      const K = (knownObj && typeof knownObj[key] === 'object') ? knownObj[key] : null;

      const L_hash = L !== null ? _itemHash(L) : null;
      const R_alive = (R !== null) && (R.deleted_at === null || R.deleted_at === undefined);
      const R_data = R_alive ? R.data : null;
      const R_hash = R_alive ? _itemHash(R_data) : null;
      const K_hash = K ? K.hash : null;

      if (!K) {
        if (L !== null && !R_alive) {
          if (R !== null && R.deleted_at) {
            const L_ts = _parseIsoSec(L.updatedAt) || localMtimeSec;
            const R_ts = _parseIsoSec(R.deleted_at);
            if (L_ts > R_ts) {
              merged.set(key, L);
              toUpsert.push({ module: mod, id: iid, data: L, updated_at: nowIso, deleted_at: null });
              newKnown[key] = { hash: L_hash, updated_at: nowIso };
              stats.pushed++;
            } else {
              stats.deleted_local++;
            }
          } else {
            merged.set(key, L);
            toUpsert.push({ module: mod, id: iid, data: L, updated_at: nowIso, deleted_at: null });
            newKnown[key] = { hash: L_hash, updated_at: nowIso };
            stats.pushed++;
          }
        } else if (L === null && R_alive) {
          merged.set(key, R_data);
          newKnown[key] = { hash: R_hash, updated_at: R.updated_at || nowIso };
          stats.pulled++;
        } else if (L !== null && R_alive) {
          if (_canonicalJson(L) === _canonicalJson(R_data)) {
            merged.set(key, L);
            newKnown[key] = { hash: L_hash, updated_at: R.updated_at || nowIso };
          } else {
            const L_ts = _parseIsoSec(L.updatedAt) || localMtimeSec;
            const R_ts = _parseIsoSec(R.updated_at);
            if (R_ts >= L_ts) {
              merged.set(key, R_data);
              newKnown[key] = { hash: R_hash, updated_at: R.updated_at || nowIso };
              stats.pulled++;
            } else {
              merged.set(key, L);
              toUpsert.push({ module: mod, id: iid, data: L, updated_at: nowIso, deleted_at: null });
              newKnown[key] = { hash: L_hash, updated_at: nowIso };
              stats.pushed++;
            }
          }
        }
        return;
      }

      const localChanged = (L_hash !== K_hash);
      const remoteChanged = (R_hash !== K_hash);

      if (!localChanged && !remoteChanged) {
        if (L !== null) {
          merged.set(key, L);
          newKnown[key] = K;
        }
      } else if (localChanged && !remoteChanged) {
        if (L !== null) {
          merged.set(key, L);
          toUpsert.push({ module: mod, id: iid, data: L, updated_at: nowIso, deleted_at: null });
          newKnown[key] = { hash: L_hash, updated_at: nowIso };
          stats.pushed++;
        } else {
          toUpsert.push({ module: mod, id: iid, data: {}, updated_at: nowIso, deleted_at: nowIso });
          stats.deleted_remote++;
        }
      } else if (remoteChanged && !localChanged) {
        if (R_alive) {
          merged.set(key, R_data);
          newKnown[key] = { hash: R_hash, updated_at: R.updated_at || nowIso };
          stats.pulled++;
        } else {
          stats.deleted_local++;
        }
      } else {
        if (L !== null && !R_alive) {
          merged.set(key, L);
          toUpsert.push({ module: mod, id: iid, data: L, updated_at: nowIso, deleted_at: null });
          newKnown[key] = { hash: L_hash, updated_at: nowIso };
          stats.pushed++;
        } else if (L === null && R_alive) {
          merged.set(key, R_data);
          newKnown[key] = { hash: R_hash, updated_at: R.updated_at || nowIso };
          stats.pulled++;
        } else if (L !== null && R_alive) {
          if (_canonicalJson(L) === _canonicalJson(R_data)) {
            merged.set(key, L);
            newKnown[key] = { hash: L_hash, updated_at: R.updated_at || nowIso };
          } else {
            const L_ts = _parseIsoSec(L.updatedAt) || localMtimeSec;
            const R_ts = _parseIsoSec(R.updated_at);
            if (R_ts >= L_ts) {
              merged.set(key, R_data);
              newKnown[key] = { hash: R_hash, updated_at: R.updated_at || nowIso };
              stats.pulled++;
            } else {
              merged.set(key, L);
              toUpsert.push({ module: mod, id: iid, data: L, updated_at: nowIso, deleted_at: null });
              newKnown[key] = { hash: L_hash, updated_at: nowIso };
              stats.pushed++;
            }
          }
        }
      }
    });

    return { merged, toUpsert, newKnown, stats };
  }

  // ── HTTP & Auth contra Supabase ─────────────────────────────────────────

  async function _http(baseUrl, anonKey, method, path, { body = undefined, token = '', extraHeaders = {} } = {}) {
    const headers = Object.assign({
      'apikey': anonKey,
      'Content-Type': 'application/json',
    }, extraHeaders);
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), 20000) : null;

    try {
      const resp = await fetch(`${baseUrl}${path}`, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: ctrl ? ctrl.signal : undefined,
      });
      const text = await resp.text();
      let data = null;
      if (text) {
        try { data = JSON.parse(text); } catch (_) { data = text; }
      }
      if (!resp.ok) {
        const msg = (data && typeof data === 'object' && (data.error_description || data.msg || data.message))
          ? (data.error_description || data.msg || data.message)
          : (typeof data === 'string' && data ? data : `HTTP ${resp.status}`);
        const err = new Error(msg);
        err.code = resp.status;
        err.isHttp = true;
        throw err;
      }
      return data;
    } catch (e) {
      if (!e.isHttp) {
        const netErr = new Error('Sin conexión con Supabase (trabajando local).');
        netErr.isOffline = true;
        throw netErr;
      }
      throw e;
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  async function _ensureToken(cfg, forceRefresh = false) {
    const nowSec = Date.now() / 1000;
    if (!forceRefresh && _accessToken && nowSec < (_expiresAt - 60)) {
      return _accessToken;
    }
    const url = String(cfg.url || '').replace(/\/+$/, '');
    const anonKey = cfg.anon_key || '';
    const rt = await _getSecureToken();
    if (!url || !anonKey || !rt) {
      const err = new Error('No hay una sesión activa.');
      err.isReauth = true;
      throw err;
    }
    try {
      const auth = await _http(url, anonKey, 'POST', '/auth/v1/token?grant_type=refresh_token', {
        body: { refresh_token: rt },
      });
      _accessToken = auth.access_token || null;
      _expiresAt = (Date.now() / 1000) + Number(auth.expires_in || 3600);
      if (auth.refresh_token) await _setSecureToken(auth.refresh_token);
      if (auth.user && auth.user.id && auth.user.id !== cfg.user_id) {
        cfg.user_id = auth.user.id;
        _writeCfg(cfg);
      }
      return _accessToken;
    } catch (e) {
      if (e.isHttp && (e.code === 400 || e.code === 401 || e.code === 403)) {
        _accessToken = null;
        _expiresAt = 0;
        await _setSecureToken('');
        const re = new Error('La sesión venció. Iniciá sesión nuevamente.');
        re.isReauth = true;
        throw re;
      }
      throw e;
    }
  }

  async function getStatus() {
    const cfg = _readCfg();
    const rt = await _getSecureToken();
    const conectado = !!(cfg.url && cfg.anon_key && cfg.user_id && rt);
    return {
      conectado,
      email: conectado ? (cfg.email || '') : '',
      url: cfg.url || DEFAULT_SUPABASE_URL,
      tiene_anon_key: !!cfg.anon_key,
      last_sync: cfg.last_sync || '',
      last_stats: cfg.last_stats || null,
      sincronizando: _syncing,
      ultimo_error: _lastError,
    };
  }

  function _notifyStatus() {
    getStatus().then(st => {
      _statusListeners.forEach(fn => {
        try { fn(st); } catch (_) {}
      });
    });
  }

  function _notifyData(datos, stats) {
    _dataListeners.forEach(fn => {
      try { fn(datos, stats); } catch (_) {}
    });
  }

  async function login(url, anonKey, email, password, { limpiarBienvenida = false } = {}) {
    const cleanUrl = String(url || '').trim().replace(/\/+$/, '');
    const cfg = _readCfg();
    let cleanKey = String(anonKey || '').trim();
    if (!cleanKey && cfg.anon_key) cleanKey = cfg.anon_key;
    const cleanEmail = String(email || '').trim();
    const rawPass = String(password || '');

    if (!cleanUrl.startsWith('https://') || !cleanUrl.includes('.supabase.co')) {
      return { ok: false, error: 'Ingresá una Project URL válida (ej: https://xxxx.supabase.co).' };
    }
    if (!cleanKey) {
      return { ok: false, error: 'Pegá tu clave pública anon de Supabase.' };
    }
    if (!cleanEmail || !rawPass) {
      return { ok: false, error: 'Completá tu email y contraseña.' };
    }

    _syncing = true;
    _notifyStatus();
    try {
      const auth = await _http(cleanUrl, cleanKey, 'POST', '/auth/v1/token?grant_type=password', {
        body: { email: cleanEmail, password: rawPass },
      });
      const accessToken = auth && auth.access_token;
      const refreshToken = auth && auth.refresh_token;
      const user = (auth && auth.user) || {};
      const userId = user.id;
      if (!accessToken || !refreshToken || !userId) {
        return { ok: false, error: 'Respuesta incompleta de Supabase Auth.' };
      }

      await _setSecureToken(refreshToken);
      _accessToken = accessToken;
      _expiresAt = (Date.now() / 1000) + Number(auth.expires_in || 3600);

      const cambioCuenta = cfg.user_id && cfg.user_id !== userId;
      cfg.url = cleanUrl;
      cfg.anon_key = cleanKey;
      cfg.email = user.email || cleanEmail;
      cfg.user_id = userId;
      if (cambioCuenta) cfg.known = {};
      _writeCfg(cfg);
      _lastError = '';

      // Si el teléfono todavía no tenía ediciones propias del usuario, vaciamos los datos de bienvenida
      // para que en el primer sync baje limpio todo lo de Supabase sin duplicar la nota "Bienvenido".
      if (limpiarBienvenida) {
        saveLocalDatos({}, { schedule: false, touchMtime: false });
      }
    } catch (e) {
      _syncing = false;
      _lastError = e.isOffline ? e.message : `Error de acceso: ${e.message}`;
      _notifyStatus();
      return { ok: false, offline: !!e.isOffline, error: _lastError, estado: await getStatus() };
    }

    _syncing = false;
    return await syncNow();
  }

  async function logout() {
    const cfg = _readCfg();
    const url = String(cfg.url || '').replace(/\/+$/, '');
    const anonKey = cfg.anon_key || '';
    if (url && anonKey && _accessToken) {
      try {
        await _http(url, anonKey, 'POST', '/auth/v1/logout', { token: _accessToken });
      } catch (_) {}
    }
    _accessToken = null;
    _expiresAt = 0;
    _lastError = '';
    await _setSecureToken('');
    delete cfg.email;
    delete cfg.user_id;
    delete cfg.last_sync;
    delete cfg.last_stats;
    cfg.known = {};
    _writeCfg(cfg);
    _notifyStatus();
    return { ok: true, estado: await getStatus() };
  }

  async function syncNow() {
    if (_syncing) {
      return { ok: false, ocupado: true, error: 'Ya hay una sincronización en curso.', estado: await getStatus() };
    }
    _syncing = true;
    _notifyStatus();

    let res = null;
    try {
      const cfg = _readCfg();
      const url = String(cfg.url || '').replace(/\/+$/, '');
      const anonKey = cfg.anon_key || '';
      const userId = cfg.user_id || '';
      const rt = await _getSecureToken();
      if (!url || !anonKey || !userId || !rt) {
        res = { ok: false, reauth: true, error: 'Iniciá sesión en Supabase para sincronizar.' };
        return res;
      }

      let token = await _ensureToken(cfg, false);
      const mtimeAntes = _getLocalMtimeSec();
      const localDatos = loadLocalDatos() || {};
      const { items: localItems, mutated } = extractItems(localDatos);
      const knownObj = (cfg.known && typeof cfg.known === 'object') ? cfg.known : {};

      let remoteRows;
      try {
        remoteRows = await _http(
          url, anonKey, 'GET',
          '/rest/v1/kury_items?select=module,id,data,updated_at,deleted_at',
          { token }
        );
      } catch (e) {
        if (e.isHttp && e.code === 401) {
          token = await _ensureToken(cfg, true);
          remoteRows = await _http(
            url, anonKey, 'GET',
            '/rest/v1/kury_items?select=module,id,data,updated_at,deleted_at',
            { token }
          );
        } else {
          throw e;
        }
      }

      const { merged, toUpsert, newKnown, stats } = computeSyncPlan(
        localItems, Array.isArray(remoteRows) ? remoteRows : [], knownObj, mtimeAntes
      );

      if (toUpsert.length > 0) {
        const rowsPayload = toUpsert.map(r => Object.assign({}, r, { user_id: userId }));
        for (let i = 0; i < rowsPayload.length; i += 100) {
          const batch = rowsPayload.slice(i, i + 100);
          await _http(
            url, anonKey, 'POST',
            '/rest/v1/kury_items?on_conflict=user_id,module,id',
            {
              body: batch,
              token,
              extraHeaders: { 'Prefer': 'resolution=merge-duplicates,return=minimal' },
            }
          );
        }
      }

      const changedLocal = (stats.pulled > 0) || (stats.deleted_local > 0);
      let mergedDatos = null;

      if (changedLocal || mutated) {
        const mtimeAhora = _getLocalMtimeSec();
        if (mtimeAntes && mtimeAhora > mtimeAntes) {
          scheduleSync(1500);
          res = { ok: true, reintentar: true, stats };
          return res;
        }
        mergedDatos = applyItems(localDatos, merged);
        saveLocalDatos(mergedDatos, { schedule: false, touchMtime: false });
      }

      cfg.known = newKnown;
      cfg.last_sync = _nowIso();
      cfg.last_stats = stats;
      _writeCfg(cfg);
      _lastError = '';

      res = {
        ok: true,
        changed: changedLocal,
        stats,
        last_sync: cfg.last_sync,
        datos: mergedDatos,
      };
      if (changedLocal && mergedDatos) {
        _notifyData(mergedDatos, stats);
      }
      return res;
    } catch (e) {
      _lastError = e.message || String(e);
      res = {
        ok: false,
        error: _lastError,
        offline: !!e.isOffline,
        reauth: !!e.isReauth,
      };
      return res;
    } finally {
      _syncing = false;
      const estado = await getStatus();
      if (res && typeof res === 'object') res.estado = estado;
      _notifyStatus();
    }
  }

  function scheduleSync(delayMs = 2500) {
    if (_debounceTimer) clearTimeout(_debounceTimer);
    _debounceTimer = setTimeout(async () => {
      _debounceTimer = null;
      const st = await getStatus();
      if (st.conectado && !_syncing) {
        syncNow();
      }
    }, delayMs);
  }

  function onStatusChange(fn) {
    if (typeof fn === 'function') _statusListeners.add(fn);
    return () => _statusListeners.delete(fn);
  }

  function onRemoteData(fn) {
    if (typeof fn === 'function') _dataListeners.add(fn);
    return () => _dataListeners.delete(fn);
  }

  global.KurySyncClient = {
    DEFAULT_SUPABASE_URL,
    SYNC_MODULES,
    loadLocalDatos,
    saveLocalDatos,
    extractItems,
    applyItems,
    computeSyncPlan,
    getStatus,
    login,
    logout,
    syncNow,
    scheduleSync,
    onStatusChange,
    onRemoteData,
  };
})(window);
