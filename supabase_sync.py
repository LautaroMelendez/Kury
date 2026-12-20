import hashlib
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

try:
    import keyring
    _KEYRING_OK = True
except ImportError:
    _KEYRING_OK = False

SYNC_KEYRING_USER = 'supabase_refresh_token'
DEFAULT_SUPABASE_URL = 'https://wtxqxpvhjhnwyksqgxfr.supabase.co'
SYNC_MODULES = ('profile', 'notes', 'tasks', 'shortcuts', 'entradas', 'cursos', 'itinerario')


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(ts):
    if not ts or not isinstance(ts, str):
        return 0.0
    s = ts.strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return 0.0


def _item_hash(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _gen_id(prefix):
    return f"{prefix}{int(time.time() * 1000):x}_{os.urandom(3).hex()}"


def extract_items(datos):
    """Convierte los módulos sincronizables de datos.json en ({(module, id): data}, mutated)."""
    items = {}
    mutated = False
    if not isinstance(datos, dict):
        return items, mutated

    if 'nombre' in datos and isinstance(datos.get('nombre'), str):
        items[('profile', 'nombre')] = {'value': datos['nombre']}

    if isinstance(datos.get('notes'), list):
        for idx, n in enumerate(datos['notes']):
            if not isinstance(n, dict):
                continue
            nid = str(n.get('id') or '').strip()
            if not nid:
                nid = _gen_id('nt_')
                n['id'] = nid
                mutated = True
            payload = dict(n)
            payload['_order'] = idx
            items[('notes', nid)] = payload

    tasks = datos.get('tasks')
    if isinstance(tasks, dict):
        for col in ('todo', 'doing', 'done'):
            col_list = tasks.get(col)
            if not isinstance(col_list, list):
                continue
            for idx, t in enumerate(col_list):
                if not isinstance(t, dict):
                    continue
                tid = str(t.get('id') or '').strip()
                if not tid:
                    tid = _gen_id('tk_')
                    t['id'] = tid
                    mutated = True
                payload = dict(t)
                payload['_col'] = col
                payload['_order'] = idx
                items[('tasks', tid)] = payload

    sc = datos.get('shortcuts')
    if isinstance(sc, dict) and isinstance(sc.get('secciones'), list):
        for idx, sec in enumerate(sc['secciones']):
            if not isinstance(sec, dict):
                continue
            sid = str(sec.get('id') or '').strip()
            if not sid:
                sid = _gen_id('sec_')
                sec['id'] = sid
                mutated = True
            payload = dict(sec)
            payload['_order'] = idx
            items[('shortcuts', sid)] = payload

    if isinstance(datos.get('entradas'), list):
        for e in datos['entradas']:
            if not isinstance(e, dict):
                continue
            eid = str(e.get('id') or '').strip()
            if not eid:
                eid = _gen_id('en_')
                e['id'] = eid
                mutated = True
            items[('entradas', eid)] = dict(e)

    cursos = datos.get('cursos')
    if isinstance(cursos, dict) and isinstance(cursos.get('carpetas'), list):
        for idx, carp in enumerate(cursos['carpetas']):
            if not isinstance(carp, dict):
                continue
            cid = str(carp.get('id') or '').strip()
            if not cid:
                cid = _gen_id('cur_')
                carp['id'] = cid
                mutated = True
            payload = dict(carp)
            payload['_order'] = idx
            items[('cursos', cid)] = payload

    itin = datos.get('itinerario')
    if isinstance(itin, dict):
        items[('itinerario', 'main')] = dict(itin)

    return items, mutated


def apply_items(base_datos, merged_items):
    """Reconstruye los módulos sincronizables en datos.json preservando claves locales
    (fondo, apariencia, finPlan, finCuotas, finSuscripciones, _local, etc.)."""
    out = dict(base_datos) if isinstance(base_datos, dict) else {}

    prof = merged_items.get(('profile', 'nombre'))
    if isinstance(prof, dict) and 'value' in prof:
        out['nombre'] = str(prof['value'] or '')

    notes_raw = [v for (m, _), v in merged_items.items() if m == 'notes' and isinstance(v, dict)]
    if notes_raw or 'notes' in out:
        notes_raw.sort(key=lambda x: (x.get('_order', 10**9), -_parse_iso(x.get('updatedAt'))))
        out['notes'] = [{k: v for k, v in n.items() if k != '_order'} for n in notes_raw]

    tasks_raw = [v for (m, _), v in merged_items.items() if m == 'tasks' and isinstance(v, dict)]
    if tasks_raw or 'tasks' in out:
        cols = {'todo': [], 'doing': [], 'done': []}
        for t in tasks_raw:
            col = t.get('_col') if t.get('_col') in cols else 'todo'
            cols[col].append(t)
        for col in cols:
            cols[col].sort(key=lambda x: x.get('_order', 10**9))
            cols[col] = [{k: v for k, v in t.items() if k not in ('_col', '_order')} for t in cols[col]]
        out['tasks'] = cols

    sc_raw = [v for (m, _), v in merged_items.items() if m == 'shortcuts' and isinstance(v, dict)]
    if sc_raw or 'shortcuts' in out:
        sc_raw.sort(key=lambda x: x.get('_order', 10**9))
        sc_obj = dict(out.get('shortcuts')) if isinstance(out.get('shortcuts'), dict) else {}
        sc_obj['secciones'] = [{k: v for k, v in s.items() if k != '_order'} for s in sc_raw]
        out['shortcuts'] = sc_obj

    ent_raw = [v for (m, _), v in merged_items.items() if m == 'entradas' and isinstance(v, dict)]
    if ent_raw or 'entradas' in out:
        ent_raw.sort(key=lambda x: _parse_iso(x.get('fecha')), reverse=True)
        out['entradas'] = ent_raw

    cur_raw = [v for (m, _), v in merged_items.items() if m == 'cursos' and isinstance(v, dict)]
    if cur_raw or 'cursos' in out:
        cur_raw.sort(key=lambda x: x.get('_order', 10**9))
        cur_obj = dict(out.get('cursos')) if isinstance(out.get('cursos'), dict) else {}
        cur_obj['carpetas'] = [{k: v for k, v in c.items() if k != '_order'} for c in cur_raw]
        out['cursos'] = cur_obj

    itin = merged_items.get(('itinerario', 'main'))
    if isinstance(itin, dict):
        out['itinerario'] = itin

    out['updatedAt'] = _now_iso()
    return out


def compute_sync_plan(local_items, remote_rows, known_map, local_mtime=0.0):
    """Merge de 3 vías entre local, remoto y el último estado sincronizado."""
    remote_by_key = {}
    for row in (remote_rows or []):
        mod = row.get('module')
        iid = row.get('id')
        if mod in SYNC_MODULES and iid:
            remote_by_key[(mod, str(iid))] = row

    all_keys = set(local_items.keys()) | set(remote_by_key.keys()) | set(known_map.keys())
    merged = {}
    to_upsert = []
    new_known = {}
    stats = {'pushed': 0, 'pulled': 0, 'deleted_local': 0, 'deleted_remote': 0}
    now_iso = _now_iso()

    for key in sorted(all_keys):
        mod, iid = key
        L = local_items.get(key)
        R = remote_by_key.get(key)
        K = known_map.get(key)

        L_hash = _item_hash(L) if L is not None else None
        R_alive = (R is not None) and (R.get('deleted_at') is None)
        R_data = R.get('data') if R_alive else None
        R_hash = _item_hash(R_data) if R_alive else None
        K_hash = K.get('hash') if isinstance(K, dict) else None

        if K is None:
            if L is not None and not R_alive:
                if R is not None and R.get('deleted_at'):
                    L_ts = _parse_iso(L.get('updatedAt')) or local_mtime
                    R_ts = _parse_iso(R.get('deleted_at'))
                    if L_ts > R_ts:
                        merged[key] = L
                        to_upsert.append({'module': mod, 'id': iid, 'data': L, 'updated_at': now_iso, 'deleted_at': None})
                        new_known[key] = {'hash': L_hash, 'updated_at': now_iso}
                        stats['pushed'] += 1
                    else:
                        stats['deleted_local'] += 1
                else:
                    merged[key] = L
                    to_upsert.append({'module': mod, 'id': iid, 'data': L, 'updated_at': now_iso, 'deleted_at': None})
                    new_known[key] = {'hash': L_hash, 'updated_at': now_iso}
                    stats['pushed'] += 1
            elif L is None and R_alive:
                merged[key] = R_data
                new_known[key] = {'hash': R_hash, 'updated_at': R.get('updated_at') or now_iso}
                stats['pulled'] += 1
            elif L is not None and R_alive:
                if L_hash == R_hash:
                    merged[key] = L
                    new_known[key] = {'hash': L_hash, 'updated_at': R.get('updated_at') or now_iso}
                else:
                    L_ts = _parse_iso(L.get('updatedAt')) or local_mtime
                    R_ts = _parse_iso(R.get('updated_at'))
                    if R_ts >= L_ts:
                        merged[key] = R_data
                        new_known[key] = {'hash': R_hash, 'updated_at': R.get('updated_at') or now_iso}
                        stats['pulled'] += 1
                    else:
                        merged[key] = L
                        to_upsert.append({'module': mod, 'id': iid, 'data': L, 'updated_at': now_iso, 'deleted_at': None})
                        new_known[key] = {'hash': L_hash, 'updated_at': now_iso}
                        stats['pushed'] += 1
            continue

        local_changed = (L_hash != K_hash)
        remote_changed = (R_hash != K_hash)

        if not local_changed and not remote_changed:
            if L is not None:
                merged[key] = L
                new_known[key] = K
        elif local_changed and not remote_changed:
            if L is not None:
                merged[key] = L
                to_upsert.append({'module': mod, 'id': iid, 'data': L, 'updated_at': now_iso, 'deleted_at': None})
                new_known[key] = {'hash': L_hash, 'updated_at': now_iso}
                stats['pushed'] += 1
            else:
                to_upsert.append({'module': mod, 'id': iid, 'data': {}, 'updated_at': now_iso, 'deleted_at': now_iso})
                stats['deleted_remote'] += 1
        elif remote_changed and not local_changed:
            if R_alive:
                merged[key] = R_data
                new_known[key] = {'hash': R_hash, 'updated_at': R.get('updated_at') or now_iso}
                stats['pulled'] += 1
            else:
                stats['deleted_local'] += 1
        else:
            if L is not None and not R_alive:
                merged[key] = L
                to_upsert.append({'module': mod, 'id': iid, 'data': L, 'updated_at': now_iso, 'deleted_at': None})
                new_known[key] = {'hash': L_hash, 'updated_at': now_iso}
                stats['pushed'] += 1
            elif L is None and R_alive:
                merged[key] = R_data
                new_known[key] = {'hash': R_hash, 'updated_at': R.get('updated_at') or now_iso}
                stats['pulled'] += 1
            elif L is not None and R_alive:
                if L_hash == R_hash:
                    merged[key] = L
                    new_known[key] = {'hash': L_hash, 'updated_at': R.get('updated_at') or now_iso}
                else:
                    L_ts = _parse_iso(L.get('updatedAt')) or local_mtime
                    R_ts = _parse_iso(R.get('updated_at'))
                    if R_ts >= L_ts:
                        merged[key] = R_data
                        new_known[key] = {'hash': R_hash, 'updated_at': R.get('updated_at') or now_iso}
                        stats['pulled'] += 1
                    else:
                        merged[key] = L
                        to_upsert.append({'module': mod, 'id': iid, 'data': L, 'updated_at': now_iso, 'deleted_at': None})
                        new_known[key] = {'hash': L_hash, 'updated_at': now_iso}
                        stats['pushed'] += 1

    return merged, to_upsert, new_known, stats


class SupabaseSync:
    """Cliente HTTPS liviano (solo stdlib + keyring) para sincronizar Kury con Supabase."""

    def __init__(self, data_dir_fn, data_path_fn, atomic_write_fn, keyring_service='Kury', on_bg_result=None):
        self._data_dir_fn = data_dir_fn
        self._data_path_fn = data_path_fn
        self._atomic_write = atomic_write_fn
        self._keyring_service = keyring_service
        self._on_bg_result = on_bg_result

        self._lock = threading.Lock()
        self._timer = None
        self._syncing = False
        self._access_token = None
        self._expires_at = 0.0
        self._last_error = ''

    # ── Configuración y credenciales ─────────────────────────────────────────

    def _cfg_path(self):
        return os.path.join(self._data_dir_fn(), 'sync_config.json')

    def _read_cfg(self):
        try:
            with open(self._cfg_path(), 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return {}

    def _write_cfg(self, cfg):
        self._atomic_write(
            self._cfg_path(),
            json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'),
        )

    def _get_refresh_token(self):
        if not _KEYRING_OK:
            return None
        try:
            return keyring.get_password(self._keyring_service, SYNC_KEYRING_USER)
        except Exception as e:
            logging.warning('sync keyring get fallo: %s', e)
            return None

    def _set_refresh_token(self, token):
        if not _KEYRING_OK:
            raise RuntimeError('Windows Credential Manager (keyring) no está disponible.')
        if token:
            keyring.set_password(self._keyring_service, SYNC_KEYRING_USER, str(token))
        else:
            try:
                keyring.delete_password(self._keyring_service, SYNC_KEYRING_USER)
            except Exception:
                pass

    def _known_from_cfg(self, cfg):
        raw = cfg.get('known')
        out = {}
        if isinstance(raw, dict):
            for k, v in raw.items():
                if '::' in k and isinstance(v, dict):
                    mod, iid = k.split('::', 1)
                    out[(mod, iid)] = v
        return out

    def _known_to_cfg(self, known_map):
        return {f'{m}::{i}': v for (m, i), v in known_map.items()}

    # ── HTTP ─────────────────────────────────────────────────────────────────

    def _http(self, url, anon_key, method, path, body=None, token=None, extra_headers=None, timeout=20):
        headers = {
            'apikey': anon_key,
            'Content-Type': 'application/json',
        }
        if token:
            headers['Authorization'] = f'Bearer {token}'
        if extra_headers:
            headers.update(extra_headers)
        data = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
        req = urllib.request.Request(f'{url}{path}', data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode('utf-8')
                return resp.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            raw = e.read().decode('utf-8', errors='replace')
            msg = raw
            try:
                parsed = json.loads(raw)
                msg = parsed.get('error_description') or parsed.get('msg') or parsed.get('message') or raw
            except Exception:
                pass
            raise _HttpErr(e.code, msg)

    def _ensure_token(self, cfg, force_refresh=False):
        if not force_refresh and self._access_token and time.time() < (self._expires_at - 60):
            return self._access_token

        url = (cfg.get('url') or '').rstrip('/')
        anon_key = cfg.get('anon_key') or ''
        rt = self._get_refresh_token()
        if not (url and anon_key and rt):
            raise _ReauthErr('No hay una sesión activa.')

        try:
            _, auth = self._http(
                url, anon_key, 'POST', '/auth/v1/token?grant_type=refresh_token',
                body={'refresh_token': rt},
            )
        except _HttpErr as e:
            if e.code in (400, 401, 403):
                self._access_token = None
                self._expires_at = 0.0
                self._set_refresh_token(None)
                raise _ReauthErr('La sesión venció. Iniciá sesión nuevamente.')
            raise

        self._access_token = auth.get('access_token')
        self._expires_at = time.time() + float(auth.get('expires_in') or 3600)
        new_rt = auth.get('refresh_token')
        if new_rt:
            self._set_refresh_token(new_rt)
        user = auth.get('user') or {}
        if user.get('id') and user.get('id') != cfg.get('user_id'):
            cfg['user_id'] = user['id']
            self._write_cfg(cfg)
        return self._access_token

    # ── API pública para main.py ─────────────────────────────────────────────

    def is_connected(self):
        cfg = self._read_cfg()
        return bool(cfg.get('url') and cfg.get('anon_key') and cfg.get('user_id') and self._get_refresh_token())

    def get_status(self):
        cfg = self._read_cfg()
        conectado = bool(cfg.get('url') and cfg.get('anon_key') and cfg.get('user_id') and self._get_refresh_token())
        return {
            'conectado': conectado,
            'email': cfg.get('email', '') if conectado else '',
            'url': cfg.get('url') or DEFAULT_SUPABASE_URL,
            'tiene_anon_key': bool(cfg.get('anon_key')),
            'last_sync': cfg.get('last_sync', ''),
            'sincronizando': self._syncing,
            'ultimo_error': self._last_error,
            'keyring_ok': _KEYRING_OK,
        }

    def login(self, url, anon_key, email, password):
        url = str(url or '').strip().rstrip('/')
        anon_key = str(anon_key or '').strip()
        email = str(email or '').strip()
        password = str(password or '')

        cfg = self._read_cfg()
        if not anon_key and cfg.get('anon_key'):
            anon_key = cfg['anon_key']

        if not url.startswith('https://') or '.supabase.co' not in url:
            return {'ok': False, 'error': 'Ingresá una Project URL válida (ej: https://xxxx.supabase.co).'}
        if not anon_key:
            return {'ok': False, 'error': 'Pegá tu clave pública anon de Supabase.'}
        if not email or not password:
            return {'ok': False, 'error': 'Completá tu email y contraseña de Supabase.'}

        try:
            _, auth = self._http(
                url, anon_key, 'POST', '/auth/v1/token?grant_type=password',
                body={'email': email, 'password': password},
            )
            access_token = auth.get('access_token')
            refresh_token = auth.get('refresh_token')
            user = auth.get('user') or {}
            user_id = user.get('id')
            if not (access_token and refresh_token and user_id):
                return {'ok': False, 'error': 'Respuesta incompleta de Supabase Auth.'}

            self._set_refresh_token(refresh_token)
            self._access_token = access_token
            self._expires_at = time.time() + float(auth.get('expires_in') or 3600)

            cambio_cuenta = cfg.get('user_id') and cfg.get('user_id') != user_id
            cfg['url'] = url
            cfg['anon_key'] = anon_key
            cfg['email'] = user.get('email') or email
            cfg['user_id'] = user_id
            if cambio_cuenta:
                cfg['known'] = {}
            self._write_cfg(cfg)
            self._last_error = ''
        except _HttpErr as e:
            return {'ok': False, 'error': f'Error de acceso ({e.code}): {e.msg}'}
        except (urllib.error.URLError, TimeoutError, OSError):
            return {'ok': False, 'error': 'No hay conexión con Supabase. Revisá tu internet.'}
        except Exception as e:
            return {'ok': False, 'error': str(e)}

        res = self.sync_now()
        res['estado'] = self.get_status()
        return res

    def logout(self):
        with self._lock:
            cfg = self._read_cfg()
            url = (cfg.get('url') or '').rstrip('/')
            anon_key = cfg.get('anon_key') or ''
            tok = self._access_token
            if url and anon_key and tok:
                try:
                    self._http(url, anon_key, 'POST', '/auth/v1/logout', token=tok, timeout=8)
                except Exception:
                    pass
            self._access_token = None
            self._expires_at = 0.0
            self._last_error = ''
            try:
                self._set_refresh_token(None)
            except Exception:
                pass
            cfg.pop('email', None)
            cfg.pop('user_id', None)
            cfg.pop('last_sync', None)
            cfg['known'] = {}
            self._write_cfg(cfg)
        return {'ok': True, 'estado': self.get_status()}

    def _read_local_datos(self):
        path = self._data_path_fn()
        if not os.path.isfile(path):
            return {}, 0.0
        mtime = os.path.getmtime(path)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return (data if isinstance(data, dict) else {}), mtime

    def sync_now(self):
        if not self._lock.acquire(blocking=False):
            return {'ok': False, 'ocupado': True, 'error': 'Ya hay una sincronización en curso.'}
        self._syncing = True
        res = None
        try:
            cfg = self._read_cfg()
            url = (cfg.get('url') or '').rstrip('/')
            anon_key = cfg.get('anon_key') or ''
            user_id = cfg.get('user_id') or ''
            if not (url and anon_key and user_id and self._get_refresh_token()):
                res = {'ok': False, 'error': 'Iniciá sesión en Supabase para sincronizar.', 'reauth': True}
                return res

            token = self._ensure_token(cfg)
            local_datos, mtime_antes = self._read_local_datos()
            local_items, mutated = extract_items(local_datos)
            known_map = self._known_from_cfg(cfg)

            try:
                _, remote_rows = self._http(
                    url, anon_key, 'GET',
                    '/rest/v1/kury_items?select=module,id,data,updated_at,deleted_at',
                    token=token,
                )
            except _HttpErr as e:
                if e.code == 401:
                    token = self._ensure_token(cfg, force_refresh=True)
                    _, remote_rows = self._http(
                        url, anon_key, 'GET',
                        '/rest/v1/kury_items?select=module,id,data,updated_at,deleted_at',
                        token=token,
                    )
                else:
                    raise

            merged_items, to_upsert, new_known, stats = compute_sync_plan(
                local_items, remote_rows or [], known_map, local_mtime=mtime_antes
            )

            if to_upsert:
                rows_payload = [dict(r, user_id=user_id) for r in to_upsert]
                for i in range(0, len(rows_payload), 100):
                    batch = rows_payload[i:i + 100]
                    self._http(
                        url, anon_key, 'POST',
                        '/rest/v1/kury_items?on_conflict=user_id,module,id',
                        body=batch,
                        token=token,
                        extra_headers={'Prefer': 'resolution=merge-duplicates,return=minimal'},
                    )

            changed_local = (stats['pulled'] > 0) or (stats['deleted_local'] > 0)
            merged_datos = None
            if changed_local or mutated:
                path = self._data_path_fn()
                mtime_ahora = os.path.getmtime(path) if os.path.isfile(path) else 0.0
                if mtime_antes and mtime_ahora > mtime_antes:
                    self.schedule_sync(delay=1.5)
                    res = {'ok': True, 'reintentar': True, 'stats': stats}
                    return res
                merged_datos = apply_items(local_datos, merged_items)
                self._atomic_write(
                    path,
                    json.dumps(merged_datos, ensure_ascii=False, indent=2).encode('utf-8'),
                )

            cfg['known'] = self._known_to_cfg(new_known)
            cfg['last_sync'] = _now_iso()
            self._write_cfg(cfg)
            self._last_error = ''
            logging.info('Supabase sync OK: %s', stats)
            res = {
                'ok': True,
                'changed': changed_local,
                'stats': stats,
                'last_sync': cfg['last_sync'],
            }
            if changed_local and merged_datos is not None:
                res['datos'] = merged_datos
            return res
        except _ReauthErr as e:
            self._last_error = str(e)
            res = {'ok': False, 'error': str(e), 'reauth': True}
            return res
        except _HttpErr as e:
            self._last_error = f'Error Supabase ({e.code}): {e.msg}'
            logging.warning('Supabase sync HTTP error: %s', self._last_error)
            res = {'ok': False, 'error': self._last_error}
            return res
        except (urllib.error.URLError, TimeoutError, OSError):
            self._last_error = 'Sin conexión con Supabase (trabajando local).'
            res = {'ok': False, 'offline': True, 'error': self._last_error}
            return res
        except Exception as e:
            self._last_error = str(e)
            logging.exception('Supabase sync excepcion')
            res = {'ok': False, 'error': str(e)}
            return res
        finally:
            self._syncing = False
            if isinstance(res, dict):
                res['estado'] = self.get_status()
            self._lock.release()

    def schedule_sync(self, delay=3.0):
        """Programa una sincronización en segundo plano con debounce (no bloquea la UI)."""
        if not self.is_connected():
            return
        if self._timer:
            try:
                self._timer.cancel()
            except Exception:
                pass

        def _bg():
            res = self.sync_now()
            if self._on_bg_result and not res.get('ocupado'):
                try:
                    self._on_bg_result(res)
                except Exception:
                    pass

        t = threading.Timer(delay, _bg)
        t.daemon = True
        self._timer = t
        t.start()


class _HttpErr(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code
        self.msg = msg


class _ReauthErr(Exception):
    pass
