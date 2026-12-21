/* ═════════════════════════════════════════════════════════════════════════
   KURY MOBILE — app.js (Fase 2B)
   Controlador completo de las 5 pestañas + subvistas + manejo nativo Atrás
   100% compatible con los esquemas de datos de Kury Desktop y supabase_sync.py
   ═════════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  const COLORS = ['#6366f1', '#14b8a6', '#f59e0b', '#f43f5e', '#a855f7', '#38bdf8'];
  const DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
  const DIAS_CORTOS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
  const DIAS_INI = ['L', 'M', 'X', 'J', 'V', 'S', 'D'];
  const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const ENTRADA_ACTIVA_KEY = 'kury_mobile_entrada_activa_v1';
  const USER_EDITED_KEY = 'kury_mobile_user_edited_v1';

  // ── Estado en memoria ───────────────────────────────────────────────────
  let datos = {};
  let notes = [];
  let tasks = { todo: [], doing: [], done: [] };
  let itinerario = { items: [[], [], [], [], [], [], []], eventos: [], checks: {}, inicio: '' };
  let shortcuts = { secciones: [] };
  let entradas = [];
  let cursos = { carpetas: [], ultimo: null };

  // UI state
  let currentTab = 'hoy';
  let currentSub = null; // null | 'accesos' | 'cursos' | 'curso-detalle' | 'entrada' | 'cuenta'
  let taskCol = 'todo';
  let taskFilter = 'all';
  let taskExpanded = {};
  let editingTask = null; // { col, id }

  let itinSemana = 0;
  let itinDia = (new Date().getDay() + 6) % 7;
  let itinExp = {};
  let itinColorSel = COLORS[0];
  let editingItin = null; // { id, key }
  let itinDaysSel = new Set([itinDia]);

  let noteFilter = 'all';
  let activeNoteId = null;
  let noteMode = 'edit';
  let noteSaveTimer = null;

  let scFilter = 'all';
  let editingSc = null; // { secId, itemId }
  let editingSecId = null;
  let secColorSel = COLORS[0];

  let activeCursoId = null;
  let cursoVidFilter = 'todos';
  let editingCursoId = null;
  let cursoColorSel = COLORS[0];
  let editingVideoId = null;

  // Timer Entrada (sin drift)
  let enEstado = 'detenido'; // 'detenido' | 'corriendo' | 'pausado'
  let enStartMs = null;
  let enBaseSeg = 0;
  let enInicioIso = '';
  let enTareasLive = [];
  let enTickTimer = null;
  let editingEntradaId = null;

  let toastTimer = null;
  let lastFocusSync = 0;

  // ── Utilidades base ─────────────────────────────────────────────────────
  const $ = id => document.getElementById(id);

  function nowIso() {
    return new Date().toISOString();
  }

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

  function openExternalUrl(rawUrl) {
    const s = String(rawUrl || '').trim();
    if (!s) return;
    const full = /^https?:\/\//i.test(s) ? s : 'https://' + s;
    global.open(full, '_blank', 'noopener');
  }

  // ── Normalizadores (espejo de Kury Desktop) ─────────────────────────────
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
    try {
      global.history.pushState({ kuryNav: true }, '');
    } catch (_) {}
  }

  function handleBackAction() {
    const openSheet = anyOpenSheetId();
    if (openSheet) {
      if (openSheet === 'sheet-entrada-fin') timerCancelFinish();
      else closeSheet(openSheet, true);
      return true;
    }
    if (!$('nt-screen').hidden) {
      closeNoteEditor(true);
      return true;
    }
    if (currentSub === 'curso-detalle') {
      currentSub = 'cursos';
      updateShellNavigation();
      return true;
    }
    if (currentSub) {
      currentSub = null;
      currentTab = 'mas';
      updateShellNavigation();
      return true;
    }
    if (currentTab !== 'hoy') {
      currentTab = 'hoy';
      updateShellNavigation();
      return true;
    }
    return false;
  }

  global.addEventListener('popstate', () => {
    handleBackAction();
  });

  // Hook nativo Capacitor Android App.backButton (listo para el APK del Paso 3)
  function bindCapacitorBack() {
    const capApp = global.Capacitor && global.Capacitor.Plugins && global.Capacitor.Plugins.App;
    if (capApp && typeof capApp.addListener === 'function') {
      capApp.addListener('backButton', () => {
        const handled = handleBackAction();
        if (!handled && typeof capApp.exitApp === 'function') {
          capApp.exitApp();
        }
      });
    }
  }

  function switchTab(tab) {
    if (!$('nt-screen').hidden) flushNoteSave();
    if (tab !== currentTab || currentSub !== null) pushNavHistory();
    currentTab = tab;
    currentSub = null;
    updateShellNavigation();
  }

  function openSub(sub) {
    pushNavHistory();
    currentTab = 'mas';
    currentSub = sub;
    updateShellNavigation();
  }

  function updateShellNavigation() {
    const titles = {
      hoy: 'Kury',
      tareas: 'Tareas',
      itinerario: 'Itinerario',
      notas: 'Notas',
      mas: 'Más módulos',
    };
    const subTitles = {
      accesos: 'Accesos directos',
      cursos: 'Cursos',
      'curso-detalle': (cursos.carpetas.find(c => c.id === activeCursoId)?.nombre) || 'Curso',
      entrada: 'Entrada y horas',
      cuenta: 'Cuenta y Sync',
    };

    const activeViewId = currentSub ? `view-sub-${currentSub}` : `view-${currentTab}`;
    document.querySelectorAll('.m-view').forEach(v => {
      v.classList.toggle('active', v.id === activeViewId);
    });

    document.querySelectorAll('.m-nav-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.tab === currentTab);
    });

    const backBtn = $('hdr-back-btn');
    const logoBox = $('hdr-logo-box');
    const showBack = currentSub !== null;
    if (backBtn) backBtn.hidden = !showBack;
    if (logoBox) logoBox.hidden = showBack;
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

  // ── Render general ──────────────────────────────────────────────────────
  function renderActiveViews() {
    renderHoy();
    if (currentTab === 'tareas' && !currentSub) renderTareas();
    if (currentTab === 'itinerario' && !currentSub) renderItinerario();
    if (currentTab === 'notas' && !currentSub) renderNotas();
    if (currentTab === 'mas' && !currentSub) renderMasHub();
    if (currentSub === 'accesos') renderAccesos();
    if (currentSub === 'cursos') renderCursos();
    if (currentSub === 'curso-detalle') renderCursoDetalle();
    if (currentSub === 'entrada') renderEntradaSub();
    if (currentSub === 'cuenta') renderCuentaSub();
  }

  // ── TAB 1: HOY ──────────────────────────────────────────────────────────
  function saludoActual() {
    const h = new Date().getHours();
    if (h >= 5 && h < 12) return 'Buen día';
    if (h >= 12 && h < 20) return 'Buenas tardes';
    return 'Buenas noches';
  }

  function renderHoy() {
    const now = new Date();
    const nombre = (typeof datos.nombre === 'string' && datos.nombre.trim()) ? `, ${datos.nombre.trim()}` : '';
    $('hoy-greet').textContent = `${saludoActual()}${nombre}`;

    const diasSem = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'];
    $('hoy-date').textContent = `${diasSem[now.getDay()]}, ${now.getDate()} de ${MESES[now.getMonth()]}`;

    // Jornada horas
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

    // Itinerario de hoy
    const hoyK = dateKey(now);
    const acts = itinOrdered(itinActivitiesOf(hoyK));
    const hechos = new Set(itinerario.checks[hoyK] || []);
    const hechasCnt = acts.filter(a => hechos.has(a.id)).length;
    const pendAct = acts.length - hechasCnt;

    $('hoy-itin-sub').textContent = acts.length
      ? `${hechasCnt} de ${acts.length} completadas (${Math.round(hechasCnt / acts.length * 100)}%)`
      : 'Nada programado para hoy';

    const itinBox = $('hoy-itin-list');
    itinBox.innerHTML = '';
    if (!acts.length) {
      itinBox.innerHTML = '<div style="font-size:12.5px;color:var(--text-3)">Día libre. Tocá «Ver día» para programar actividades.</div>';
    } else {
      const nowMin = now.getHours() * 60 + now.getMinutes();
      acts.slice(0, 6).forEach(a => {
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

        row.appendChild(cb);
        row.appendChild(dot);
        row.appendChild(txt);

        if (a.hora) {
          const b = document.createElement('span');
          const mIni = timeToMin(a.hora);
          const mFin = a.fin ? timeToMin(a.fin) : null;
          const enCurso = !done && mFin !== null && mIni <= nowMin && nowMin < mFin;
          b.className = 'm-mini-badge' + (enCurso ? ' now' : '');
          b.textContent = enCurso ? 'En curso' : a.hora;
          row.appendChild(b);
        }
        itinBox.appendChild(row);
      });
    }

    // Tareas
    const nTodo = tasks.todo.length;
    const nDoing = tasks.doing.length;
    const nDone = tasks.done.length;
    const pendTk = nTodo + nDoing;
    $('hoy-tk-sub').textContent = `${pendTk} ${pendTk === 1 ? 'pendiente' : 'pendientes'} · ${nDone} ${nDone === 1 ? 'lista' : 'listas'}`;
    $('hoy-bar-todo').style.flex = String(nTodo);
    $('hoy-bar-doing').style.flex = String(nDoing);
    $('hoy-bar-done').style.flex = String(nDone);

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
      tkBox.innerHTML = '<div style="font-size:12.5px;color:var(--text-3)">Todo al día: no tenés tareas pendientes.</div>';
    } else {
      candidatas.slice(0, 5).forEach(({ t, col }) => {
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
          b.className = 'm-mini-badge ' + ven.cls;
          b.textContent = ven.txt;
          row.appendChild(b);
        } else if (col === 'doing') {
          const b = document.createElement('span');
          b.className = 'm-mini-badge';
          b.textContent = 'En curso';
          row.appendChild(b);
        }
        tkBox.appendChild(row);
      });
    }

    // Línea resumen superior
    const sumParts = [];
    if (pendAct > 0) sumParts.push(`${pendAct} ${pendAct === 1 ? 'actividad' : 'actividades'} hoy`);
    if (pendTk > 0) sumParts.push(`${pendTk} ${pendTk === 1 ? 'tarea pendiente' : 'tareas pendientes'}`);
    $('hoy-summary').textContent = sumParts.length ? sumParts.join(' · ') : 'Todo al día';
  }

  // ── TAB 2: TAREAS ───────────────────────────────────────────────────────
  function taskDueBadge(due) {
    if (!due) return null;
    const dif = daysBetween(dateKey(new Date()), due);
    if (dif < 0) return { txt: dif === -1 ? 'Ayer' : `Hace ${-dif}d`, cls: 'late' };
    if (dif === 0) return { txt: 'Hoy', cls: 'hoy' };
    if (dif === 1) return { txt: 'Mañana', cls: 'hoy' };
    const d = parseKey(due);
    return { txt: `${d.getDate()} ${MESES[d.getMonth()].slice(0, 3)}`, cls: '' };
  }

  function setTaskCol(c) {
    taskCol = c;
    renderTareas();
  }

  function setTaskFilter(f) {
    taskFilter = f;
    renderTareas();
  }

  function renderTareas() {
    const segBtns = document.querySelectorAll('#tk-col-seg button');
    const labels = { todo: 'Por hacer', doing: 'En curso', done: 'Listas' };
    segBtns.forEach(b => {
      const c = b.dataset.col;
      b.classList.toggle('active', c === taskCol);
      b.textContent = `${labels[c]} (${tasks[c].length})`;
    });

    document.querySelectorAll('#tk-filter-chips .m-chip').forEach(b => {
      b.classList.toggle('active', b.dataset.f === taskFilter);
    });

    $('tk-clear-done-btn').hidden = !(taskCol === 'done' && tasks.done.length > 0);

    const q = ($('tk-search')?.value || '').trim().toLowerCase();
    const hoyK = dateKey(new Date());
    const list = (tasks[taskCol] || []).filter(t => {
      if (taskFilter === 'high' && t.priority !== 'high') return false;
      if (taskFilter === 'soon') {
        if (!t.due || daysBetween(hoyK, t.due) > 3) return false;
      }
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
      cont.innerHTML = `<div class="m-empty">${q || taskFilter !== 'all' ? 'No hay tareas con este filtro.' : 'No hay tareas en esta columna.'}</div>`;
      return;
    }

    const prioNames = { high: 'Alta', med: 'Media', low: 'Baja' };
    list.forEach(t => {
      const isDone = taskCol === 'done';
      const steps = Array.isArray(t.steps) ? t.steps : [];
      const stepsDone = steps.filter(s => s.done).length;
      const hasDetail = steps.length > 0 || !!(t.notes && t.notes.trim());
      const open = !!taskExpanded[t.id];

      const card = document.createElement('div');
      card.className = 'tk-item' + (isDone ? ' done' : '');
      card.dataset.prio = t.priority || 'med';

      const top = document.createElement('div');
      top.className = 'tk-top';

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'm-cb';
      cb.checked = isDone;
      cb.onchange = () => toggleTaskDone(taskCol, t.id);

      const title = document.createElement('div');
      title.className = 'tk-title';
      title.textContent = t.title;
      title.onclick = () => {
        if (hasDetail) { taskExpanded[t.id] = !open; renderTareas(); }
        else openTaskSheet({ col: taskCol, id: t.id });
      };

      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'm-icon-btn';
      editBtn.style.width = '30px';
      editBtn.style.height = '30px';
      editBtn.textContent = '✎';
      editBtn.onclick = () => openTaskSheet({ col: taskCol, id: t.id });

      top.appendChild(cb);
      top.appendChild(title);
      top.appendChild(editBtn);
      card.appendChild(top);

      const meta = document.createElement('div');
      meta.className = 'tk-meta-row';
      const pBadge = document.createElement('span');
      pBadge.className = 'm-mini-badge';
      pBadge.textContent = prioNames[t.priority] || 'Media';
      meta.appendChild(pBadge);

      const ven = isDone ? null : taskDueBadge(t.due);
      if (ven) {
        const dBadge = document.createElement('span');
        dBadge.className = 'm-mini-badge ' + ven.cls;
        dBadge.textContent = 'Vence: ' + ven.txt;
        meta.appendChild(dBadge);
      }

      if (hasDetail) {
        const subBtn = document.createElement('button');
        subBtn.type = 'button';
        subBtn.className = 'm-mini-badge';
        subBtn.style.border = '1px solid var(--line-2)';
        subBtn.textContent = steps.length ? `${open ? '▾' : '▸'} ${stepsDone}/${steps.length}` : `${open ? '▾' : '▸'} Notas`;
        subBtn.onclick = () => { taskExpanded[t.id] = !open; renderTareas(); };
        meta.appendChild(subBtn);
      }

      if (taskCol === 'todo') {
        const mv = document.createElement('button');
        mv.type = 'button';
        mv.className = 'm-mini-badge';
        mv.style.marginLeft = 'auto';
        mv.style.border = '1px solid var(--line-2)';
        mv.textContent = 'En curso →';
        mv.onclick = () => moveTaskCol('todo', t.id, 'doing');
        meta.appendChild(mv);
      } else if (taskCol === 'doing') {
        const mv = document.createElement('button');
        mv.type = 'button';
        mv.className = 'm-mini-badge';
        mv.style.marginLeft = 'auto';
        mv.style.border = '1px solid var(--line-2)';
        mv.textContent = '← Por hacer';
        mv.onclick = () => moveTaskCol('doing', t.id, 'todo');
        meta.appendChild(mv);
      }

      card.appendChild(meta);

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
          scb.onchange = () => {
            s.done = scb.checked;
            t.updatedAt = nowIso();
            persistAll();
          };
          const sp = document.createElement('span');
          sp.textContent = s.text;
          lbl.appendChild(scb);
          lbl.appendChild(sp);
          box.appendChild(lbl);
        });
        card.appendChild(box);
      }

      cont.appendChild(card);
    });
  }

  function quickAddTask() {
    const inp = $('tk-quick-inp');
    const title = (inp?.value || '').trim();
    if (!title) return;
    const now = nowIso();
    tasks[taskCol].unshift({
      id: genId('tk_'),
      title,
      priority: taskFilter === 'high' ? 'high' : 'med',
      notes: '',
      steps: [],
      prevCol: taskCol === 'done' ? 'todo' : taskCol,
      createdAt: now,
      updatedAt: now,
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

  function clearDoneTasks() {
    if (!tasks.done.length) return;
    if (!confirm(`¿Eliminar las ${tasks.done.length} tareas completadas?`)) return;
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
        t.title = title;
        t.priority = priority;
        t.notes = notesTxt;
        t.updatedAt = now;
        if (due) t.due = due; else delete t.due;
        if (targetCol !== col) {
          if (targetCol === 'done') t.prevCol = col;
          tasks[targetCol].unshift(tasks[col].splice(idx, 1)[0]);
        }
      }
    } else {
      tasks[targetCol].unshift({
        id: genId('tk_'),
        title,
        priority,
        ...(due ? { due } : {}),
        notes: notesTxt,
        steps: stepLines.map(text => ({ id: genId('tk_'), text, done: false })),
        prevCol: targetCol === 'done' ? 'todo' : targetCol,
        createdAt: now,
        updatedAt: now,
      });
    }
    editingTask = null;
    closeSheet('sheet-task');
    persistAll();
  }

  function deleteTaskFromSheet() {
    if (!editingTask) return;
    const { col, id } = editingTask;
    tasks[col] = tasks[col].filter(t => t.id !== id);
    editingTask = null;
    closeSheet('sheet-task');
    persistAll();
  }

  // ── TAB 3: ITINERARIO ───────────────────────────────────────────────────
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

  function itinMoveWeek(delta) {
    itinSemana += delta;
    renderItinerario();
  }

  function itinGoToday() {
    itinSemana = 0;
    itinDia = (new Date().getDay() + 6) % 7;
    renderItinerario();
  }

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
      btn.innerHTML = `
        <span>${DIAS_CORTOS[d]}</span>
        <b>${fd.getDate()}</b>
        <div class="itin-day-bar"><i style="width:${pct}%"></i></div>`;
      btn.onclick = () => { itinDia = d; renderItinerario(); };
      strip.appendChild(btn);
    }

    const selDate = itinDateOf(itinDia, itinSemana);
    const selKey = dateKey(selDate);
    const acts = itinOrdered(itinActivitiesOf(selKey));
    const hechos = new Set(itinerario.checks[selKey] || []);
    const doneCnt = acts.filter(a => hechos.has(a.id)).length;

    $('itin-day-title').textContent = DIAS[itinDia] + (selKey === hoyK ? ' (Hoy)' : '');
    $('itin-day-date').textContent = `${selDate.getDate()} de ${MESES[selDate.getMonth()]} de ${selDate.getFullYear()}`;
    $('itin-day-prog').textContent = `${doneCnt}/${acts.length}`;
    $('itin-day-pct').textContent = acts.length ? `${Math.round(doneCnt / acts.length * 100)}% cumplido` : 'Día libre';

    const listEl = $('itin-list');
    listEl.innerHTML = '';
    if (!acts.length) {
      listEl.innerHTML = '<div class="m-empty">No hay actividades programadas para este día.</div>';
      return;
    }

    acts.forEach(a => {
      const done = hechos.has(a.id);
      const hasExtra = (a.pasos && a.pasos.length > 0) || !!(a.notas && a.notas.trim());
      const open = itinExp[a.id] ?? (hasExtra && !done);

      const card = document.createElement('div');
      card.className = 'itin-act-card' + (done ? ' done' : '');
      card.style.setProperty('--c', a.color);

      const top = document.createElement('div');
      top.className = 'm-row';

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'm-cb';
      cb.checked = done;
      cb.onchange = () => itinToggleCheck(selKey, a.id);

      const info = document.createElement('div');
      info.style.flex = '1';
      info.style.minWidth = '0';
      const timeStr = a.hora ? (a.fin ? `${a.hora} – ${a.fin}` : a.hora) : 'Todo el día';
      info.innerHTML = `<div class="itin-act-time">${esc(timeStr)}</div><div class="itin-act-title">${esc(a.texto)}</div>`;
      info.onclick = () => { itinExp[a.id] = !open; renderItinerario(); };

      top.appendChild(cb);
      top.appendChild(info);

      if (a.pasos && a.pasos.length) {
        const ph = a.pasos.filter(p => hechos.has(p.id)).length;
        const badge = document.createElement('span');
        badge.className = 'm-mini-badge';
        badge.textContent = `${ph}/${a.pasos.length}`;
        top.appendChild(badge);
      }

      const editBtn = document.createElement('button');
      editBtn.type = 'button';
      editBtn.className = 'm-icon-btn';
      editBtn.style.width = '30px';
      editBtn.style.height = '30px';
      editBtn.textContent = '✎';
      editBtn.onclick = () => openItinSheet({ id: a.id, key: selKey });
      top.appendChild(editBtn);

      card.appendChild(top);

      if (open && hasExtra) {
        const sub = document.createElement('div');
        sub.className = 'tk-sub-box';
        sub.style.marginLeft = '30px';
        if (a.notas && a.notas.trim()) {
          const nt = document.createElement('div');
          nt.className = 'tk-notes-txt';
          nt.textContent = a.notas;
          sub.appendChild(nt);
        }
        (a.pasos || []).forEach(p => {
          const pDone = hechos.has(p.id);
          const lbl = document.createElement('label');
          lbl.className = 'tk-step-lbl' + (pDone ? ' done' : '');
          const pcb = document.createElement('input');
          pcb.type = 'checkbox';
          pcb.className = 'm-cb sm';
          pcb.checked = pDone;
          pcb.onchange = () => itinToggleCheck(selKey, p.id);
          const sp = document.createElement('span');
          sp.textContent = p.texto;
          lbl.appendChild(pcb);
          lbl.appendChild(sp);
          sub.appendChild(lbl);
        });
        card.appendChild(sub);
      }

      listEl.appendChild(card);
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

    // Al editar se mantiene su esquema de repetición original igual que en Desktop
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
    renderSwatches('sh-it-colors', itinColorSel, c => {
      itinColorSel = c;
      _bindItinSwatches();
    });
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
          itinerario.items[d].push({
            id: genId('it_'),
            texto, hora, fin, notas, color: itinColorSel,
            pasos: mkPasos(),
            desde: refKey,
            hasta: '',
            excepciones: [],
          });
        });
      } else {
        const fecha = $('sh-it-fecha').value;
        if (!isValidKey(fecha)) {
          errEl.textContent = 'Elegí una fecha válida.';
          errEl.hidden = false;
          return;
        }
        itinerario.eventos.push({
          id: genId('ev_'),
          texto, hora, fin, notas, color: itinColorSel,
          pasos: mkPasos(),
          fecha,
          repite: (rep === '2sem' || rep === 'mes') ? rep : 'no',
          hasta: '',
          excepciones: [],
        });
      }
    }

    itinerario.updatedAt = nowIso();
    editingItin = null;
    closeSheet('sheet-itin');
    persistAll();
  }

  function requestDeleteItin() {
    if (!editingItin) return;
    const it = itinFind(editingItin.id);
    if (!it) return;
    const esUnica = !!it.fecha && it.repite === 'no';
    if (esUnica) {
      confirmDeleteItin('siguientes');
    } else {
      $('sh-it-del-choice').hidden = false;
    }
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

  // ── TAB 4: NOTAS + MARKDOWN EDITOR ──────────────────────────────────────
  function setNoteFilter(f) {
    noteFilter = f;
    renderNotas();
  }

  function notesSorted() {
    return [...notes.filter(n => n.pinned), ...notes.filter(n => !n.pinned)];
  }

  function renderNotas() {
    document.querySelectorAll('#nt-filter-chips .m-chip').forEach(b => {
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
      cont.innerHTML = `<div class="m-empty">${notes.length ? 'Ninguna nota coincide con el filtro.' : 'Todavía no tenés notas. Tocá «+ Nueva».'}</div>`;
      return;
    }

    list.forEach(n => {
      const card = document.createElement('div');
      card.className = 'nt-card';
      card.style.setProperty('--c', validColor(n.color));
      const clean = (n.body || '').replace(/```[\s\S]*?```/g, '[código]').replace(/[#*_`>-]/g, ' ').replace(/\s+/g, ' ').trim();
      const d = n.updatedAt ? new Date(n.updatedAt) : null;
      const fTxt = (d && !isNaN(d.getTime()))
        ? d.toLocaleDateString('es-AR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
        : '';

      card.innerHTML = `
        <div class="nt-card-title">
          <span>${esc(n.title || 'Sin título')}</span>
          ${n.pinned ? '<span title="Fijada">📌</span>' : ''}
        </div>
        <div class="nt-card-snip">${esc(clean || 'Nota vacía')}</div>
        <div class="nt-card-foot">
          <span>${n.tag ? `<span class="m-mini-badge">${esc(n.tag)}</span>` : ''}</span>
          <span>${esc(fTxt)}</span>
        </div>`;
      card.onclick = () => openNoteEditor(n.id);
      cont.appendChild(card);
    });
  }

  function createNote() {
    const n = {
      id: genId('nt_'),
      title: '',
      body: '',
      pinned: noteFilter === 'pinned',
      color: COLORS[notes.length % COLORS.length],
      tag: '',
      updatedAt: nowIso(),
    };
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
    $('nt-pin-btn').style.opacity = n.pinned ? '1' : '0.45';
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
    $('nt-save-lbl').textContent = 'Guardando…';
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
      n.title = t;
      n.tag = tg;
      n.body = b;
      n.updatedAt = nowIso();
      persistAll();
    }
    $('nt-save-lbl').textContent = 'Guardado';
  }

  function setNoteMode(mode) {
    flushNoteSave();
    noteMode = mode;
    _applyNoteModeUI();
  }

  function _applyNoteModeUI() {
    const isEdit = noteMode === 'edit';
    $('nt-mode-edit').classList.toggle('active', isEdit);
    $('nt-mode-read').classList.toggle('active', !isEdit);
    $('nt-toolbar').hidden = !isEdit;
    $('nt-ed-body').hidden = !isEdit;
    const prev = $('nt-ed-preview');
    prev.hidden = isEdit;
    if (!isEdit) {
      prev.innerHTML = renderMarkdown($('nt-ed-body').value);
    }
  }

  function toggleActiveNotePin() {
    const n = notes.find(x => x.id === activeNoteId);
    if (!n) return;
    n.pinned = !n.pinned;
    n.updatedAt = nowIso();
    $('nt-pin-btn').style.opacity = n.pinned ? '1' : '0.45';
    persistAll();
    showToast(n.pinned ? 'Nota fijada arriba' : 'Nota desfijada');
  }

  function deleteActiveNote() {
    const n = notes.find(x => x.id === activeNoteId);
    if (!n) return;
    if (!confirm(`¿Eliminar la nota «${n.title || 'Sin título'}»?`)) return;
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
    let ins = '';
    let cursorOffset = 0;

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
    if (!src.trim()) return '<div style="color:var(--text-3)">Nota vacía. Pasá a Editar para escribir.</div>';
    const lines = src.split('\n');
    const out = [];
    let inCode = false;
    let codeBuf = [];

    lines.forEach((line, idx) => {
      if (line.trim().startsWith('```')) {
        if (inCode) {
          out.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`);
          codeBuf = [];
          inCode = false;
        } else {
          inCode = true;
        }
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
    if (inCode && codeBuf.length) {
      out.push(`<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`);
    }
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

  // ── TAB 5: HUB MÁS + SUBVISTAS ──────────────────────────────────────────
  function renderMasHub() {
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
  function setScFilter(f) {
    scFilter = f;
    renderAccesos();
  }

  function renderAccesos() {
    document.querySelectorAll('#sc-chips-m .m-chip').forEach(b => {
      b.classList.toggle('active', b.dataset.f === scFilter);
    });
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
        if (q) {
          return it.nombre.toLowerCase().includes(q) || (it.url || '').toLowerCase().includes(q) || sec.nombre.toLowerCase().includes(q);
        }
        return true;
      });
      if (!items.length && (q || scFilter === 'favs')) return;
      shown++;

      const wrap = document.createElement('div');
      wrap.className = 'm-card';

      const head = document.createElement('div');
      head.className = 'm-row-between';
      head.innerHTML = `
        <div class="m-row">
          <span class="m-dot" style="--c:${validColor(sec.color)}"></span>
          <b>${esc(sec.nombre)}</b>
          <span class="m-card-sub">(${items.length})</span>
        </div>`;
      const editSecBtn = document.createElement('button');
      editSecBtn.type = 'button';
      editSecBtn.className = 'm-icon-btn';
      editSecBtn.style.width = '30px';
      editSecBtn.style.height = '30px';
      editSecBtn.textContent = '✎';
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
            <b>${it.fav ? '★ ' : ''}${esc(it.nombre)}</b>
            <small>${esc(dom)}</small>
          </div>`;
        tile.onclick = () => openExternalUrl(it.url);

        const more = document.createElement('button');
        more.type = 'button';
        more.className = 'm-icon-btn';
        more.style.width = '28px';
        more.style.height = '28px';
        more.textContent = '✎';
        more.onclick = e => { e.stopPropagation(); openShortcutSheet(sec.id, it.id); };
        tile.appendChild(more);
        grid.appendChild(tile);
      });
      wrap.appendChild(grid);
      cont.appendChild(wrap);
    });

    if (!shown) {
      cont.innerHTML = '<div class="m-empty">No se encontraron accesos con este filtro.</div>';
    }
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

    const item = {
      id: editingSc ? editingSc.itemId : genId('sc_'),
      nombre,
      url,
      tipo: emoji ? 'emoji' : 'favicon',
      emoji,
      fav,
    };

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
    if (sec) {
      sec.items = sec.items.filter(x => x.id !== editingSc.itemId);
      sec.updatedAt = nowIso();
    }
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

  function deleteSectionSheet() {
    if (!editingSecId) return;
    const sec = shortcuts.secciones.find(s => s.id === editingSecId);
    if (!sec || !confirm(`¿Eliminar la sección «${sec.nombre}» y sus enlaces?`)) return;
    shortcuts.secciones = shortcuts.secciones.filter(s => s.id !== editingSecId);
    editingSecId = null;
    closeSheet('sheet-section');
    persistAll();
  }

  // ── SUBVISTA: CURSOS ────────────────────────────────────────────────────
  function renderCursos() {
    const q = ($('cur-search-m')?.value || '').trim().toLowerCase();
    const list = cursos.carpetas.filter(c =>
      !q || c.nombre.toLowerCase().includes(q) || (c.etiqueta || '').toLowerCase().includes(q)
    );
    const cont = $('cur-list-m');
    cont.innerHTML = '';
    if (!list.length) {
      cont.innerHTML = '<div class="m-empty">No tenés carpetas de cursos todavía.</div>';
      return;
    }

    list.forEach(c => {
      const tot = c.videos.length;
      const vistos = c.videos.filter(v => v.visto).length;
      const pct = tot ? Math.round(vistos / tot * 100) : 0;

      const card = document.createElement('div');
      card.className = 'm-card';
      card.style.setProperty('--c', validColor(c.color));
      card.innerHTML = `
        <div class="m-row-between">
          <div class="m-row">
            <span class="m-dot" style="--c:${validColor(c.color)}"></span>
            <b>${esc(c.nombre)}</b>
          </div>
          ${c.etiqueta ? `<span class="m-mini-badge">${esc(c.etiqueta)}</span>` : ''}
        </div>
        <div class="cur-prog"><i style="width:${pct}%"></i></div>
        <div class="m-row-between" style="font-size:12px;color:var(--text-3)">
          <span>${vistos} de ${tot} clases vistas</span>
          <span>${pct}%</span>
        </div>`;
      card.onclick = () => {
        activeCursoId = c.id;
        openSub('curso-detalle');
      };
      cont.appendChild(card);
    });
  }

  function setCursoVidFilter(f) {
    cursoVidFilter = f;
    renderCursoDetalle();
  }

  function renderCursoDetalle() {
    const c = cursos.carpetas.find(x => x.id === activeCursoId);
    if (!c) {
      currentSub = 'cursos';
      updateShellNavigation();
      return;
    }
    $('hdr-title').textContent = c.nombre;
    const tot = c.videos.length;
    const vistos = c.videos.filter(v => v.visto).length;
    const pct = tot ? Math.round(vistos / tot * 100) : 0;

    const head = $('cur-det-head');
    head.style.setProperty('--c', validColor(c.color));
    head.innerHTML = `
      <div class="m-row-between">
        <div>
          <div style="font-size:16px;font-weight:700">${esc(c.nombre)}</div>
          <div class="m-card-sub">${vistos}/${tot} clases completadas (${pct}%)</div>
        </div>
        <button type="button" class="m-btn m-btn-sm" id="cur-edit-folder-btn">Editar / Apuntes</button>
      </div>
      <div class="cur-prog"><i style="width:${pct}%"></i></div>
      ${c.notas ? `<div style="font-size:12.5px;color:var(--text-2);white-space:pre-wrap;max-height:90px;overflow:hidden">${esc(c.notas)}</div>` : ''}`;
    head.querySelector('#cur-edit-folder-btn').onclick = () => openCursoSheet(c.id);

    document.querySelectorAll('#cur-vid-chips .m-chip').forEach(b => {
      b.classList.toggle('active', b.dataset.f === cursoVidFilter);
    });

    const vids = c.videos.filter(v => {
      if (cursoVidFilter === 'pendientes') return !v.visto;
      if (cursoVidFilter === 'vistos') return !!v.visto;
      return true;
    });

    const listEl = $('cur-vid-list');
    listEl.innerHTML = '';
    if (!vids.length) {
      listEl.innerHTML = '<div class="m-empty">No hay clases con este filtro.</div>';
      return;
    }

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
        <div style="font-size:13.5px;font-weight:600;${v.visto ? 'text-decoration:line-through;color:var(--text-3)' : ''}">${esc(v.titulo || `Clase ${idx + 1}`)}</div>
        <div style="font-size:11.5px;color:var(--text-3);margin-top:2px">${v.notas ? '📝 Con apuntes · ' : ''}Tocá miniatura para YouTube ↗</div>`;
      mid.onclick = () => openVideoSheet(v.id);

      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.className = 'm-cb';
      cb.checked = !!v.visto;
      cb.onchange = () => {
        v.visto = cb.checked;
        v.vistoEn = v.visto ? nowIso() : '';
        c.updatedAt = nowIso();
        persistAll();
      };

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
      if (c) {
        c.nombre = nombre;
        c.etiqueta = etiqueta;
        c.color = cursoColorSel;
        c.notas = notas;
        c.updatedAt = nowIso();
      }
    } else {
      cursos.carpetas.push({
        id: genId('cur_'),
        nombre,
        etiqueta,
        color: cursoColorSel,
        notas,
        updatedAt: nowIso(),
        videos: [],
      });
    }
    editingCursoId = null;
    closeSheet('sheet-curso');
    persistAll();
  }

  function deleteCursoSheet() {
    if (!editingCursoId) return;
    const c = cursos.carpetas.find(x => x.id === editingCursoId);
    if (!c || !confirm(`¿Eliminar el curso «${c.nombre}»?`)) return;
    cursos.carpetas = cursos.carpetas.filter(x => x.id !== editingCursoId);
    if (activeCursoId === editingCursoId) {
      activeCursoId = null;
      currentSub = 'cursos';
    }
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
      if (v) {
        v.titulo = titulo || v.titulo;
        v.notas = notas;
        c.updatedAt = nowIso();
      }
    } else {
      const yt = extractYtId($('sh-vid-url').value);
      if (!yt) {
        $('sh-vid-err').textContent = 'Pegá un link válido de YouTube (watch?v=... o youtu.be/...).';
        $('sh-vid-err').hidden = false;
        return;
      }
      c.videos.push({
        id: genId('vid_'),
        yt,
        titulo: titulo || `Video ${c.videos.length + 1}`,
        canal: '',
        visto: false,
        vistoEn: '',
        notas,
        progresoSeg: 0,
        duracionSeg: 0,
      });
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

  // ── SUBVISTA: ENTRADA (CRONÓMETRO SIN DRIFT + HISTORIAL) ────────────────
  function timerCurrentSec() {
    if (enEstado === 'corriendo' && enStartMs != null) {
      return enBaseSeg + Math.max(0, Math.floor((Date.now() - enStartMs) / 1000));
    }
    return enBaseSeg;
  }

  function saveActiveTimerLocal() {
    try {
      if (enEstado === 'detenido') {
        global.localStorage.removeItem(ENTRADA_ACTIVA_KEY);
      } else {
        global.localStorage.setItem(ENTRADA_ACTIVA_KEY, JSON.stringify({
          estado: enEstado,
          startMs: enStartMs,
          baseSeg: enBaseSeg,
          inicioIso: enInicioIso,
          tareas: enTareasLive,
        }));
      }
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

  function startTimerInterval() {
    clearInterval(enTickTimer);
    enTickTimer = setInterval(syncTimerUI, 500);
  }

  function syncTimerUI() {
    const sec = timerCurrentSec();
    const hms = formatHMS(sec);
    const dotCls = 'm-status-dot' + (enEstado === 'corriendo' ? ' run' : enEstado === 'pausado' ? ' pause' : '');
    const lbl = enEstado === 'corriendo' ? 'Trabajando ahora' : enEstado === 'pausado' ? 'En pausa' : 'Sin jornada activa';
    const btnTxt = enEstado === 'corriendo' ? 'Pausar' : enEstado === 'pausado' ? 'Reanudar' : 'Iniciar';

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
      enEstado = 'corriendo';
      enBaseSeg = 0;
      enStartMs = Date.now();
      enInicioIso = nowIso();
      enTareasLive = [];
      startTimerInterval();
    } else if (enEstado === 'corriendo') {
      enBaseSeg = timerCurrentSec();
      enStartMs = null;
      enEstado = 'pausado';
      clearInterval(enTickTimer);
    } else {
      enEstado = 'corriendo';
      enStartMs = Date.now();
      startTimerInterval();
    }
    saveActiveTimerLocal();
    syncTimerUI();
    if (currentSub === 'entrada') renderLiveChips();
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
      b.type = 'button';
      b.className = 'm-chip';
      b.textContent = `${t} ✕`;
      b.onclick = () => { enTareasLive.splice(i, 1); saveActiveTimerLocal(); renderLiveChips(); };
      box.appendChild(b);
    });
  }

  function timerOpenFinish() {
    if (enEstado === 'corriendo') {
      enBaseSeg = timerCurrentSec();
      enStartMs = null;
      clearInterval(enTickTimer);
    }
    $('sh-en-fin-dur').textContent = formatHMS(enBaseSeg);
    $('sh-en-fin-tareas').value = enTareasLive.join('\n');
    openSheet('sheet-entrada-fin');
  }

  function timerCancelFinish() {
    closeSheet('sheet-entrada-fin');
    if (enEstado === 'corriendo') {
      enStartMs = Date.now();
      startTimerInterval();
    }
    syncTimerUI();
  }

  function timerConfirmFinish() {
    const tareas = $('sh-en-fin-tareas').value.split('\n').map(l => l.trim()).filter(Boolean);
    const now = nowIso();
    entradas.unshift({
      id: genId('en_'),
      fecha: enInicioIso || now,
      updatedAt: now,
      duracionSeg: Math.max(1, Math.floor(enBaseSeg)),
      tareas,
    });
    entradas.sort((a, b) => new Date(b.fecha) - new Date(a.fecha));

    enEstado = 'detenido';
    enBaseSeg = 0;
    enStartMs = null;
    enInicioIso = '';
    enTareasLive = [];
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
    if (!entradas.length) {
      cont.innerHTML = '<div class="m-empty">Todavía no registraste sesiones de trabajo.</div>';
      return;
    }

    entradas.slice(0, 40).forEach(e => {
      const f = new Date(e.fecha);
      const fechaLbl = isNaN(f.getTime())
        ? e.fecha
        : f.toLocaleDateString('es-AR', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
      const card = document.createElement('div');
      card.className = 'm-card';
      card.style.padding = '12px 14px';
      card.innerHTML = `
        <div class="m-row-between">
          <span style="font-size:12.5px;color:var(--text-2)">${esc(fechaLbl)}</span>
          <b style="font-variant-numeric:tabular-nums">${formatHMS(e.duracionSeg)}</b>
        </div>
        <div style="font-size:13px;color:var(--text-3)">${e.tareas && e.tareas.length ? esc(e.tareas.join(' · ')) : 'Sin tareas detalladas'}</div>`;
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
      $('sh-enm-err').textContent = 'Ingresá una fecha y una duración mayor a 0.';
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
      if (idx >= 0) {
        entradas[idx] = Object.assign({}, entradas[idx], { fecha: fechaIso, updatedAt: now, duracionSeg: totalSeg, tareas });
      }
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

  // ── SUBVISTA: CUENTA Y SINCRONIZACIÓN (SUPABASE) ────────────────────────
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
      if (st.sincronizando) {
        pill.dataset.estado = 'syncing';
        txt.textContent = 'Sync…';
      } else if (st.ultimo_error) {
        const off = /sin conexi[oó]n/i.test(st.ultimo_error);
        pill.dataset.estado = off ? 'warn' : 'err';
        txt.textContent = off ? 'Offline' : 'Error';
      } else {
        pill.dataset.estado = 'ok';
        txt.textContent = 'Conectado';
      }
    } else {
      pill.dataset.estado = 'off';
      txt.textContent = 'Conectar';
    }

    if ($('cfg-login-box')) $('cfg-login-box').hidden = !!st.conectado;
    if ($('cfg-conn-box')) $('cfg-conn-box').hidden = !st.conectado;
    if ($('cfg-supa-url') && !$('cfg-supa-url').value.trim()) {
      $('cfg-supa-url').value = st.url || KurySyncClient.DEFAULT_SUPABASE_URL;
    }
    if ($('cfg-supa-key')) {
      $('cfg-supa-key').placeholder = st.tiene_anon_key
        ? 'Ya guardada (dejala vacía para mantenerla)'
        : 'eyJhbGci... (API Keys → Legacy anon)';
    }
    if (st.conectado) {
      $('cfg-conn-email').textContent = st.email || 'Conectado';
      $('cfg-conn-last').textContent = fmtSyncTime(st.last_sync);
      $('cfg-conn-stats').textContent = fmtStats(st.last_stats);
      $('cfg-btn-sync-now').disabled = !!st.sincronizando;
      $('hub-cnt-cuenta').textContent = `${st.email} · Conectado`;
    } else {
      $('hub-cnt-cuenta').textContent = 'Sin conectar a Supabase';
    }
  }

  function renderCuentaSub() {
    $('cfg-nombre-inp').value = typeof datos.nombre === 'string' ? datos.nombre : '';
    KurySyncClient.getStatus().then(paintSyncStatus);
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
    btn.textContent = 'Conectando…';
    setSyncFeedback('Iniciando sesión y sincronizando con Supabase…', '');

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
      setSyncFeedback(`Conectado y sincronizado (${fmtStats(res.stats)}).`, 'ok');
      showToast('Sincronizado con Supabase');
    } else {
      setSyncFeedback((res && res.error) || 'No se pudo conectar.', 'err');
    }
  }

  async function doSyncNow() {
    setSyncFeedback('Sincronizando…', '');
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
    if (!confirm('¿Cerrar sesión de Supabase en este dispositivo?\n\nTus datos descargados quedan guardados localmente.')) return;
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

  // ── Inicialización ──────────────────────────────────────────────────────
  function init() {
    const saved = KurySyncClient.loadLocalDatos();
    if (saved) {
      hydrateFromObject(saved);
    } else {
      hydrateFromObject({
        nombre: '',
        notes: [{
          id: genId('nt_'),
          title: 'Bienvenido a Kury Mobile',
          body: 'Conectá tu cuenta en **Más → Cuenta y sincronización** para traer tus notas, tareas, itinerario, accesos, cursos y entradas desde Supabase.',
          pinned: false,
          color: COLORS[0],
          tag: 'Inicio',
          updatedAt: nowIso(),
        }],
        tasks: { todo: [], doing: [], done: [] },
        itinerario: { items: [[], [], [], [], [], [], []], eventos: [], checks: {}, inicio: dateKey(new Date()) },
        shortcuts: { secciones: [] },
        entradas: [],
        cursos: { carpetas: [], ultimo: null },
      });
    }

    restoreActiveTimerLocal();
    bindCapacitorBack();

    $('hdr-back-btn').onclick = () => handleBackAction();
    $('hdr-sync-pill').onclick = async () => {
      const st = await KurySyncClient.getStatus();
      if (!st.conectado) {
        openSub('cuenta');
      } else {
        doSyncNow();
      }
    };

    KurySyncClient.onStatusChange(paintSyncStatus);
    KurySyncClient.onRemoteData((newDatos, stats) => {
      // No pisar el editor si el usuario está tipeando una nota en este instante
      if (!$('nt-screen').hidden && noteSaveTimer !== null) return;
      hydrateFromObject(newDatos);
      renderActiveViews();
      showToast(`Actualizado: ${fmtStats(stats)}`);
    });

    updateShellNavigation();

    // Auto-sync al iniciar si ya hay sesión guardada
    KurySyncClient.getStatus().then(st => {
      paintSyncStatus(st);
      if (st.conectado) {
        setTimeout(() => KurySyncClient.syncNow(), 500);
      }
    });

    // Auto-sync al volver la app a primer plano o recuperar red
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && (Date.now() - lastFocusSync > 30000)) {
        lastFocusSync = Date.now();
        KurySyncClient.getStatus().then(st => { if (st.conectado) KurySyncClient.syncNow(); });
      }
    });
    global.addEventListener('online', () => {
      KurySyncClient.getStatus().then(st => { if (st.conectado) KurySyncClient.syncNow(); });
    });
  }

  global.App = {
    switchTab,
    openSub,
    openSheet,
    closeSheet,
    // Tareas
    setTaskCol,
    setTaskFilter,
    renderTareas,
    quickAddTask,
    openTaskSheet,
    saveTaskSheet,
    deleteTaskFromSheet,
    clearDoneTasks,
    // Itinerario
    itinMoveWeek,
    itinGoToday,
    openItinSheet,
    onItinRepChange,
    saveItinSheet,
    requestDeleteItin,
    confirmDeleteItin,
    // Notas
    setNoteFilter,
    renderNotas,
    createNote,
    closeNoteEditor,
    setNoteMode,
    onNoteInput,
    toggleActiveNotePin,
    deleteActiveNote,
    noteFmt,
    toggleMdLine,
    // Accesos
    setScFilter,
    renderAccesos,
    openShortcutSheet,
    saveShortcutSheet,
    deleteShortcutSheet,
    openSectionSheet,
    saveSectionSheet,
    deleteSectionSheet,
    // Cursos
    renderCursos,
    setCursoVidFilter,
    openCursoSheet,
    saveCursoSheet,
    deleteCursoSheet,
    openVideoSheet,
    saveVideoSheet,
    deleteVideoSheet,
    // Entrada
    timerToggle,
    timerAddLiveTask,
    timerOpenFinish,
    timerCancelFinish,
    timerConfirmFinish,
    openEntradaManualSheet,
    saveEntradaManual,
    deleteEntradaManual,
    // Cuenta & Sync
    saveProfileName,
    doSyncLogin,
    doSyncNow,
    doSyncLogout,
    exportBackupJson,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
