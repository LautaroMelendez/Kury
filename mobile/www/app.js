/* ═════════════════════════════════════════════════════════════════════════
   KURY MOBILE — app.js (v1.1 Redesign + Bot + Finanzas + Bóveda Local)
   100% compatible con Kury Desktop, sync-client.js (Supabase) y Apps Script
   ═════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const COLORS = ['#38bdf8', '#a855f7', '#14b8a6', '#f59e0b', '#f43f5e', '#6366f1'];
  const DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
  const DIAS_CORTOS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
  const DIAS_INI = ['L', 'M', 'X', 'J', 'V', 'S', 'D'];
  const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

  const ENTRADA_ACTIVA_KEY = 'kury_mobile_entrada_activa_v1';
  const USER_EDITED_KEY = 'kury_mobile_user_edited_v1';
  const FIN_CFG_KEY = 'kury_mobile_fin_cfg_v1';
  const FIN_CACHE_KEY = 'kury_mobile_fin_cache_v1';
  const VAULT_KEY = 'kury_mobile_vault_v1';

  const FIN_CATS_DEFAULT = ['Sueldo', 'Freelance', 'Ventas', 'Comida', 'Transporte', 'Vivienda', 'Servicios', 'Salud', 'Educación', 'Ocio', 'Suscripciones', 'Ropa', 'Impuestos', 'Regalos', 'Transferencias', 'Otros'];
  const FIN_CUENTAS_DEFAULT = ['Mercado Pago', 'Banco', 'Efectivo', 'Tarjeta de crédito'];
  const FIN_MEDIOS_DEFAULT = ['Débito', 'Transferencia', 'QR', 'Efectivo', 'Crédito', 'Otro'];

  // ── SVGs lineales unificados (cero emojis) ──────────────────────────────
  const SVG = {
    edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>',
    chevDown: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>',
    chevUp: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M18 15l-6-6-6 6"/></svg>',
    arrowRight: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>',
    arrowLeft: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/></svg>',
    x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M18 6L6 18"/><path d="M6 6l12 12"/></svg>',
    pin: '<svg class="nt-pin-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>',
    star: '<svg viewBox="0 0 24 24" fill="currentColor" width="11" height="11"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
    user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>',
    eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>',
    eyeOff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>',
    note: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" width="12" height="12" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/></svg>',
    external: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" width="11" height="11" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>',
  };

  // ── Estado en memoria (Supabase) ────────────────────────────────────────
  let datos = {};
  let notes = [];
  let tasks = { todo: [], doing: [], done: [] };
  let itinerario = { items: [[], [], [], [], [], [], []], eventos: [], checks: {}, inicio: '' };
  let shortcuts = { secciones: [] };
  let entradas = [];
  let cursos = { carpetas: [], ultimo: null };

  // ── Estado UI & Navegación ──────────────────────────────────────────────
  let currentTab = 'dashboard';
  let currentSub = null;
  let subOriginTab = 'mas';

  let taskCol = 'todo';
  let taskFilter = 'all';
  let taskExpanded = {};
  let editingTask = null;

  let itinSemana = 0;
  let itinDia = (new Date().getDay() + 6) % 7;
  let itinExp = {};
  let itinColorSel = COLORS[0];
  let editingItin = null;
  let itinDaysSel = new Set([itinDia]);

  let noteFilter = 'all';
  let activeNoteId = null;
  let noteMode = 'edit';
  let noteSaveTimer = null;

  let scFilter = 'all';
  let editingSc = null;
  let editingSecId = null;
  let secColorSel = COLORS[0];

  let activeCursoId = null;
  let cursoVidFilter = 'todos';
  let editingCursoId = null;
  let cursoColorSel = COLORS[0];
  let editingVideoId = null;

  let enEstado = 'detenido';
  let enStartMs = null;
  let enBaseSeg = 0;
  let enInicioIso = '';
  let enTareasLive = [];
  let enTickTimer = null;
  let editingEntradaId = null;

  // Finanzas & Bot (Apps Script — Movimientos + Cuotas + Suscripciones + Plan)
  let finCfg = { url: '', token: '' };
  let finMovs = [];
  let finCuotas = [];
  let finSubs = [];
  let finPlan = { pct: { N: 50, D: 30, A: 20 }, base: 'ingresos', baseFija: 0, map: {} };
  let finListas = { categorias: [...FIN_CATS_DEFAULT], cuentas: [...FIN_CUENTAS_DEFAULT], medios: [...FIN_MEDIOS_DEFAULT], estados: ['Confirmado', 'Pendiente'] };
  let finLastFetch = '';
  let finLoading = false;
  let finSubView = 'movs';
  let finFilter = 'all';
  let finCuotasFilter = 'activas';
  let finSubsFilter = 'activas';
  let finPlanCfgOpen = false;
  let finYear = new Date().getFullYear();
  let finMonth = new Date().getMonth();
  let editingFinMovId = null;
  let editingFinCuotaId = null;
  let editingFinSubId = null;
  let activeDraftIndex = null;

  const PLAN_B = {
    N: { nombre: 'Necesidades', color: '#818cf8' },
    D: { nombre: 'Deseos', color: '#fbbf24' },
    A: { nombre: 'Ahorro', color: '#34d399' }
  };
  const PLAN_DEF = {
    N: ['comida', 'transporte', 'vivienda', 'servicios', 'salud', 'educacion', 'impuestos', 'alquiler'],
    D: ['ocio', 'suscripciones', 'ropa', 'regalos', 'otros', 'entretenimiento', 'credito'],
    A: ['ahorro', 'inversion', 'inversiones']
  };

  let botMessages = [];
  let botBusy = false;
  let botExpanded = false;
  let botPendingAttach = null;
  let widgetSyncTimer = null;
  let micRecording = false;
  let micCtx = null;
  let micStream = null;
  let micNode = null;
  let micChunks = [];
  let micSampleRate = 44100;

  // Contraseñas locales
  let pwUnlocked = false;
  let pwPinMem = '';
  let pwItems = [];
  let pwRevealed = {};
  let editingPwId = null;

  let confirmResolver = null;
  let toastTimer = null;
  let lastFocusSync = 0;

  // ── Utilidades base ─────────────────────────────────────────────────────
  const $ = id => document.getElementById(id);

  function nowIso() { return new Date().toISOString(); }

  function genId(pref) {
    return (pref || 'id_') + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }

  function esc(str) {
    const d = document.createElement('div');
    d.textContent = str == null ? '' : String(str);
    return d.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function validColor(c) {
    return /^#[0-9a-f]{3,8}$/i.test(c || '') ? c : COLORS[0];
  }

  function dateKey(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function parseKey(k) {
    const [y, m, d] = String(k).split('-').map(Number);
    return new Date(y, (m || 1) - 1, d || 1);
  }

  function daysBetween(a, b) {
    const [ya, ma, da] = a.split('-').map(Number);
    const [yb, mb, db] = b.split('-').map(Number);
    return Math.round((Date.UTC(yb, mb - 1, db) - Date.UTC(ya, ma - 1, da)) / 86400000);
  }

  function addDaysKey(k, delta) {
    const d = parseKey(k);
    d.setDate(d.getDate() + delta);
    return dateKey(d);
  }

  function isValidKey(s) {
    return typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) ? s : '';
  }

  function formatHMS(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    const h = String(Math.floor(s / 3600)).padStart(2, '0');
    const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
    const r = String(s % 60).padStart(2, '0');
    return `${h}:${m}:${r}`;
  }

  function formatHM(sec) {
    const s = Math.max(0, Math.floor(Number(sec) || 0));
    return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
  }

  function formatMoney(n, moneda) {
    const val = Number(n) || 0;
    const neg = val < 0;
    const abs = Math.abs(val).toFixed(2).split('.');
    const intFmt = abs[0].replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    const pref = moneda && moneda !== 'ARS' ? `${moneda} ` : '$ ';
    return `${neg ? '-' : ''}${pref}${intFmt},${abs[1]}`;
  }

  function inicioSemana(ref) {
    const d = new Date(ref);
    const day = d.getDay();
    const diff = (day === 0 ? -6 : 1) - day;
    d.setDate(d.getDate() + diff);
    d.setHours(0, 0, 0, 0);
    return d;
  }

  function esMismoDia(iso, ref) {
    const d = new Date(iso);
    return !isNaN(d.getTime()) &&
      d.getFullYear() === ref.getFullYear() &&
      d.getMonth() === ref.getMonth() &&
      d.getDate() === ref.getDate();
  }

  function showToast(msg) {
    const el = $('m-toast');
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 2400);
  }

  function copyToClipboard(text, label) {
    const str = String(text || '');
    if (!str) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(str).then(() => showToast(label || 'Copiado')).catch(() => fallbackCopy(str, label));
    } else {
      fallbackCopy(str, label);
    }
  }

  function fallbackCopy(str, label) {
    const ta = document.createElement('textarea');
    ta.value = str;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); showToast(label || 'Copiado'); } catch (_) {}
    ta.remove();
  }

  function openExternalUrl(rawUrl) {
    const s = String(rawUrl || '').trim();
    if (!s) return;
    const full = /^https?:\/\//i.test(s) ? s : 'https://' + s;
    global.open(full, '_blank', 'noopener');
  }

  function askConfirm(title, message, okText) {
    return new Promise(resolve => {
      confirmResolver = resolve;
      $('sh-cf-title').textContent = title || 'Confirmar';
      $('sh-cf-msg').textContent = message || '';
      $('sh-cf-ok').textContent = okText || 'Confirmar';
      openSheet('sheet-confirm');
    });
  }

  function resolveConfirm(val) {
    closeSheet('sheet-confirm');
    if (confirmResolver) {
      const r = confirmResolver;
      confirmResolver = null;
      r(!!val);
    }
  }

  // ── Normalizadores ──────────────────────────────────────────────────────
  function normNotes(arr) {
    return (Array.isArray(arr) ? arr : []).filter(n => n && typeof n === 'object').map(n => ({
      id: n.id || genId('nt_'),
      title: typeof n.title === 'string' ? n.title : '',
      body: typeof n.body === 'string' ? n.body : '',
      pinned: !!n.pinned,
      color: validColor(n.color),
      tag: typeof n.tag === 'string' ? n.tag.trim() : '',
      updatedAt: typeof n.updatedAt === 'string' ? n.updatedAt : '',
    }));
  }

  function normTasks(d) {
    const norm = t => ({
      id: (t && t.id) || genId('tk_'),
      title: String((t && t.title) || 'Sin título').trim() || 'Sin título',
      priority: ['high', 'med', 'low'].includes(t?.priority) ? t.priority : 'med',
      ...(t?.due ? { due: String(t.due) } : {}),
      notes: typeof t?.notes === 'string' ? t.notes : '',
      steps: Array.isArray(t?.steps) ? t.steps.filter(s => s && s.text).map(s => ({
        id: s.id || genId('tk_'),
        text: String(s.text),
        done: !!s.done,
      })) : [],
      prevCol: ['todo', 'doing'].includes(t?.prevCol) ? t.prevCol : 'todo',
      createdAt: typeof t?.createdAt === 'string' ? t.createdAt : '',
      updatedAt: typeof t?.updatedAt === 'string' ? t.updatedAt : '',
    });
    return {
      todo: (Array.isArray(d?.todo) ? d.todo : []).map(norm),
      doing: (Array.isArray(d?.doing) ? d.doing : []).map(norm),
      done: (Array.isArray(d?.done) ? d.done : []).map(norm),
    };
  }

  function normItin(d) {
    const base = it => ({
      id: it.id || genId('it_'),
      texto: it.texto || '',
      hora: it.hora || '',
      fin: it.fin || '',
      color: validColor(it.color),
      notas: it.notas || '',
      pasos: Array.isArray(it.pasos) ? it.pasos.filter(p => p && p.texto).map(p => ({ id: p.id || genId('ps_'), texto: String(p.texto) })) : [],
      hasta: isValidKey(it.hasta),
      excepciones: Array.isArray(it.excepciones) ? it.excepciones.filter(isValidKey) : [],
    });
    const items = Array.from({ length: 7 }, (_, i) =>
      (Array.isArray(d?.items?.[i]) ? d.items[i] : []).map(it => Object.assign(base(it), { desde: isValidKey(it.desde) }))
    );
    const eventos = (Array.isArray(d?.eventos) ? d.eventos : [])
      .filter(e => e && isValidKey(e.fecha))
      .map(e => Object.assign(base(e), {
        fecha: e.fecha,
        repite: ['no', '2sem', 'mes'].includes(e.repite) ? e.repite : 'no',
      }));
    const checks = (d?.checks && typeof d.checks === 'object') ? d.checks : {};
    const keys = Object.keys(checks).filter(isValidKey).sort();
    const inicio = isValidKey(d?.inicio) || keys[0] || dateKey(new Date());
    return { items, eventos, checks, inicio, updatedAt: d?.updatedAt || '' };
  }

  function normShortcuts(d) {
    const secs = Array.isArray(d?.secciones) ? d.secciones : [];
    return {
      secciones: secs.map((s, idx) => ({
        id: s?.id || genId('sec_'),
        nombre: String(s?.nombre || 'General').trim() || 'General',
        color: validColor(s?.color || COLORS[idx % COLORS.length]),
        collapsed: !!s?.collapsed,
        updatedAt: typeof s?.updatedAt === 'string' ? s.updatedAt : '',
        items: (Array.isArray(s?.items) ? s.items : [])
          .filter(it => it && (it.nombre || it.url))
          .map(it => {
            const rawU = String(it.url || '').trim();
            const fullU = rawU && !/^https?:\/\//i.test(rawU) ? 'https://' + rawU : rawU;
            return {
              id: it.id || genId('sc_'),
              nombre: String(it.nombre || fullU || 'Acceso').trim(),
              url: fullU,
              tipo: it.tipo === 'emoji' && it.emoji ? 'emoji' : 'favicon',
              emoji: typeof it.emoji === 'string' ? it.emoji : '',
              fav: !!it.fav,
            };
          }),
      })),
    };
  }

  function normCursos(d) {
    const carpetas = (Array.isArray(d?.carpetas) ? d.carpetas : []).map(c => ({
      id: c?.id || genId('cur_'),
      nombre: String(c?.nombre || 'Sin nombre').trim() || 'Sin nombre',
      color: validColor(c?.color),
      etiqueta: typeof c?.etiqueta === 'string' ? c.etiqueta.trim() : '',
      notas: typeof c?.notas === 'string' ? c.notas : '',
      updatedAt: typeof c?.updatedAt === 'string' ? c.updatedAt : '',
      videos: (Array.isArray(c?.videos) ? c.videos : [])
        .filter(v => v && typeof v.yt === 'string' && /^[\w-]{11}$/.test(v.yt))
        .map(v => ({
          id: v.id || genId('vid_'),
          yt: v.yt,
          titulo: typeof v.titulo === 'string' ? v.titulo : '',
          canal: typeof v.canal === 'string' ? v.canal : '',
          visto: !!v.visto,
          vistoEn: typeof v.vistoEn === 'string' ? v.vistoEn : '',
          notas: typeof v.notas === 'string' ? v.notas : '',
          progresoSeg: Number.isFinite(+v.progresoSeg) && +v.progresoSeg > 0 ? Math.floor(+v.progresoSeg) : 0,
          duracionSeg: Number.isFinite(+v.duracionSeg) && +v.duracionSeg > 0 ? Math.floor(+v.duracionSeg) : 0,
        })),
    }));
    return { carpetas, ultimo: d?.ultimo || null };
  }

  function normEntradas(arr) {
    return (Array.isArray(arr) ? arr : [])
      .filter(e => e && typeof e === 'object' && e.fecha)
      .map(e => ({
        id: e.id || genId('en_'),
        fecha: String(e.fecha),
        updatedAt: typeof e.updatedAt === 'string' ? e.updatedAt : String(e.fecha),
        duracionSeg: Math.max(0, Math.floor(Number(e.duracionSeg) || 0)),
        tareas: Array.isArray(e.tareas) ? e.tareas.map(String) : [],
      }))
      .sort((a, b) => new Date(b.fecha) - new Date(a.fecha));
  }

  function hydrateFromObject(raw) {
    const d = (raw && typeof raw === 'object') ? raw : {};
    datos = Object.assign({}, d);
    notes = normNotes(d.notes);
    tasks = normTasks(d.tasks);
    itinerario = normItin(d.itinerario);
    shortcuts = normShortcuts(d.shortcuts);
    entradas = normEntradas(d.entradas);
    cursos = normCursos(d.cursos);
  }

  function persistAll({ markEdited = true, schedule = true } = {}) {
    datos.notes = notes;
    datos.tasks = tasks;
    datos.itinerario = itinerario;
    datos.shortcuts = shortcuts;
    datos.entradas = entradas;
    datos.cursos = cursos;
    datos.updatedAt = nowIso();
    if (markEdited) {
      try { global.localStorage.setItem(USER_EDITED_KEY, '1'); } catch (_) {}
    }
    KurySyncClient.saveLocalDatos(datos, { schedule, touchMtime: markEdited });
    renderActiveViews();
    scheduleNativeSync();
  }

  // ── Navegación + Botón físico Atrás de Android ──────────────────────────
  function anyOpenSheetId() {
    const sheets = document.querySelectorAll('.m-sheet-backdrop');
    for (const s of sheets) {
      if (!s.hidden) return s.id;
    }
    return null;
  }

  function pushNavHistory() {
    try { global.history.pushState({ kuryNav: true }, ''); } catch (_) {}
  }

  function handleBackAction() {
    const lb = $('img-lightbox');
    if (lb && !lb.hidden) {
      closeImgLightbox();
      return true;
    }
    const openSheetId = anyOpenSheetId();
    if (openSheetId) {
      if (openSheetId === 'sheet-confirm') resolveConfirm(false);
      else if (openSheetId === 'sheet-entrada-fin') timerCancelFinish();
      else closeSheet(openSheetId);
      return true;
    }
    if (!$('nt-screen').hidden) {
      closeNoteEditor();
      return true;
    }
    if (botExpanded) {
      exitBotExpanded();
      return true;
    }
    if (currentSub === 'curso-detalle') {
      currentSub = 'cursos';
      updateShellNavigation();
      return true;
    }
    if (currentSub) {
      currentSub = null;
      currentTab = subOriginTab || 'mas';
      updateShellNavigation();
      return true;
    }
    if (currentTab !== 'dashboard') {
      currentTab = 'dashboard';
      updateShellNavigation();
      return true;
    }
    return false;
  }

  global.addEventListener('popstate', () => { handleBackAction(); });

  function bindCapacitorBack() {
    const capApp = global.Capacitor && global.Capacitor.Plugins && global.Capacitor.Plugins.App;
    if (capApp && typeof capApp.addListener === 'function') {
      capApp.addListener('backButton', () => {
        const handled = handleBackAction();
        if (!handled && typeof capApp.exitApp === 'function') capApp.exitApp();
      });
    }
  }

  function switchTab(tab) {
    if (!$('nt-screen').hidden) flushNoteSave();
    if (botExpanded && tab !== 'dashboard') exitBotExpanded();
    if (tab !== currentTab || currentSub !== null) pushNavHistory();
    currentTab = tab;
    currentSub = null;
    updateShellNavigation();
    if (tab === 'finanzas' && finIsConfigured() && !finMovs.length && !finLoading) {
      finLoad(false);
    }
  }

  function openSub(sub) {
    if (botExpanded) exitBotExpanded();
    pushNavHistory();
    if (!currentSub) subOriginTab = currentTab;
    currentSub = sub;
    updateShellNavigation();
  }

  function updateShellNavigation() {
    const titles = {
      dashboard: 'Kury',
      itinerario: 'Itinerario',
      finanzas: 'Finanzas',
      notas: 'Notas',
      mas: 'Más',
    };
    const subTitles = {
      tareas: 'Tareas',
      passwords: 'Contraseñas',
      accesos: 'Accesos',
      cursos: 'Cursos',
      'curso-detalle': (cursos.carpetas.find(c => c.id === activeCursoId)?.nombre) || 'Curso',
      entrada: 'Jornada',
      cuenta: 'Cuenta',
    };

    const activeViewId = currentSub ? `view-sub-${currentSub}` : `view-${currentTab}`;
    document.querySelectorAll('.m-view').forEach(v => {
      v.classList.toggle('active', v.id === activeViewId);
    });

    const navTab = currentSub ? 'mas' : currentTab;
    document.querySelectorAll('.m-nav-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.tab === navTab);
    });

    const showBack = currentSub !== null;
    if ($('hdr-back-btn')) $('hdr-back-btn').hidden = !showBack;
    if ($('hdr-logo-box')) $('hdr-logo-box').hidden = showBack;
    $('hdr-title').textContent = currentSub ? (subTitles[currentSub] || 'Kury') : (titles[currentTab] || 'Kury');

    $('m-main').scrollTop = 0;
    renderActiveViews();
  }

  function openSheet(id) {
    const el = $(id);
    if (!el) return;
    pushNavHistory();
    el.hidden = false;
  }

  function closeSheet(id) {
    const el = $(id);
    if (el) el.hidden = true;
  }

  function renderSwatches(containerId, selectedColor, onSelect) {
    const cont = $(containerId);
    if (!cont) return;
    cont.innerHTML = '';
    COLORS.forEach(c => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'swatch-btn' + (c.toLowerCase() === selectedColor.toLowerCase() ? ' sel' : '');
      b.style.setProperty('--c', c);
      b.onclick = () => onSelect(c);
      cont.appendChild(b);
    });
  }

  function renderActiveViews() {
    renderDashboard();
    if (currentTab === 'itinerario' && !currentSub) renderItinerario();
    if (currentTab === 'finanzas' && !currentSub) renderFinanzas();
    if (currentTab === 'notas' && !currentSub) renderNotas();
    if (currentTab === 'mas' && !currentSub) renderMasHub();
    if (currentSub === 'tareas') renderTareas();
    if (currentSub === 'passwords') renderPasswordsView();
    if (currentSub === 'accesos') renderAccesos();
    if (currentSub === 'cursos') renderCursos();
    if (currentSub === 'curso-detalle') renderCursoDetalle();
    if (currentSub === 'entrada') renderEntradaSub();
    if (currentSub === 'cuenta') renderCuentaSub();
  }

  // ── TAB CENTRO: DASHBOARD ───────────────────────────────────────────────
  function saludoActual() {
    const h = new Date().getHours();
    if (h >= 5 && h < 12) return 'Buen día';
    if (h >= 12 && h < 20) return 'Buenas tardes';
    return 'Buenas noches';
  }

  function updateDashClock() {
    const el = $('dash-clock');
    if (!el) return;
    const now = new Date();
    let h = now.getHours();
    const m = String(now.getMinutes()).padStart(2, '0');
    const ap = h >= 12 ? 'PM' : 'AM';
    h = h % 12 || 12;
    el.textContent = `${h}:${m} ${ap}`;
  }

  function renderDashboard() {
    const now = new Date();
    updateDashClock();
    const nombre = (typeof datos.nombre === 'string' && datos.nombre.trim()) ? `, ${datos.nombre.trim()}` : '';
    $('hoy-greet').textContent = `${saludoActual()}${nombre}`;

    const diasSem = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'];
    const pendTk = tasks.todo.length + tasks.doing.length;
    const hoyK = dateKey(now);
    const acts = itinOrdered(itinActivitiesOf(hoyK));
    const hechos = new Set(itinerario.checks[hoyK] || []);
    const pendAct = acts.filter(a => !hechos.has(a.id)).length;

    const metaParts = [`${diasSem[now.getDay()]}, ${now.getDate()} de ${MESES[now.getMonth()]}`];
    if (pendTk > 0) metaParts.push(`${pendTk} ${pendTk === 1 ? 'tarea pendiente' : 'tareas pendientes'}`);
    else if (pendAct > 0) metaParts.push(`${pendAct} ${pendAct === 1 ? 'actividad hoy' : 'actividades hoy'}`);
    $('hoy-date').textContent = metaParts.join(' · ');

    const iniSem = inicioSemana(now);
    const liveSeg = timerCurrentSec();
    let sHoy = enEstado !== 'detenido' ? liveSeg : 0;
    let sSem = sHoy;
    entradas.forEach(e => {
      const f = new Date(e.fecha);
      if (isNaN(f.getTime())) return;
      if (esMismoDia(e.fecha, now)) sHoy += e.duracionSeg || 0;
      if (f >= iniSem) sSem += e.duracionSeg || 0;
    });
    $('hoy-hrs-dia').textContent = formatHM(sHoy);
    $('hoy-hrs-sem').textContent = formatHM(sSem);
    syncTimerUI();

    renderDashFinanzas(now);

    const hechasCnt = acts.length - pendAct;
    $('hoy-itin-sub').textContent = acts.length ? `${hechasCnt}/${acts.length} hoy` : 'Libre hoy';
    const itinBox = $('hoy-itin-list');
    itinBox.innerHTML = '';
    if (!acts.length) {
      itinBox.innerHTML = '<div style="font-size:12.5px;color:var(--text-3);padding:4px 0">Nada programado para hoy</div>';
    } else {
      const nowMin = now.getHours() * 60 + now.getMinutes();
      acts.slice(0, 5).forEach(a => {
        const done = hechos.has(a.id);
        const row = document.createElement('div');
        row.className = 'm-mini-item' + (done ? ' done' : '');
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.className = 'm-cb sm';
        cb.checked = done;
        cb.onchange = () => itinToggleCheck(hoyK, a.id);

        const dot = document.createElement('span');
        dot.className = 'm-dot';
        dot.style.setProperty('--c', a.color);

        const txt = document.createElement('span');
        txt.className = 'm-mini-txt';
        txt.textContent = a.texto;
        txt.onclick = () => switchTab('itinerario');

        row.appendChild(cb);
        row.appendChild(dot);
        row.appendChild(txt);

        if (a.hora) {
          const b = document.createElement('span');
          const mIni = timeToMin(a.hora);
          const mFin = a.fin ? timeToMin(a.fin) : null;
          const enCurso = !done && mFin !== null && mIni <= nowMin && nowMin < mFin;
          b.className = 'm-pill-tag' + (enCurso ? ' now' : '');
          b.textContent = enCurso ? 'Ahora' : a.hora;
          row.appendChild(b);
        }
        itinBox.appendChild(row);
      });
    }

    const nTodo = tasks.todo.length;
    const nDoing = tasks.doing.length;
    const nDone = tasks.done.length;
    $('hoy-tk-sub').textContent = `${nDone} ${nDone === 1 ? 'lista' : 'listas'}`;
    $('hoy-tk-big').textContent = String(pendTk);
    $('hoy-tk-big-lbl').textContent = pendTk === 1 ? 'pendiente' : 'pendientes';
    $('hoy-bar-todo').style.flex = String(nTodo);
    $('hoy-bar-doing').style.flex = String(nDoing);
    $('hoy-bar-done').style.flex = String(nDone);

    $('hoy-tk-legend').innerHTML = `
      <span><i class="m-dot" style="--c:#ef4444"></i><b>${nTodo}</b> por hacer</span>
      <span><i class="m-dot" style="--c:#f59e0b"></i><b>${nDoing}</b> en curso</span>
      <span><i class="m-dot" style="--c:#22c55e"></i><b>${nDone}</b> listas</span>`;

    const ordenPrio = { high: 0, med: 1, low: 2 };
    const prioColors = { high: '#ef4444', med: '#f59e0b', low: '#22c55e' };
    const candidatas = [
      ...tasks.doing.map(t => ({ t, col: 'doing' })),
      ...tasks.todo.map(t => ({ t, col: 'todo' })),
    ].sort((a, b) => {
      const ua = (a.t.due && a.t.due <= hoyK) ? 0 : 1;
      const ub = (b.t.due && b.t.due <= hoyK) ? 0 : 1;
      return (ua - ub) || ((ordenPrio[a.t.priority] ?? 1) - (ordenPrio[b.t.priority] ?? 1));
    });

    const tkBox = $('hoy-tk-list');
    tkBox.innerHTML = '';
    if (!candidatas.length) {
      tkBox.innerHTML = '<div style="font-size:12.5px;color:var(--text-3);padding:4px 0">Sin tareas pendientes</div>';
    } else {
      candidatas.slice(0, 4).forEach(({ t, col }) => {
        const row = document.createElement('div');
        row.className = 'm-mini-item';
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.className = 'm-cb sm';
        cb.onchange = () => toggleTaskDone(col, t.id);

        const dot = document.createElement('span');
        dot.className = 'm-dot';
        dot.style.setProperty('--c', prioColors[t.priority] || '#f59e0b');

        const txt = document.createElement('span');
        txt.className = 'm-mini-txt';
        txt.textContent = t.title;
        txt.onclick = () => openTaskSheet({ col, id: t.id });

        row.appendChild(cb);
        row.appendChild(dot);
        row.appendChild(txt);

        const ven = taskDueBadge(t.due);
        if (ven) {
          const b = document.createElement('span');
          b.className = 'm-pill-tag ' + ven.cls;
          b.textContent = ven.txt;
          row.appendChild(b);
        }
        tkBox.appendChild(row);
      });
    }

    renderBotThread();
  }

  function renderDashFinanzas(now) {
    const ok = finIsConfigured();
    $('dash-fin-connected').hidden = !ok;
    $('dash-fin-unconfigured').hidden = ok;
    if (!ok) return;

    const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    let ing = 0, gas = 0;
    finMovs.forEach(m => {
      if (String(m.fecha || '').slice(0, 7) !== ym) return;
      if ((m.moneda || 'ARS') !== 'ARS') return;
      if ((m.estado || 'Confirmado') !== 'Confirmado') return;
      if (m.tipo === 'Ingreso') ing += Number(m.monto) || 0;
      else if (m.tipo === 'Gasto') gas += Number(m.monto) || 0;
    });
    const bal = ing - gas;
    const balEl = $('dash-fin-bal');
    balEl.textContent = formatMoney(bal, 'ARS');
    balEl.classList.toggle('neg', bal < 0);
    $('dash-fin-sub').textContent = `Balance de ${MESES[now.getMonth()]}`;
    $('dash-fin-in').textContent = `↑ ${formatMoney(ing, 'ARS')}`;
    $('dash-fin-out').textContent = `↓ ${formatMoney(gas, 'ARS')}`;
  }

  // ── BOT / AGENTE KURY v2 TURBO (Multi-módulo + Contexto vivo + Aprobar audio) ──
  let botHistory = [];
  let botActionMap = {};
  let pendingEditActionRef = null;

  function updateViewportHeight() {
    const vv = global.visualViewport;
    if (vv) {
      document.documentElement.style.setProperty('--vv-h', Math.round(vv.height) + 'px');
      document.documentElement.style.setProperty('--vv-top', Math.max(0, Math.round(vv.offsetTop)) + 'px');
    } else {
      document.documentElement.style.setProperty('--vv-h', global.innerHeight + 'px');
      document.documentElement.style.setProperty('--vv-top', '0px');
    }
    if (botExpanded) {
      const th = $('bot-thread');
      if (th && !th.hidden) th.scrollTop = th.scrollHeight;
    }
  }

  function enterBotExpanded(focusInp) {
    if (currentTab !== 'dashboard' || currentSub !== null) switchTab('dashboard');
    if (!botExpanded) {
      botExpanded = true;
      pushNavHistory();
      document.body.classList.add('bot-expanded');
      $('dash-bot-panel')?.classList.add('expanded');
      if ($('bot-expanded-hdr')) $('bot-expanded-hdr').hidden = false;
      updateViewportHeight();
    }
    renderBotThread();
    if (focusInp) {
      setTimeout(() => { $('bot-input')?.focus(); updateViewportHeight(); }, 40);
    }
  }

  function exitBotExpanded() {
    if (!botExpanded) return;
    botExpanded = false;
    document.body.classList.remove('bot-expanded');
    $('dash-bot-panel')?.classList.remove('expanded');
    if ($('bot-expanded-hdr')) $('bot-expanded-hdr').hidden = true;
    try { $('bot-input')?.blur(); } catch (_) {}
    renderBotThread();
  }

  function onBotInputFocus() {
    enterBotExpanded(false);
    setTimeout(updateViewportHeight, 120);
  }

  function onBotInputTyping() {
    if (!botExpanded && ($('bot-input')?.value || '').length > 0) {
      enterBotExpanded(false);
    }
  }

  function openImgLightbox(src) {
    if (!src) return;
    const lb = $('img-lightbox');
    const im = $('img-lightbox-img');
    if (!lb || !im) return;
    pushNavHistory();
    im.src = src;
    lb.hidden = false;
  }

  function closeImgLightbox() {
    const lb = $('img-lightbox');
    if (lb) lb.hidden = true;
    const im = $('img-lightbox-img');
    if (im) im.removeAttribute('src');
  }

  function renderAttachmentPreview() {
    const box = $('bot-attach-preview');
    if (!box) return;
    if (!botPendingAttach) {
      box.hidden = true;
      $('bot-attach-img')?.removeAttribute('src');
      return;
    }
    box.hidden = false;
    const img = $('bot-attach-img');
    const pdf = $('bot-attach-pdf');
    if (botPendingAttach.isImg && botPendingAttach.previewUrl) {
      img.src = botPendingAttach.previewUrl;
      img.hidden = false;
      if (pdf) pdf.hidden = true;
    } else {
      img.hidden = true;
      img.removeAttribute('src');
      if (pdf) pdf.hidden = false;
    }
    if ($('bot-attach-name')) $('bot-attach-name').textContent = botPendingAttach.name || 'Archivo adjunto';
  }

  function botRemoveAttachment() {
    botPendingAttach = null;
    renderAttachmentPreview();
  }

  function focusBotInput() { enterBotExpanded(true); }
  function clearBotChat() {
    botMessages = [];
    botHistory = [];
    botActionMap = {};
    botRemoveAttachment();
    renderBotThread();
  }

  function setBotBusy(flag, label) {
    botBusy = !!flag;
    const orb = $('bot-orb');
    const expOrb = $('bot-exp-orb');
    if (orb) orb.classList.toggle('busy', botBusy);
    if (expOrb) expOrb.classList.toggle('busy', botBusy);
    const txt = botBusy ? (label || 'Pensando...') : (micRecording ? 'Grabando nota de voz... tocá el micrófono para enviar' : 'Preguntame lo que quieras');
    if ($('bot-orb-lbl')) $('bot-orb-lbl').textContent = txt;
    if ($('bot-status-lbl')) $('bot-status-lbl').textContent = botBusy ? (label || 'Pensando...') : '';
    if ($('bot-exp-status')) $('bot-exp-status').textContent = botBusy ? (label || 'Pensando...') : (micRecording ? 'Grabando nota de voz...' : (botMessages.length ? 'En línea' : 'Preguntame lo que quieras'));
    if ($('bot-send-btn')) $('bot-send-btn').disabled = botBusy;
  }

  function renderBotMd(raw) {
    const src = String(raw || '').trim();
    if (!src) return '';
    const lines = src.split('\n');
    const out = [];
    let inCode = false, codeBuf = [], listBuf = [];
    const flushL = () => { if (listBuf.length) { out.push('<ul>' + listBuf.join('') + '</ul>'); listBuf = []; } };
    lines.forEach(line => {
      if (line.trim().startsWith('```')) {
        flushL();
        if (inCode) { out.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`); codeBuf = []; inCode = false; }
        else inCode = true;
        return;
      }
      if (inCode) { codeBuf.push(line); return; }
      const mLi = line.match(/^\s*[-*•]\s+(.*)$/);
      if (mLi) { listBuf.push(`<li>${inlineMd(mLi[1])}</li>`); return; }
      flushL();
      if (!line.trim()) return;
      if (/^###?\s+/.test(line)) { out.push(`<p><b>${inlineMd(line.replace(/^###?\s+/, ''))}</b></p>`); return; }
      out.push(`<p>${inlineMd(line)}</p>`);
    });
    flushL();
    if (inCode && codeBuf.length) out.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`);
    return `<div class="bot-md">${out.join('')}</div>`;
  }

  function buildMobileWorkspaceContext() {
    const now = new Date();
    const iniSem = inicioSemana(now);
    const liveSeg = enEstado !== 'detenido' ? timerCurrentSec() : 0;
    let sHoy = liveSeg, sSem = liveSeg;
    entradas.forEach(e => {
      const f = new Date(e.fecha);
      if (isNaN(f.getTime())) return;
      if (esMismoDia(e.fecha, now)) sHoy += e.duracionSeg || 0;
      if (f >= iniSem) sSem += e.duracionSeg || 0;
    });

    const mapT = t => ({
      id: t.id,
      titulo: t.title,
      prioridad: t.priority || 'med',
      vence: t.due || '',
      pasos: Array.isArray(t.steps) && t.steps.length ? `${t.steps.filter(s => s.done).length}/${t.steps.length}` : '',
      notas: (t.notes || '').slice(0, 90),
    });

    const diasSem = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'];
    const itinProx = [];
    for (let d = 0; d < 7; d++) {
      const fd = new Date(now);
      fd.setHours(0, 0, 0, 0);
      fd.setDate(fd.getDate() + d);
      const k = dateKey(fd);
      const hd = new Set(itinerario.checks[k] || []);
      const acts = itinOrdered(itinActivitiesOf(k)).slice(0, 12).map(a => ({
        id: a.id, texto: a.texto, hora: a.hora || '', fin: a.fin || '',
        hecha: hd.has(a.id), pasos: (a.pasos || []).slice(0, 6).map(p => p.texto),
      }));
      itinProx.push({ fecha: k, dia: diasSem[fd.getDay()], actividades: acts });
    }

    return {
      usuario: (typeof datos.nombre === 'string' && datos.nombre.trim()) ? datos.nombre.trim() : '',
      jornada: {
        estado: enEstado,
        actual_hm: enEstado !== 'detenido' ? formatHM(liveSeg) : '',
        hoy_hm: formatHM(sHoy),
        semana_hm: formatHM(sSem),
        tareas_vivo: enTareasLive.slice(0, 6),
      },
      tareas: {
        doing: (tasks.doing || []).slice(0, 20).map(mapT),
        todo: (tasks.todo || []).slice(0, 25).map(mapT),
        done_recientes: (tasks.done || []).slice(0, 6).map(t => ({ titulo: t.title })),
      },
      itinerario: itinProx,
      notas: notesSorted().slice(0, 14).map(n => ({
        id: n.id, titulo: n.title || 'Sin título', etiqueta: n.tag || '',
        fijada: !!n.pinned, extracto: (n.body || '').slice(0, 150),
      })),
      cursos: (cursos.carpetas || []).slice(0, 10).map(c => ({
        nombre: c.nombre,
        progreso: `${(c.videos || []).filter(v => v.visto).length}/${(c.videos || []).length}`,
      })),
    };
  }

  function pushBotHistory(rol, texto) {
    const t = String(texto || '').trim();
    if (!t) return;
    botHistory.push({ rol, texto: t.slice(0, 1000) });
    if (botHistory.length > 10) botHistory = botHistory.slice(-10);
  }

  function describeAgentAction(a) {
    const prioMap = { high: 'Alta', med: 'Media', low: 'Baja' };
    if (a.tipo === 'crear_tarea') {
      const m = [`Prioridad ${prioMap[a.prioridad] || 'Media'}`, a.columna === 'doing' ? 'En curso' : 'Por hacer'];
      if (a.fecha_limite) m.push(`Vence ${a.fecha_limite}`);
      let meta = m.join(' · ');
      if (Array.isArray(a.subtareas) && a.subtareas.length) meta += `\nPasos: ${a.subtareas.join(' · ')}`;
      if (a.notas) meta += `\n${a.notas}`;
      return { kind: 'Tarea', title: a.titulo, meta };
    }
    if (a.tipo === 'actualizar_tarea') {
      const op = { completar: 'Completar tarea', en_progreso: 'Mover a En curso', por_hacer: 'Mover a Por hacer', agregar_subtareas: 'Sumar subtareas', editar: 'Actualizar tarea' };
      return { kind: 'Tarea', title: op[a.operacion] || 'Actualizar tarea', meta: a.busqueda_titulo || a.id_tarea || '' };
    }
    if (a.tipo === 'crear_actividad_itinerario') {
      const hr = a.hora ? (a.fin ? `${a.hora}–${a.fin}` : a.hora) : 'Todo el día';
      const rep = a.repite === 'dias' ? 'Semanal' : a.repite === '2sem' ? 'Quincenal' : a.repite === 'mes' ? 'Mensual' : a.fecha;
      let meta = `${rep} · ${hr}`;
      if (Array.isArray(a.pasos) && a.pasos.length) meta += `\nPasos: ${a.pasos.join(' · ')}`;
      return { kind: 'Itinerario', title: a.texto, meta };
    }
    if (a.tipo === 'marcar_actividad_itinerario') {
      return { kind: 'Itinerario', title: `${a.completada !== false ? 'Completar' : 'Reabrir'}: ${a.busqueda_texto || a.id_actividad}`, meta: a.fecha || '' };
    }
    if (a.tipo === 'crear_nota') {
      return { kind: 'Nota', title: a.titulo, meta: (a.etiqueta ? `[${a.etiqueta}] ` : '') + (a.contenido_markdown || '').slice(0, 130) };
    }
    if (a.tipo === 'agregar_a_nota') {
      return { kind: 'Nota', title: `Agregar a «${a.busqueda_titulo || a.id_nota || 'Nota'}»`, meta: (a.contenido_markdown || '').slice(0, 130) };
    }
    if (a.tipo === 'controlar_jornada') {
      return { kind: 'Jornada', title: `Jornada: ${a.operacion}`, meta: a.texto_tarea || '' };
    }
    return { kind: 'Acción', title: a.tipo, meta: '' };
  }

  function applyAgentActionReal(a) {
    const now = nowIso();
    if (a.tipo === 'crear_tarea') {
      const col = a.columna === 'doing' ? 'doing' : 'todo';
      const item = {
        id: genId('tk_'),
        title: a.titulo,
        priority: ['high', 'med', 'low'].includes(a.prioridad) ? a.prioridad : 'med',
        ...(a.fecha_limite ? { due: a.fecha_limite } : {}),
        notes: a.notas || '',
        steps: (a.subtareas || []).map(txt => ({ id: genId('tk_'), text: txt, done: false })),
        prevCol: col,
        createdAt: now,
        updatedAt: now,
      };
      tasks[col].unshift(item);
      persistAll();
      return () => { tasks[col] = tasks[col].filter(x => x.id !== item.id); persistAll(); };
    }

    if (a.tipo === 'actualizar_tarea') {
      const q = String(a.busqueda_titulo || '').toLowerCase().trim();
      let hitCol = null, hitIdx = -1;
      for (const c of ['doing', 'todo', 'done']) {
        const idx = tasks[c].findIndex(t => (a.id_tarea && t.id === a.id_tarea) || (q && t.title.toLowerCase().includes(q)));
        if (idx >= 0) { hitCol = c; hitIdx = idx; break; }
      }
      if (!hitCol || hitIdx < 0) return null;
      const snap = JSON.parse(JSON.stringify(tasks));
      const t = tasks[hitCol][hitIdx];
      t.updatedAt = now;
      if (a.prioridad) t.priority = a.prioridad;
      if (a.fecha_limite) t.due = a.fecha_limite;
      if (Array.isArray(a.subtareas) && a.subtareas.length) {
        a.subtareas.forEach(st => t.steps.push({ id: genId('tk_'), text: st, done: false }));
      }
      if (a.operacion === 'completar' && hitCol !== 'done') {
        t.prevCol = hitCol;
        tasks.done.unshift(tasks[hitCol].splice(hitIdx, 1)[0]);
      } else if (a.operacion === 'en_progreso' && hitCol !== 'doing') {
        tasks.doing.unshift(tasks[hitCol].splice(hitIdx, 1)[0]);
      } else if (a.operacion === 'por_hacer' && hitCol !== 'todo') {
        tasks.todo.unshift(tasks[hitCol].splice(hitIdx, 1)[0]);
      }
      persistAll();
      return () => { tasks = snap; persistAll(); };
    }

    if (a.tipo === 'crear_actividad_itinerario') {
      const snap = JSON.parse(JSON.stringify(itinerario));
      const mkP = () => (a.pasos || []).map(p => ({ id: genId('ps_'), texto: p }));
      const colHex = validColor(a.color);
      const fKey = isValidKey(a.fecha) || dateKey(new Date());
      if (a.repite === 'dias') {
        const dias = (Array.isArray(a.dias_semana) && a.dias_semana.length)
          ? a.dias_semana
          : [((parseKey(fKey).getDay() + 6) % 7)];
        dias.forEach(d => {
          if (d >= 0 && d < 7) {
            itinerario.items[d].push({ id: genId('it_'), texto: a.texto, hora: a.hora || '', fin: a.fin || '', notas: a.notas || '', color: colHex, pasos: mkP(), desde: fKey, hasta: '', excepciones: [] });
          }
        });
      } else {
        itinerario.eventos.push({ id: genId('ev_'), texto: a.texto, hora: a.hora || '', fin: a.fin || '', notas: a.notas || '', color: colHex, pasos: mkP(), fecha: fKey, repite: ['2sem', 'mes'].includes(a.repite) ? a.repite : 'no', hasta: '', excepciones: [] });
      }
      itinerario.updatedAt = now;
      persistAll();
      return () => { itinerario = snap; persistAll(); };
    }

    if (a.tipo === 'marcar_actividad_itinerario') {
      const fKey = isValidKey(a.fecha) || dateKey(new Date());
      const q = String(a.busqueda_texto || '').toLowerCase().trim();
      const hit = itinActivitiesOf(fKey).find(x => (a.id_actividad && x.id === a.id_actividad) || (q && x.texto.toLowerCase().includes(q)));
      if (!hit) return null;
      const snap = JSON.parse(JSON.stringify(itinerario));
      const set = new Set(itinerario.checks[fKey] || []);
      if (a.completada !== false) set.add(hit.id); else set.delete(hit.id);
      if (set.size) itinerario.checks[fKey] = [...set]; else delete itinerario.checks[fKey];
      if (Array.isArray(a.agregar_pasos) && a.agregar_pasos.length) {
        a.agregar_pasos.forEach(p => hit.pasos.push({ id: genId('ps_'), texto: p }));
      }
      itinerario.updatedAt = now;
      persistAll();
      return () => { itinerario = snap; persistAll(); };
    }

    if (a.tipo === 'crear_nota') {
      const n = { id: genId('nt_'), title: a.titulo || 'Nota', body: a.contenido_markdown || '', pinned: !!a.fijada, color: validColor(a.color), tag: a.etiqueta || '', updatedAt: now };
      notes.unshift(n);
      persistAll();
      return () => { notes = notes.filter(x => x.id !== n.id); persistAll(); };
    }

    if (a.tipo === 'agregar_a_nota') {
      const q = String(a.busqueda_titulo || '').toLowerCase().trim();
      const target = (a.id_nota && notes.find(n => n.id === a.id_nota)) || notes.find(n => q && (n.title || '').toLowerCase().includes(q)) || notes[0];
      if (!target) return null;
      const prev = target.body;
      target.body = (prev ? prev.trimEnd() + '\n\n' : '') + (a.contenido_markdown || '');
      target.updatedAt = now;
      persistAll();
      return () => { target.body = prev; target.updatedAt = nowIso(); persistAll(); };
    }

    if (a.tipo === 'controlar_jornada') {
      if (a.operacion === 'iniciar' && enEstado === 'detenido') timerToggle();
      else if (a.operacion === 'pausar' && enEstado === 'corriendo') timerToggle();
      else if (a.operacion === 'reanudar' && enEstado === 'pausado') timerToggle();
      else if (a.operacion === 'anotar_tarea' && a.texto_tarea) {
        if (enEstado === 'detenido') timerToggle();
        enTareasLive.push(a.texto_tarea);
        saveActiveTimerLocal();
      }
      return null;
    }
    return null;
  }

  function botApproveAction(uid) {
    const reg = botActionMap[uid];
    if (!reg || reg.state !== 'pending') return;
    reg.undoFn = applyAgentActionReal(reg.act);
    reg.state = 'applied';
    renderBotThread();
    showToast('Aprobado y guardado');
  }

  function botApproveAllMsg(msgIdx) {
    const m = botMessages[msgIdx];
    if (!m || !Array.isArray(m.uids)) return;
    let cnt = 0;
    m.uids.forEach(uid => {
      const reg = botActionMap[uid];
      if (reg && reg.state === 'pending') {
        reg.undoFn = applyAgentActionReal(reg.act);
        reg.state = 'applied';
        cnt++;
      }
    });
    renderBotThread();
    if (cnt) showToast(`${cnt} pendientes aprobados`);
  }

  function botDiscardAction(uid) {
    const reg = botActionMap[uid];
    if (!reg || reg.state !== 'pending') return;
    reg.state = 'discarded';
    renderBotThread();
  }

  function botUndoAction(uid) {
    const reg = botActionMap[uid];
    if (!reg || reg.state !== 'applied' || !reg.undoFn) return;
    try { reg.undoFn(); } catch (_) {}
    reg.undoFn = null;
    reg.state = 'undone';
    renderBotThread();
    showToast('Acción deshecha');
  }

  function botEditPendingAction(uid) {
    const reg = botActionMap[uid];
    if (!reg || reg.state !== 'pending') return;
    const a = reg.act;
    if (a.tipo === 'crear_tarea') {
      openTaskSheet(null);
      $('sh-tk-title').value = a.titulo || '';
      $('sh-tk-prio').value = a.prioridad || 'med';
      $('sh-tk-col').value = a.columna === 'doing' ? 'doing' : 'todo';
      $('sh-tk-due').value = a.fecha_limite || '';
      $('sh-tk-steps').value = (a.subtareas || []).join('\n');
      $('sh-tk-notes').value = a.notas || '';
      pendingEditActionRef = uid;
    } else if (a.tipo === 'crear_actividad_itinerario') {
      openItinSheet(null);
      $('sh-it-texto').value = a.texto || '';
      $('sh-it-hora').value = a.hora || '';
      $('sh-it-fin').value = a.fin || '';
      $('sh-it-pasos').value = (a.pasos || []).join('\n');
      $('sh-it-notas').value = a.notas || '';
      $('sh-it-repite').value = a.repite === 'dias' ? 'dias' : (['2sem', 'mes'].includes(a.repite) ? a.repite : 'no');
      if (a.fecha) $('sh-it-fecha').value = a.fecha;
      onItinRepChange();
      pendingEditActionRef = uid;
    } else if (a.tipo === 'crear_nota') {
      botApproveAction(uid);
      switchTab('notas');
    }
  }

  function markPendingEditedIfAny() {
    if (!pendingEditActionRef) return;
    const uid = pendingEditActionRef;
    pendingEditActionRef = null;
    const reg = botActionMap[uid];
    if (reg && reg.state === 'pending') {
      reg.state = 'applied';
      reg.undoFn = null;
      renderBotThread();
    }
  }

  function renderBotThread() {
    const hasChat = botMessages.length > 0;
    const panel = $('dash-bot-panel');
    if (panel) panel.classList.toggle('has-messages', hasChat);
    $('bot-orb-stage').hidden = hasChat;
    $('bot-thread-hdr').hidden = !hasChat || botExpanded;
    if ($('bot-expanded-hdr')) $('bot-expanded-hdr').hidden = !botExpanded;
    const thread = $('bot-thread');
    thread.hidden = !hasChat;
    if (!hasChat) return;

    thread.innerHTML = '';
    botMessages.forEach((m, msgIdx) => {
      if (m.role === 'user') {
        const div = document.createElement('div');
        div.className = 'bot-msg user';
        if (m.imgSrc) {
          const im = document.createElement('img');
          im.className = 'bot-msg-img';
          im.src = m.imgSrc;
          im.alt = m.fileName || 'Imagen adjunta';
          im.onclick = () => openImgLightbox(m.imgSrc);
          div.appendChild(im);
        } else if (m.fileName) {
          const pill = document.createElement('div');
          pill.className = 'bot-msg-file-pill';
          pill.innerHTML = `${SVG.note}<span>${esc(m.fileName)}</span>`;
          div.appendChild(pill);
        }
        if (m.text) {
          const sp = document.createElement('div');
          sp.textContent = m.text;
          div.appendChild(sp);
        }
        thread.appendChild(div);
      } else if (m.role === 'bot') {
        const div = document.createElement('div');
        div.className = 'bot-msg bot';
        div.innerHTML = renderBotMd(m.text);
        thread.appendChild(div);
      } else if (m.role === 'actions' && Array.isArray(m.uids)) {
        const batch = document.createElement('div');
        batch.className = 'bot-act-batch';
        const pendCnt = m.uids.filter(u => botActionMap[u]?.state === 'pending').length;
        if (pendCnt >= 2) {
          const hdr = document.createElement('div');
          hdr.className = 'bot-act-batch-hdr';
          hdr.innerHTML = `<span>${pendCnt} pendientes por aprobar</span>`;
          const allBtn = document.createElement('button');
          allBtn.type = 'button';
          allBtn.className = 'm-btn m-btn-primary m-btn-sm';
          allBtn.textContent = `Aprobar todas (${pendCnt})`;
          allBtn.onclick = () => botApproveAllMsg(msgIdx);
          hdr.appendChild(allBtn);
          batch.appendChild(hdr);
        }
        m.uids.forEach(uid => {
          const reg = botActionMap[uid];
          if (!reg) return;
          const info = describeAgentAction(reg.act);
          const card = document.createElement('div');
          card.className = `bot-act-card ${reg.state}`;
          const stLbl = reg.state === 'pending' ? 'Pendiente' : reg.state === 'applied' ? 'Aplicada' : reg.state === 'undone' ? 'Deshecha' : 'Descartada';
          const stCls = reg.state === 'pending' ? 'hoy' : reg.state === 'applied' ? 'now' : '';
          card.innerHTML = `
            <div class="m-row-between">
              <span class="bot-act-kind">${esc(info.kind)}</span>
              <span class="m-pill-tag ${stCls}">${esc(stLbl)}</span>
            </div>
            <div class="bot-act-title">${esc(info.title)}</div>
            ${info.meta ? `<div class="bot-act-meta">${esc(info.meta)}</div>` : ''}`;

          if (reg.state === 'pending') {
            const acts = document.createElement('div');
            acts.className = 'm-row';
            acts.style.justifyContent = 'flex-end';
            acts.style.marginTop = '2px';

            const dBtn = document.createElement('button');
            dBtn.type = 'button'; dBtn.className = 'm-link-btn'; dBtn.textContent = 'Descartar';
            dBtn.onclick = () => botDiscardAction(uid);
            acts.appendChild(dBtn);

            if (['crear_tarea', 'crear_actividad_itinerario', 'crear_nota'].includes(reg.act.tipo)) {
              const eBtn = document.createElement('button');
              eBtn.type = 'button'; eBtn.className = 'm-btn m-btn-sm'; eBtn.textContent = 'Editar';
              eBtn.onclick = () => botEditPendingAction(uid);
              acts.appendChild(eBtn);
            }

            const aBtn = document.createElement('button');
            aBtn.type = 'button'; aBtn.className = 'm-btn m-btn-primary m-btn-sm'; aBtn.textContent = 'Aprobar';
            aBtn.onclick = () => botApproveAction(uid);
            acts.appendChild(aBtn);
            card.appendChild(acts);
          } else if (reg.state === 'applied' && reg.undoFn) {
            const acts = document.createElement('div');
            acts.className = 'm-row';
            acts.style.justifyContent = 'flex-end';
            const uBtn = document.createElement('button');
            uBtn.type = 'button'; uBtn.className = 'm-btn m-btn-sm'; uBtn.textContent = 'Deshacer';
            uBtn.onclick = () => botUndoAction(uid);
            acts.appendChild(uBtn);
            card.appendChild(acts);
          }
          batch.appendChild(card);
        });
        thread.appendChild(batch);
      } else if (m.role === 'drafts' && Array.isArray(m.drafts)) {
        m.drafts.forEach((dr, dIdx) => {
          const card = document.createElement('div');
          card.className = 'bot-draft-card';
          const dudas = Array.isArray(dr.dudas) ? dr.dudas : [];
          const hasWarn = dudas.length > 0 || dr.duplicado || !!dr.aviso;
          const statusTxt = dr._saved
            ? 'Guardado en Movimientos'
            : (dr.duplicado ? 'Posible duplicado' : (dudas.length ? `Revisar: ${dudas.join(', ')}` : 'Listo para guardar'));

          card.innerHTML = `
            <div class="m-row-between">
              <span class="m-card-title">${esc(dr.descripcion || 'Movimiento detectado')}</span>
              <span class="m-pill-tag ${dr._saved ? 'now' : (hasWarn ? 'hoy' : '')}">${esc(statusTxt)}</span>
            </div>
            <div class="m-row-between">
              <span class="bot-draft-amt ${dr.tipo === 'Ingreso' ? 'fin-up' : (dr.tipo === 'Gasto' ? 'fin-down' : '')}">
                ${dr.monto ? formatMoney(dr.monto, dr.moneda) : 'Monto a confirmar'}
              </span>
              <span class="m-card-sub">${esc([dr.tipo || 'Tipo?', dr.categoria || 'Sin cat.', dr.fecha || 'Sin fecha'].join(' · '))}</span>
            </div>
            ${dr.aviso ? `<div class="m-card-sub" style="color:#fcd34d">${esc(dr.aviso)}</div>` : ''}`;

          if (!dr._saved) {
            const actions = document.createElement('div');
            actions.className = 'm-row';
            actions.style.justifyContent = 'flex-end';
            actions.style.marginTop = '2px';

            const revBtn = document.createElement('button');
            revBtn.type = 'button'; revBtn.className = 'm-btn m-btn-sm';
            revBtn.textContent = hasWarn ? 'Revisar y guardar' : 'Editar';
            revBtn.onclick = () => openFinMovSheet(dr, { draftRef: { msgIdx, dIdx } });
            actions.appendChild(revBtn);

            if (!hasWarn) {
              const saveBtn = document.createElement('button');
              saveBtn.type = 'button'; saveBtn.className = 'm-btn m-btn-primary m-btn-sm';
              saveBtn.textContent = 'Guardar';
              saveBtn.onclick = () => quickSaveBotDraft(msgIdx, dIdx);
              actions.appendChild(saveBtn);
            }
            card.appendChild(actions);
          }
          thread.appendChild(card);
        });
      }
    });
    thread.scrollTop = thread.scrollHeight;
  }

  function buildLocalTodayReply() {
    const now = new Date();
    const hoyK = dateKey(now);
    const acts = itinOrdered(itinActivitiesOf(hoyK));
    const hechos = new Set(itinerario.checks[hoyK] || []);
    const lines = [];
    if (acts.length) {
      lines.push(`**Itinerario de hoy (${acts.filter(a => hechos.has(a.id)).length}/${acts.length}):**`);
      acts.forEach(a => {
        const mark = hechos.has(a.id) ? '[Hecho]' : '[ ]';
        const hr = a.hora ? (a.fin ? `${a.hora}-${a.fin}` : a.hora) : 'Todo el día';
        lines.push(`- ${mark} ${hr} · ${a.texto}`);
      });
    } else {
      lines.push('**Itinerario:** día libre.');
    }
    const pend = [...tasks.doing, ...tasks.todo];
    lines.push('');
    if (pend.length) {
      lines.push(`**Tareas pendientes (${pend.length}):**`);
      pend.slice(0, 6).forEach(t => lines.push(`- ${t.title}${t.due ? ` *(vence ${t.due})*` : ''}`));
    } else {
      lines.push('**Tareas:** todo al día.');
    }
    return lines.join('\n');
  }

  function stripMdForNotif(raw) {
    return String(raw || '')
      .replace(/```[\s\S]*?```/g, '[código]')
      .replace(/[*_`#>]/g, '')
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, 160);
  }

  function notifyAiOutcome(res, isReceiptOrTask) {
    if (!global.KuryNotify || typeof global.KuryNotify.notifyAiResult !== 'function') return;
    const borradores = Array.isArray(res && res.borradores) ? res.borradores : [];
    const acciones = Array.isArray(res && res.acciones) ? res.acciones : [];
    const modoAcc = (res && res.modo_acciones) || 'directo';

    let title = 'Kury IA respondió';
    let body = stripMdForNotif(res && res.respuesta) || 'Tocá para abrir el chat.';

    if (borradores.length > 0) {
      const dr = borradores[0];
      title = borradores.length === 1 ? 'Comprobante listo para revisar' : `${borradores.length} comprobantes listos`;
      const amt = dr.monto ? formatMoney(dr.monto, dr.moneda) : 'Confirmar monto';
      body = `${dr.descripcion || 'Movimiento'} · ${amt} — Tocá para guardar.`;
    } else if (acciones.length > 0 && modoAcc === 'aprobar') {
      const first = describeAgentAction(acciones[0]);
      title = acciones.length === 1 ? 'Acción lista para aprobar' : `${acciones.length} acciones para aprobar`;
      body = `${first.kind}: ${first.title}` + (acciones.length > 1 ? ` (+${acciones.length - 1} más)` : '');
    } else if (acciones.length > 0) {
      const first = describeAgentAction(acciones[0]);
      title = acciones.length === 1 ? `Listo · ${first.kind}` : `Kury registró ${acciones.length} cambios`;
      body = `${first.title}` + (acciones.length > 1 ? ` (+${acciones.length - 1} más)` : '');
    }

    global.KuryNotify.notifyAiResult(title, body, 'open_chat', !!isReceiptOrTask);
  }

  async function botQuickPrompt(text) {
    enterBotExpanded(false);
    const inp = $('bot-input');
    if (inp) inp.value = text;
    await botSendText();
  }

  async function botSendText() {
    const inp = $('bot-input');
    const texto = (inp?.value || '').trim();
    const attach = botPendingAttach;
    if ((!texto && !attach) || botBusy) return;
    if (inp) inp.value = '';

    enterBotExpanded(false);

    if (attach) {
      botPendingAttach = null;
      renderAttachmentPreview();

      botMessages.push({
        role: 'user',
        text: texto,
        imgSrc: attach.isImg ? attach.previewUrl : '',
        fileName: attach.name || 'Archivo',
      });
      renderBotThread();

      if (!finIsConfigured()) {
        botMessages.push({ role: 'bot', text: 'Para analizar comprobantes, configurá tu URL `/exec` de Apps Script y tu `TOKEN` en **Finanzas -> engranaje**.' });
        renderBotThread();
        return;
      }

      if (global.KuryNotify) global.KuryNotify.beginAi('Analizando comprobante...');
      setBotBusy(true, 'Analizando archivo...');
      try {
        const res = await botPostApp({
          accion: 'agente',
          origen: 'archivo',
          mime: attach.mime,
          data: attach.b64Data,
          texto,
          historial: botHistory.slice(-6),
          contexto: buildMobileWorkspaceContext(),
        });
        handleBotResponse(res, texto || `[Archivo ${attach.name}]`);
        notifyAiOutcome(res, true);
      } catch (err) {
        botMessages.push({ role: 'bot', text: `No pude procesar el archivo: ${err.message || err}` });
        if (global.KuryNotify) global.KuryNotify.notifyAiResult('Error al analizar comprobante', String(err.message || err), 'open_chat', false);
      } finally {
        if (global.KuryNotify) global.KuryNotify.endAi();
        setBotBusy(false);
        renderBotThread();
      }
      return;
    }

    botMessages.push({ role: 'user', text: texto });
    renderBotThread();

    if (/^(que|qué)\s+tengo\s+hoy\??$/i.test(texto)) {
      const rep = buildLocalTodayReply();
      pushBotHistory('user', texto);
      pushBotHistory('model', rep);
      botMessages.push({ role: 'bot', text: rep });
      renderBotThread();
      return;
    }

    if (!finIsConfigured()) {
      botMessages.push({ role: 'bot', text: 'Para usar el Agente Kury, configurá tu URL `/exec` de Apps Script y tu `TOKEN` en **Finanzas -> engranaje**.' });
      renderBotThread();
      return;
    }

    if (global.KuryNotify) global.KuryNotify.beginAi('Kury IA pensando...');
    setBotBusy(true, 'Pensando...');
    try {
      const res = await botPostApp({
        accion: 'agente',
        origen: 'texto',
        texto,
        historial: botHistory.slice(-6),
        contexto: buildMobileWorkspaceContext(),
      });
      handleBotResponse(res, texto);
      notifyAiOutcome(res, false);
    } catch (err) {
      botMessages.push({ role: 'bot', text: `Error: ${err.message || err}` });
      if (global.KuryNotify) global.KuryNotify.endAi();
    } finally {
      if (global.KuryNotify) global.KuryNotify.endAi();
      setBotBusy(false);
      renderBotThread();
    }
  }

  function botPickFile() {
    if (!finIsConfigured()) {
      showToast('Configurá primero tu conexión de Apps Script');
      openFinConfigSheet();
      return;
    }
    if (global.KuryBioLock && typeof global.KuryBioLock.suppressNextLockOnce === 'function') {
      global.KuryBioLock.suppressNextLockOnce();
    }
    const f = $('bot-file-input');
    if (f) { f.value = ''; f.click(); }
  }

  function compressImageToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error('No se pudo leer la imagen.'));
      reader.onload = () => {
        const img = new Image();
        img.onerror = () => reject(new Error('Imagen no válida.'));
        img.onload = () => {
          const maxDim = 1500;
          let w = img.width, h = img.height;
          if (w > maxDim || h > maxDim) {
            const sc = maxDim / Math.max(w, h);
            w = Math.round(w * sc); h = Math.round(h * sc);
          }
          const c = document.createElement('canvas');
          c.width = w; c.height = h;
          c.getContext('2d').drawImage(img, 0, 0, w, h);
          const dataUrl = c.toDataURL('image/jpeg', 0.82);
          resolve({ mime: 'image/jpeg', data: dataUrl.split(',')[1] });
        };
        img.src = reader.result;
      };
      reader.readAsDataURL(file);
    });
  }

  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = () => reject(new Error('No se pudo leer el archivo.'));
      reader.onload = () => {
        const s = String(reader.result || '');
        const idx = s.indexOf(',');
        resolve({ mime: file.type || 'application/pdf', data: idx >= 0 ? s.slice(idx + 1) : s });
      };
      reader.readAsDataURL(file);
    });
  }

  async function prepareAttachment(file) {
    const isImg = /^image\//i.test(file.type || '');
    const payloadFile = isImg ? await compressImageToBase64(file) : await fileToBase64(file);
    return {
      name: file.name || (isImg ? 'imagen.jpg' : 'comprobante.pdf'),
      mime: payloadFile.mime,
      b64Data: payloadFile.data,
      isImg,
      previewUrl: isImg ? (`data:${payloadFile.mime};base64,${payloadFile.data}`) : '',
    };
  }

  async function botHandleFile(inputEl) {
    const file = inputEl?.files?.[0];
    if (!file) return;
    enterBotExpanded(false);
    try {
      botPendingAttach = await prepareAttachment(file);
      renderAttachmentPreview();
      setTimeout(() => { $('bot-input')?.focus(); updateViewportHeight(); }, 60);
    } catch (err) {
      showToast(err.message || 'No se pudo cargar la vista previa');
    }
  }

  async function botHandleSharedFile(file) {
    if (!file) return;
    enterBotExpanded(false);
    try {
      const att = await prepareAttachment(file);
      botPendingAttach = att;
      renderAttachmentPreview();
      await botSendText();
    } catch (err) {
      botMessages.push({ role: 'bot', text: `No pude leer el comprobante compartido: ${err.message || err}` });
      renderBotThread();
    }
  }

  async function botToggleMic() {
    if (!finIsConfigured()) {
      showToast('Configurá primero tu conexión de Apps Script');
      openFinConfigSheet();
      return;
    }
    if (botBusy) return;
    if (micRecording) { stopMicAndSend(); return; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showToast('Micrófono no disponible en este entorno');
      return;
    }

    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioCtx = global.AudioContext || global.webkitAudioContext;
      micCtx = new AudioCtx();
      micSampleRate = micCtx.sampleRate || 44100;
      const src = micCtx.createMediaStreamSource(micStream);
      micNode = micCtx.createScriptProcessor(4096, 1, 1);
      micChunks = [];
      micNode.onaudioprocess = e => {
        if (!micRecording) return;
        micChunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
      };
      src.connect(micNode);
      micNode.connect(micCtx.destination);
      micRecording = true;
      $('bot-mic-btn')?.classList.add('rec');
      $('bot-orb')?.classList.add('rec');
      if ($('bot-orb-lbl')) $('bot-orb-lbl').textContent = 'Grabando nota de voz... tocá de nuevo para enviar';
      showToast('Grabando nota de voz...');
    } catch (_) {
      showToast('Sin permiso de micrófono');
    }
  }

  // Codifica a WAV 12 kHz mono recortando silencios en las puntas (~30% más rápido de subir)
  function encodeWav12kTrimmed(chunks, origRate) {
    let totalLen = 0;
    chunks.forEach(c => { totalLen += c.length; });
    const merged = new Float32Array(totalLen);
    let offset = 0;
    chunks.forEach(c => { merged.set(c, offset); offset += c.length; });

    const targetRate = 12000;
    const ratio = origRate / targetRate;
    const outLen = Math.max(1, Math.floor(merged.length / ratio));
    const down = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) down[i] = merged[Math.floor(i * ratio)] || 0;

    let ini = 0, fin = down.length - 1;
    const thr = 0.008;
    while (ini < fin && Math.abs(down[ini]) < thr) ini++;
    while (fin > ini && Math.abs(down[fin]) < thr) fin--;
    ini = Math.max(0, ini - Math.floor(targetRate * 0.12));
    fin = Math.min(down.length - 1, fin + Math.floor(targetRate * 0.12));
    const trimmed = down.subarray(ini, fin + 1);

    const samples = new Int16Array(trimmed.length);
    for (let i = 0; i < trimmed.length; i++) {
      const s = Math.max(-1, Math.min(1, trimmed[i]));
      samples[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }

    const buf = new ArrayBuffer(44 + samples.length * 2);
    const v = new DataView(buf);
    const writeStr = (pos, str) => { for (let i = 0; i < str.length; i++) v.setUint8(pos + i, str.charCodeAt(i)); };
    writeStr(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true);
    writeStr(8, 'WAVE'); writeStr(12, 'fmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, targetRate, true); v.setUint32(28, targetRate * 2, true);
    v.setUint16(32, 2, true); v.setUint16(34, 16, true);
    writeStr(36, 'data'); v.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) v.setInt16(44 + i * 2, samples[i], true);

    const bytes = new Uint8Array(buf);
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    }
    return btoa(bin);
  }

  async function stopMicAndSend() {
    micRecording = false;
    $('bot-mic-btn')?.classList.remove('rec');
    $('bot-orb')?.classList.remove('rec');
    try { micNode && micNode.disconnect(); } catch (_) {}
    try { micStream && micStream.getTracks().forEach(t => t.stop()); } catch (_) {}
    try { micCtx && micCtx.close(); } catch (_) {}
    micNode = null; micStream = null; micCtx = null;

    if (!micChunks.length) { setBotBusy(false); return; }
    const wavB64 = encodeWav12kTrimmed(micChunks, micSampleRate);
    micChunks = [];

    const extraText = ($('bot-input')?.value || '').trim();
    if ($('bot-input')) $('bot-input').value = '';

    enterBotExpanded(false);
    botMessages.push({ role: 'user', text: 'Nota de voz' + (extraText ? ` — ${extraText}` : '') });
    renderBotThread();
    if (global.KuryNotify) global.KuryNotify.beginAi('Interpretando nota de voz...');
    setBotBusy(true, 'Interpretando nota de voz...');
    try {
      const res = await botPostApp({
        accion: 'agente',
        origen: 'audio',
        mime: 'audio/wav',
        data: wavB64,
        texto: extraText,
        historial: botHistory.slice(-6),
        contexto: buildMobileWorkspaceContext(),
      });
      handleBotResponse(res, extraText || '[Nota de voz]');
      notifyAiOutcome(res, true);
    } catch (err) {
      botMessages.push({ role: 'bot', text: `Error con el audio: ${err.message || err}` });
      if (global.KuryNotify) global.KuryNotify.endAi();
    } finally {
      if (global.KuryNotify) global.KuryNotify.endAi();
      setBotBusy(false);
      renderBotThread();
    }
  }

  async function botPostApp(payload) {
    const body = JSON.stringify(Object.assign({}, payload, { token: finCfg.token }));
    const resp = await fetch(finCfg.url, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      redirect: 'follow',
      body,
    });
    const txt = await resp.text();
    let parsed;
    try { parsed = JSON.parse(txt); } catch (_) { throw new Error('Respuesta inesperada de Apps Script. Verificá haber publicado una Nueva Versión de la implementación /exec.'); }
    if (!parsed.ok) throw new Error(parsed.error || 'Error en Apps Script.');
    return parsed;
  }

  function handleBotResponse(res, userText) {
    const acciones = Array.isArray(res.acciones) ? res.acciones : [];
    const borradores = Array.isArray(res.borradores) ? res.borradores : [];
    const modoAcc = res.modo_acciones || 'directo';
    const respTxt = res.respuesta || (borradores.length ? 'Revisá el movimiento detectado abajo.' : '');

    if (userText) pushBotHistory('user', userText);
    if (respTxt) {
      pushBotHistory('model', respTxt);
      botMessages.push({ role: 'bot', text: respTxt });
    }

    if (acciones.length) {
      const uids = [];
      acciones.forEach(act => {
        const uid = act.uid || genId('act_');
        act.uid = uid;
        let state = 'pending';
        let undoFn = null;
        if (modoAcc !== 'aprobar') {
          undoFn = applyAgentActionReal(act);
          state = 'applied';
        }
        botActionMap[uid] = { act, state, undoFn };
        uids.push(uid);
      });
      botMessages.push({ role: 'actions', uids });
    }

    if (borradores.length) {
      botMessages.push({ role: 'drafts', drafts: borradores });
    }

    if (!respTxt && !acciones.length && !borradores.length) {
      botMessages.push({ role: 'bot', text: 'Listo.' });
    }
  }

  async function quickSaveBotDraft(msgIdx, dIdx) {
    const dr = botMessages[msgIdx]?.drafts?.[dIdx];
    if (!dr || dr._saved) return;
    setBotBusy(true, 'Guardando...');
    try {
      const mov = {
        id: null,
        fecha: dr.fecha || dateKey(new Date()),
        tipo: dr.tipo || 'Gasto',
        descripcion: dr.descripcion || 'Movimiento',
        categoria: dr.categoria || 'Otros',
        cuenta: dr.cuenta || 'Mercado Pago',
        medio: dr.medio || 'Débito',
        monto: Number(dr.monto),
        moneda: dr.moneda || 'ARS',
        estado: 'Confirmado',
        notas: dr.notas || 'Cargado desde Kury Mobile',
        destino: dr.destino || '',
      };
      await finApiSaveMov(mov);
      dr._saved = true;
      showToast('Movimiento guardado en Finanzas');
    } catch (err) {
      showToast(`Error: ${err.message || err}`);
    } finally {
      setBotBusy(false);
      renderBotThread();
    }
  }

  // ── TAB 2: FINANZAS (Código.gs — Movimientos, Cuotas, Suscripciones y Plan) ──
  function normFinPlanObj(p) {
    if (!p || typeof p !== 'object') return { pct: { N: 50, D: 30, A: 20 }, base: 'ingresos', baseFija: 0, map: {} };
    const pct = (p.pct && typeof p.pct === 'object') ? p.pct : {};
    return {
      pct: {
        N: isFinite(Number(pct.N)) ? Number(pct.N) : 50,
        D: isFinite(Number(pct.D)) ? Number(pct.D) : 30,
        A: isFinite(Number(pct.A)) ? Number(pct.A) : 20,
      },
      base: p.base === 'fija' ? 'fija' : 'ingresos',
      baseFija: Number(p.baseFija) || 0,
      map: (p.map && typeof p.map === 'object') ? Object.assign({}, p.map) : {},
    };
  }

  function applyFinServerPayload(res) {
    if (!res || typeof res !== 'object') return;
    if (Array.isArray(res.data)) finMovs = res.data;
    if (res.listas) mergeFinListas(res.listas);
    if (Array.isArray(res.cuotas)) finCuotas = res.cuotas;
    if (Array.isArray(res.suscripciones)) finSubs = res.suscripciones;
    if (res.plan && typeof res.plan === 'object' && res.plan.pct) finPlan = normFinPlanObj(res.plan);
    finLastFetch = nowIso();
    saveFinCache();
  }

  function loadFinLocal() {
    try {
      const rawCfg = global.localStorage.getItem(FIN_CFG_KEY);
      if (rawCfg) {
        const c = JSON.parse(rawCfg);
        finCfg = { url: String(c.url || '').trim(), token: String(c.token || '').trim() };
      }
    } catch (_) {}
    try {
      const rawCache = global.localStorage.getItem(FIN_CACHE_KEY);
      if (rawCache) {
        const ca = JSON.parse(rawCache);
        if (Array.isArray(ca.data)) finMovs = ca.data;
        if (Array.isArray(ca.cuotas)) finCuotas = ca.cuotas;
        if (Array.isArray(ca.suscripciones)) finSubs = ca.suscripciones;
        if (ca.plan && typeof ca.plan === 'object') finPlan = normFinPlanObj(ca.plan);
        if (ca.listas) mergeFinListas(ca.listas);
        finLastFetch = ca.updatedAt || '';
      }
    } catch (_) {}
  }

  function saveFinCache() {
    try {
      global.localStorage.setItem(FIN_CACHE_KEY, JSON.stringify({
        data: finMovs,
        cuotas: finCuotas,
        suscripciones: finSubs,
        plan: finPlan,
        listas: finListas,
        updatedAt: finLastFetch,
      }));
    } catch (_) {}
  }

  function mergeFinListas(l) {
    if (!l || typeof l !== 'object') return;
    if (Array.isArray(l.categorias) && l.categorias.length) finListas.categorias = l.categorias;
    if (Array.isArray(l.cuentas) && l.cuentas.length) finListas.cuentas = l.cuentas;
    if (Array.isArray(l.medios) && l.medios.length) finListas.medios = l.medios;
    if (Array.isArray(l.estados) && l.estados.length) finListas.estados = l.estados;
  }

  function finIsConfigured() {
    return !!(finCfg.url && /^https:\/\//i.test(finCfg.url) && finCfg.token);
  }

  async function finApiGet(params) {
    const qs = new URLSearchParams(Object.assign({}, params, { token: finCfg.token }));
    const sep = finCfg.url.includes('?') ? '&' : '?';
    const resp = await fetch(finCfg.url + sep + qs.toString(), { method: 'GET', redirect: 'follow' });
    const txt = await resp.text();
    let parsed;
    try { parsed = JSON.parse(txt); } catch (_) { throw new Error('Apps Script devolvió HTML en vez de JSON. Revisá que la URL termine en /exec y tenga acceso "Cualquier persona".'); }
    if (!parsed.ok) throw new Error(parsed.error || 'Error al consultar Finanzas.');
    return parsed;
  }

  async function finApiPost(payload) {
    return await botPostApp(payload);
  }

  async function finLoad(showFeedback) {
    if (!finIsConfigured() || finLoading) return;
    finLoading = true;
    const btn = $('fin-refresh-btn');
    if (btn) btn.querySelector('svg')?.classList.add('spin');
    try {
      const res = await finApiGet({ accion: 'listar' });
      applyFinServerPayload(res);
      if (showFeedback) showToast(`Finanzas actualizadas (${finMovs.length})`);
    } catch (err) {
      if (showFeedback) showToast(err.message || 'Error al actualizar Finanzas');
    } finally {
      finLoading = false;
      if (btn) btn.querySelector('svg')?.classList.remove('spin');
      renderActiveViews();
      scheduleNativeSync();
    }
  }

  async function finApiSaveMov(mov) {
    const res = await finApiGet({ accion: 'guardar', mov: JSON.stringify(mov) });
    applyFinServerPayload(res);
    renderActiveViews();
    scheduleNativeSync();
  }

  async function finApiDeleteMov(id) {
    const res = await finApiGet({ accion: 'eliminar', id: String(id) });
    applyFinServerPayload(res);
    renderActiveViews();
    scheduleNativeSync();
  }

  function finMoveMonth(delta) {
    const d = new Date(finYear, finMonth + delta, 1);
    finYear = d.getFullYear();
    finMonth = d.getMonth();
    renderFinanzas();
  }

  function setFinSubView(sv) {
    finSubView = ['movs', 'cuotas', 'plan'].includes(sv) ? sv : 'movs';
    renderFinanzas();
  }

  function finPrimaryAction() {
    if (finSubView === 'cuotas') openFinCuotaSheet(null);
    else if (finSubView === 'plan') toggleFinPlanCfg();
    else openFinMovSheet(null);
  }

  function setFinFilter(f) { finFilter = f; renderFinanzas(); }
  function setFinCuotasFilter(f) { finCuotasFilter = f === 'finalizadas' ? 'finalizadas' : 'activas'; renderFinCuotasYFijos(); }
  function setFinSubsFilter(f) { finSubsFilter = f === 'pausadas' ? 'pausadas' : 'activas'; renderFinCuotasYFijos(); }

  function finMesIndex(ym) {
    const p = String(ym || '').split('-').map(Number);
    return (p[0] || 0) * 12 + ((p[1] || 1) - 1);
  }

  function finIndexAMes(idx) {
    const y = Math.floor(idx / 12);
    const m = (idx % 12) + 1;
    return `${y}-${String(m).padStart(2, '0')}`;
  }

  function finCurYm() {
    return `${finYear}-${String(finMonth + 1).padStart(2, '0')}`;
  }

  function cfEstadoCuotaM(c, mesRef) {
    const cant = Math.max(1, parseInt(c.cuotas, 10) || 1);
    const total = Math.max(0, Number(c.total) || (Number(c.valorCuota) || 0) * cant);
    const valor = Math.round((Number(c.valorCuota) || (total / cant)) * 100) / 100;
    const idxRef = finMesIndex(mesRef);
    const idxIni = finMesIndex(c.inicioMes || mesRef);
    const idxFin = idxIni + cant - 1;
    const diff = idxRef - idxIni;
    const numeroActual = diff + 1;
    const vigenteEnMes = diff >= 0 && diff < cant;
    const finalizada = idxRef > idxFin;
    const futura = idxRef < idxIni;
    const pagadas = finalizada ? cant : (futura ? 0 : numeroActual);
    const restantes = Math.max(0, cant - pagadas);
    const pagadoMonto = Math.min(total, Math.round(pagadas * valor * 100) / 100);
    const restanteMonto = Math.max(0, Math.round((total - pagadoMonto) * 100) / 100);
    return { vigenteEnMes, finalizada, futura, numeroActual, pagadas, restantes, pagadoMonto, restanteMonto, valor, total, cant, finMesStr: finIndexAMes(idxFin) };
  }

  function cfSubMensualM(s) {
    const m = Number(s.monto) || 0;
    return s.frecuencia === 'anual' ? (m / 12) : m;
  }

  function renderFinanzas() {
    const mesCap = MESES[finMonth].charAt(0).toUpperCase() + MESES[finMonth].slice(1);
    $('fin-month-lbl').textContent = `${mesCap} ${finYear}`;

    const ok = finIsConfigured();
    $('fin-setup-card').hidden = ok;
    if ($('fin-sub-seg')) $('fin-sub-seg').hidden = !ok;

    document.querySelectorAll('#fin-sub-seg button').forEach(b => {
      b.classList.toggle('active', b.dataset.sv === finSubView);
    });
    if ($('fin-sv-movs')) $('fin-sv-movs').hidden = !ok || finSubView !== 'movs';
    if ($('fin-sv-cuotas')) $('fin-sv-cuotas').hidden = !ok || finSubView !== 'cuotas';
    if ($('fin-sv-plan')) $('fin-sv-plan').hidden = !ok || finSubView !== 'plan';

    if (!ok) {
      if ($('fin-list')) $('fin-list').innerHTML = '';
      return;
    }

    if (finSubView === 'cuotas') {
      renderFinCuotasYFijos();
      return;
    }
    if (finSubView === 'plan') {
      renderFinPlan();
      return;
    }

    document.querySelectorAll('#fin-filter-chips .m-chip').forEach(b => {
      b.classList.toggle('active', b.dataset.f === finFilter);
    });

    const ym = finCurYm();
    const mesMovs = finMovs.filter(m => String(m.fecha || '').slice(0, 7) === ym);

    let ing = 0, gas = 0;
    const catTotals = {};
    mesMovs.forEach(m => {
      if ((m.moneda || 'ARS') !== 'ARS' || (m.estado || 'Confirmado') !== 'Confirmado') return;
      if (m.tipo === 'Ingreso') ing += Number(m.monto) || 0;
      else if (m.tipo === 'Gasto') {
        const amt = Number(m.monto) || 0;
        gas += amt;
        const c = m.categoria || 'Otros';
        catTotals[c] = (catTotals[c] || 0) + amt;
      }
    });

    const bal = ing - gas;
    const balEl = $('fin-bal-val');
    balEl.textContent = formatMoney(bal, 'ARS');
    balEl.classList.toggle('neg', bal < 0);
    $('fin-in-val').textContent = formatMoney(ing, 'ARS');
    $('fin-out-val').textContent = formatMoney(gas, 'ARS');
    $('fin-sync-state').textContent = finLoading ? 'Actualizando...' : (finLastFetch ? `Act. ${fmtSyncTime(finLastFetch)}` : '');

    const catsBox = $('fin-cats-bar');
    catsBox.innerHTML = '';
    const topCats = Object.entries(catTotals).sort((a, b) => b[1] - a[1]).slice(0, 4);
    if (topCats.length && gas > 0) {
      topCats.forEach(([cat, amt]) => {
        const pct = Math.max(4, Math.round((amt / gas) * 100));
        const row = document.createElement('div');
        row.className = 'fin-cat-row';
        row.innerHTML = `<span style="width:94px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(cat)}</span>
          <div class="fin-cat-track"><i style="width:${pct}%"></i></div>
          <span style="min-width:68px;text-align:right;font-variant-numeric:tabular-nums">${esc(formatMoney(amt, 'ARS'))}</span>`;
        catsBox.appendChild(row);
      });
    }

    const q = ($('fin-search')?.value || '').trim().toLowerCase();
    const filtered = mesMovs.filter(m => {
      if (finFilter !== 'all' && m.tipo !== finFilter) return false;
      if (q) {
        const hay = `${m.descripcion || ''} ${m.categoria || ''} ${m.cuenta || ''} ${m.notas || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    }).sort((a, b) => String(b.fecha).localeCompare(String(a.fecha)) || (Number(b.id) || 0) - (Number(a.id) || 0));

    const listEl = $('fin-list');
    listEl.innerHTML = '';
    if (!filtered.length) {
      listEl.innerHTML = `<div class="m-empty">${mesMovs.length ? 'Sin resultados para este filtro.' : 'No hay movimientos registrados este mes.'}</div>`;
      return;
    }

    const groups = new Map();
    filtered.forEach(m => {
      const k = String(m.fecha || 'Sin fecha');
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(m);
    });

    groups.forEach((items, fKey) => {
      const grp = document.createElement('div');
      grp.className = 'fin-day-grp';
      const dObj = isValidKey(fKey) ? parseKey(fKey) : null;
      const lbl = dObj ? `${dObj.getDate()} de ${MESES[dObj.getMonth()]}` : fKey;
      grp.innerHTML = `<div class="fin-day-lbl">${esc(lbl)}</div>`;

      items.forEach(m => {
        const row = document.createElement('div');
        row.className = 'fin-mov-row';
        const isIn = m.tipo === 'Ingreso';
        const isOut = m.tipo === 'Gasto';
        const sign = isIn ? '+' : (isOut ? '-' : '');
        const amtCls = isIn ? 'fin-up' : (isOut ? 'fin-down' : '');
        const meta = [m.categoria || 'Sin categoría', m.tipo === 'Transferencia' && m.destino ? `${m.cuenta} -> ${m.destino}` : m.cuenta].filter(Boolean).join(' · ');

        row.innerHTML = `
          <div class="fin-mov-info">
            <div class="fin-mov-desc">${esc(m.descripcion || m.categoria || m.tipo)}</div>
            <div class="fin-mov-meta">${esc(meta)}</div>
          </div>
          <div class="fin-mov-amt ${amtCls}">${sign}${esc(formatMoney(m.monto, m.moneda))}</div>`;
        row.onclick = () => openFinMovSheet(m);
        grp.appendChild(row);
      });
      listEl.appendChild(grp);
    });
  }

  // ── FINANZAS SUBVISTA 2: CUOTAS Y FIJOS ─────────────────────────────────
  function renderFinCuotasYFijos() {
    const ym = finCurYm();
    const idxBase = finMesIndex(ym);

    let compCuo = 0, compSub = 0, saldoPend = 0, activasCnt = 0, subsAnual = 0, subsActCnt = 0;
    finCuotas.forEach(c => {
      const st = cfEstadoCuotaM(c, ym);
      if (!st.finalizada) activasCnt++;
      if ((c.moneda || 'ARS') === 'ARS') {
        if (st.vigenteEnMes) compCuo += st.valor;
        if (!st.finalizada) saldoPend += st.restanteMonto;
      }
    });
    finSubs.forEach(s => {
      if (s.activa === false) return;
      subsActCnt++;
      if ((s.moneda || 'ARS') === 'ARS') {
        const m = cfSubMensualM(s);
        compSub += m;
        subsAnual += m * 12;
      }
    });

    if ($('m-cf-kpi-mes')) $('m-cf-kpi-mes').textContent = formatMoneyCompact(compCuo + compSub, 'ARS');
    if ($('m-cf-kpi-mes-sub')) $('m-cf-kpi-mes-sub').textContent = `C: ${formatMoneyCompact(compCuo, 'ARS')} · F: ${formatMoneyCompact(compSub, 'ARS')}`;
    if ($('m-cf-kpi-saldo')) $('m-cf-kpi-saldo').textContent = formatMoneyCompact(saldoPend, 'ARS');
    if ($('m-cf-kpi-saldo-sub')) $('m-cf-kpi-saldo-sub').textContent = `${activasCnt} ${activasCnt === 1 ? 'activa' : 'activas'}`;
    if ($('m-cf-kpi-anual')) $('m-cf-kpi-anual').textContent = formatMoneyCompact(subsAnual, 'ARS');
    if ($('m-cf-kpi-anual-sub')) $('m-cf-kpi-anual-sub').textContent = `${subsActCnt} ${subsActCnt === 1 ? 'activa' : 'activas'}`;

    const projBox = $('m-cf-proj-bars');
    if (projBox) {
      const months = [];
      let maxTot = 1;
      for (let i = 0; i < 6; i++) {
        const mYm = finIndexAMes(idxBase + i);
        let cSum = 0, sSum = 0;
        finCuotas.forEach(c => {
          if ((c.moneda || 'ARS') !== 'ARS') return;
          const st = cfEstadoCuotaM(c, mYm);
          if (st.vigenteEnMes) cSum += st.valor;
        });
        finSubs.forEach(s => {
          if (s.activa === false || (s.moneda || 'ARS') !== 'ARS') return;
          sSum += cfSubMensualM(s);
        });
        const tot = cSum + sSum;
        if (tot > maxTot) maxTot = tot;
        const moIdx = parseInt(mYm.slice(5, 7), 10) - 1;
        months.push({ lbl: MESES[moIdx].slice(0, 3), cSum, sSum, tot });
      }
      projBox.innerHTML = months.map(m => {
        const hC = m.cSum > 0 ? Math.max(4, Math.round((m.cSum / maxTot) * 58)) : 0;
        const hS = m.sSum > 0 ? Math.max(4, Math.round((m.sSum / maxTot) * 58)) : 0;
        return `<div class="cf-proj-col">
          <span class="cf-proj-amt">${m.tot > 0 ? esc(formatMoneyCompact(m.tot, 'ARS')) : '—'}</span>
          <div class="cf-proj-stack">
            ${hC ? `<div class="cf-proj-seg-c" style="height:${hC}px"></div>` : ''}
            ${hS ? `<div class="cf-proj-seg-s" style="height:${hS}px"></div>` : ''}
          </div>
          <span class="cf-proj-lbl">${esc(m.lbl)}</span>
        </div>`;
      }).join('');
    }

    document.querySelectorAll('#m-cf-cuotas-seg button').forEach(b => b.classList.toggle('active', b.dataset.f === finCuotasFilter));
    document.querySelectorAll('#m-cf-subs-seg button').forEach(b => b.classList.toggle('active', b.dataset.f === finSubsFilter));

    const cList = $('m-cf-cuotas-list');
    if (cList) {
      const items = finCuotas.map(c => ({ c, st: cfEstadoCuotaM(c, ym) }))
        .filter(({ st }) => finCuotasFilter === 'finalizadas' ? st.finalizada : !st.finalizada);
      cList.innerHTML = '';
      if (!items.length) {
        cList.innerHTML = `<div class="m-empty">${finCuotas.length ? 'No hay compras en este filtro.' : 'Todavía no cargaste compras en cuotas.'}</div>`;
      } else {
        items.forEach(({ c, st }) => {
          const pct = Math.min(100, Math.round((st.pagadas / st.cant) * 100));
          const card = document.createElement('div');
          card.className = 'cf-item-card';
          const badgeTxt = st.finalizada ? 'Finalizada' : (st.futura ? `Inicia ${c.inicioMes}` : `Cuota ${st.numeroActual}/${st.cant}`);
          card.innerHTML = `
            <div class="m-row-between">
              <div style="min-width:0">
                <div class="m-card-title" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(c.desc)}</div>
                <div class="m-card-sub">${esc(c.tarjeta || 'Tarjeta')} · ${esc(c.categoria || 'Crédito')}</div>
              </div>
              <span class="m-pill-tag ${st.vigenteEnMes ? 'now' : ''}">${esc(badgeTxt)}</span>
            </div>
            <div class="m-row-between">
              <b style="font-size:15px;font-variant-numeric:tabular-nums">${esc(formatMoney(st.valor, c.moneda))}<span class="m-card-sub"> /mes</span></b>
              <span class="m-card-sub">${st.finalizada ? `Total ${formatMoney(st.total, c.moneda)}` : `Restan ${st.restantes} (${formatMoney(st.restanteMonto, c.moneda)})`}</span>
            </div>
            <div class="cf-prog-track"><i style="width:${pct}%"></i></div>
            <div class="m-row" style="justify-content:flex-end;gap:6px">
              <button type="button" class="m-btn m-btn-sm" data-act="mov">Cargar cuota</button>
              <button type="button" class="m-btn m-btn-sm" data-act="edit">Editar</button>
            </div>`;
          card.querySelector('[data-act="mov"]').onclick = () => {
            openFinMovSheet({
              tipo: 'Gasto',
              monto: st.valor,
              descripcion: `${c.desc} (${Math.min(st.cant, Math.max(1, st.numeroActual))}/${st.cant})`,
              categoria: c.categoria || 'Crédito',
              cuenta: c.tarjeta || 'Tarjeta de crédito',
              medio: 'Crédito',
              moneda: c.moneda || 'ARS',
              notas: c.notas || '',
            });
          };
          card.querySelector('[data-act="edit"]').onclick = () => openFinCuotaSheet(c.id);
          cList.appendChild(card);
        });
      }
    }

    const sList = $('m-cf-subs-list');
    if (sList) {
      const items = finSubs.filter(s => finSubsFilter === 'pausadas' ? s.activa === false : s.activa !== false);
      sList.innerHTML = '';
      if (!items.length) {
        sList.innerHTML = `<div class="m-empty">${finSubs.length ? 'No hay suscripciones en este filtro.' : 'Todavía no cargaste suscripciones o gastos fijos.'}</div>`;
      } else {
        items.forEach(s => {
          const isAct = s.activa !== false;
          const card = document.createElement('div');
          card.className = 'cf-item-card' + (isAct ? '' : ' paused');
          const frecLbl = s.frecuencia === 'anual' ? '/año' : '/mes';
          card.innerHTML = `
            <div class="m-row-between">
              <div style="min-width:0">
                <div class="m-card-title" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(s.nombre)}</div>
                <div class="m-card-sub">${esc([s.cuenta || s.medio || 'Fijo', s.categoria || 'Suscripciones'].filter(Boolean).join(' · '))}</div>
              </div>
              <span class="m-pill-tag">Día ${s.diaCobro || 1}</span>
            </div>
            <div class="m-row-between">
              <b style="font-size:15px;font-variant-numeric:tabular-nums">${esc(formatMoney(s.monto, s.moneda))}<span class="m-card-sub">${frecLbl}</span></b>
              <div class="m-row" style="gap:6px">
                <button type="button" class="m-btn m-btn-sm" data-act="toggle">${isAct ? 'Pausar' : 'Activar'}</button>
                <button type="button" class="m-btn m-btn-sm" data-act="mov">Cargar</button>
                <button type="button" class="m-btn m-btn-sm" data-act="edit">Editar</button>
              </div>
            </div>`;
          card.querySelector('[data-act="toggle"]').onclick = () => toggleFinSubActivaMobile(s.id);
          card.querySelector('[data-act="mov"]').onclick = () => {
            openFinMovSheet({
              tipo: 'Gasto',
              monto: s.monto,
              descripcion: s.nombre,
              categoria: s.categoria || 'Suscripciones',
              cuenta: s.cuenta || 'Mercado Pago',
              medio: s.medio || 'Débito',
              moneda: s.moneda || 'ARS',
              notas: s.notas || '',
            });
          };
          card.querySelector('[data-act="edit"]').onclick = () => openFinSubSheet(s.id);
          sList.appendChild(card);
        });
      }
    }
  }

  function syncFinCuotaCalc(origen) {
    const cant = Math.max(1, parseInt($('sh-cuo-cant')?.value, 10) || 1);
    const totEl = $('sh-cuo-total');
    const valEl = $('sh-cuo-valor');
    const tot = parseFloat(totEl?.value) || 0;
    const val = parseFloat(valEl?.value) || 0;
    if (origen === 'total' && tot > 0) valEl.value = (Math.round((tot / cant) * 100) / 100).toString();
    else if (origen === 'valor' && val > 0) totEl.value = (Math.round((val * cant) * 100) / 100).toString();
    else if (origen === 'cant') {
      if (tot > 0) valEl.value = (Math.round((tot / cant) * 100) / 100).toString();
      else if (val > 0) totEl.value = (Math.round((val * cant) * 100) / 100).toString();
    }
  }

  function openFinCuotaSheet(id) {
    if (!finIsConfigured()) { openFinConfigSheet(); return; }
    const c = id ? finCuotas.find(x => x.id === id) : null;
    editingFinCuotaId = c ? c.id : null;
    $('sh-cuo-header').textContent = c ? 'Editar compra en cuotas' : 'Nueva compra en cuotas';
    $('sh-cuo-desc').value = c ? c.desc : '';
    $('sh-cuo-total').value = c ? c.total : '';
    $('sh-cuo-valor').value = c ? c.valorCuota : '';
    $('sh-cuo-cant').value = c ? c.cuotas : 3;
    $('sh-cuo-inicio').value = c ? c.inicioMes : finCurYm();
    $('sh-cuo-tarjeta').value = c ? (c.tarjeta || 'Tarjeta de crédito') : 'Tarjeta de crédito';
    $('sh-cuo-moneda').value = c ? (c.moneda || 'ARS') : 'ARS';
    $('sh-cuo-notas').value = c ? (c.notas || '') : '';
    fillSelect('sh-cuo-cat', finListas.categorias, (c && c.categoria) || 'Otros');
    $('sh-cuo-err').hidden = true;
    $('sh-cuo-del').hidden = !c;
    openSheet('sheet-fin-cuota');
  }

  async function saveFinCuotaSheet() {
    const desc = $('sh-cuo-desc').value.trim();
    const cant = Math.max(1, parseInt($('sh-cuo-cant').value, 10) || 0);
    let total = parseFloat($('sh-cuo-total').value) || 0;
    const val = parseFloat($('sh-cuo-valor').value) || 0;
    if (!total && val > 0) total = Math.round(val * cant * 100) / 100;
    const inicioMes = $('sh-cuo-inicio').value;
    const errEl = $('sh-cuo-err');

    if (!desc || !(total > 0) || !/^\d{4}-\d{2}$/.test(inicioMes)) {
      errEl.textContent = 'Completá descripción, monto y mes de la 1.ª cuota.';
      errEl.hidden = false;
      return;
    }

    const cuota = {
      id: editingFinCuotaId || genId('cuo_'),
      desc,
      total: Math.round(total * 100) / 100,
      valorCuota: Math.round((total / cant) * 100) / 100,
      cuotas: cant,
      inicioMes,
      tarjeta: $('sh-cuo-tarjeta').value.trim() || 'Tarjeta de crédito',
      moneda: $('sh-cuo-moneda').value || 'ARS',
      categoria: $('sh-cuo-cat').value || 'Crédito',
      notas: $('sh-cuo-notas').value.trim(),
    };

    const btn = $('sh-cuo-save-btn');
    btn.disabled = true; btn.textContent = 'Guardando...';
    errEl.hidden = true;
    try {
      const res = await finApiPost({ accion: 'guardar_cuota', cuota });
      applyFinServerPayload(res);
      editingFinCuotaId = null;
      closeSheet('sheet-fin-cuota');
      renderActiveViews();
      showToast('Cuota guardada en Sheets');
    } catch (err) {
      errEl.textContent = err.message || 'No se pudo guardar.';
      errEl.hidden = false;
    } finally {
      btn.disabled = false; btn.textContent = 'Guardar';
    }
  }

  async function deleteFinCuotaSheet() {
    if (!editingFinCuotaId) return;
    const ok = await askConfirm('Eliminar cuota', 'Se borrará esta compra en cuotas de tu Google Sheet.', 'Eliminar');
    if (!ok) return;
    try {
      const res = await finApiPost({ accion: 'eliminar_cuota', id: editingFinCuotaId });
      applyFinServerPayload(res);
      editingFinCuotaId = null;
      closeSheet('sheet-fin-cuota');
      renderActiveViews();
      showToast('Cuota eliminada');
    } catch (err) {
      $('sh-cuo-err').textContent = err.message || 'No se pudo eliminar.';
      $('sh-cuo-err').hidden = false;
    }
  }

  function openFinSubSheet(id) {
    if (!finIsConfigured()) { openFinConfigSheet(); return; }
    const s = id ? finSubs.find(x => x.id === id) : null;
    editingFinSubId = s ? s.id : null;
    $('sh-sub-header').textContent = s ? 'Editar suscripción' : 'Nueva suscripción o fijo';
    $('sh-sub-nombre').value = s ? s.nombre : '';
    $('sh-sub-monto').value = s ? s.monto : '';
    $('sh-sub-moneda').value = s ? (s.moneda || 'ARS') : 'ARS';
    $('sh-sub-frec').value = s ? (s.frecuencia || 'mensual') : 'mensual';
    $('sh-sub-dia').value = s ? (s.diaCobro || 1) : 1;
    $('sh-sub-cuenta').value = s ? (s.cuenta || '') : 'Mercado Pago';
    $('sh-sub-estado').value = s ? (s.activa === false ? 'pausada' : 'activa') : 'activa';
    $('sh-sub-notas').value = s ? (s.notas || '') : '';
    fillSelect('sh-sub-medio', finListas.medios, (s && s.medio) || 'Débito');
    fillSelect('sh-sub-cat', finListas.categorias, (s && s.categoria) || 'Suscripciones');
    $('sh-sub-err').hidden = true;
    $('sh-sub-del').hidden = !s;
    openSheet('sheet-fin-sub');
  }

  async function saveFinSubSheet() {
    const nombre = $('sh-sub-nombre').value.trim();
    const monto = parseFloat($('sh-sub-monto').value) || 0;
    const diaCobro = Math.max(1, Math.min(31, parseInt($('sh-sub-dia').value, 10) || 1));
    const errEl = $('sh-sub-err');
    if (!nombre || !(monto > 0)) {
      errEl.textContent = 'Ingresá nombre y un monto mayor a 0.';
      errEl.hidden = false;
      return;
    }

    const sub = {
      id: editingFinSubId || genId('sub_'),
      nombre,
      monto: Math.round(monto * 100) / 100,
      moneda: $('sh-sub-moneda').value || 'ARS',
      frecuencia: $('sh-sub-frec').value === 'anual' ? 'anual' : 'mensual',
      diaCobro,
      cuenta: $('sh-sub-cuenta').value.trim(),
      medio: $('sh-sub-medio').value || 'Débito',
      categoria: $('sh-sub-cat').value || 'Suscripciones',
      activa: $('sh-sub-estado').value === 'activa',
      notas: $('sh-sub-notas').value.trim(),
    };

    const btn = $('sh-sub-save-btn');
    btn.disabled = true; btn.textContent = 'Guardando...';
    errEl.hidden = true;
    try {
      const res = await finApiPost({ accion: 'guardar_sub', sub });
      applyFinServerPayload(res);
      editingFinSubId = null;
      closeSheet('sheet-fin-sub');
      renderActiveViews();
      showToast('Suscripción guardada en Sheets');
    } catch (err) {
      errEl.textContent = err.message || 'No se pudo guardar.';
      errEl.hidden = false;
    } finally {
      btn.disabled = false; btn.textContent = 'Guardar';
    }
  }

  async function toggleFinSubActivaMobile(id) {
    const s = finSubs.find(x => x.id === id);
    if (!s) return;
    const updated = Object.assign({}, s, { activa: s.activa === false });
    try {
      const res = await finApiPost({ accion: 'guardar_sub', sub: updated });
      applyFinServerPayload(res);
      renderActiveViews();
      showToast(updated.activa ? 'Suscripción activada' : 'Suscripción pausada');
    } catch (err) {
      showToast(err.message || 'Error al actualizar');
    }
  }

  async function deleteFinSubSheet() {
    if (!editingFinSubId) return;
    const ok = await askConfirm('Eliminar suscripción', 'Se borrará esta suscripción de tu Google Sheet.', 'Eliminar');
    if (!ok) return;
    try {
      const res = await finApiPost({ accion: 'eliminar_sub', id: editingFinSubId });
      applyFinServerPayload(res);
      editingFinSubId = null;
      closeSheet('sheet-fin-sub');
      renderActiveViews();
      showToast('Suscripción eliminada');
    } catch (err) {
      $('sh-sub-err').textContent = err.message || 'No se pudo eliminar.';
      $('sh-sub-err').hidden = false;
    }
  }

  // ── FINANZAS SUBVISTA 3: PLAN DE AHORRO ─────────────────────────────────
  function _normCatStr(t) {
    return String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  }

  function finPlanBucket(cat) {
    const map = (finPlan && finPlan.map) || {};
    if (cat in map) return map[cat];
    const n = _normCatStr(cat);
    for (const k in PLAN_DEF) if (PLAN_DEF[k].includes(n)) return k;
    return '';
  }

  function finPlanCalc() {
    const ym = finCurYm();
    const movs = finMovs.filter(m => String(m.fecha || '').slice(0, 7) === ym && (m.moneda || 'ARS') === 'ARS' && (m.estado || 'Confirmado') === 'Confirmado');
    const ing = movs.filter(m => m.tipo === 'Ingreso').reduce((s, m) => s + (Number(m.monto) || 0), 0);
    const base = finPlan.base === 'fija' ? (Number(finPlan.baseFija) || 0) : ing;
    const real = { N: 0, D: 0, A: 0, S: 0 };
    movs.filter(m => m.tipo === 'Gasto').forEach(m => {
      const k = finPlanBucket(m.categoria) || 'S';
      real[k] += Number(m.monto) || 0;
    });
    const ahorrado = Math.max(0, base - real.N - real.D - real.S);
    return { base, ing, real, ahorrado };
  }

  function renderFinPlan() {
    const c = finPlanCalc();
    const pct = finPlan.pct || { N: 50, D: 30, A: 20 };
    if ($('m-plan-ratio-lbl')) $('m-plan-ratio-lbl').textContent = `${pct.N} / ${pct.D} / ${pct.A} · Base ${formatMoney(c.base, 'ARS')}`;

    const donutBox = $('m-plan-donut');
    if (donutBox) {
      const totalBase = c.base > 0 ? c.base : 1;
      const parts = [
        { k: 'N', val: c.real.N, frac: Math.min(1, c.real.N / totalBase), color: PLAN_B.N.color },
        { k: 'D', val: c.real.D, frac: Math.min(1, c.real.D / totalBase), color: PLAN_B.D.color },
        { k: 'A', val: c.ahorrado, frac: Math.min(1, c.ahorrado / totalBase), color: PLAN_B.A.color },
      ];
      const R = 56, C = 2 * Math.PI * R;
      let off = 0;
      const segs = parts.filter(p => p.frac > 0.005).map(p => {
        const len = Math.max(2, p.frac * C - 3);
        const s = `<circle cx="74" cy="74" r="${R}" fill="none" stroke="${p.color}" stroke-width="13" stroke-linecap="round" stroke-dasharray="${len} ${C}" stroke-dashoffset="${-off}" transform="rotate(-90 74 74)"/>`;
        off += p.frac * C;
        return s;
      }).join('');
      const ahoPct = c.base > 0 ? Math.round((c.ahorrado / c.base) * 100) : 0;
      donutBox.innerHTML = `
        <svg class="m-plan-donut-svg" viewBox="0 0 148 148">
          <circle cx="74" cy="74" r="${R}" fill="none" stroke="rgba(255,255,255,0.08)" stroke-width="13"/>
          ${segs}
          <text x="74" y="70" text-anchor="middle" fill="#f3f3f6" font-size="22" font-weight="600">${ahoPct}%</text>
          <text x="74" y="88" text-anchor="middle" fill="rgba(243,243,246,0.5)" font-size="11">Ahorro real</text>
        </svg>
        <div class="m-plan-legend">
          <div class="m-plan-legend-row"><span><i class="m-dot" style="--c:${PLAN_B.N.color};display:inline-block;margin-right:6px"></i>Nec.</span><b>${esc(formatMoneyCompact(c.real.N, 'ARS'))}</b></div>
          <div class="m-plan-legend-row"><span><i class="m-dot" style="--c:${PLAN_B.D.color};display:inline-block;margin-right:6px"></i>Des.</span><b>${esc(formatMoneyCompact(c.real.D, 'ARS'))}</b></div>
          <div class="m-plan-legend-row"><span><i class="m-dot" style="--c:${PLAN_B.A.color};display:inline-block;margin-right:6px"></i>Aho.</span><b>${esc(formatMoneyCompact(c.ahorrado, 'ARS'))}</b></div>
        </div>`;
    }

    const cardsBox = $('m-plan-cards');
    if (cardsBox) {
      cardsBox.innerHTML = ['N', 'D', 'A'].map(k => {
        const meta = Math.round((c.base * (pct[k] / 100)) * 100) / 100;
        const usado = k === 'A' ? c.ahorrado : c.real[k];
        const dif = k === 'A' ? (usado - meta) : (meta - usado);
        const barPct = meta > 0 ? Math.min(100, Math.round((usado / meta) * 100)) : 0;
        const bad = k === 'A' ? (usado < meta && c.base > 0) : (usado > meta && meta > 0);
        return `<div class="cf-item-card">
          <div class="m-row-between">
            <span class="m-card-title"><i class="m-dot" style="--c:${PLAN_B[k].color};display:inline-block;margin-right:7px"></i>${PLAN_B[k].nombre} (${pct[k]}%)</span>
            <span class="m-pill-tag ${bad ? 'late' : 'now'}">${barPct}%</span>
          </div>
          <div class="m-plan-bar-track"><i style="width:${barPct}%;background:${bad ? '#f87171' : PLAN_B[k].color}"></i></div>
          <div class="m-plan-nums">
            <div><small>Meta</small><b>${esc(formatMoney(meta, 'ARS'))}</b></div>
            <div><small>${k === 'A' ? 'Ahorrado' : 'Gastado'}</small><b>${esc(formatMoney(usado, 'ARS'))}</b></div>
            <div><small>${k === 'A' ? 'Diferencia' : 'Disponible'}</small><b class="${dif < 0 ? 'fin-down' : 'fin-up'}">${esc(formatMoney(dif, 'ARS'))}</b></div>
          </div>
        </div>`;
      }).join('');
    }

    const cfgCard = $('m-plan-cfg-card');
    if (cfgCard) {
      cfgCard.hidden = !finPlanCfgOpen;
      if (finPlanCfgOpen) fillFinPlanCfgForm();
    }
  }

  function toggleFinPlanCfg() {
    finPlanCfgOpen = !finPlanCfgOpen;
    renderFinPlan();
  }

  function fillFinPlanCfgForm() {
    const pct = finPlan.pct || { N: 50, D: 30, A: 20 };
    if ($('m-plan-p-N')) $('m-plan-p-N').value = pct.N;
    if ($('m-plan-p-D')) $('m-plan-p-D').value = pct.D;
    if ($('m-plan-p-A')) $('m-plan-p-A').value = pct.A;
    if ($('m-plan-base')) $('m-plan-base').value = finPlan.base || 'ingresos';
    if ($('m-plan-fija')) $('m-plan-fija').value = finPlan.baseFija || '';
    onFinPlanBaseChange();

    const cats = [...new Set([
      ...finListas.categorias,
      ...finMovs.filter(m => m.tipo === 'Gasto').map(m => m.categoria).filter(Boolean),
    ])].sort();
    const mapBox = $('m-plan-map');
    if (!mapBox) return;
    mapBox.innerHTML = '';
    cats.forEach(cat => {
      const cur = finPlanBucket(cat);
      const row = document.createElement('div');
      row.className = 'm-plan-map-row';
      row.innerHTML = `<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(cat)}</span>`;
      const seg = document.createElement('div');
      seg.className = 'm-seg';
      [['N', 'Nec'], ['D', 'Des'], ['A', 'Aho'], ['', '—']].forEach(([val, lbl]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = cur === val ? 'active' : '';
        b.textContent = lbl;
        b.onclick = () => setFinPlanCatMap(cat, val);
        seg.appendChild(b);
      });
      row.appendChild(seg);
      mapBox.appendChild(row);
    });
  }

  function onFinPlanBaseChange() {
    if ($('m-plan-fija-wrap')) $('m-plan-fija-wrap').hidden = $('m-plan-base')?.value !== 'fija';
  }

  function applyFinPlanPreset(n, d, a) {
    if ($('m-plan-p-N')) $('m-plan-p-N').value = n;
    if ($('m-plan-p-D')) $('m-plan-p-D').value = d;
    if ($('m-plan-p-A')) $('m-plan-p-A').value = a;
  }

  async function setFinPlanCatMap(cat, bucket) {
    if (!finPlan.map) finPlan.map = {};
    finPlan.map[cat] = bucket;
    saveFinCache();
    renderFinPlan();
    try {
      const res = await finApiPost({ accion: 'guardar_plan', plan: finPlan });
      applyFinServerPayload(res);
      renderFinPlan();
    } catch (err) {
      showToast(err.message || 'No se pudo sincronizar el plan');
    }
  }

  async function saveFinPlanCfg() {
    const N = parseFloat($('m-plan-p-N').value) || 0;
    const D = parseFloat($('m-plan-p-D').value) || 0;
    const A = parseFloat($('m-plan-p-A').value) || 0;
    const errEl = $('m-plan-cfg-err');
    if (Math.abs((N + D + A) - 100) > 0.05) {
      errEl.className = 'm-feedback err';
      errEl.textContent = `Los porcentajes suman ${N + D + A}%. Tienen que sumar 100%.`;
      return;
    }
    const nextPlan = {
      pct: { N, D, A },
      base: $('m-plan-base').value === 'fija' ? 'fija' : 'ingresos',
      baseFija: parseFloat($('m-plan-fija').value) || 0,
      map: finPlan.map || {},
    };
    const btn = $('m-plan-save-btn');
    btn.disabled = true; btn.textContent = 'Guardando...';
    errEl.textContent = '';
    try {
      const res = await finApiPost({ accion: 'guardar_plan', plan: nextPlan });
      applyFinServerPayload(res);
      finPlanCfgOpen = false;
      renderFinPlan();
      showToast('Plan de ahorro guardado en Sheets');
    } catch (err) {
      errEl.className = 'm-feedback err';
      errEl.textContent = err.message || 'Error al guardar el plan.';
    } finally {
      btn.disabled = false; btn.textContent = 'Guardar plan en Sheets';
    }
  }

  function openFinConfigSheet() {
    $('sh-fc-url').value = finCfg.url || '';
    $('sh-fc-token').value = finCfg.token || '';
    $('sh-fc-feedback').textContent = '';
    $('sh-fc-feedback').className = 'm-feedback';
    $('sh-fc-clear').hidden = !finIsConfigured();
    openSheet('sheet-fin-config');
  }

  async function saveFinConfig() {
    const url = $('sh-fc-url').value.trim();
    const token = $('sh-fc-token').value.trim();
    const fb = $('sh-fc-feedback');
    if (!/^https:\/\/script\.google\.com\/macros\/s\/.+\/exec/i.test(url)) {
      fb.textContent = 'Pegá la URL completa del Web App terminada en /exec.';
      fb.className = 'm-feedback err';
      return;
    }
    if (!token) {
      fb.textContent = 'Ingresá el TOKEN configurado en Propiedades del script.';
      fb.className = 'm-feedback err';
      return;
    }

    const btn = $('sh-fc-save-btn');
    btn.disabled = true;
    btn.textContent = 'Probando...';
    fb.textContent = 'Verificando acceso con Google Sheets...';
    fb.className = 'm-feedback';

    const prev = Object.assign({}, finCfg);
    finCfg = { url, token };
    try {
      const res = await finApiGet({ accion: 'listar' });
      global.localStorage.setItem(FIN_CFG_KEY, JSON.stringify(finCfg));
      applyFinServerPayload(res);
      closeSheet('sheet-fin-config');
      renderActiveViews();
      showToast(`Finanzas y Bot conectados (${finMovs.length} movs)`);
    } catch (err) {
      finCfg = prev;
      fb.textContent = err.message || 'No se pudo conectar.';
      fb.className = 'm-feedback err';
    } finally {
      btn.disabled = false;
      btn.textContent = 'Probar y guardar';
    }
  }

  async function clearFinConfig() {
    const ok = await askConfirm('Desconectar Finanzas', 'Se quitarán la URL de Apps Script y el TOKEN guardados en este celular. Tu hoja de Google Sheets no se modifica.', 'Desconectar');
    if (!ok) return;
    finCfg = { url: '', token: '' };
    finMovs = [];
    finCuotas = [];
    finSubs = [];
    finPlan = normFinPlanObj(null);
    finLastFetch = '';
    try {
      global.localStorage.removeItem(FIN_CFG_KEY);
      global.localStorage.removeItem(FIN_CACHE_KEY);
    } catch (_) {}
    closeSheet('sheet-fin-config');
    renderActiveViews();
    showToast('Finanzas desconectadas');
  }

  function fillSelect(selId, options, selected) {
    const sel = $(selId);
    if (!sel) return;
    const list = [...options];
    if (selected && !list.includes(selected)) list.unshift(selected);
    sel.innerHTML = list.map(v => `<option value="${esc(v)}" ${v === selected ? 'selected' : ''}>${esc(v)}</option>`).join('');
  }

  function onFinTipoChange() {
    $('sh-fm-dest-field').hidden = $('sh-fm-tipo').value !== 'Transferencia';
  }

  function openFinMovSheet(mov, opts) {
    if (!finIsConfigured()) { openFinConfigSheet(); return; }
    const isDraft = !!(opts && opts.draftRef);
    activeDraftIndex = isDraft ? opts.draftRef : null;
    editingFinMovId = (!isDraft && mov && mov.id) ? mov.id : null;

    $('sh-fm-header').textContent = isDraft ? 'Confirmar comprobante' : (editingFinMovId ? 'Editar movimiento' : 'Nuevo movimiento');
    $('sh-fm-tipo').value = (mov && mov.tipo) || 'Gasto';
    $('sh-fm-fecha').value = (mov && isValidKey(mov.fecha)) ? mov.fecha : dateKey(new Date());
    $('sh-fm-monto').value = (mov && mov.monto) ? mov.monto : '';
    $('sh-fm-moneda').value = (mov && mov.moneda) || 'ARS';
    $('sh-fm-desc').value = (mov && mov.descripcion) || '';
    $('sh-fm-notas').value = (mov && mov.notas) || '';
    $('sh-fm-err').hidden = true;
    $('sh-fm-del').hidden = !editingFinMovId;

    fillSelect('sh-fm-cat', finListas.categorias, (mov && mov.categoria) || 'Otros');
    fillSelect('sh-fm-cuenta', finListas.cuentas, (mov && mov.cuenta) || 'Mercado Pago');
    fillSelect('sh-fm-medio', finListas.medios, (mov && mov.medio) || 'Débito');
    fillSelect('sh-fm-dest', finListas.cuentas, (mov && mov.destino) || finListas.cuentas[1] || 'Banco');
    onFinTipoChange();

    const warnBox = $('sh-fm-warn');
    const warnParts = [];
    if (isDraft && mov.aviso) warnParts.push(mov.aviso);
    if (isDraft && mov.duplicado) warnParts.push('Ya existe un movimiento similar con igual fecha y monto.');
    if (isDraft && Array.isArray(mov.dudas) && mov.dudas.length) warnParts.push(`Campos a revisar: ${mov.dudas.join(', ')}.`);
    warnBox.textContent = warnParts.join(' ');
    warnBox.hidden = !warnParts.length;

    const candsBox = $('sh-fm-cands');
    candsBox.innerHTML = '';
    if (isDraft && Array.isArray(mov.candidatos) && mov.candidatos.length) {
      candsBox.hidden = false;
      mov.candidatos.forEach(c => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'm-chip';
        b.textContent = formatMoney(c, mov.moneda);
        b.onclick = () => { $('sh-fm-monto').value = String(c); };
        candsBox.appendChild(b);
      });
    } else {
      candsBox.hidden = true;
    }

    openSheet('sheet-fin-mov');
  }

  async function saveFinMovSheet() {
    const tipo = $('sh-fm-tipo').value;
    const fecha = $('sh-fm-fecha').value;
    const monto = Number($('sh-fm-monto').value);
    const errEl = $('sh-fm-err');

    if (!isValidKey(fecha) || !(monto > 0)) {
      errEl.textContent = 'Ingresá una fecha válida y un monto mayor a 0.';
      errEl.hidden = false;
      return;
    }

    const mov = {
      id: editingFinMovId || null,
      fecha,
      tipo,
      descripcion: $('sh-fm-desc').value.trim() || $('sh-fm-cat').value,
      categoria: $('sh-fm-cat').value,
      cuenta: $('sh-fm-cuenta').value,
      medio: $('sh-fm-medio').value,
      monto: Math.round(monto * 100) / 100,
      moneda: $('sh-fm-moneda').value || 'ARS',
      estado: 'Confirmado',
      notas: $('sh-fm-notas').value.trim(),
      destino: tipo === 'Transferencia' ? $('sh-fm-dest').value : '',
    };

    const btn = $('sh-fm-save-btn');
    btn.disabled = true;
    btn.textContent = 'Guardando...';
    errEl.hidden = true;

    try {
      await finApiSaveMov(mov);
      if (activeDraftIndex) {
        const dr = botMessages[activeDraftIndex.msgIdx]?.drafts?.[activeDraftIndex.dIdx];
        if (dr) dr._saved = true;
        renderBotThread();
      }
      editingFinMovId = null;
      activeDraftIndex = null;
      closeSheet('sheet-fin-mov');
      showToast('Movimiento guardado');
    } catch (err) {
      errEl.textContent = err.message || 'Error al guardar.';
      errEl.hidden = false;
    } finally {
      btn.disabled = false;
      btn.textContent = 'Guardar';
    }
  }

  async function deleteFinMovSheet() {
    if (!editingFinMovId) return;
    const ok = await askConfirm('Eliminar movimiento', 'Se borrará esta fila de tu hoja Movimientos en Google Sheets.', 'Eliminar');
    if (!ok) return;
    try {
      await finApiDeleteMov(editingFinMovId);
      editingFinMovId = null;
      closeSheet('sheet-fin-mov');
      showToast('Movimiento eliminado');
    } catch (err) {
      $('sh-fm-err').textContent = err.message || 'No se pudo eliminar.';
      $('sh-fm-err').hidden = false;
    }
  }

  // ── TAB 1: ITINERARIO (TIMELINE DESKTOP) ────────────────────────────────
  function itinDateOf(dia, semana) {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() - ((d.getDay() + 6) % 7) + semana * 7 + dia);
    return d;
  }

  function timeToMin(h) {
    if (!h) return 9999;
    const [a, b] = h.split(':').map(Number);
    return (a || 0) * 60 + (b || 0);
  }

  function itinOrdered(arr) {
    const sorted = [...arr].sort((a, b) => (a.hora || '99:99').localeCompare(b.hora || '99:99'));
    return [...sorted.filter(i => !i.hora), ...sorted.filter(i => i.hora)];
  }

  function itinFind(id) {
    for (const arr of itinerario.items) {
      const f = arr.find(i => i.id === id);
      if (f) return f;
    }
    return itinerario.eventos.find(e => e.id === id) || null;
  }

  function itinOccursOn(it, key) {
    if (it.hasta && it.hasta < key) return false;
    if (it.excepciones && it.excepciones.includes(key)) return false;
    if (!it.fecha) return !it.desde || it.desde <= key;
    if (key < it.fecha) return false;
    if (it.repite === 'no') return key === it.fecha;
    if (it.repite === '2sem') return daysBetween(it.fecha, key) % 14 === 0;
    if (it.repite === 'mes') {
      const fDay = parseKey(it.fecha).getDate();
      const kd = parseKey(key);
      const ult = new Date(kd.getFullYear(), kd.getMonth() + 1, 0).getDate();
      return kd.getDate() === Math.min(fDay, ult);
    }
    return false;
  }

  function itinActivitiesOf(key) {
    const wd = (parseKey(key).getDay() + 6) % 7;
    return [...itinerario.items[wd], ...itinerario.eventos].filter(it => itinOccursOn(it, key));
  }

  function itinToggleCheck(key, id) {
    const set = new Set(itinerario.checks[key] || []);
    if (set.has(id)) set.delete(id); else set.add(id);
    if (set.size) itinerario.checks[key] = [...set];
    else delete itinerario.checks[key];
    itinerario.updatedAt = nowIso();
    persistAll();
  }

  function itinQuickAddStep(actId, text) {
    const t = String(text || '').trim();
    if (!t) return;
    const it = itinFind(actId);
    if (!it) return;
    if (!Array.isArray(it.pasos)) it.pasos = [];
    it.pasos.push({ id: genId('ps_'), texto: t });
    itinerario.updatedAt = nowIso();
    itinExp[actId] = true;
    persistAll();
  }

  function itinDeleteStep(actId, stepId) {
    const it = itinFind(actId);
    if (!it || !Array.isArray(it.pasos)) return;
    it.pasos = it.pasos.filter(p => p.id !== stepId);
    itinerario.updatedAt = nowIso();
    persistAll();
  }

  function itinMoveWeek(delta) { itinSemana += delta; renderItinerario(); }
  function itinGoToday() { itinSemana = 0; itinDia = (new Date().getDay() + 6) % 7; renderItinerario(); }

  function renderItinerario() {
    const ini = itinDateOf(0, itinSemana);
    const fin = itinDateOf(6, itinSemana);
    $('itin-week-lbl').textContent = itinSemana === 0
      ? 'Esta semana'
      : `${ini.getDate()} ${MESES[ini.getMonth()].slice(0, 3)} – ${fin.getDate()} ${MESES[fin.getMonth()].slice(0, 3)}`;

    const hoyK = dateKey(new Date());
    const strip = $('itin-days-strip');
    strip.innerHTML = '';

    for (let d = 0; d < 7; d++) {
      const fd = itinDateOf(d, itinSemana);
      const kd = dateKey(fd);
      const acts = itinActivitiesOf(kd);
      const hd = new Set(itinerario.checks[kd] || []);
      const pct = acts.length ? Math.round(acts.filter(i => hd.has(i.id)).length / acts.length * 100) : 0;

      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'itin-day-btn' + (d === itinDia ? ' active' : '') + (kd === hoyK ? ' hoy' : '');
      btn.innerHTML = `<span>${DIAS_CORTOS[d]}</span><b>${fd.getDate()}</b><div class="itin-day-bar"><i style="width:${pct}%"></i></div>`;
      btn.onclick = () => { itinDia = d; renderItinerario(); };
      strip.appendChild(btn);
    }

    const selDate = itinDateOf(itinDia, itinSemana);
    const selKey = dateKey(selDate);
    const acts = itinOrdered(itinActivitiesOf(selKey));
    const hechos = new Set(itinerario.checks[selKey] || []);
    const doneCnt = acts.filter(a => hechos.has(a.id)).length;

    $('itin-day-title').textContent = DIAS[itinDia] + (selKey === hoyK ? ' · Hoy' : '');
    $('itin-day-date').textContent = `${selDate.getDate()} de ${MESES[selDate.getMonth()]} de ${selDate.getFullYear()}`;
    $('itin-day-prog').textContent = `${doneCnt}/${acts.length}`;
    $('itin-day-pct').textContent = acts.length ? `${Math.round(doneCnt / acts.length * 100)}% cumplido` : 'Día libre';

    const listEl = $('itin-list');
    listEl.innerHTML = '';
    if (!acts.length) {
      listEl.innerHTML = '<div class="m-empty">Sin actividades para este día.</div>';
      return;
    }

    acts.forEach(a => {
      const done = hechos.has(a.id);
      const pasos = Array.isArray(a.pasos) ? a.pasos : [];
      const hasExtra = pasos.length > 0 || !!(a.notas && a.notas.trim());
      const open = itinExp[a.id] ?? (hasExtra && !done);
      const isUnica = !!a.fecha && a.repite === 'no';
      const repLabel = isUnica ? 'Única' : (a.repite === '2sem' ? 'Quinc.' : (a.repite === 'mes' ? 'Mensual' : 'Semanal'));

      const row = document.createElement('div');
      row.className = 'itin-tl-row';
      row.style.setProperty('--c', a.color);

      const tCol = document.createElement('div');
      tCol.className = 'itin-tl-time';
      tCol.innerHTML = a.hora ? `<b>${esc(a.hora)}</b>${a.fin ? `<small>${esc(a.fin)}</small>` : ''}` : '<small>Día</small>';

      const axis = document.createElement('div');
      axis.className = 'itin-tl-axis';
      axis.innerHTML = '<span class="itin-tl-dot"></span>';

      const card = document.createElement('div');
      card.className = 'itin-tl-card' + (done ? ' done' : '');

      const head = document.createElement('div');
      head.className = 'itin-tl-head';

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'm-cb';
      cb.checked = done;
      cb.onchange = () => itinToggleCheck(selKey, a.id);

      const title = document.createElement('div');
      title.className = 'itin-tl-title';
      title.textContent = a.texto;
      title.onclick = () => { itinExp[a.id] = !open; renderItinerario(); };

      head.appendChild(cb);
      head.appendChild(title);

      if (isUnica || a.repite === '2sem' || a.repite === 'mes') {
        const rb = document.createElement('span');
        rb.className = 'm-pill-tag';
        rb.textContent = repLabel;
        head.appendChild(rb);
      }

      if (pasos.length) {
        const ph = pasos.filter(p => hechos.has(p.id)).length;
        const pb = document.createElement('span');
        pb.className = 'm-pill-tag';
        pb.textContent = `${ph}/${pasos.length}`;
        head.appendChild(pb);
      }

      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'm-icon-btn xs';
      editBtn.innerHTML = SVG.edit;
      editBtn.setAttribute('aria-label', 'Editar actividad');
      editBtn.onclick = () => openItinSheet({ id: a.id, key: selKey });
      head.appendChild(editBtn);

      const expBtn = document.createElement('button');
      expBtn.type = 'button';
      expBtn.className = 'm-icon-btn xs';
      expBtn.innerHTML = open ? SVG.chevUp : SVG.chevDown;
      expBtn.setAttribute('aria-label', 'Desplegar pasos');
      expBtn.onclick = () => { itinExp[a.id] = !open; renderItinerario(); };
      head.appendChild(expBtn);

      card.appendChild(head);

      if (open) {
        const body = document.createElement('div');
        body.className = 'itin-tl-body';

        if (a.notas && a.notas.trim()) {
          const nt = document.createElement('div');
          nt.className = 'tk-notes-txt';
          nt.textContent = a.notas;
          body.appendChild(nt);
        }

        pasos.forEach(p => {
          const pDone = hechos.has(p.id);
          const sRow = document.createElement('div');
          sRow.className = 'itin-step-row' + (pDone ? ' done' : '');

          const pcb = document.createElement('input');
          pcb.type = 'checkbox';
          pcb.className = 'm-cb sm';
          pcb.checked = pDone;
          pcb.onchange = () => itinToggleCheck(selKey, p.id);

          const sp = document.createElement('span');
          sp.textContent = p.texto;
          sp.onclick = () => itinToggleCheck(selKey, p.id);

          const delS = document.createElement('button');
          delS.type = 'button';
          delS.className = 'm-icon-btn xs';
          delS.innerHTML = SVG.x;
          delS.setAttribute('aria-label', 'Quitar paso');
          delS.onclick = () => itinDeleteStep(a.id, p.id);

          sRow.appendChild(pcb);
          sRow.appendChild(sp);
          sRow.appendChild(delS);
          body.appendChild(sRow);
        });

        const addRow = document.createElement('div');
        addRow.className = 'inline-add-row';
        addRow.style.padding = '5px 0';
        const inp = document.createElement('input');
        inp.type = 'text';
        inp.className = 'inline-add-inp';
        inp.placeholder = 'Agregar un paso y presionar Enter';
        inp.onkeydown = e => {
          if (e.key === 'Enter') { e.preventDefault(); itinQuickAddStep(a.id, inp.value); }
        };
        addRow.appendChild(inp);
        body.appendChild(addRow);
        card.appendChild(body);
      }

      row.appendChild(tCol);
      row.appendChild(axis);
      row.appendChild(card);
      listEl.appendChild(row);
    });
  }

  function renderItinDayChips() {
    const cont = $('sh-it-days');
    cont.innerHTML = '';
    DIAS_INI.forEach((lbl, idx) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'day-check-pill' + (itinDaysSel.has(idx) ? ' sel' : '');
      b.textContent = lbl;
      b.onclick = () => {
        if (itinDaysSel.has(idx) && itinDaysSel.size > 1) itinDaysSel.delete(idx);
        else itinDaysSel.add(idx);
        renderItinDayChips();
      };
      cont.appendChild(b);
    });
  }

  function onItinRepChange() {
    const v = $('sh-it-repite').value;
    $('sh-it-days-field').hidden = v !== 'dias';
    $('sh-it-date-field').hidden = v === 'dias';
  }

  function openItinSheet(ctx) {
    editingItin = ctx || null;
    const it = ctx ? itinFind(ctx.id) : null;
    const refKey = ctx ? ctx.key : dateKey(itinDateOf(itinDia, itinSemana));

    $('sh-it-header').textContent = it ? 'Editar actividad' : 'Nueva actividad';
    $('sh-it-texto').value = it ? it.texto : '';
    $('sh-it-hora').value = it?.hora || '';
    $('sh-it-fin').value = it?.fin || '';
    $('sh-it-pasos').value = it ? (it.pasos || []).map(p => p.texto).join('\n') : '';
    $('sh-it-notas').value = it?.notas || '';
    $('sh-it-fecha').value = refKey;
    $('sh-it-repite').value = 'dias';
    $('sh-it-err').hidden = true;
    $('sh-it-del-choice').hidden = true;
    $('sh-it-del-btn').hidden = !it;

    $('sh-it-rep-field').hidden = !!it;
    $('sh-it-days-field').hidden = !!it;
    $('sh-it-date-field').hidden = true;

    itinColorSel = it ? validColor(it.color) : COLORS[0];
    _bindItinSwatches();

    itinDaysSel = new Set([itinDia]);
    renderItinDayChips();
    openSheet('sheet-itin');
  }

  function _bindItinSwatches() {
    renderSwatches('sh-it-colors', itinColorSel, c => { itinColorSel = c; _bindItinSwatches(); });
  }

  function saveItinSheet() {
    const texto = $('sh-it-texto').value.trim();
    const hora = $('sh-it-hora').value;
    const fin = $('sh-it-fin').value;
    const notas = $('sh-it-notas').value.trim();
    const lineas = $('sh-it-pasos').value.split('\n').map(l => l.trim()).filter(Boolean);
    const errEl = $('sh-it-err');

    if (!texto) { $('sh-it-texto').focus(); return; }
    if (fin && (!hora || fin <= hora)) {
      errEl.textContent = 'La hora de fin debe ser posterior a la hora de inicio.';
      errEl.hidden = false;
      return;
    }

    if (editingItin) {
      const it = itinFind(editingItin.id);
      if (it) {
        const oldP = [...(it.pasos || [])];
        it.pasos = lineas.map(l => {
          const k = oldP.findIndex(p => p.texto === l);
          return k >= 0 ? oldP.splice(k, 1)[0] : { id: genId('ps_'), texto: l };
        });
        Object.assign(it, { texto, hora, fin, notas, color: itinColorSel });
      }
    } else {
      const rep = $('sh-it-repite').value;
      const mkPasos = () => lineas.map(l => ({ id: genId('ps_'), texto: l }));
      if (rep === 'dias') {
        const refKey = dateKey(itinDateOf(itinDia, itinSemana));
        itinDaysSel.forEach(d => {
          itinerario.items[d].push({ id: genId('it_'), texto, hora, fin, notas, color: itinColorSel, pasos: mkPasos(), desde: refKey, hasta: '', excepciones: [] });
        });
      } else {
        const fecha = $('sh-it-fecha').value;
        if (!isValidKey(fecha)) { errEl.textContent = 'Elegí una fecha válida.'; errEl.hidden = false; return; }
        itinerario.eventos.push({ id: genId('ev_'), texto, hora, fin, notas, color: itinColorSel, pasos: mkPasos(), fecha, repite: (rep === '2sem' || rep === 'mes') ? rep : 'no', hasta: '', excepciones: [] });
      }
    }

    itinerario.updatedAt = nowIso();
    editingItin = null;
    closeSheet('sheet-itin');
    persistAll();
    markPendingEditedIfAny();
  }

  function requestDeleteItin() {
    if (!editingItin) return;
    const it = itinFind(editingItin.id);
    if (!it) return;
    if (!!it.fecha && it.repite === 'no') confirmDeleteItin('siguientes');
    else $('sh-it-del-choice').hidden = false;
  }

  function confirmDeleteItin(modo) {
    if (!editingItin) return;
    const { id, key } = editingItin;
    const it = itinFind(id);
    if (!it) return;

    if (modo === 'dia') {
      if (!Array.isArray(it.excepciones)) it.excepciones = [];
      if (!it.excepciones.includes(key)) it.excepciones.push(key);
    } else {
      const prevKey = addDaysKey(key, -1);
      const ids = [it.id, ...(it.pasos || []).map(p => p.id)];
      const hayTildesPrevias = Object.keys(itinerario.checks).some(
        k => k <= prevKey && ids.some(x => (itinerario.checks[k] || []).includes(x))
      );
      if (hayTildesPrevias && !(it.fecha && it.repite === 'no')) {
        it.hasta = prevKey;
      } else {
        itinerario.items.forEach((arr, i) => { itinerario.items[i] = arr.filter(x => x.id !== id); });
        itinerario.eventos = itinerario.eventos.filter(x => x.id !== id);
      }
    }

    itinerario.updatedAt = nowIso();
    editingItin = null;
    closeSheet('sheet-itin');
    persistAll();
  }

  // ── TAB 4: NOTAS (BENTO 2 COLUMNAS) ─────────────────────────────────────
  function setNoteFilter(f) { noteFilter = f; renderNotas(); }
  function notesSorted() { return [...notes.filter(n => n.pinned), ...notes.filter(n => !n.pinned)]; }

  function looksLikeCode(body) {
    const s = String(body || '').trim();
    if (!s) return false;
    return s.startsWith('```') || /^(cd |git |py |python|npm |npx |curl |sudo |SELECT |ssh )/i.test(s);
  }

  function renderNotas() {
    document.querySelectorAll('#nt-filter-chips button').forEach(b => {
      b.classList.toggle('active', b.dataset.f === noteFilter);
    });
    const q = ($('nt-search')?.value || '').trim().toLowerCase();
    const list = notesSorted().filter(n => {
      if (noteFilter === 'pinned' && !n.pinned) return false;
      if (q) {
        const hit = (n.title || '').toLowerCase().includes(q) ||
          (n.body || '').toLowerCase().includes(q) ||
          (n.tag || '').toLowerCase().includes(q);
        if (!hit) return false;
      }
      return true;
    });

    const cont = $('nt-list');
    cont.innerHTML = '';
    if (!list.length) {
      cont.innerHTML = `<div class="m-empty">${notes.length ? 'Ninguna nota coincide con el filtro.' : 'Todavía no tenés notas.'}</div>`;
      return;
    }

    list.forEach(n => {
      const card = document.createElement('div');
      card.className = 'nt-card' + (n.pinned ? ' pinned' : '');
      const rawBody = (n.body || '').trim();
      const isMono = looksLikeCode(rawBody);
      const clean = isMono
        ? rawBody.replace(/^```[^\n]*\n?/, '').replace(/\n?```$/, '').trim()
        : rawBody.replace(/```[\s\S]*?```/g, '[código]').replace(/[#*_`>-]/g, ' ').replace(/\s+/g, ' ').trim();
      const d = n.updatedAt ? new Date(n.updatedAt) : null;
      const fTxt = (d && !isNaN(d.getTime())) ? d.toLocaleDateString('es-AR', { day: '2-digit', month: 'short' }) : '';

      card.innerHTML = `
        <div class="nt-card-head">
          <span class="m-dot" style="--c:${validColor(n.color)}"></span>
          <span class="nt-card-title">${esc(n.title || 'Sin título')}</span>
          ${n.pinned ? SVG.pin : ''}
        </div>
        ${clean ? `<div class="nt-card-snip${isMono ? ' mono' : ''}">${esc(clean)}</div>` : ''}
        <div class="nt-card-foot">
          <span>${n.tag ? `<span class="m-pill-tag">${esc(n.tag)}</span>` : ''}</span>
          <span>${esc(fTxt)}</span>
        </div>`;
      card.onclick = () => openNoteEditor(n.id);
      cont.appendChild(card);
    });
  }

  function createNote() {
    const n = { id: genId('nt_'), title: '', body: '', pinned: noteFilter === 'pinned', color: COLORS[notes.length % COLORS.length], tag: '', updatedAt: nowIso() };
    notes.unshift(n);
    persistAll();
    openNoteEditor(n.id, true);
  }

  function openNoteEditor(id, focusTitle = false) {
    const n = notes.find(x => x.id === id);
    if (!n) return;
    pushNavHistory();
    activeNoteId = n.id;
    noteMode = 'edit';
    $('nt-ed-title').value = n.title || '';
    $('nt-ed-tag').value = n.tag || '';
    $('nt-ed-body').value = n.body || '';
    $('nt-pin-btn').classList.toggle('active', !!n.pinned);
    $('nt-save-lbl').textContent = 'Guardado';
    _bindNoteColors(n.color);
    _applyNoteModeUI();
    $('nt-screen').hidden = false;
    if (focusTitle) setTimeout(() => $('nt-ed-title').focus(), 60);
  }

  function _bindNoteColors(sel) {
    renderSwatches('nt-ed-colors', sel, c => {
      const n = notes.find(x => x.id === activeNoteId);
      if (!n) return;
      n.color = c;
      n.updatedAt = nowIso();
      _bindNoteColors(c);
      persistAll();
    });
  }

  function closeNoteEditor() {
    flushNoteSave();
    activeNoteId = null;
    $('nt-screen').hidden = true;
    renderActiveViews();
  }

  function onNoteInput() {
    $('nt-save-lbl').textContent = 'Guardando...';
    clearTimeout(noteSaveTimer);
    noteSaveTimer = setTimeout(() => flushNoteSave(), 400);
  }

  function flushNoteSave() {
    if (noteSaveTimer) { clearTimeout(noteSaveTimer); noteSaveTimer = null; }
    if (!activeNoteId) return;
    const n = notes.find(x => x.id === activeNoteId);
    if (!n) return;
    const t = $('nt-ed-title').value;
    const tg = $('nt-ed-tag').value.trim();
    const b = $('nt-ed-body').value;
    if (n.title !== t || n.tag !== tg || n.body !== b) {
      n.title = t; n.tag = tg; n.body = b; n.updatedAt = nowIso();
      persistAll();
    }
    $('nt-save-lbl').textContent = 'Guardado';
  }

  function setNoteMode(mode) { flushNoteSave(); noteMode = mode; _applyNoteModeUI(); }

  function _applyNoteModeUI() {
    const isEdit = noteMode === 'edit';
    $('nt-mode-edit').classList.toggle('active', isEdit);
    $('nt-mode-read').classList.toggle('active', !isEdit);
    $('nt-toolbar').hidden = !isEdit;
    $('nt-ed-body').hidden = !isEdit;
    const prev = $('nt-ed-preview');
    prev.hidden = isEdit;
    if (!isEdit) prev.innerHTML = renderMarkdown($('nt-ed-body').value);
  }

  function toggleActiveNotePin() {
    const n = notes.find(x => x.id === activeNoteId);
    if (!n) return;
    n.pinned = !n.pinned;
    n.updatedAt = nowIso();
    $('nt-pin-btn').classList.toggle('active', !!n.pinned);
    persistAll();
    showToast(n.pinned ? 'Nota fijada' : 'Nota desfijada');
  }

  async function deleteActiveNote() {
    const n = notes.find(x => x.id === activeNoteId);
    if (!n) return;
    const ok = await askConfirm('Eliminar nota', `¿Eliminar «${n.title || 'Sin título'}»?`, 'Eliminar');
    if (!ok) return;
    if (noteSaveTimer) { clearTimeout(noteSaveTimer); noteSaveTimer = null; }
    notes = notes.filter(x => x.id !== activeNoteId);
    activeNoteId = null;
    $('nt-screen').hidden = true;
    persistAll();
  }

  function noteFmt(kind) {
    const ta = $('nt-ed-body');
    if (!ta) return;
    if (noteMode !== 'edit') setNoteMode('edit');
    const s = ta.selectionStart || 0;
    const e = ta.selectionEnd || 0;
    const sel = ta.value.slice(s, e);
    let ins = '', cursorOffset = 0;

    if (kind === 'bold') { ins = `**${sel || 'texto'}**`; cursorOffset = sel ? ins.length : 2; }
    else if (kind === 'italic') { ins = `*${sel || 'texto'}*`; cursorOffset = sel ? ins.length : 1; }
    else if (kind === 'h2') { ins = `\n## ${sel || 'Título'}`; cursorOffset = ins.length; }
    else if (kind === 'list') { ins = `\n- ${sel || ''}`; cursorOffset = ins.length; }
    else if (kind === 'check') { ins = `\n- [ ] ${sel || ''}`; cursorOffset = ins.length; }
    else if (kind === 'code') { ins = `\n\`\`\`\n${sel || ''}\n\`\`\`\n`; cursorOffset = 5; }

    ta.value = ta.value.slice(0, s) + ins + ta.value.slice(e);
    ta.focus();
    ta.setSelectionRange(s + cursorOffset, s + cursorOffset);
    onNoteInput();
  }

  function inlineMd(text) {
    return esc(text)
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
      .replace(/\*([^*]+)\*/g, '<i>$1</i>');
  }

  function renderMarkdown(raw) {
    const src = String(raw || '');
    if (!src.trim()) return '<div style="color:var(--text-3)">Pasá a Editar para escribir.</div>';
    const lines = src.split('\n');
    const out = [];
    let inCode = false, codeBuf = [];

    lines.forEach((line, idx) => {
      if (line.trim().startsWith('```')) {
        if (inCode) { out.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`); codeBuf = []; inCode = false; }
        else { inCode = true; }
        return;
      }
      if (inCode) { codeBuf.push(line); return; }

      const mCheck = line.match(/^\s*-\s*\[([ xX])\]\s*(.*)$/);
      if (mCheck) {
        const checked = mCheck[1].toLowerCase() === 'x';
        out.push(`<label class="md-check-row${checked ? ' done' : ''}">
          <input type="checkbox" class="m-cb sm" data-md-line="${idx}" ${checked ? 'checked' : ''} onchange="App.toggleMdLine(${idx})">
          <span>${inlineMd(mCheck[2])}</span>
        </label>`);
        return;
      }
      if (/^###\s+/.test(line)) { out.push(`<h3>${inlineMd(line.replace(/^###\s+/, ''))}</h3>`); return; }
      if (/^##\s+/.test(line))  { out.push(`<h2>${inlineMd(line.replace(/^##\s+/, ''))}</h2>`); return; }
      if (/^#\s+/.test(line))   { out.push(`<h1>${inlineMd(line.replace(/^#\s+/, ''))}</h1>`); return; }
      if (/^\s*[-*]\s+/.test(line)) { out.push(`<div style="padding-left:10px">• ${inlineMd(line.replace(/^\s*[-*]\s+/, ''))}</div>`); return; }
      if (!line.trim()) { out.push('<div style="height:6px"></div>'); return; }
      out.push(`<p>${inlineMd(line)}</p>`);
    });
    if (inCode && codeBuf.length) out.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`);
    return out.join('');
  }

  function toggleMdLine(lineIdx) {
    const ta = $('nt-ed-body');
    const lines = ta.value.split('\n');
    if (!lines[lineIdx]) return;
    lines[lineIdx] = lines[lineIdx].replace(/^(\s*-\s*\[)([ xX])(\])/, (_, a, c, b) => a + (c.toLowerCase() === 'x' ? ' ' : 'x') + b);
    ta.value = lines.join('\n');
    flushNoteSave();
    $('nt-ed-preview').innerHTML = renderMarkdown(ta.value);
  }

  // ── SUBVISTA: TAREAS (LISTA MINIMALISTA) ────────────────────────────────
  function taskDueBadge(due) {
    if (!due) return null;
    const dif = daysBetween(dateKey(new Date()), due);
    if (dif < 0) return { txt: dif === -1 ? 'Ayer' : `Hace ${-dif}d`, cls: 'late' };
    if (dif === 0) return { txt: 'Hoy', cls: 'hoy' };
    if (dif === 1) return { txt: 'Mañana', cls: 'hoy' };
    const d = parseKey(due);
    return { txt: `${d.getDate()} ${MESES[d.getMonth()].slice(0, 3)}`, cls: '' };
  }

  function toggleTaskSearch() {
    const dr = $('tk-tools-drawer');
    if (!dr) return;
    dr.hidden = !dr.hidden;
    $('tk-search-toggle')?.classList.toggle('active', !dr.hidden);
    if (!dr.hidden) $('tk-search')?.focus();
  }

  function setTaskCol(c) { taskCol = c; renderTareas(); }
  function setTaskFilter(f) { taskFilter = f; renderTareas(); }

  function renderTareas() {
    const labels = { todo: 'Por hacer', doing: 'En curso', done: 'Listas' };
    document.querySelectorAll('#tk-col-seg button').forEach(b => {
      const c = b.dataset.col;
      b.classList.toggle('active', c === taskCol);
      b.innerHTML = `${labels[c]} <span class="tab-cnt">${tasks[c].length}</span>`;
    });

    document.querySelectorAll('#tk-filter-chips .m-chip').forEach(b => {
      b.classList.toggle('active', b.dataset.f === taskFilter);
    });

    $('tk-clear-done-btn').hidden = !(taskCol === 'done' && tasks.done.length > 0);

    const q = ($('tk-search')?.value || '').trim().toLowerCase();
    const hoyK = dateKey(new Date());
    const list = (tasks[taskCol] || []).filter(t => {
      if (taskFilter === 'high' && t.priority !== 'high') return false;
      if (taskFilter === 'soon' && (!t.due || daysBetween(hoyK, t.due) > 3)) return false;
      if (q) {
        const hit = (t.title || '').toLowerCase().includes(q) ||
          (t.notes || '').toLowerCase().includes(q) ||
          (t.steps || []).some(s => (s.text || '').toLowerCase().includes(q));
        if (!hit) return false;
      }
      return true;
    });

    const cont = $('tk-list');
    cont.innerHTML = '';
    if (!list.length) {
      cont.innerHTML = `<div class="m-empty" style="margin-top:10px">${q || taskFilter !== 'all' ? 'Sin resultados con este filtro.' : 'Sin tareas en esta lista.'}</div>`;
      return;
    }

    const prioColors = { high: '#ef4444', med: '#f59e0b', low: '#22c55e' };
    list.forEach(t => {
      const isDone = taskCol === 'done';
      const steps = Array.isArray(t.steps) ? t.steps : [];
      const stepsDone = steps.filter(s => s.done).length;
      const hasDetail = steps.length > 0 || !!(t.notes && t.notes.trim());
      const open = !!taskExpanded[t.id];

      const row = document.createElement('div');
      row.className = 'tk-flat-row' + (isDone ? ' done' : '');

      const main = document.createElement('div');
      main.className = 'tk-flat-main';

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'm-cb';
      cb.checked = isDone;
      cb.onchange = () => toggleTaskDone(taskCol, t.id);

      const pDot = document.createElement('span');
      pDot.className = 'm-dot';
      pDot.style.setProperty('--c', prioColors[t.priority] || '#f59e0b');

      const title = document.createElement('div');
      title.className = 'tk-flat-title';
      title.textContent = t.title;
      title.onclick = () => {
        if (hasDetail) { taskExpanded[t.id] = !open; renderTareas(); }
        else openTaskSheet({ col: taskCol, id: t.id });
      };

      main.appendChild(cb);
      main.appendChild(pDot);
      main.appendChild(title);

      if (taskCol === 'todo' || taskCol === 'doing') {
        const mv = document.createElement('button');
        mv.type = 'button';
        mv.className = 'm-icon-btn xs';
        mv.innerHTML = taskCol === 'todo' ? SVG.arrowRight : SVG.arrowLeft;
        mv.title = taskCol === 'todo' ? 'Pasar a En curso' : 'Volver a Por hacer';
        mv.onclick = () => moveTaskCol(taskCol, t.id, taskCol === 'todo' ? 'doing' : 'todo');
        main.appendChild(mv);
      }

      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'm-icon-btn xs';
      editBtn.innerHTML = SVG.edit;
      editBtn.setAttribute('aria-label', 'Editar tarea');
      editBtn.onclick = () => openTaskSheet({ col: taskCol, id: t.id });
      main.appendChild(editBtn);

      row.appendChild(main);

      const ven = isDone ? null : taskDueBadge(t.due);
      if (ven || hasDetail) {
        const meta = document.createElement('div');
        meta.className = 'tk-flat-meta';
        if (ven) {
          const dBadge = document.createElement('span');
          dBadge.className = 'm-pill-tag ' + ven.cls;
          dBadge.textContent = ven.txt;
          meta.appendChild(dBadge);
        }
        if (hasDetail) {
          const subBtn = document.createElement('button');
          subBtn.type = 'button';
          subBtn.className = 'm-pill-tag';
          subBtn.style.border = '0';
          subBtn.textContent = steps.length ? `${stepsDone}/${steps.length} pasos` : 'Notas';
          subBtn.onclick = () => { taskExpanded[t.id] = !open; renderTareas(); };
          meta.appendChild(subBtn);
        }
        row.appendChild(meta);
      }

      if (hasDetail && open) {
        const box = document.createElement('div');
        box.className = 'tk-sub-box';
        if (t.notes && t.notes.trim()) {
          const nt = document.createElement('div');
          nt.className = 'tk-notes-txt';
          nt.textContent = t.notes;
          box.appendChild(nt);
        }
        steps.forEach(s => {
          const lbl = document.createElement('label');
          lbl.className = 'tk-step-lbl' + (s.done ? ' done' : '');
          const scb = document.createElement('input');
          scb.type = 'checkbox';
          scb.className = 'm-cb sm';
          scb.checked = !!s.done;
          scb.onchange = () => { s.done = scb.checked; t.updatedAt = nowIso(); persistAll(); };
          const sp = document.createElement('span');
          sp.textContent = s.text;
          lbl.appendChild(scb);
          lbl.appendChild(sp);
          box.appendChild(lbl);
        });
        row.appendChild(box);
      }

      cont.appendChild(row);
    });
  }

  function quickAddTask() {
    const inp = $('tk-quick-inp');
    const title = (inp?.value || '').trim();
    if (!title) return;
    const now = nowIso();
    tasks[taskCol].unshift({
      id: genId('tk_'), title, priority: taskFilter === 'high' ? 'high' : 'med',
      notes: '', steps: [], prevCol: taskCol === 'done' ? 'todo' : taskCol, createdAt: now, updatedAt: now,
    });
    inp.value = '';
    persistAll();
  }

  function toggleTaskDone(col, id) {
    const idx = tasks[col].findIndex(t => t.id === id);
    if (idx < 0) return;
    const [item] = tasks[col].splice(idx, 1);
    item.updatedAt = nowIso();
    if (col === 'done') {
      const dest = ['todo', 'doing'].includes(item.prevCol) ? item.prevCol : 'todo';
      tasks[dest].unshift(item);
    } else {
      item.prevCol = col;
      tasks.done.unshift(item);
    }
    persistAll();
  }

  function moveTaskCol(fromCol, id, toCol) {
    const idx = tasks[fromCol].findIndex(t => t.id === id);
    if (idx < 0) return;
    const [item] = tasks[fromCol].splice(idx, 1);
    item.updatedAt = nowIso();
    if (toCol === 'done') item.prevCol = fromCol;
    tasks[toCol].unshift(item);
    persistAll();
  }

  async function clearDoneTasks() {
    if (!tasks.done.length) return;
    const ok = await askConfirm('Limpiar completadas', `¿Eliminar las ${tasks.done.length} tareas completadas?`, 'Eliminar');
    if (!ok) return;
    tasks.done = [];
    persistAll();
  }

  function openTaskSheet(ctx) {
    editingTask = ctx || null;
    const t = ctx ? (tasks[ctx.col] || []).find(x => x.id === ctx.id) : null;
    $('sh-tk-header').textContent = t ? 'Editar tarea' : 'Nueva tarea';
    $('sh-tk-title').value = t ? t.title : '';
    $('sh-tk-prio').value = t ? (t.priority || 'med') : 'med';
    $('sh-tk-col').value = ctx ? ctx.col : taskCol;
    $('sh-tk-due').value = t?.due || '';
    $('sh-tk-steps').value = t ? (t.steps || []).map(s => s.text).join('\n') : '';
    $('sh-tk-notes').value = t?.notes || '';
    $('sh-tk-del').hidden = !t;
    openSheet('sheet-task');
  }

  function saveTaskSheet() {
    const title = $('sh-tk-title').value.trim();
    if (!title) { $('sh-tk-title').focus(); return; }
    const priority = $('sh-tk-prio').value;
    const targetCol = $('sh-tk-col').value;
    const due = $('sh-tk-due').value;
    const notesTxt = $('sh-tk-notes').value.trim();
    const stepLines = $('sh-tk-steps').value.split('\n').map(l => l.trim()).filter(Boolean);
    const now = nowIso();

    if (editingTask) {
      const { col, id } = editingTask;
      const idx = tasks[col].findIndex(x => x.id === id);
      if (idx >= 0) {
        const t = tasks[col][idx];
        const oldSteps = [...(t.steps || [])];
        t.steps = stepLines.map(line => {
          const k = oldSteps.findIndex(s => s.text === line);
          return k >= 0 ? oldSteps.splice(k, 1)[0] : { id: genId('tk_'), text: line, done: false };
        });
        t.title = title; t.priority = priority; t.notes = notesTxt; t.updatedAt = now;
        if (due) t.due = due; else delete t.due;
        if (targetCol !== col) {
          if (targetCol === 'done') t.prevCol = col;
          tasks[targetCol].unshift(tasks[col].splice(idx, 1)[0]);
        }
      }
    } else {
      tasks[targetCol].unshift({
        id: genId('tk_'), title, priority, ...(due ? { due } : {}), notes: notesTxt,
        steps: stepLines.map(text => ({ id: genId('tk_'), text, done: false })),
        prevCol: targetCol === 'done' ? 'todo' : targetCol, createdAt: now, updatedAt: now,
      });
    }
    editingTask = null;
    closeSheet('sheet-task');
    persistAll();
    markPendingEditedIfAny();
  }

  function deleteTaskFromSheet() {
    if (!editingTask) return;
    const { col, id } = editingTask;
    tasks[col] = tasks[col].filter(t => t.id !== id);
    editingTask = null;
    closeSheet('sheet-task');
    persistAll();
  }

  // ── SUBVISTA: CONTRASEÑAS (BÓVEDA 100% LOCAL AES-256-GCM) ───────────────
  function bytesToB64(u8) {
    let s = '';
    for (let i = 0; i < u8.length; i++) s += String.fromCharCode(u8[i]);
    return btoa(s);
  }
  function b64ToBytes(b64) {
    const bin = atob(b64);
    const u8 = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
    return u8;
  }

  function hasVaultRecord() {
    try { return !!global.localStorage.getItem(VAULT_KEY); } catch (_) { return false; }
  }

  async function deriveVaultKey(pin, saltBytes) {
    const enc = new TextEncoder();
    const keyMat = await crypto.subtle.importKey('raw', enc.encode(pin), 'PBKDF2', false, ['deriveKey']);
    return crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt: saltBytes, iterations: 100000, hash: 'SHA-256' },
      keyMat,
      { name: 'AES-GCM', length: 256 },
      false,
      ['encrypt', 'decrypt']
    );
  }

  async function saveVaultEncrypted(pin, items) {
    const plain = JSON.stringify({ v: 1, items });
    if (global.crypto && global.crypto.subtle) {
      const salt = crypto.getRandomValues(new Uint8Array(16));
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const key = await deriveVaultKey(pin, salt);
      const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(plain));
      global.localStorage.setItem(VAULT_KEY, JSON.stringify({
        mode: 'aes-gcm', salt: bytesToB64(salt), iv: bytesToB64(iv), ct: bytesToB64(new Uint8Array(ct)),
      }));
    } else {
      const enc = new TextEncoder().encode(plain);
      const key = new TextEncoder().encode(pin);
      const out = new Uint8Array(enc.length);
      for (let i = 0; i < enc.length; i++) out[i] = enc[i] ^ key[i % key.length];
      global.localStorage.setItem(VAULT_KEY, JSON.stringify({ mode: 'xor-dev', ct: bytesToB64(out) }));
    }
  }

  async function loadVaultDecrypted(pin) {
    const raw = global.localStorage.getItem(VAULT_KEY);
    if (!raw) throw new Error('No existe bóveda.');
    const obj = JSON.parse(raw);
    if (obj.mode === 'aes-gcm' && global.crypto && global.crypto.subtle) {
      const key = await deriveVaultKey(pin, b64ToBytes(obj.salt));
      const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64ToBytes(obj.iv) }, key, b64ToBytes(obj.ct));
      const parsed = JSON.parse(new TextDecoder().decode(pt));
      if (!parsed || !Array.isArray(parsed.items)) throw new Error('Clave incorrecta.');
      return parsed.items;
    } else if (obj.mode === 'xor-dev') {
      const enc = b64ToBytes(obj.ct);
      const key = new TextEncoder().encode(pin);
      const out = new Uint8Array(enc.length);
      for (let i = 0; i < enc.length; i++) out[i] = enc[i] ^ key[i % key.length];
      const parsed = JSON.parse(new TextDecoder().decode(out));
      if (!parsed || !Array.isArray(parsed.items)) throw new Error('Clave incorrecta.');
      return parsed.items;
    }
    throw new Error('Contexto no compatible.');
  }

  function renderPasswordsView() {
    const exists = hasVaultRecord();
    $('pw-setup-box').hidden = exists;
    $('pw-lock-box').hidden = !exists || pwUnlocked;
    $('pw-vault-box').hidden = !exists || !pwUnlocked;
    if (exists && pwUnlocked) renderPasswords();
  }

  async function pwSetupVault() {
    const p1 = $('pw-setup-pin').value;
    const p2 = $('pw-setup-pin2').value;
    const err = $('pw-setup-err');
    if (p1.length < 4) { err.textContent = 'Usá al menos 4 caracteres.'; return; }
    if (p1 !== p2) { err.textContent = 'Las claves no coinciden.'; return; }
    err.textContent = '';
    await saveVaultEncrypted(p1, []);
    pwPinMem = p1; pwItems = []; pwUnlocked = true;
    $('pw-setup-pin').value = ''; $('pw-setup-pin2').value = '';
    renderPasswordsView();
    showToast('Bóveda local creada');
  }

  async function pwUnlockVault() {
    const pin = $('pw-unlock-pin').value;
    const err = $('pw-unlock-err');
    if (!pin) return;
    try {
      pwItems = await loadVaultDecrypted(pin);
      pwPinMem = pin; pwUnlocked = true; pwRevealed = {};
      $('pw-unlock-pin').value = ''; err.textContent = '';
      renderPasswordsView();
    } catch (_) {
      err.textContent = 'PIN o clave incorrecta.';
    }
  }

  function pwLockVault() {
    pwUnlocked = false; pwPinMem = ''; pwItems = []; pwRevealed = {};
    renderPasswordsView();
    showToast('Bóveda bloqueada');
  }

  async function pwResetVaultPrompt() {
    const ok = await askConfirm('Reiniciar bóveda local', 'Esto borrará todas las contraseñas guardadas en este teléfono para crear un PIN nuevo. Esta acción no se puede deshacer.', 'Borrar y reiniciar');
    if (!ok) return;
    try { global.localStorage.removeItem(VAULT_KEY); } catch (_) {}
    pwLockVault();
  }

  function renderPasswords() {
    const q = ($('pw-search')?.value || '').trim().toLowerCase();
    const list = pwItems.filter(it =>
      !q || (it.site || '').toLowerCase().includes(q) || (it.user || '').toLowerCase().includes(q) || (it.notes || '').toLowerCase().includes(q)
    );
    const cont = $('pw-list');
    cont.innerHTML = '';
    if (!list.length) {
      cont.innerHTML = `<div class="m-empty">${pwItems.length ? 'Sin resultados.' : 'Todavía no guardaste contraseñas locales.'}</div>`;
      return;
    }

    list.forEach(it => {
      const show = !!pwRevealed[it.id];
      const card = document.createElement('div');
      card.className = 'pw-item';

      const top = document.createElement('div');
      top.className = 'm-row-between';
      top.innerHTML = `<div style="min-width:0"><div class="pw-site">${esc(it.site)}</div>${it.user ? `<div class="pw-user">${esc(it.user)}</div>` : ''}</div>`;

      const topActs = document.createElement('div');
      topActs.className = 'm-row';
      topActs.style.gap = '4px';

      if (it.user) {
        const cu = document.createElement('button');
        cu.type = 'button'; cu.className = 'm-icon-btn xs'; cu.innerHTML = SVG.user; cu.title = 'Copiar usuario';
        cu.onclick = () => copyToClipboard(it.user, 'Usuario copiado');
        topActs.appendChild(cu);
      }

      const ed = document.createElement('button');
      ed.type = 'button'; ed.className = 'm-icon-btn xs'; ed.innerHTML = SVG.edit; ed.title = 'Editar';
      ed.onclick = () => openPwSheet(it.id);
      topActs.appendChild(ed);

      top.appendChild(topActs);
      card.appendChild(top);

      const secRow = document.createElement('div');
      secRow.className = 'pw-secret-row';
      const val = document.createElement('span');
      val.className = 'pw-secret-val';
      val.textContent = show ? it.secret : '••••••••••••';

      const secActs = document.createElement('div');
      secActs.className = 'm-row';
      secActs.style.gap = '4px';

      const eye = document.createElement('button');
      eye.type = 'button'; eye.className = 'm-icon-btn xs'; eye.innerHTML = show ? SVG.eyeOff : SVG.eye; eye.title = show ? 'Ocultar' : 'Ver';
      eye.onclick = () => { pwRevealed[it.id] = !show; renderPasswords(); };

      const cp = document.createElement('button');
      cp.type = 'button'; cp.className = 'm-icon-btn xs'; cp.innerHTML = SVG.copy; cp.title = 'Copiar contraseña';
      cp.onclick = () => copyToClipboard(it.secret, 'Contraseña copiada');

      secActs.appendChild(eye);
      secActs.appendChild(cp);
      secRow.appendChild(val);
      secRow.appendChild(secActs);
      card.appendChild(secRow);

      if (it.notes) {
        const nt = document.createElement('div');
        nt.className = 'm-card-sub';
        nt.textContent = it.notes;
        card.appendChild(nt);
      }
      cont.appendChild(card);
    });
  }

  function openPwSheet(id) {
    editingPwId = id || null;
    const it = id ? pwItems.find(x => x.id === id) : null;
    $('sh-pw-header').textContent = it ? 'Editar credencial' : 'Nueva credencial';
    $('sh-pw-site').value = it ? it.site : '';
    $('sh-pw-user').value = it ? it.user : '';
    $('sh-pw-secret').value = it ? it.secret : '';
    $('sh-pw-secret').type = 'password';
    $('sh-pw-notes').value = it ? it.notes : '';
    $('sh-pw-del').hidden = !it;
    openSheet('sheet-password');
  }

  function pwToggleSecretVis() {
    const inp = $('sh-pw-secret');
    if (inp) inp.type = inp.type === 'password' ? 'text' : 'password';
  }

  function pwGenerateRandom() {
    const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%&*';
    const arr = new Uint32Array(16);
    crypto.getRandomValues(arr);
    let out = '';
    for (let i = 0; i < arr.length; i++) out += chars[arr[i] % chars.length];
    const inp = $('sh-pw-secret');
    inp.value = out;
    inp.type = 'text';
  }

  async function savePwSheet() {
    const site = $('sh-pw-site').value.trim();
    const user = $('sh-pw-user').value.trim();
    const secret = $('sh-pw-secret').value;
    const notesTxt = $('sh-pw-notes').value.trim();
    if (!site || !secret) return;

    if (editingPwId) {
      const it = pwItems.find(x => x.id === editingPwId);
      if (it) Object.assign(it, { site, user, secret, notes: notesTxt, updatedAt: nowIso() });
    } else {
      pwItems.unshift({ id: genId('pw_'), site, user, secret, notes: notesTxt, updatedAt: nowIso() });
    }
    await saveVaultEncrypted(pwPinMem, pwItems);
    editingPwId = null;
    closeSheet('sheet-password');
    renderPasswords();
    showToast('Credencial guardada localmente');
  }

  async function deletePwSheet() {
    if (!editingPwId) return;
    const ok = await askConfirm('Eliminar credencial', '¿Eliminar esta contraseña de tu bóveda local?', 'Eliminar');
    if (!ok) return;
    pwItems = pwItems.filter(x => x.id !== editingPwId);
    await saveVaultEncrypted(pwPinMem, pwItems);
    editingPwId = null;
    closeSheet('sheet-password');
    renderPasswords();
  }

  // ── TAB 5: HUB MÁS + SUBVISTAS ──────────────────────────────────────────
  function renderMasHub() {
    const pendTk = tasks.todo.length + tasks.doing.length;
    if ($('hub-cnt-tareas')) $('hub-cnt-tareas').textContent = `${pendTk} ${pendTk === 1 ? 'pendiente' : 'pendientes'} · ${tasks.done.length} listas`;
    if ($('hub-cnt-passwords')) $('hub-cnt-passwords').textContent = hasVaultRecord() ? (pwUnlocked ? `${pwItems.length} guardadas · Desbloqueada` : 'Protegida con PIN · Solo local') : 'Sin configurar · Solo local';

    const totSc = shortcuts.secciones.reduce((a, s) => a + s.items.length, 0);
    $('hub-cnt-accesos').textContent = `${totSc} ${totSc === 1 ? 'enlace' : 'enlaces'} en ${shortcuts.secciones.length} secciones`;

    const totCur = cursos.carpetas.length;
    const totVid = cursos.carpetas.reduce((a, c) => a + c.videos.length, 0);
    $('hub-cnt-cursos').textContent = `${totCur} ${totCur === 1 ? 'carpeta' : 'carpetas'} · ${totVid} clases`;

    $('hub-cnt-entrada').textContent = enEstado !== 'detenido'
      ? `Activa (${formatHMS(timerCurrentSec())})`
      : `${entradas.length} ${entradas.length === 1 ? 'sesión registrada' : 'sesiones registradas'}`;
  }

  // ── SUBVISTA: ACCESOS DIRECTOS ──────────────────────────────────────────
  function setScFilter(f) { scFilter = f; renderAccesos(); }

  function renderAccesos() {
    document.querySelectorAll('#sc-chips-m .m-chip').forEach(b => b.classList.toggle('active', b.dataset.f === scFilter));
    const q = ($('sc-search-m')?.value || '').trim().toLowerCase();
    const cont = $('sc-list-m');
    cont.innerHTML = '';

    if (!shortcuts.secciones.length) {
      cont.innerHTML = '<div class="m-empty">Todavía no tenés secciones de accesos directos.</div>';
      return;
    }

    let shown = 0;
    shortcuts.secciones.forEach(sec => {
      const items = sec.items.filter(it => {
        if (scFilter === 'favs' && !it.fav) return false;
        if (q) return it.nombre.toLowerCase().includes(q) || (it.url || '').toLowerCase().includes(q) || sec.nombre.toLowerCase().includes(q);
        return true;
      });
      if (!items.length && (q || scFilter === 'favs')) return;
      shown++;

      const wrap = document.createElement('div');
      wrap.className = 'm-card';

      const head = document.createElement('div');
      head.className = 'm-row-between';
      head.innerHTML = `<div class="m-row"><span class="m-dot" style="--c:${validColor(sec.color)}"></span><b>${esc(sec.nombre)}</b><span class="m-card-sub">(${items.length})</span></div>`;
      const editSecBtn = document.createElement('button');
      editSecBtn.type = 'button'; editSecBtn.className = 'm-icon-btn xs'; editSecBtn.innerHTML = SVG.edit;
      editSecBtn.onclick = () => openSectionSheet(sec.id);
      head.appendChild(editSecBtn);
      wrap.appendChild(head);

      const grid = document.createElement('div');
      grid.className = 'sc-grid-m';
      items.forEach(it => {
        const tile = document.createElement('div');
        tile.className = 'sc-tile';
        let dom = '';
        try { dom = new URL(it.url).hostname.replace(/^www\./, ''); } catch (_) { dom = it.url; }
        const icoHtml = (it.tipo === 'emoji' && it.emoji)
          ? esc(it.emoji)
          : (dom ? `<img src="https://icons.duckduckgo.com/ip3/${encodeURIComponent(dom)}.ico" alt="" onerror="this.remove()">` : esc((it.nombre || '?')[0].toUpperCase()));

        tile.innerHTML = `
          <div class="sc-ico">${icoHtml}</div>
          <div class="sc-info">
            <b>${it.fav ? SVG.star : ''}<span>${esc(it.nombre)}</span></b>
            <small>${esc(dom)}</small>
          </div>`;
        tile.onclick = () => openExternalUrl(it.url);

        const more = document.createElement('button');
        more.type = 'button'; more.className = 'm-icon-btn xs'; more.innerHTML = SVG.edit;
        more.onclick = e => { e.stopPropagation(); openShortcutSheet(sec.id, it.id); };
        tile.appendChild(more);
        grid.appendChild(tile);
      });
      wrap.appendChild(grid);
      cont.appendChild(wrap);
    });

    if (!shown) cont.innerHTML = '<div class="m-empty">Sin accesos para este filtro.</div>';
  }

  function openShortcutSheet(secId, itemId) {
    if (!shortcuts.secciones.length) {
      shortcuts.secciones.push({ id: genId('sec_'), nombre: 'General', color: COLORS[0], collapsed: false, updatedAt: nowIso(), items: [] });
    }
    const sec = secId ? shortcuts.secciones.find(s => s.id === secId) : shortcuts.secciones[0];
    const it = (sec && itemId) ? sec.items.find(x => x.id === itemId) : null;
    editingSc = it ? { secId: sec.id, itemId: it.id } : null;

    $('sh-sc-header').textContent = it ? 'Editar acceso' : 'Nuevo acceso';
    $('sh-sc-name').value = it ? it.nombre : '';
    $('sh-sc-url').value = it ? it.url : '';
    $('sh-sc-emoji').value = (it && it.tipo === 'emoji') ? (it.emoji || '') : '';
    $('sh-sc-fav').checked = it ? !!it.fav : (scFilter === 'favs');
    $('sh-sc-del').hidden = !it;

    const sel = $('sh-sc-sec');
    sel.innerHTML = shortcuts.secciones.map(s => `<option value="${esc(s.id)}" ${sec && s.id === sec.id ? 'selected' : ''}>${esc(s.nombre)}</option>`).join('');
    openSheet('sheet-shortcut');
  }

  function saveShortcutSheet() {
    const nombre = $('sh-sc-name').value.trim();
    const urlRaw = $('sh-sc-url').value.trim();
    const emoji = $('sh-sc-emoji').value.trim();
    const fav = $('sh-sc-fav').checked;
    const targetSecId = $('sh-sc-sec').value;
    if (!nombre || !urlRaw) return;
    const url = /^https?:\/\//i.test(urlRaw) ? urlRaw : 'https://' + urlRaw;
    const targetSec = shortcuts.secciones.find(s => s.id === targetSecId) || shortcuts.secciones[0];
    if (!targetSec) return;

    const item = { id: editingSc ? editingSc.itemId : genId('sc_'), nombre, url, tipo: emoji ? 'emoji' : 'favicon', emoji, fav };

    if (editingSc) {
      const oldSec = shortcuts.secciones.find(s => s.id === editingSc.secId);
      const idx = oldSec ? oldSec.items.findIndex(x => x.id === editingSc.itemId) : -1;
      if (oldSec && idx >= 0) {
        oldSec.updatedAt = nowIso();
        if (oldSec.id === targetSec.id) oldSec.items[idx] = item;
        else { oldSec.items.splice(idx, 1); targetSec.items.push(item); }
      }
    } else {
      targetSec.items.push(item);
    }
    targetSec.updatedAt = nowIso();
    editingSc = null;
    closeSheet('sheet-shortcut');
    persistAll();
  }

  function deleteShortcutSheet() {
    if (!editingSc) return;
    const sec = shortcuts.secciones.find(s => s.id === editingSc.secId);
    if (sec) { sec.items = sec.items.filter(x => x.id !== editingSc.itemId); sec.updatedAt = nowIso(); }
    editingSc = null;
    closeSheet('sheet-shortcut');
    persistAll();
  }

  function openSectionSheet(secId) {
    editingSecId = secId || null;
    const sec = secId ? shortcuts.secciones.find(s => s.id === secId) : null;
    $('sh-sec-header').textContent = sec ? 'Editar sección' : 'Nueva sección';
    $('sh-sec-name').value = sec ? sec.nombre : '';
    $('sh-sec-del').hidden = !sec;
    secColorSel = sec ? validColor(sec.color) : COLORS[shortcuts.secciones.length % COLORS.length];
    const paint = () => renderSwatches('sh-sec-colors', secColorSel, c => { secColorSel = c; paint(); });
    paint();
    openSheet('sheet-section');
  }

  function saveSectionSheet() {
    const nombre = $('sh-sec-name').value.trim();
    if (!nombre) return;
    if (editingSecId) {
      const sec = shortcuts.secciones.find(s => s.id === editingSecId);
      if (sec) { sec.nombre = nombre; sec.color = secColorSel; sec.updatedAt = nowIso(); }
    } else {
      shortcuts.secciones.push({ id: genId('sec_'), nombre, color: secColorSel, collapsed: false, updatedAt: nowIso(), items: [] });
    }
    editingSecId = null;
    closeSheet('sheet-section');
    persistAll();
  }

  async function deleteSectionSheet() {
    if (!editingSecId) return;
    const sec = shortcuts.secciones.find(s => s.id === editingSecId);
    if (!sec) return;
    const ok = await askConfirm('Eliminar sección', `¿Eliminar «${sec.nombre}» y sus enlaces?`, 'Eliminar');
    if (!ok) return;
    shortcuts.secciones = shortcuts.secciones.filter(s => s.id !== editingSecId);
    editingSecId = null;
    closeSheet('sheet-section');
    persistAll();
  }

  // ── SUBVISTA: CURSOS ────────────────────────────────────────────────────
  function renderCursos() {
    const q = ($('cur-search-m')?.value || '').trim().toLowerCase();
    const list = cursos.carpetas.filter(c => !q || c.nombre.toLowerCase().includes(q) || (c.etiqueta || '').toLowerCase().includes(q));
    const cont = $('cur-list-m');
    cont.innerHTML = '';
    if (!list.length) { cont.innerHTML = '<div class="m-empty">No tenés carpetas de cursos todavía.</div>'; return; }

    list.forEach(c => {
      const tot = c.videos.length;
      const vistos = c.videos.filter(v => v.visto).length;
      const pct = tot ? Math.round(vistos / tot * 100) : 0;

      const card = document.createElement('div');
      card.className = 'm-card';
      card.style.setProperty('--c', validColor(c.color));
      card.innerHTML = `
        <div class="m-row-between">
          <div class="m-row"><span class="m-dot" style="--c:${validColor(c.color)}"></span><b>${esc(c.nombre)}</b></div>
          ${c.etiqueta ? `<span class="m-pill-tag">${esc(c.etiqueta)}</span>` : ''}
        </div>
        <div class="cur-prog"><i style="width:${pct}%"></i></div>
        <div class="m-row-between" style="font-size:12px;color:var(--text-3)">
          <span>${vistos} de ${tot} clases vistas</span><span>${pct}%</span>
        </div>`;
      card.onclick = () => { activeCursoId = c.id; openSub('curso-detalle'); };
      cont.appendChild(card);
    });
  }

  function setCursoVidFilter(f) { cursoVidFilter = f; renderCursoDetalle(); }

  function renderCursoDetalle() {
    const c = cursos.carpetas.find(x => x.id === activeCursoId);
    if (!c) { currentSub = 'cursos'; updateShellNavigation(); return; }
    $('hdr-title').textContent = c.nombre;
    const tot = c.videos.length;
    const vistos = c.videos.filter(v => v.visto).length;
    const pct = tot ? Math.round(vistos / tot * 100) : 0;

    const head = $('cur-det-head');
    head.style.setProperty('--c', validColor(c.color));
    head.innerHTML = `
      <div class="m-row-between">
        <div>
          <div style="font-size:15.5px;font-weight:650">${esc(c.nombre)}</div>
          <div class="m-card-sub">${vistos}/${tot} clases completadas (${pct}%)</div>
        </div>
        <button type="button" class="m-icon-btn sm" id="cur-edit-folder-btn" title="Editar curso y apuntes">${SVG.edit}</button>
      </div>
      <div class="cur-prog"><i style="width:${pct}%"></i></div>
      ${c.notas ? `<div style="font-size:12.5px;color:var(--text-2);white-space:pre-wrap;max-height:90px;overflow:hidden">${esc(c.notas)}</div>` : ''}`;
    head.querySelector('#cur-edit-folder-btn').onclick = () => openCursoSheet(c.id);

    document.querySelectorAll('#cur-vid-chips .m-chip').forEach(b => b.classList.toggle('active', b.dataset.f === cursoVidFilter));

    const vids = c.videos.filter(v => {
      if (cursoVidFilter === 'pendientes') return !v.visto;
      if (cursoVidFilter === 'vistos') return !!v.visto;
      return true;
    });

    const listEl = $('cur-vid-list');
    listEl.innerHTML = '';
    if (!vids.length) { listEl.innerHTML = '<div class="m-empty">Sin clases con este filtro.</div>'; return; }

    vids.forEach((v, idx) => {
      const row = document.createElement('div');
      row.className = 'vid-row';

      const thumb = document.createElement('img');
      thumb.className = 'vid-thumb';
      thumb.src = `https://i.ytimg.com/vi/${encodeURIComponent(v.yt)}/mqdefault.jpg`;
      thumb.alt = '';
      thumb.onclick = () => openExternalUrl(`https://www.youtube.com/watch?v=${encodeURIComponent(v.yt)}`);

      const mid = document.createElement('div');
      mid.style.flex = '1';
      mid.style.minWidth = '0';
      mid.innerHTML = `
        <div style="font-size:13.5px;font-weight:550;${v.visto ? 'text-decoration:line-through;color:var(--text-3)' : ''}">${esc(v.titulo || `Clase ${idx + 1}`)}</div>
        <div class="m-row" style="font-size:11px;color:var(--text-3);margin-top:3px;gap:5px">
          ${v.notas ? `${SVG.note}<span>Apuntes ·</span>` : ''}
          <span>YouTube</span>${SVG.external}
        </div>`;
      mid.onclick = () => openVideoSheet(v.id);

      const cb = document.createElement('input');
      cb.type = 'checkbox'; cb.className = 'm-cb'; cb.checked = !!v.visto;
      cb.onchange = () => { v.visto = cb.checked; v.vistoEn = v.visto ? nowIso() : ''; c.updatedAt = nowIso(); persistAll(); };

      row.appendChild(thumb);
      row.appendChild(mid);
      row.appendChild(cb);
      listEl.appendChild(row);
    });
  }

  function openCursoSheet(cid) {
    editingCursoId = cid || null;
    const c = cid ? cursos.carpetas.find(x => x.id === cid) : null;
    $('sh-cur-header').textContent = c ? 'Editar curso y apuntes' : 'Nueva carpeta de curso';
    $('sh-cur-name').value = c ? c.nombre : '';
    $('sh-cur-tag').value = c?.etiqueta || '';
    $('sh-cur-notas').value = c?.notas || '';
    $('sh-cur-del').hidden = !c;
    cursoColorSel = c ? validColor(c.color) : COLORS[cursos.carpetas.length % COLORS.length];
    const paint = () => renderSwatches('sh-cur-colors', cursoColorSel, col => { cursoColorSel = col; paint(); });
    paint();
    openSheet('sheet-curso');
  }

  function saveCursoSheet() {
    const nombre = $('sh-cur-name').value.trim();
    if (!nombre) return;
    const etiqueta = $('sh-cur-tag').value.trim();
    const notas = $('sh-cur-notas').value;

    if (editingCursoId) {
      const c = cursos.carpetas.find(x => x.id === editingCursoId);
      if (c) Object.assign(c, { nombre, etiqueta, color: cursoColorSel, notas, updatedAt: nowIso() });
    } else {
      cursos.carpetas.push({ id: genId('cur_'), nombre, etiqueta, color: cursoColorSel, notas, updatedAt: nowIso(), videos: [] });
    }
    editingCursoId = null;
    closeSheet('sheet-curso');
    persistAll();
  }

  async function deleteCursoSheet() {
    if (!editingCursoId) return;
    const c = cursos.carpetas.find(x => x.id === editingCursoId);
    if (!c) return;
    const ok = await askConfirm('Eliminar curso', `¿Eliminar la carpeta «${c.nombre}»?`, 'Eliminar');
    if (!ok) return;
    cursos.carpetas = cursos.carpetas.filter(x => x.id !== editingCursoId);
    if (activeCursoId === editingCursoId) { activeCursoId = null; currentSub = 'cursos'; }
    editingCursoId = null;
    closeSheet('sheet-curso');
    persistAll();
    updateShellNavigation();
  }

  function extractYtId(raw) {
    const s = String(raw || '').trim();
    if (/^[\w-]{11}$/.test(s)) return s;
    const m = s.match(/(?:v=|youtu\.be\/|embed\/|shorts\/)([\w-]{11})/);
    return m ? m[1] : '';
  }

  function openVideoSheet(vidId) {
    const c = cursos.carpetas.find(x => x.id === activeCursoId);
    if (!c) return;
    const v = vidId ? c.videos.find(x => x.id === vidId) : null;
    editingVideoId = v ? v.id : null;
    $('sh-vid-header').textContent = v ? 'Editar clase y apuntes' : 'Agregar clase de YouTube';
    $('sh-vid-url-field').hidden = !!v;
    $('sh-vid-url').value = v ? v.yt : '';
    $('sh-vid-title').value = v ? v.titulo : '';
    $('sh-vid-notas').value = v ? (v.notas || '') : '';
    $('sh-vid-err').hidden = true;
    $('sh-vid-del').hidden = !v;
    openSheet('sheet-video');
  }

  function saveVideoSheet() {
    const c = cursos.carpetas.find(x => x.id === activeCursoId);
    if (!c) return;
    const titulo = $('sh-vid-title').value.trim();
    const notas = $('sh-vid-notas').value;

    if (editingVideoId) {
      const v = c.videos.find(x => x.id === editingVideoId);
      if (v) { v.titulo = titulo || v.titulo; v.notas = notas; c.updatedAt = nowIso(); }
    } else {
      const yt = extractYtId($('sh-vid-url').value);
      if (!yt) { $('sh-vid-err').textContent = 'Pegá un link válido de YouTube.'; $('sh-vid-err').hidden = false; return; }
      c.videos.push({ id: genId('vid_'), yt, titulo: titulo || `Video ${c.videos.length + 1}`, canal: '', visto: false, vistoEn: '', notas, progresoSeg: 0, duracionSeg: 0 });
      c.updatedAt = nowIso();
    }
    editingVideoId = null;
    closeSheet('sheet-video');
    persistAll();
  }

  function deleteVideoSheet() {
    const c = cursos.carpetas.find(x => x.id === activeCursoId);
    if (!c || !editingVideoId) return;
    c.videos = c.videos.filter(v => v.id !== editingVideoId);
    c.updatedAt = nowIso();
    editingVideoId = null;
    closeSheet('sheet-video');
    persistAll();
  }

  // ── SUBVISTA: ENTRADA ───────────────────────────────────────────────────
  function timerCurrentSec() {
    if (enEstado === 'corriendo' && enStartMs != null) {
      return enBaseSeg + Math.max(0, Math.floor((Date.now() - enStartMs) / 1000));
    }
    return enBaseSeg;
  }

  function saveActiveTimerLocal() {
    try {
      if (enEstado === 'detenido') global.localStorage.removeItem(ENTRADA_ACTIVA_KEY);
      else global.localStorage.setItem(ENTRADA_ACTIVA_KEY, JSON.stringify({ estado: enEstado, startMs: enStartMs, baseSeg: enBaseSeg, inicioIso: enInicioIso, tareas: enTareasLive }));
    } catch (_) {}
  }

  function restoreActiveTimerLocal() {
    try {
      const raw = global.localStorage.getItem(ENTRADA_ACTIVA_KEY);
      if (!raw) return;
      const s = JSON.parse(raw);
      if (!s || !s.estado || s.estado === 'detenido') return;
      enEstado = s.estado === 'pausado' ? 'pausado' : 'corriendo';
      enBaseSeg = Math.max(0, Number(s.baseSeg) || 0);
      enStartMs = (enEstado === 'corriendo' && s.startMs) ? Number(s.startMs) : null;
      enInicioIso = s.inicioIso || nowIso();
      enTareasLive = Array.isArray(s.tareas) ? s.tareas.map(String) : [];
      if (enEstado === 'corriendo') startTimerInterval();
    } catch (_) {}
  }

  function startTimerInterval() { clearInterval(enTickTimer); enTickTimer = setInterval(syncTimerUI, 500); }

  function syncTimerUI() {
    const sec = timerCurrentSec();
    const hms = formatHMS(sec);
    const dotCls = 'm-status-dot' + (enEstado === 'corriendo' ? ' run' : enEstado === 'pausado' ? ' pause' : '');
    const lbl = enEstado === 'corriendo' ? 'Trabajando' : enEstado === 'pausado' ? 'En pausa' : 'Sin jornada activa';
    const btnTxt = enEstado === 'corriendo' ? 'Pausar' : enEstado === 'pausado' ? 'Reanudar' : 'Iniciar jornada';

    if ($('hoy-timer-val')) $('hoy-timer-val').textContent = enEstado === 'detenido' ? '00:00:00' : hms;
    if ($('hoy-timer-dot')) $('hoy-timer-dot').className = dotCls;
    if ($('hoy-timer-sub')) $('hoy-timer-sub').textContent = lbl;
    if ($('hoy-timer-toggle')) $('hoy-timer-toggle').textContent = btnTxt;
    if ($('hoy-timer-fin')) $('hoy-timer-fin').hidden = enEstado === 'detenido';

    if ($('en-timer-m')) $('en-timer-m').textContent = enEstado === 'detenido' ? '00:00:00' : hms;
    if ($('en-dot-m')) $('en-dot-m').className = dotCls;
    if ($('en-status-m')) $('en-status-m').textContent = lbl;
    if ($('en-btn-toggle-m')) $('en-btn-toggle-m').textContent = btnTxt;
    if ($('en-btn-fin-m')) $('en-btn-fin-m').hidden = enEstado === 'detenido';
    if ($('en-live-wrap-m')) $('en-live-wrap-m').hidden = enEstado === 'detenido';
  }

  function timerToggle() {
    if (enEstado === 'detenido') {
      enEstado = 'corriendo'; enBaseSeg = 0; enStartMs = Date.now(); enInicioIso = nowIso(); enTareasLive = [];
      startTimerInterval();
    } else if (enEstado === 'corriendo') {
      enBaseSeg = timerCurrentSec(); enStartMs = null; enEstado = 'pausado'; clearInterval(enTickTimer);
    } else {
      enEstado = 'corriendo'; enStartMs = Date.now(); startTimerInterval();
    }
    saveActiveTimerLocal();
    syncTimerUI();
    if (currentSub === 'entrada') renderLiveChips();
    scheduleNativeSync();
  }

  function timerAddLiveTask() {
    const inp = $('en-live-inp-m');
    const v = (inp?.value || '').trim();
    if (!v) return;
    enTareasLive.push(v);
    inp.value = '';
    saveActiveTimerLocal();
    renderLiveChips();
  }

  function renderLiveChips() {
    const box = $('en-live-chips-m');
    if (!box) return;
    box.innerHTML = '';
    enTareasLive.forEach((t, i) => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'm-chip';
      b.innerHTML = `<span>${esc(t)}</span><span style="display:inline-flex;width:12px;height:12px">${SVG.x}</span>`;
      b.onclick = () => { enTareasLive.splice(i, 1); saveActiveTimerLocal(); renderLiveChips(); };
      box.appendChild(b);
    });
  }

  function timerOpenFinish() {
    if (enEstado === 'corriendo') { enBaseSeg = timerCurrentSec(); enStartMs = null; clearInterval(enTickTimer); }
    $('sh-en-fin-dur').textContent = formatHMS(enBaseSeg);
    $('sh-en-fin-tareas').value = enTareasLive.join('\n');
    openSheet('sheet-entrada-fin');
  }

  function timerCancelFinish() {
    closeSheet('sheet-entrada-fin');
    if (enEstado === 'corriendo') { enStartMs = Date.now(); startTimerInterval(); }
    syncTimerUI();
  }

  function timerConfirmFinish() {
    const tareas = $('sh-en-fin-tareas').value.split('\n').map(l => l.trim()).filter(Boolean);
    const now = nowIso();
    entradas.unshift({ id: genId('en_'), fecha: enInicioIso || now, updatedAt: now, duracionSeg: Math.max(1, Math.floor(enBaseSeg)), tareas });
    entradas.sort((a, b) => new Date(b.fecha) - new Date(a.fecha));

    enEstado = 'detenido'; enBaseSeg = 0; enStartMs = null; enInicioIso = ''; enTareasLive = [];
    clearInterval(enTickTimer);
    saveActiveTimerLocal();
    closeSheet('sheet-entrada-fin');
    persistAll();
    showToast('Sesión guardada');
  }

  function renderEntradaSub() {
    syncTimerUI();
    renderLiveChips();
    const now = new Date();
    const iniSem = inicioSemana(now);
    let sHoy = enEstado !== 'detenido' ? timerCurrentSec() : 0;
    let sSem = sHoy;
    entradas.forEach(e => {
      const f = new Date(e.fecha);
      if (isNaN(f.getTime())) return;
      if (esMismoDia(e.fecha, now)) sHoy += e.duracionSeg || 0;
      if (f >= iniSem) sSem += e.duracionSeg || 0;
    });
    $('en-kpi-hoy-m').textContent = formatHM(sHoy);
    $('en-kpi-sem-m').textContent = formatHM(sSem);

    const cont = $('en-hist-list-m');
    cont.innerHTML = '';
    if (!entradas.length) { cont.innerHTML = '<div class="m-empty">Todavía no registraste sesiones.</div>'; return; }

    entradas.slice(0, 40).forEach(e => {
      const f = new Date(e.fecha);
      const fechaLbl = isNaN(f.getTime()) ? e.fecha : f.toLocaleDateString('es-AR', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
      const card = document.createElement('div');
      card.className = 'm-card';
      card.style.padding = '11px 13px';
      card.innerHTML = `
        <div class="m-row-between">
          <span style="font-size:12.5px;color:var(--text-2)">${esc(fechaLbl)}</span>
          <b style="font-variant-numeric:tabular-nums">${formatHMS(e.duracionSeg)}</b>
        </div>
        <div style="font-size:12.5px;color:var(--text-3)">${e.tareas && e.tareas.length ? esc(e.tareas.join(' · ')) : 'Sin tareas detalladas'}</div>`;
      card.onclick = () => openEntradaManualSheet(e.id);
      cont.appendChild(card);
    });
  }

  function openEntradaManualSheet(eid) {
    editingEntradaId = eid || null;
    const e = eid ? entradas.find(x => x.id === eid) : null;
    const ref = e ? new Date(e.fecha) : new Date();
    $('sh-enm-header').textContent = e ? 'Editar sesión' : 'Registro manual';
    $('sh-enm-fecha').value = dateKey(ref);
    $('sh-enm-hora').value = String(ref.getHours()).padStart(2, '0') + ':' + String(ref.getMinutes()).padStart(2, '0');
    const seg = e ? (e.duracionSeg || 0) : 1800;
    $('sh-enm-hrs').value = Math.floor(seg / 3600);
    $('sh-enm-mins').value = Math.floor((seg % 3600) / 60);
    $('sh-enm-tareas').value = e && Array.isArray(e.tareas) ? e.tareas.join('\n') : '';
    $('sh-enm-err').hidden = true;
    $('sh-enm-del').hidden = !e;
    openSheet('sheet-entrada-manual');
  }

  function saveEntradaManual() {
    const fStr = $('sh-enm-fecha').value;
    const hStr = $('sh-enm-hora').value || '09:00';
    const hh = Math.max(0, parseInt($('sh-enm-hrs').value, 10) || 0);
    const mm = Math.max(0, Math.min(59, parseInt($('sh-enm-mins').value, 10) || 0));
    const totalSeg = hh * 3600 + mm * 60;
    if (!fStr || totalSeg <= 0) {
      $('sh-enm-err').textContent = 'Ingresá fecha y duración mayor a 0.';
      $('sh-enm-err').hidden = false;
      return;
    }
    const [y, m, d] = fStr.split('-').map(Number);
    const [hr, mi] = hStr.split(':').map(Number);
    const fechaIso = new Date(y, m - 1, d, hr || 0, mi || 0, 0).toISOString();
    const tareas = $('sh-enm-tareas').value.split('\n').map(l => l.trim()).filter(Boolean);
    const now = nowIso();

    if (editingEntradaId) {
      const idx = entradas.findIndex(x => x.id === editingEntradaId);
      if (idx >= 0) entradas[idx] = Object.assign({}, entradas[idx], { fecha: fechaIso, updatedAt: now, duracionSeg: totalSeg, tareas });
    } else {
      entradas.unshift({ id: genId('en_'), fecha: fechaIso, updatedAt: now, duracionSeg: totalSeg, tareas });
    }
    entradas.sort((a, b) => new Date(b.fecha) - new Date(a.fecha));
    editingEntradaId = null;
    closeSheet('sheet-entrada-manual');
    persistAll();
  }

  function deleteEntradaManual() {
    if (!editingEntradaId) return;
    entradas = entradas.filter(x => x.id !== editingEntradaId);
    editingEntradaId = null;
    closeSheet('sheet-entrada-manual');
    persistAll();
  }

  // ── SUBVISTA: CUENTA Y CONEXIONES ───────────────────────────────────────
  function fmtSyncTime(iso) {
    if (!iso) return 'Nunca';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return 'Nunca';
    return d.toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' }) + ' · ' +
      d.toLocaleDateString('es-AR', { day: 'numeric', month: 'short' });
  }

  function fmtStats(st) {
    if (!st) return 'Todo al día';
    const p = [];
    if (st.pushed > 0) p.push(`${st.pushed} subido${st.pushed === 1 ? '' : 's'}`);
    if (st.pulled > 0) p.push(`${st.pulled} bajado${st.pulled === 1 ? '' : 's'}`);
    const del = (st.deleted_local || 0) + (st.deleted_remote || 0);
    if (del > 0) p.push(`${del} borrado${del === 1 ? '' : 's'}`);
    return p.length ? p.join(' · ') : 'Todo al día';
  }

  function setSyncFeedback(msg, cls) {
    const el = $('cfg-sync-feedback');
    if (!el) return;
    el.textContent = msg || '';
    el.className = 'm-feedback' + (cls ? ' ' + cls : '');
  }

  function paintSyncStatus(st) {
    if (!st) return;
    const pill = $('hdr-sync-pill');
    const txt = $('hdr-sync-txt');

    if (st.conectado) {
      if (st.sincronizando) { pill.dataset.estado = 'syncing'; txt.textContent = 'Sync...'; }
      else if (st.ultimo_error) {
        const off = /sin conexi[oó]n/i.test(st.ultimo_error);
        pill.dataset.estado = off ? 'warn' : 'err';
        txt.textContent = off ? 'Offline' : 'Error';
      } else { pill.dataset.estado = 'ok'; txt.textContent = 'Conectado'; }
    } else {
      pill.dataset.estado = 'off';
      txt.textContent = 'Conectar';
    }

    if ($('cfg-login-box')) $('cfg-login-box').hidden = !!st.conectado;
    if ($('cfg-conn-box')) $('cfg-conn-box').hidden = !st.conectado;
    if ($('cfg-supa-url') && !$('cfg-supa-url').value.trim()) $('cfg-supa-url').value = st.url || KurySyncClient.DEFAULT_SUPABASE_URL;
    if ($('cfg-supa-key')) $('cfg-supa-key').placeholder = st.tiene_anon_key ? 'Ya guardada (dejala vacía para mantenerla)' : 'eyJhbGci... (API Keys -> Legacy anon)';

    if (st.conectado) {
      $('cfg-conn-email').textContent = st.email || 'Conectado';
      $('cfg-conn-last').textContent = fmtSyncTime(st.last_sync);
      $('cfg-conn-stats').textContent = fmtStats(st.last_stats);
      $('cfg-btn-sync-now').disabled = !!st.sincronizando;
      $('hub-cnt-cuenta').textContent = `${st.email} · ${finIsConfigured() ? 'Finanzas OK' : 'Solo Supabase'}`;
    } else {
      $('hub-cnt-cuenta').textContent = finIsConfigured() ? 'Finanzas OK · Supabase sin conectar' : 'Sin conectar';
    }
  }

  function renderCuentaSub() {
    $('cfg-nombre-inp').value = typeof datos.nombre === 'string' ? datos.nombre : '';
    if ($('cfg-fin-status')) {
      $('cfg-fin-status').textContent = finIsConfigured()
        ? `Conectado (${finMovs.length} movimientos en caché)`
        : 'Sin configurar · Pegá tu URL /exec y TOKEN';
    }
    KurySyncClient.getStatus().then(paintSyncStatus);
    if (global.KuryNativeUI && typeof global.KuryNativeUI.renderCuentaCards === 'function') {
      global.KuryNativeUI.renderCuentaCards();
    }
  }

  function saveProfileName() {
    datos.nombre = $('cfg-nombre-inp').value.trim();
    persistAll();
    showToast(datos.nombre ? `Saludo: ${datos.nombre}` : 'Nombre borrado');
  }

  async function doSyncLogin() {
    const url = $('cfg-supa-url').value.trim();
    const key = $('cfg-supa-key').value.trim();
    const email = $('cfg-supa-email').value.trim();
    const pass = $('cfg-supa-pass').value;

    const btn = $('cfg-btn-login');
    btn.disabled = true;
    btn.textContent = 'Conectando...';
    setSyncFeedback('Iniciando sesión y sincronizando con Supabase...', '');

    let userEdited = false;
    try { userEdited = global.localStorage.getItem(USER_EDITED_KEY) === '1'; } catch (_) {}

    const res = await KurySyncClient.login(url, key, email, pass, { limpiarBienvenida: !userEdited });
    btn.disabled = false;
    btn.textContent = 'Conectar y sincronizar';

    if (res && res.ok) {
      $('cfg-supa-pass').value = '';
      $('cfg-supa-key').value = '';
      if (res.datos) hydrateFromObject(res.datos);
      else hydrateFromObject(KurySyncClient.loadLocalDatos() || {});
      renderActiveViews();
      setSyncFeedback(`Conectado (${fmtStats(res.stats)}).`, 'ok');
      showToast('Sincronizado con Supabase');
    } else {
      setSyncFeedback((res && res.error) || 'No se pudo conectar.', 'err');
    }
  }

  async function doSyncNow() {
    setSyncFeedback('Sincronizando...', '');
    const res = await KurySyncClient.syncNow();
    if (res && res.ok) {
      if (res.changed && res.datos) {
        if (activeNoteId && noteSaveTimer) flushNoteSave();
        hydrateFromObject(res.datos);
        renderActiveViews();
      }
      setSyncFeedback(`Sincronización completa: ${fmtStats(res.stats)}.`, 'ok');
      showToast(fmtStats(res.stats));
    } else if (res && !res.ocupado) {
      setSyncFeedback(res.error || 'Error al sincronizar.', 'err');
    }
  }

  async function doSyncLogout() {
    const ok = await askConfirm('Cerrar sesión', 'Tus datos descargados quedan guardados localmente en el teléfono.', 'Cerrar sesión');
    if (!ok) return;
    await KurySyncClient.logout();
    setSyncFeedback('Sesión cerrada.', '');
  }

  function exportBackupJson() {
    const blob = new Blob([JSON.stringify(datos, null, 2)], { type: 'application/json;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `Kury_mobile_respaldo_${dateKey(new Date())}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1200);
  }

  // ── Sincronización con Widgets nativos y Recordatorios locales ─────────
  function formatMoneyCompact(n, moneda) {
    const val = Number(n) || 0;
    const neg = val < 0 ? '-' : '';
    const abs = Math.abs(val);
    const pref = moneda && moneda !== 'ARS' ? `${moneda} ` : '$';
    if (abs >= 1000000) return `${neg}${pref}${(abs / 1000000).toFixed(1).replace('.', ',')}M`;
    if (abs >= 10000) return `${neg}${pref}${Math.round(abs / 1000)}k`;
    return `${neg}${pref}${Math.round(abs).toLocaleString('es-AR')}`;
  }

  function buildWidgetSnapshot() {
    const now = new Date();
    const ym = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    let ing = 0, gas = 0;
    if (finIsConfigured()) {
      finMovs.forEach(m => {
        if (String(m.fecha || '').slice(0, 7) !== ym) return;
        if ((m.moneda || 'ARS') !== 'ARS') return;
        if ((m.estado || 'Confirmado') !== 'Confirmado') return;
        if (m.tipo === 'Ingreso') ing += Number(m.monto) || 0;
        else if (m.tipo === 'Gasto') gas += Number(m.monto) || 0;
      });
    }
    const bal = ing - gas;
    const totalFlow = ing + gas;
    const finIncomeRatio = totalFlow > 0 ? Math.max(4, Math.min(96, Math.round((ing / totalFlow) * 100))) : 50;

    const pendTk = tasks.todo.length + tasks.doing.length;
    const hoyK = dateKey(now);
    const acts = itinOrdered(itinActivitiesOf(hoyK));
    const hechos = new Set(itinerario.checks[hoyK] || []);
    const hechasCnt = acts.filter(a => hechos.has(a.id)).length;
    const itinTotal = acts.length;
    const itinPct = itinTotal > 0 ? Math.round((hechasCnt / itinTotal) * 100) : 0;

    const nowMin = now.getHours() * 60 + now.getMinutes();
    const nextAct = acts.find(a => !hechos.has(a.id) && (!a.hora || timeToMin(a.hora) >= nowMin - 15))
      || acts.find(a => !hechos.has(a.id));

    let nextItin = 'Itinerario al día';
    let nextItinShort = 'Día completo';
    if (!itinTotal) {
      nextItin = 'Sin actividades programadas hoy';
      nextItinShort = 'Día libre';
    } else if (nextAct) {
      nextItin = `Próximo: ${nextAct.hora ? nextAct.hora + ' · ' : ''}${nextAct.texto}`;
      nextItinShort = `${nextAct.hora ? nextAct.hora + ' · ' : ''}${nextAct.texto}`;
    }

    const liveSeg = timerCurrentSec();
    const jornadaTxt = enEstado === 'corriendo'
      ? `● Trabajando · ${formatHM(liveSeg)}`
      : (enEstado === 'pausado' ? `● En pausa · ${formatHM(liveSeg)}` : 'Sin jornada');

    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    const diasCort = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb'];
    const todayLabel = `${diasCort[now.getDay()]} ${now.getDate()}`;

    const orbBadge = pendTk > 0
      ? `${pendTk} ${pendTk === 1 ? 'pendiente' : 'pendientes'}`
      : (itinTotal > hechasCnt ? `${itinTotal - hechasCnt} hoy` : 'Todo al día');

    const pulseFooter = nextAct
      ? `${pendTk} ${pendTk === 1 ? 'tarea' : 'tareas'} · ${nextAct.hora || nextAct.texto}`
      : `${pendTk} ${pendTk === 1 ? 'tarea' : 'tareas'} · ${itinTotal ? `${hechasCnt}/${itinTotal} hoy` : 'Día libre'}`;

    // Días del mes actual con actividades para el Widget Calendario (2x2)
    const calendarEventDays = [];
    const daysInMo = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
    for (let dayNum = 1; dayNum <= daysInMo; dayNum++) {
      const dk = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(dayNum).padStart(2, '0')}`;
      if (itinActivitiesOf(dk).length > 0) calendarEventDays.push(dayNum);
    }

    // Nota fijada principal (o la más reciente si no hay fijadas) para Widget Nota (2x2)
    const sortedNt = notesSorted();
    const featNote = sortedNt.find(n => n.pinned) || sortedNt[0] || null;
    const pinnedNoteId = featNote ? featNote.id : '';
    const pinnedNoteTitle = featNote ? (featNote.title || 'Sin título') : 'Sin nota fijada';
    const pinnedNoteTag = featNote ? (featNote.tag || (featNote.pinned ? 'Fijada' : 'Nota')) : 'Nota';
    const pinnedNoteBody = featNote
      ? String(featNote.body || '')
          .replace(/```[\s\S]*?```/g, '[código]')
          .replace(/^\s*-\s*\[[xX]\]\s*/gm, '✓ ')
          .replace(/^\s*-\s*\[ \]\s*/gm, '○ ')
          .replace(/[#*_`>]/g, '')
          .trim()
          .slice(0, 220) || 'Nota vacía'
      : 'Fijá una nota en Kury para verla directo en tu escritorio.';

    // Top 5 tareas pendientes para Widget Lista de Tareas (4x2)
    const prioOrd = { high: 0, med: 1, low: 2 };
    const pendSorted = [
      ...tasks.doing.map(t => ({ t, col: 'doing' })),
      ...tasks.todo.map(t => ({ t, col: 'todo' })),
    ].sort((a, b) => {
      const ua = (a.t.due && a.t.due <= hoyK) ? 0 : 1;
      const ub = (b.t.due && b.t.due <= hoyK) ? 0 : 1;
      return (ua - ub) || ((prioOrd[a.t.priority] ?? 1) - (prioOrd[b.t.priority] ?? 1));
    });
    const pendingTasks = pendSorted.slice(0, 5).map(({ t }) => {
      const bd = taskDueBadge(t.due);
      return {
        id: t.id,
        title: t.title || 'Sin título',
        priority: t.priority || 'med',
        dueText: bd ? bd.txt : '',
      };
    });

    return {
      finBalance: finIsConfigured() ? formatMoney(bal, 'ARS') : 'Sin conectar',
      finBalanceShort: finIsConfigured() ? formatMoneyCompact(bal, 'ARS') : 'Configurar',
      finNegative: finIsConfigured() && bal < 0,
      finSub: finIsConfigured() ? `Balance de ${MESES[now.getMonth()]}` : 'Tocá para configurar',
      finIncomeShort: finIsConfigured() ? `↑ ${formatMoneyCompact(ing, 'ARS')}` : '↑ —',
      finExpenseShort: finIsConfigured() ? `↓ ${formatMoneyCompact(gas, 'ARS')}` : '↓ —',
      finIncomeRatio,
      finHasData: finIsConfigured() && totalFlow > 0,
      tasksCount: pendTk,
      tasksText: `${pendTk} ${pendTk === 1 ? 'tarea' : 'tareas'}`,
      pendingTasks,
      itinSub: itinTotal ? `Itinerario ${hechasCnt}/${itinTotal} hoy` : 'Día libre hoy',
      itinDone: hechasCnt,
      itinTotal,
      itinPct,
      nextItin,
      nextItinShort,
      calendarEventDays,
      pinnedNoteId,
      pinnedNoteTitle,
      pinnedNoteTag,
      pinnedNoteBody,
      orbBadge,
      pulseFooter,
      todayLabel,
      jornadaText: jornadaTxt,
      jornadaActive: enEstado !== 'detenido',
      jornadaState: enEstado,
      jornadaBaseSeg: enBaseSeg,
      jornadaStartMs: enStartMs || 0,
      updatedAt: `${hh}:${mm}`,
    };
  }

  function applyNativeWidgetMutations(mutations) {
    if (!Array.isArray(mutations) || !mutations.length) return;
    let changedData = false;
    let changedTimer = false;

    mutations.forEach(m => {
      if (!m || typeof m !== 'object') return;
      if (m.type === 'complete_task' && m.id) {
        for (const col of ['doing', 'todo']) {
          const idx = tasks[col].findIndex(t => t.id === m.id);
          if (idx >= 0) {
            const [item] = tasks[col].splice(idx, 1);
            item.prevCol = col;
            item.updatedAt = nowIso();
            tasks.done.unshift(item);
            changedData = true;
            break;
          }
        }
      } else if (m.type === 'timer_sync' && m.state) {
        enEstado = m.state === 'corriendo' ? 'corriendo' : (m.state === 'pausado' ? 'pausado' : 'detenido');
        enBaseSeg = Math.max(0, Number(m.baseSeg) || 0);
        enStartMs = (enEstado === 'corriendo' && m.startMs) ? Number(m.startMs) : null;
        if (enEstado !== 'detenido' && !enInicioIso) enInicioIso = nowIso();
        if (enEstado === 'corriendo') startTimerInterval();
        else clearInterval(enTickTimer);
        saveActiveTimerLocal();
        changedTimer = true;
      }
    });

    if (changedData) {
      persistAll();
    } else if (changedTimer) {
      syncTimerUI();
      renderActiveViews();
    }
  }

  function openPinnedNote() {
    const sortedNt = notesSorted();
    const feat = sortedNt.find(n => n.pinned) || sortedNt[0] || null;
    switchTab('notas');
    if (feat) {
      setTimeout(() => openNoteEditor(feat.id, false), 80);
    }
  }

  function syncWidgetsAndReminders() {
    try {
      if (global.KuryWidgets && typeof global.KuryWidgets.pushSnapshot === 'function') {
        global.KuryWidgets.pushSnapshot(buildWidgetSnapshot());
      }
      if (global.KuryNotify && typeof global.KuryNotify.syncReminders === 'function') {
        global.KuryNotify.syncReminders(itinerario, itinActivitiesOf, enEstado, enStartMs);
      }
    } catch (_) {}
  }

  function scheduleNativeSync() {
    clearTimeout(widgetSyncTimer);
    widgetSyncTimer = setTimeout(syncWidgetsAndReminders, 280);
  }

  // ── Inicialización ──────────────────────────────────────────────────────
  function init() {
    loadFinLocal();

    const saved = KurySyncClient.loadLocalDatos();
    if (saved) {
      hydrateFromObject(saved);
    } else {
      hydrateFromObject({
        nombre: '',
        notes: [],
        tasks: { todo: [], doing: [], done: [] },
        itinerario: { items: [[], [], [], [], [], [], []], eventos: [], checks: {}, inicio: dateKey(new Date()) },
        shortcuts: { secciones: [] },
        entradas: [],
        cursos: { carpetas: [], ultimo: null },
      });
    }

    restoreActiveTimerLocal();
    bindCapacitorBack();
    setInterval(updateDashClock, 15000);

    $('hdr-back-btn').onclick = () => handleBackAction();
    $('hdr-sync-pill').onclick = async () => {
      const st = await KurySyncClient.getStatus();
      if (!st.conectado) openSub('cuenta');
      else doSyncNow();
    };

    KurySyncClient.onStatusChange(paintSyncStatus);
    KurySyncClient.onRemoteData((newDatos, stats) => {
      if (!$('nt-screen').hidden && noteSaveTimer !== null) return;
      hydrateFromObject(newDatos);
      renderActiveViews();
      scheduleNativeSync();
      showToast(`Actualizado: ${fmtStats(stats)}`);
    });

    updateShellNavigation();
    updateViewportHeight();
    if (global.visualViewport) {
      global.visualViewport.addEventListener('resize', updateViewportHeight);
      global.visualViewport.addEventListener('scroll', updateViewportHeight);
    }
    global.addEventListener('resize', updateViewportHeight);
    setTimeout(syncWidgetsAndReminders, 600);

    KurySyncClient.getStatus().then(st => {
      paintSyncStatus(st);
      if (st.conectado) setTimeout(() => KurySyncClient.syncNow(), 500);
    });

    if (finIsConfigured()) {
      setTimeout(() => finLoad(false), 700);
    }

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && (Date.now() - lastFocusSync > 30000)) {
        lastFocusSync = Date.now();
        KurySyncClient.getStatus().then(st => { if (st.conectado) KurySyncClient.syncNow(); });
        if (finIsConfigured()) finLoad(false);
      }
    });
    global.addEventListener('online', () => {
      KurySyncClient.getStatus().then(st => { if (st.conectado) KurySyncClient.syncNow(); });
      if (finIsConfigured()) finLoad(false);
    });
  }

  global.App = {
    switchTab, openSub, openSheet, closeSheet, resolveConfirm,
    focusBotInput, clearBotChat, botQuickPrompt, botSendText, botPickFile, botHandleFile, botHandleSharedFile, botRemoveAttachment, botToggleMic,
    enterBotExpanded, exitBotExpanded, onBotInputFocus, onBotInputTyping, openImgLightbox, closeImgLightbox, showToast, syncWidgetsAndReminders, applyNativeWidgetMutations, openPinnedNote,
    finMoveMonth, finLoad, setFinSubView, finPrimaryAction, setFinFilter, setFinCuotasFilter, setFinSubsFilter, renderFinanzas, openFinConfigSheet, saveFinConfig, clearFinConfig, openFinMovSheet, onFinTipoChange, saveFinMovSheet, deleteFinMovSheet, syncFinCuotaCalc, openFinCuotaSheet, saveFinCuotaSheet, deleteFinCuotaSheet, openFinSubSheet, saveFinSubSheet, deleteFinSubSheet, toggleFinPlanCfg, onFinPlanBaseChange, applyFinPlanPreset, saveFinPlanCfg,
    toggleTaskSearch, setTaskCol, setTaskFilter, renderTareas, quickAddTask, openTaskSheet, saveTaskSheet, deleteTaskFromSheet, clearDoneTasks,
    itinMoveWeek, itinGoToday, openItinSheet, onItinRepChange, saveItinSheet, requestDeleteItin, confirmDeleteItin,
    setNoteFilter, renderNotas, createNote, closeNoteEditor, setNoteMode, onNoteInput, toggleActiveNotePin, deleteActiveNote, noteFmt, toggleMdLine,
    pwSetupVault, pwUnlockVault, pwLockVault, pwResetVaultPrompt, renderPasswords, openPwSheet, pwToggleSecretVis, pwGenerateRandom, savePwSheet, deletePwSheet,
    setScFilter, renderAccesos, openShortcutSheet, saveShortcutSheet, deleteShortcutSheet, openSectionSheet, saveSectionSheet, deleteSectionSheet,
    renderCursos, setCursoVidFilter, openCursoSheet, saveCursoSheet, deleteCursoSheet, openVideoSheet, saveVideoSheet, deleteVideoSheet,
    timerToggle, timerAddLiveTask, timerOpenFinish, timerCancelFinish, timerConfirmFinish, openEntradaManualSheet, saveEntradaManual, deleteEntradaManual,
    saveProfileName, doSyncLogin, doSyncNow, doSyncLogout, exportBackupJson,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
