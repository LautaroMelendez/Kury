/* ═════════════════════════════════════════════════════════════════════════
   KURY — store.js (Fase 0)
   Capa de datos única en JS:
     - schemaVersion + runner de migraciones ordenado (preserva campos futuros)
     - Separación limpia entre claves sincronizables (Fase 2) y locales del equipo
     - API unificada: init, get, set, getLocal, setLocal, upsert, remove,
       subscribe, replaceAll, flush, getSyncPayload, getSchemaVersion
   ═════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const SCHEMA_VERSION = 1;
  const LOCAL_PREFIX = 'kury_local_';

  const SYNC_KEYS = [
    'nombre',
    'apariencia',
    'shortcuts',
    'notes',
    'tasks',
    'itinerario',
    'entradas',
    'cursos',
    'finPlan',
    'finCuotas',
    'finSuscripciones'
  ];

  const LOCAL_KEYS = [
    'fondo',
    'sidebarCollapsed',
    'forzarAnimaciones',
    'entradaActiva',
    'canalUpdate'
  ];

  let _state = { schemaVersion: SCHEMA_VERSION };
  let _ready = false;
  let _savingEnabled = false;
  let _migrated = false;
  let _persistAdapter = null;
  const _listeners = new Map(); // key -> Set<fn>

  function _nowIso() {
    return new Date().toISOString();
  }

  function _genId(pref) {
    return (pref || 'id_') + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
  }

  function _ensureEntityMeta(item, pref, fallbackIso) {
    if (!item || typeof item !== 'object') return item;
    if (!item.id) item.id = _genId(pref);
    if (!item.updatedAt) item.updatedAt = fallbackIso || _nowIso();
    return item;
  }

  // Migraciones ordenadas por versión (v0 -> v1, y futuro v1 -> v2...)
  const MIGRATIONS = {
    1: function migrateV0toV1(data) {
      const now = _nowIso();

      // Notes
      if (Array.isArray(data.notes)) {
        data.notes = data.notes.map(n => {
          if (!n || typeof n !== 'object') return n;
          _ensureEntityMeta(n, 'nt_', n.updatedAt || n.createdAt || now);
          return n;
        });
      }

      // Tasks (todo / doing / done)
      if (data.tasks && typeof data.tasks === 'object') {
        ['todo', 'doing', 'done'].forEach(col => {
          if (Array.isArray(data.tasks[col])) {
            data.tasks[col] = data.tasks[col].map(t => {
              if (!t || typeof t !== 'object') return t;
              _ensureEntityMeta(t, 'tk_', t.updatedAt || t.createdAt || now);
              return t;
            });
          }
        });
      }

      // Itinerario
      if (data.itinerario && typeof data.itinerario === 'object' && Array.isArray(data.itinerario.items)) {
        data.itinerario.items = data.itinerario.items.map(it => _ensureEntityMeta(it, 'it_', now));
      } else if (Array.isArray(data.itinerario)) {
        data.itinerario = data.itinerario.map(it => _ensureEntityMeta(it, 'it_', now));
      }

      // Cursos
      if (data.cursos && typeof data.cursos === 'object' && Array.isArray(data.cursos.carpetas)) {
        data.cursos.carpetas = data.cursos.carpetas.map(c => {
          _ensureEntityMeta(c, 'cur_', c.updatedAt || now);
          if (Array.isArray(c.videos)) {
            c.videos = c.videos.map(v => _ensureEntityMeta(v, 'vid_', v.updatedAt || now));
          }
          return c;
        });
      }

      // Accesos directos (secciones e ítems)
      if (data.shortcuts && typeof data.shortcuts === 'object' && Array.isArray(data.shortcuts.secciones)) {
        data.shortcuts.secciones = data.shortcuts.secciones.map(s => {
          _ensureEntityMeta(s, 'sec_', now);
          if (Array.isArray(s.items)) {
            s.items = s.items.map(it => _ensureEntityMeta(it, 'sc_', now));
          }
          return s;
        });
      }

      // Entradas (sesiones de trabajo)
      if (Array.isArray(data.entradas)) {
        data.entradas = data.entradas.map(e => _ensureEntityMeta(e, 'en_', e && e.fecha ? e.fecha : now));
      }

      // Finanzas: Cuotas y Suscripciones
      if (Array.isArray(data.finCuotas)) {
        data.finCuotas = data.finCuotas.map(c => _ensureEntityMeta(c, 'cuo_', now));
      }
      if (Array.isArray(data.finSuscripciones)) {
        data.finSuscripciones = data.finSuscripciones.map(s => _ensureEntityMeta(s, 'sub_', now));
      }

      // Bloque local por dispositivo (espejado con claves top-level por compatibilidad)
      if (!data._local || typeof data._local !== 'object') data._local = {};
      LOCAL_KEYS.forEach(k => {
        if (k in data && !(k in data._local)) {
          data._local[k] = data[k];
        } else if (k in data._local && !(k in data)) {
          data[k] = data._local[k];
        }
      });

      data.schemaVersion = 1;
      return data;
    }
  };

  function _runMigrations(raw) {
    const data = (raw && typeof raw === 'object') ? Object.assign({}, raw) : {};
    let current = Number(data.schemaVersion) || 0;
    let changed = false;

    if (current > SCHEMA_VERSION) {
      // Datos creados por una versión más nueva: preservar intactos sin degradar
      return { data, migrated: false };
    }

    while (current < SCHEMA_VERSION) {
      const next = current + 1;
      if (typeof MIGRATIONS[next] === 'function') {
        MIGRATIONS[next](data);
        changed = true;
      }
      current = next;
    }

    data.schemaVersion = Math.max(Number(data.schemaVersion) || 0, SCHEMA_VERSION);
    if (!data._local || typeof data._local !== 'object') data._local = {};
    return { data, migrated: changed };
  }

  function _emit(key, value) {
    const specific = _listeners.get(key);
    if (specific) {
      specific.forEach(fn => { try { fn(value, key); } catch (e) { console.error('Store listener error:', e); } });
    }
    if (key !== '*') {
      const wild = _listeners.get('*');
      if (wild) {
        wild.forEach(fn => { try { fn(_state, key); } catch (e) { console.error('Store listener error:', e); } });
      }
    }
  }

  function _lsGet(key) {
    try {
      const raw = global.localStorage && global.localStorage.getItem(LOCAL_PREFIX + key);
      return raw != null ? JSON.parse(raw) : undefined;
    } catch (_) {
      return undefined;
    }
  }

  function _lsSet(key, val) {
    try {
      if (!global.localStorage) return;
      if (val === undefined || val === null) global.localStorage.removeItem(LOCAL_PREFIX + key);
      else global.localStorage.setItem(LOCAL_PREFIX + key, JSON.stringify(val));
    } catch (_) {}
  }

  function _persistNow() {
    if (!_savingEnabled) return false;
    _state.schemaVersion = Math.max(Number(_state.schemaVersion) || 0, SCHEMA_VERSION);
    _state.updatedAt = _nowIso();
    if (typeof _persistAdapter === 'function') {
      return _persistAdapter(_state);
    }
    if (global.pywebview && global.pywebview.api && typeof global.pywebview.api.guardar === 'function') {
      return global.pywebview.api.guardar(_state);
    }
    return false;
  }

  const Store = {
    SCHEMA_VERSION,
    SYNC_KEYS: SYNC_KEYS.slice(),
    LOCAL_KEYS: LOCAL_KEYS.slice(),

    setPersistAdapter(fn) {
      _persistAdapter = typeof fn === 'function' ? fn : null;
    },

    setSavingEnabled(on) {
      _savingEnabled = !!on;
    },

    init(rawData) {
      const res = _runMigrations(rawData);
      _state = res.data;
      _migrated = res.migrated;
      _ready = true;

      // Recuperar entradaActiva desde localStorage si no estaba aún en datos.json
      if (!_state._local.entradaActiva) {
        const lsEnt = _lsGet('entradaActiva');
        if (lsEnt && typeof lsEnt === 'object' && lsEnt.estado && lsEnt.estado !== 'detenido') {
          _state._local.entradaActiva = lsEnt;
          _state.entradaActiva = lsEnt;
        }
      }
      _emit('*', _state);
      return { data: _state, migrated: _migrated };
    },

    isReady() {
      return _ready;
    },

    wasMigrated() {
      return _migrated;
    },

    getSchemaVersion() {
      return Number(_state.schemaVersion) || SCHEMA_VERSION;
    },

    get(key, fallback) {
      if (!key) return _state;
      return (key in _state && _state[key] !== undefined) ? _state[key] : fallback;
    },

    set(key, value, opts) {
      const o = opts || {};
      _state[key] = value;
      if (LOCAL_KEYS.includes(key)) {
        if (!_state._local) _state._local = {};
        _state._local[key] = value;
        _lsSet(key, value);
      }
      _emit(key, value);
      if (o.persist !== false) _persistNow();
      return value;
    },

    getLocal(key, fallback) {
      if (_state._local && key in _state._local && _state._local[key] !== undefined) {
        return _state._local[key];
      }
      if (key in _state && _state[key] !== undefined) {
        return _state[key];
      }
      const fromLs = _lsGet(key);
      return fromLs !== undefined ? fromLs : fallback;
    },

    setLocal(key, value, opts) {
      const o = opts || {};
      if (!_state._local) _state._local = {};
      _state._local[key] = value;
      _state[key] = value;
      _lsSet(key, value);
      _emit('local:' + key, value);
      _emit(key, value);
      if (o.persist !== false) _persistNow();
      return value;
    },

    upsert(collection, item, opts) {
      const o = opts || {};
      if (!Array.isArray(_state[collection])) _state[collection] = [];
      const arr = _state[collection];
      const copy = Object.assign({}, item);
      if (!copy.id) copy.id = _genId(collection.slice(0, 3) + '_');
      copy.updatedAt = _nowIso();
      if (copy.deleted === undefined) copy.deleted = false;
      const idx = arr.findIndex(x => x && x.id === copy.id);
      if (idx >= 0) arr[idx] = copy;
      else arr.unshift(copy);
      _emit(collection, arr);
      if (o.persist !== false) _persistNow();
      return copy;
    },

    remove(collection, id, opts) {
      const o = opts || {};
      if (!Array.isArray(_state[collection])) return false;
      const arr = _state[collection];
      const idx = arr.findIndex(x => x && x.id === id);
      if (idx < 0) return false;
      if (o.soft) {
        arr[idx] = Object.assign({}, arr[idx], { deleted: true, updatedAt: _nowIso() });
      } else {
        arr.splice(idx, 1);
      }
      _emit(collection, arr);
      if (o.persist !== false) _persistNow();
      return true;
    },

    subscribe(key, fn) {
      if (typeof fn !== 'function') return function () {};
      const k = key || '*';
      if (!_listeners.has(k)) _listeners.set(k, new Set());
      _listeners.get(k).add(fn);
      return function unsubscribe() {
        const set = _listeners.get(k);
        if (set) set.delete(fn);
      };
    },

    replaceAll(obj, opts) {
      const o = opts || {};
      if (obj && typeof obj === 'object') {
        Object.keys(obj).forEach(k => {
          _state[k] = obj[k];
          if (LOCAL_KEYS.includes(k)) {
            if (!_state._local) _state._local = {};
            _state._local[k] = obj[k];
          }
        });
      }
      _state.schemaVersion = Math.max(Number(_state.schemaVersion) || 0, SCHEMA_VERSION);
      _emit('*', _state);
      if (o.persist !== false) _persistNow();
      return _state;
    },

    snapshot() {
      return _state;
    },

    getSyncPayload() {
      const out = { schemaVersion: Store.getSchemaVersion(), updatedAt: _state.updatedAt || _nowIso() };
      SYNC_KEYS.forEach(k => {
        if (k in _state && _state[k] !== undefined) out[k] = _state[k];
      });
      return out;
    },

    flush() {
      return _persistNow();
    }
  };

  global.Store = Store;
})(window);
