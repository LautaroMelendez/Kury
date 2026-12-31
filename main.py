import webview
import os
import sys
import json
import shutil
import threading
import asyncio
import mimetypes
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import logging
import re
import subprocess
import urllib.request
import webbrowser
import supabase_sync

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    try:
        import certifi
        os.environ.setdefault('SSL_CERT_FILE', certifi.where())
    except Exception:
        pass

try:
    from cryptography.fernet import Fernet
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False

try:
    import keyring
    KEYRING_AVAILABLE = True
except ImportError:
    KEYRING_AVAILABLE = False

try:
    from winsdk.windows.security.credentials.ui import (
        UserConsentVerifier,
        UserConsentVerifierAvailability,
        UserConsentVerificationResult,
    )
    WINDOWS_HELLO_AVAILABLE = True
except ImportError:
    WINDOWS_HELLO_AVAILABLE = False

# ── CONSTANTES ───────────────────────────────────────────────────────────────
APP_NAME        = 'Kury'
LEGACY_NAMES    = ('MiDashboard', 'MiWorkspace')
KEYRING_SERVICE = APP_NAME
KEYRING_USER    = 'passwords_key'

APP_VERSION     = '1.2.1'
UPDATE_REPO     = 'LautaroMelendez/Kury'  # usuario/repositorio de GitHub donde publicás las versiones
BACKUP_MAX      = 10

_MIGRADO_DESDE  = None

def _ver(v):
    s = str(v or '').strip().lstrip('vV')
    partes = s.split('-', 1)
    nums = [int(x) for x in re.findall(r'\d+', partes[0])[:3]]
    maj, min_, pat = (nums + [0, 0, 0])[:3]
    if len(partes) == 1 or not partes[1].strip():
        return (maj, min_, pat, 1, 0, 0)
    pre = partes[1].lower()
    etapa = 3 if 'rc' in pre else (2 if 'beta' in pre else 1)
    pnum = [int(x) for x in re.findall(r'\d+', pre)[:1]]
    return (maj, min_, pat, 0, etapa, pnum[0] if pnum else 0)

def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

def app_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def _appdata_root():
    if sys.platform == 'win32':
        return os.environ.get('APPDATA') or os.path.expanduser('~')
    if sys.platform == 'darwin':
        return os.path.expanduser('~/Library/Application Support')
    return os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')

def user_data_dir():
    """Carpeta persistente de datos del usuario (%APPDATA%\Kury), separada del ejecutable."""
    base = os.path.join(_appdata_root(), APP_NAME)
    os.makedirs(base, exist_ok=True)
    return base

def data_path():
    return os.path.join(user_data_dir(), 'datos.json')

def passwords_path():
    return os.path.join(user_data_dir(), 'passwords.enc')

def backups_dir():
    path = os.path.join(user_data_dir(), 'backups')
    os.makedirs(path, exist_ok=True)
    return path

def webview_storage_dir():
    path = os.path.join(user_data_dir(), 'webview_data')
    os.makedirs(path, exist_ok=True)
    return path

def _migrar_datos_legacy():
    """Copia única y segura desde la carpeta anterior (junto al .exe o %APPDATA%\MiDashboard)
    hacia %APPDATA%\Kury. No borra los archivos viejos."""
    global _MIGRADO_DESDE
    destino = os.path.realpath(user_data_dir())
    candidatos = [app_dir()] + [os.path.join(_appdata_root(), n) for n in LEGACY_NAMES]
    archivos = (
        'datos.json',
        'passwords.enc',
        'passwords.json',
        'finanzas_cache.json',
        'finanzas_sync.json',
        'anotador_geom.json',
    )
    for origen in candidatos:
        if not origen or not os.path.isdir(origen):
            continue
        if os.path.realpath(origen) == destino:
            continue
        copio_algo = False
        for fname in archivos:
            src = os.path.join(origen, fname)
            dst = os.path.join(destino, fname)
            if os.path.isfile(src) and not os.path.exists(dst):
                try:
                    shutil.copy2(src, dst)
                    copio_algo = True
                except Exception as e:
                    print(f'Error migrando {fname}:', e)
        src_bg = os.path.join(origen, 'backgrounds')
        dst_bg = os.path.join(destino, 'backgrounds')
        if os.path.isdir(src_bg):
            os.makedirs(dst_bg, exist_ok=True)
            for fname in os.listdir(src_bg):
                s = os.path.join(src_bg, fname)
                d = os.path.join(dst_bg, fname)
                if os.path.isfile(s) and not os.path.exists(d):
                    try:
                        shutil.copy2(s, d)
                        copio_algo = True
                    except Exception:
                        pass
        if copio_algo and not _MIGRADO_DESDE:
            _MIGRADO_DESDE = origen

def _backup_datos_si_cambio():
    """Guarda un respaldo de datos.json al arrancar solo si cambió respecto al último backup,
    manteniendo los últimos BACKUP_MAX respaldos."""
    import hashlib
    import datetime as _d
    src = data_path()
    if not os.path.isfile(src):
        return None
    try:
        with open(src, 'rb') as f:
            raw = f.read()
        if not raw.strip():
            return None
        bdir = backups_dir()
        existentes = sorted(
            [fn for fn in os.listdir(bdir) if fn.startswith('datos_') and fn.endswith('.json')]
        )
        hash_actual = hashlib.sha256(raw).hexdigest()
        if existentes:
            ultimo = os.path.join(bdir, existentes[-1])
            try:
                with open(ultimo, 'rb') as f:
                    if hashlib.sha256(f.read()).hexdigest() == hash_actual:
                        return ultimo
            except Exception:
                pass
        nombre = f"datos_{_d.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        destino = os.path.join(bdir, nombre)
        _atomic_write(destino, raw)
        if nombre not in existentes:
            existentes.append(nombre)
        while len(existentes) > BACKUP_MAX:
            viejo = existentes.pop(0)
            try:
                os.remove(os.path.join(bdir, viejo))
            except Exception:
                pass
        return destino
    except Exception as e:
        print('Error en backup automático:', e)
        return None

_migrar_datos_legacy()

try:  # registro de diagnóstico en %APPDATA%\Kury\kury.log
    logging.basicConfig(filename=os.path.join(user_data_dir(), f'{APP_NAME.lower()}.log'), level=logging.INFO,
                        format='%(asctime)s %(message)s', encoding='utf-8')
except Exception:
    pass

WE_DIR = r'C:\Program Files (x86)\Steam\steamapps\workshop\content\431960'

_WRITE_LOCK = threading.Lock()

def _atomic_write(path, data: bytes):
    import time
    with _WRITE_LOCK:
        tmp = f'{path}.{os.getpid()}.{threading.get_ident()}.tmp'
        try:
            with open(tmp, 'wb') as f:
                f.write(data)
                f.flush()
            last_err = None
            for intento in range(6):
                try:
                    os.replace(tmp, path)
                    return
                except PermissionError as e:
                    last_err = e
                    time.sleep(0.05 * (intento + 1))
            raise last_err
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            raise

# ── SERVIDOR LOCAL ───────────────────────────────────────────────────────────
# La app se sirve por http://127.0.0.1 en vez de file:///. Con file:// el WebView no
# manda Referer y YouTube rechaza el embed con "Error 153".
_SERVER_PORT = None
mimetypes.add_type('video/mp4', '.mp4')
mimetypes.add_type('video/webm', '.webm')
mimetypes.add_type('image/webp', '.webp')

def local_url(path):
    """URL http para un archivo local (fondos / Wallpaper Engine)."""
    return '/local?p=' + urllib.parse.quote(path.replace('\\', '/'), safe="!'()*")  # = encodeURIComponent

def _dentro_de(path, raiz):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(raiz)]) == os.path.realpath(raiz)
    except ValueError:
        return False

class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == '/local':
            ruta = urllib.parse.parse_qs(u.query).get('p', [''])[0]
            if not any(_dentro_de(ruta, r) for r in (backgrounds_dir(), WE_DIR)):
                return self.send_error(403)
        else:
            raiz = resource_path('assets')
            rel = urllib.parse.unquote(u.path).lstrip('/') or 'index.html'
            ruta = os.path.join(raiz, rel)
            if not _dentro_de(ruta, raiz):
                return self.send_error(403)
            if not os.path.isfile(ruta) and '/' not in rel:
                # Archivos sueltos (ej. Logoo.gif): también se buscan junto al .exe o en datos de usuario
                for extra in (app_dir(), user_data_dir()):
                    alt = os.path.join(extra, rel)
                    if os.path.isfile(alt):
                        ruta = alt
                        break
        if not os.path.isfile(ruta):
            return self.send_error(404)
        self._enviar(ruta)

    def _enviar(self, ruta):
        size = os.path.getsize(ruta)
        ctype = mimetypes.guess_type(ruta)[0] or 'application/octet-stream'
        start, end = 0, size - 1
        rng = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
        if rng and size:
            a, b = rng.groups()
            if a:
                start = int(a); end = int(b) if b else end
            elif b:
                start = max(0, size - int(b))
            end = min(end, size - 1)
            if start > end:
                self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.end_headers(); return
            self.send_response(206)
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        else:
            self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(end - start + 1 if size else 0))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        try:
            with open(ruta, 'rb') as f:
                f.seek(start)
                falta = end - start + 1 if size else 0
                while falta > 0:
                    chunk = f.read(min(256 * 1024, falta))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    falta -= len(chunk)
        except (ConnectionError, OSError):
            pass  # el WebView cortó la descarga (normal en videos)

def iniciar_servidor():
    global _SERVER_PORT
    srv = None
    ThreadingHTTPServer.allow_reuse_address = False  # en Windows permitiría 2 procesos en el mismo puerto
    for puerto in (47821, 47822, 47823, 0):  # puerto fijo = mismo origen siempre
        try:
            srv = ThreadingHTTPServer(('127.0.0.1', puerto), _Handler)
            break
        except OSError:
            continue
    srv.daemon_threads = True
    _SERVER_PORT = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{_SERVER_PORT}/index.html'

def backgrounds_dir():
    path = os.path.join(user_data_dir(), 'backgrounds')
    os.makedirs(path, exist_ok=True)
    return path

# ── ENCRIPTACIÓN ─────────────────────────────────────────────────────────────

def _get_or_create_key():
    """Obtiene la clave de encriptación del Credential Manager de Windows.
    Si no existe, genera una nueva y la guarda."""
    if not CRYPTO_AVAILABLE or not KEYRING_AVAILABLE:
        return None
    try:
        key = keyring.get_password(KEYRING_SERVICE, KEYRING_USER)
        if not key:
            for legacy_svc in LEGACY_NAMES:
                legacy_key = keyring.get_password(legacy_svc, KEYRING_USER)
                if legacy_key:
                    key = legacy_key
                    keyring.set_password(KEYRING_SERVICE, KEYRING_USER, key)
                    logging.info('Clave de contraseñas migrada desde %s a %s', legacy_svc, KEYRING_SERVICE)
                    break
        if not key:
            key = Fernet.generate_key().decode()
            keyring.set_password(KEYRING_SERVICE, KEYRING_USER, key)
        return key.encode()
    except Exception as e:
        print('Error obteniendo clave:', e)
        return None

def _encrypt(data: list) -> bytes:
    """Encripta una lista de contraseñas."""
    key = _get_or_create_key()
    if not key:
        return json.dumps(data).encode()
    f = Fernet(key)
    return f.encrypt(json.dumps(data, ensure_ascii=False).encode('utf-8'))

def _decrypt(raw: bytes) -> list:
    """Desencripta el archivo de contraseñas."""
    key = _get_or_create_key()
    if not key:
        return json.loads(raw)
    try:
        f = Fernet(key)
        return json.loads(f.decrypt(raw).decode('utf-8'))
    except Exception:
        # Intentar leer como JSON plano (migración desde versión sin encriptación)
        try:
            return json.loads(raw)
        except Exception:
            # No se pudo leer: respaldar antes de que un guardado lo pise con []
            try:
                shutil.copy2(passwords_path(), passwords_path() + '.bak')
                logging.error('passwords.enc ilegible; respaldo en passwords.enc.bak')
            except Exception:
                pass
            return []

# ── ASYNC HELPER ─────────────────────────────────────────────────────────────

def _run_async(coro, timeout=30):
    result = [None]
    exc    = [None]

    def _run():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result[0] = loop.run_until_complete(coro)
        except Exception as e:
            exc[0] = e
        finally:
            loop.close()

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=timeout)
    if exc[0]:
        raise exc[0]
    return result[0]

# ── FINANZAS (una sola hoja de Google, vía Apps Script) ──────────────────────
import datetime as _dt

_FIN_LOCK = threading.Lock()
_FIN_COLS = ['id', 'fecha', 'tipo', 'descripcion', 'categoria', 'cuenta',
             'medio', 'monto', 'moneda', 'estado', 'notas', 'destino']
_FIN_TIPOS = ('Ingreso', 'Gasto', 'Transferencia')

def _fin_listas_vacias():
    return {'categorias': [], 'cuentas': [], 'medios': [], 'estados': []}

def _fin_cache_path():
    return os.path.join(user_data_dir(), 'finanzas_cache.json')

def _fin_cache_leer():
    """Última copia de la hoja guardada en este equipo (para abrir al instante)."""
    try:
        with open(_fin_cache_path(), 'r', encoding='utf-8') as f:
            c = json.load(f)
        return (
            c.get('movimientos', []),
            c.get('listas', _fin_listas_vacias()),
            c.get('cuotas', None),
            c.get('suscripciones', None),
            c.get('plan', None),
        )
    except Exception:
        return [], _fin_listas_vacias(), None, None, None

def _fin_cache_guardar(movs, listas, cuotas=None, suscripciones=None, plan=None):
    try:
        payload = {'movimientos': movs, 'listas': listas}
        if cuotas is not None:
            payload['cuotas'] = cuotas
        if suscripciones is not None:
            payload['suscripciones'] = suscripciones
        if plan is not None:
            payload['plan'] = plan
        tmp = _fin_cache_path() + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False)
        os.replace(tmp, _fin_cache_path())
    except Exception as e:
        print('No se pudo guardar el caché de finanzas:', e)

def _fin_normalizar(mov):
    m = {k: mov.get(k, '') for k in _FIN_COLS}
    for k in _FIN_COLS:
        if k not in ('id', 'monto') and m[k] is None:
            m[k] = ''
        elif isinstance(m[k], str):
            m[k] = m[k].strip()
    if m['tipo'] not in _FIN_TIPOS:
        raise ValueError('Tipo inválido')
    try:
        m['monto'] = round(float(m['monto']), 2)
    except (TypeError, ValueError):
        raise ValueError('Monto inválido')
    if m['monto'] <= 0:
        raise ValueError('El monto debe ser mayor a 0')
    try:
        _dt.datetime.strptime(m['fecha'], '%Y-%m-%d')
    except ValueError:
        raise ValueError('Fecha inválida')
    if m['tipo'] != 'Transferencia':
        m['destino'] = ''
    m['moneda'] = m['moneda'] or 'ARS'
    m['estado'] = m['estado'] or 'Confirmado'
    return m

def _fin_sync_path():
    return os.path.join(user_data_dir(), 'finanzas_sync.json')

def _fin_sync_cfg():
    try:
        with open(_fin_sync_path(), 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def _fin_sync_guardar(cfg):
    _atomic_write(_fin_sync_path(), json.dumps(cfg, ensure_ascii=False, indent=2).encode('utf-8'))

def _fin_http(cfg, accion, **extra):
    import urllib.parse
    q = urllib.parse.urlencode(dict(accion=accion, token=cfg['token'], **extra))
    sep = '&' if '?' in cfg['url'] else '?'
    with urllib.request.urlopen(cfg['url'] + sep + q, timeout=25) as r:
        try:
            data = json.loads(r.read().decode('utf-8'))
        except ValueError:
            raise ValueError('La URL no responde como se esperaba. Revisá que sea la URL de la implementación (termina en /exec).')
    if not data.get('ok'):
        raise ValueError(data.get('error', 'Error de sincronización'))
    return data

def _fin_post(cuerpo, timeout=90):
    """POST al script (preguntas y comprobantes). Gemini puede tardar: timeout largo."""
    cfg = _fin_sync_cfg()
    if not (cfg.get('url') and cfg.get('token')):
        raise ValueError('no_configurado')
    data = json.dumps(dict(cuerpo, token=cfg['token']), ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(cfg['url'], data=data, method='POST',
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # Apps Script responde 302; urllib lo sigue con GET
        try:
            resp = json.loads(r.read().decode('utf-8'))
        except ValueError:
            raise ValueError('El script no respondió como se esperaba. ¿Creaste una versión nueva de la implementación?')
    if not resp.get('ok'):
        raise ValueError(resp.get('error', 'Error del script'))
    return resp

def _fin_parse_resp(resp):
    movs = []
    for r in resp.get('data', []):
        m = {k: ('' if r.get(k) is None else r.get(k)) for k in _FIN_COLS}
        try:
            m['id'] = int(m['id'])
        except (TypeError, ValueError):
            continue
        try:
            m['monto'] = float(m['monto'] or 0)
        except (TypeError, ValueError):
            m['monto'] = 0.0
        m['fecha'] = str(m['fecha'])[:10]
        movs.append(m)
    listas = dict(_fin_listas_vacias(), **(resp.get('listas') or {}))
    has_extras = ('cuotas' in resp) or ('suscripciones' in resp) or ('plan' in resp)
    cuotas = resp.get('cuotas') if 'cuotas' in resp else None
    subs = resp.get('suscripciones') if 'suscripciones' in resp else None
    plan = resp.get('plan') if 'plan' in resp else None
    _fin_cache_guardar(movs, listas, cuotas, subs, plan)
    return movs, listas, cuotas, subs, plan, has_extras

def _fin_remoto(accion, **extra):
    """Llama al script (GET), actualiza caché local y devuelve (movs, listas, cuotas, subs, plan, has_extras)."""
    cfg = _fin_sync_cfg()
    if not (cfg.get('url') and cfg.get('token')):
        raise ValueError('no_configurado')
    resp = _fin_http(cfg, accion, **extra)
    return _fin_parse_resp(resp), resp

def _fin_remoto_post(cuerpo):
    """Llama al script vía POST (para cuotas, suscripciones, plan y migración sin límite de URL)."""
    resp = _fin_post(cuerpo, timeout=35)
    return _fin_parse_resp(resp), resp

def _fin_resultado(movs, listas, cuotas=None, suscripciones=None, plan=None, has_extras=False, extra=None):
    out = {'ok': True, 'movimientos': movs, 'listas': dict(listas, tipos=list(_FIN_TIPOS))}
    if has_extras or cuotas is not None:
        out['cuotas'] = cuotas if isinstance(cuotas, list) else []
    if has_extras or suscripciones is not None:
        out['suscripciones'] = suscripciones if isinstance(suscripciones, list) else []
    if has_extras:
        out['plan'] = plan
        out['soporta_extras'] = True
    elif plan is not None:
        out['plan'] = plan
    if isinstance(extra, dict):
        out.update(extra)
    return out

def _fin_error(e):
    import socket
    import urllib.error
    if isinstance(e, ValueError) and str(e) == 'no_configurado':
        return {'ok': False, 'error': 'Falta configurar la conexión con Google (botón ⚙).'}
    if isinstance(e, urllib.error.HTTPError):
        return {'ok': False, 'error': f'Apps Script devolvió HTTP {e.code}. Revisá que la implementación tenga acceso «Cualquier persona» y Nueva versión.'}
    if isinstance(e, (TimeoutError, socket.timeout)) or 'timed out' in str(e).lower():
        return {'ok': False, 'error': 'Apps Script tardó demasiado en responder (timeout). Verificá haber publicado «Nueva versión» en Implementar -> Administrar implementaciones.'}
    if isinstance(e, (urllib.error.URLError, OSError)) and not isinstance(e, PermissionError):
        return {'ok': False, 'error': f'No se pudo conectar con Google ({getattr(e, "reason", e)}).'}
    return {'ok': False, 'error': str(e)}

# ── CURSOS: IMPORTACIÓN DE PLAYLISTS DE YOUTUBE ──────────────────────────────

def _yt_extraer_list_id(texto):
    s = str(texto or '').strip()
    if not s:
        return None
    if re.match(r'^[A-Za-z0-9_-]{13,64}$', s) and not s.lower().startswith('http'):
        return s
    if not re.match(r'^https?://', s, re.I):
        s = 'https://' + s
    try:
        u = urllib.parse.urlparse(s)
        lid = (urllib.parse.parse_qs(u.query).get('list') or [None])[0]
        if lid and re.match(r'^[A-Za-z0-9_-]{10,64}$', lid):
            return lid
    except Exception:
        return None
    return None

def _yt_texto(obj):
    if not isinstance(obj, dict):
        return ''
    if 'simpleText' in obj:
        return str(obj['simpleText']).strip()
    if isinstance(obj.get('runs'), list):
        return ''.join(str(r.get('text', '')) for r in obj['runs'] if isinstance(r, dict)).strip()
    if isinstance(obj.get('content'), str):
        return obj['content'].strip()
    return ''

def _yt_recolectar_playlist(nodo, videos, vistos, estado):
    if isinstance(nodo, dict):
        pvr = nodo.get('playlistVideoRenderer')
        if isinstance(pvr, dict):
            vid = str(pvr.get('videoId') or '').strip()
            if re.match(r'^[\w-]{11}$', vid):
                if pvr.get('isPlayable') is False:
                    estado['omitidos'] += 1
                elif vid not in vistos:
                    vistos.add(vid)
                    videos.append({
                        'yt': vid,
                        'titulo': _yt_texto(pvr.get('title')),
                        'canal': _yt_texto(pvr.get('shortBylineText')),
                    })
            return
        cir = nodo.get('continuationItemRenderer')
        if isinstance(cir, dict):
            ep = cir.get('continuationEndpoint') or {}
            tok = ((ep.get('continuationCommand') or {}).get('token')
                   or (((ep.get('commandExecutorCommand') or {}).get('commands') or [{}])[-1]
                       .get('continuationCommand') or {}).get('token'))
            if tok:
                estado['token'] = tok
            return
        for v in nodo.values():
            _yt_recolectar_playlist(v, videos, vistos, estado)
    elif isinstance(nodo, list):
        for item in nodo:
            _yt_recolectar_playlist(item, videos, vistos, estado)

# ── CURSOS: ANOTADOR DESACOPLABLE (VENTANA NATIVA + GEOMETRÍA) ───────────────

def _anotador_geom_path():
    return os.path.join(user_data_dir(), 'anotador_geom.json')

def _anotador_geom_leer():
    try:
        with open(_anotador_geom_path(), 'r', encoding='utf-8') as f:
            g = json.load(f)
        if isinstance(g, dict):
            return g
    except Exception:
        pass
    return {}

def _anotador_geom_guardar(geom):
    try:
        _atomic_write(_anotador_geom_path(), json.dumps(geom, ensure_ascii=False, indent=2).encode('utf-8'))
    except Exception as e:
        print('No se pudo guardar geometría del anotador:', e)

def _eval_async(win, js_code):
    """Ejecuta JS en otra ventana en un hilo daemon para evitar bloqueos cruzados."""
    if not win:
        return
    def _run():
        try:
            win.evaluate_js(js_code)
        except Exception:
            pass
    threading.Thread(target=_run, daemon=True).start()

def _enfocar_ventana_titulo(titulo):
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, titulo)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            user32.BringWindowToTop(hwnd)
    except Exception:
        pass

# ── API ───────────────────────────────────────────────────────────────────────

class Api:
    def __init__(self):
        self._window = None
        self._anotador_win = None
        self._anotador_lock = threading.Lock()
        self._anotador_estado = None
        self._anotador_geom_timer = None
        self._sync = supabase_sync.SupabaseSync(
            data_dir_fn=user_data_dir,
            data_path_fn=data_path,
            atomic_write_fn=_atomic_write,
            keyring_service=KEYRING_SERVICE,
            on_bg_result=self._on_sync_bg_result,
        )

    def log_js(self, msg):
        logging.info('JS: %s', msg)

    def guardar(self, datos):
        try:
            _atomic_write(data_path(), json.dumps(datos, ensure_ascii=False, indent=2).encode('utf-8'))
            self._sync.schedule_sync(delay=3.0)
            return True
        except Exception as e:
            print('Error al guardar:', e)
            return False

    def cargar(self):
        try:
            path = data_path()
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print('Error al cargar:', e)
        return None

    # ── SINCRONIZACIÓN (SUPABASE) ────────────────────────────────────────────

    def _on_sync_bg_result(self, res):
        if not self._window:
            return
        try:
            payload = json.dumps(res, ensure_ascii=False)
            _eval_async(self._window, f'window.__onSyncResult && window.__onSyncResult({payload})')
        except Exception:
            pass

    def sync_estado(self):
        return self._sync.get_status()

    def sync_login(self, url, anon_key, email, password):
        return self._sync.login(url, anon_key, email, password)

    def sync_ahora(self):
        return self._sync.sync_now()

    def sync_logout(self):
        return self._sync.logout()

    # ── WINDOWS HELLO ────────────────────────────────────────────────────────

    def windows_hello_disponible(self):
        if not WINDOWS_HELLO_AVAILABLE:
            return False
        try:
            availability = _run_async(
                UserConsentVerifier.check_availability_async(), timeout=8
            )
            return availability == UserConsentVerifierAvailability.AVAILABLE
        except Exception as e:
            print('windows_hello_disponible error:', e)
            return False

    def verificar_identidad(self):
        if not WINDOWS_HELLO_AVAILABLE:
            return {'ok': False, 'error': 'Windows Hello no disponible'}
        try:
            import ctypes
            import time
            resultado = [None]
            evento = threading.Event()

            async def _verificar():
                resultado[0] = await UserConsentVerifier.request_verification_async(
                    'Verificá tu identidad para acceder a las contraseñas'
                )
                evento.set()

            def _run():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(_verificar())
                loop.close()

            t = threading.Thread(target=_run, daemon=True)
            t.start()

            time.sleep(0.3)
            user32 = ctypes.windll.user32

            def bring_hello_to_front():
                for title in ['Seguridad de Windows', 'Windows Security', 'Credenciales de Windows']:
                    hwnd = user32.FindWindowW(None, title)
                    if hwnd:
                        user32.SetForegroundWindow(hwnd)
                        user32.BringWindowToTop(hwnd)
                        user32.ShowWindow(hwnd, 9)
                        break

            for _ in range(8):
                bring_hello_to_front()
                time.sleep(0.2)

            evento.wait(timeout=35)
            result = resultado[0]

            if result == UserConsentVerificationResult.VERIFIED:
                return {'ok': True, 'error': None}
            elif result == UserConsentVerificationResult.CANCELED:
                return {'ok': False, 'error': 'Verificación cancelada'}
            else:
                return {'ok': False, 'error': 'Verificación fallida, intentá de nuevo'}
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    # ── CONTRASEÑAS ENCRIPTADAS ───────────────────────────────────────────────

    def guardar_passwords(self, passwords):
        try:
            _atomic_write(passwords_path(), _encrypt(passwords))
            return True
        except Exception as e:
            print('Error al guardar contraseñas:', e)
            return False

    def cargar_passwords(self):
        try:
            path = passwords_path()

            # Migración: si existe passwords.json plano, migrarlo a .enc
            old_path = os.path.join(user_data_dir(), 'passwords.json')
            if not os.path.exists(old_path):
                old_path = os.path.join(app_dir(), 'passwords.json')
            if os.path.exists(old_path) and not os.path.exists(path):
                with open(old_path, 'r', encoding='utf-8') as f:
                    old_data = json.load(f)
                self.guardar_passwords(old_data)
                os.rename(old_path, old_path + '.migrated')
                return old_data

            if os.path.exists(path):
                with open(path, 'rb') as f:
                    return _decrypt(f.read())
        except Exception as e:
            print('Error al cargar contraseñas:', e)
        return []

    def crypto_disponible(self):
        """Informa al frontend si la encriptación está activa."""
        return CRYPTO_AVAILABLE and KEYRING_AVAILABLE

    # ── FONDOS ───────────────────────────────────────────────────────────────

    def listar_fondos(self):
        try:
            bg_dir = backgrounds_dir()
            extensiones = ('.jpg', '.jpeg', '.png', '.gif', '.mp4', '.webm', '.webp')
            archivos = []
            for f in sorted(os.listdir(bg_dir)):
                if f.lower().endswith(extensiones):
                    archivos.append({
                        'nombre': f,
                        'ruta': local_url(os.path.join(bg_dir, f)),
                        'tipo': 'video' if f.lower().endswith(('.mp4', '.webm')) else 'imagen'
                    })
            return archivos
        except Exception as e:
            print('Error al listar fondos:', e)
            return []

    def subir_fondo(self):
        try:
            resultado = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=('Imágenes y videos (*.jpg;*.jpeg;*.png;*.gif;*.mp4;*.webm;*.webp)',)
            )
            if not resultado:
                return None
            origen = resultado[0]
            nombre = os.path.basename(origen)
            destino = os.path.join(backgrounds_dir(), nombre)
            shutil.copy2(origen, destino)
            return {
                'nombre': nombre,
                'ruta': local_url(destino),
                'tipo': 'video' if nombre.lower().endswith(('.mp4', '.webm')) else 'imagen'
            }
        except Exception as e:
            print('Error al subir fondo:', e)
            return None

    def eliminar_fondo(self, nombre):
        try:
            ruta = os.path.join(backgrounds_dir(), os.path.basename(str(nombre)))  # evita ../
            if os.path.isfile(ruta):
                os.remove(ruta)
                return True
        except Exception as e:
            print('Error al eliminar fondo:', e)
        return False

    def listar_wallpaper_engine(self):
        try:
            we_path = WE_DIR
            if not os.path.exists(we_path):
                return []
            extensiones_video = ('.mp4', '.webm')
            extensiones_preview = ('.gif', '.jpg', '.jpeg', '.png')
            wallpapers = []
            for carpeta in os.listdir(we_path):
                carpeta_path = os.path.join(we_path, carpeta)
                if not os.path.isdir(carpeta_path):
                    continue
                video = None
                preview = None
                nombre = carpeta
                for archivo in os.listdir(carpeta_path):
                    archivo_lower = archivo.lower()
                    ruta_archivo = os.path.join(carpeta_path, archivo)
                    if archivo_lower.endswith(extensiones_video) and not video:
                        video = local_url(ruta_archivo)
                    if archivo_lower.startswith('preview') and archivo_lower.endswith(extensiones_preview) and not preview:
                        preview = local_url(ruta_archivo)
                project_json = os.path.join(carpeta_path, 'project.json')
                if os.path.exists(project_json):
                    try:
                        with open(project_json, 'r', encoding='utf-8') as f:
                            project = json.load(f)
                            nombre = project.get('title', carpeta)
                    except Exception:
                        pass
                if video:
                    wallpapers.append({
                        'id': carpeta,
                        'nombre': nombre,
                        'video': video,
                        'preview': preview,
                        'tipo': 'video'
                    })
            return sorted(wallpapers, key=lambda x: x['nombre'].lower())
        except Exception as e:
            print('Error al listar Wallpaper Engine:', e)
            return []

    # ── CURSOS (PLAYLISTS DE YOUTUBE) ────────────────────────────────────────

    def cursos_leer_playlist(self, url_o_id):
        """Extrae título y videos de una playlist pública o no listada de YouTube (sin API key)."""
        try:
            list_id = _yt_extraer_list_id(url_o_id)
            if not list_id:
                return {'ok': False, 'error': 'No se detectó un link de playlist válido.'}
            if list_id in ('WL', 'LL'):
                return {'ok': False, 'error': 'Las listas «Ver más tarde» o «Me gusta» son privadas en YouTube.'}

            headers = {
                'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                               'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'),
                'Accept-Language': 'es-AR,es;q=0.9,en;q=0.8',
                'Cookie': 'SOCS=CAI',
            }
            url = f'https://www.youtube.com/playlist?list={urllib.parse.quote(list_id)}&hl=es'
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as r:
                html_txt = r.read().decode('utf-8', errors='replace')

            m = re.search(r'(?:var\s+ytInitialData|window\[["\']ytInitialData["\']\])\s*=\s*\{', html_txt)
            if not m:
                return {'ok': False, 'error': 'No se pudo interpretar la página de YouTube.'}
            brace_idx = html_txt.rfind('{', m.start(), m.end())
            data, _ = json.JSONDecoder().raw_decode(html_txt, brace_idx)

            titulo = (
                ((data.get('metadata') or {}).get('playlistMetadataRenderer') or {}).get('title')
                or _yt_texto(((data.get('header') or {}).get('playlistHeaderRenderer') or {}).get('title'))
                or ((data.get('header') or {}).get('pageHeaderRenderer') or {}).get('pageTitle')
                or ((data.get('microformat') or {}).get('microformatDataRenderer') or {}).get('title')
                or ''
            ).strip()

            videos, vistos, estado = [], set(), {'token': None, 'omitidos': 0}
            _yt_recolectar_playlist(data, videos, vistos, estado)

            # Si la playlist tiene más de 100 videos, trae las páginas siguientes (hasta ~500)
            api_key_m = re.search(r'"INNERTUBE_API_KEY"\s*:\s*"([^"]+)"', html_txt)
            ver_m = re.search(r'"INNERTUBE_CLIENT_VERSION"\s*:\s*"([^"]+)"', html_txt)
            client_ver = ver_m.group(1) if ver_m else '2.20250101.00.00'
            browse_url = 'https://www.youtube.com/youtubei/v1/browse'
            if api_key_m:
                browse_url += '?key=' + urllib.parse.quote(api_key_m.group(1))

            for _ in range(4):
                tok = estado.get('token')
                if not tok:
                    break
                estado['token'] = None
                try:
                    payload = json.dumps({
                        'context': {'client': {'clientName': 'WEB', 'clientVersion': client_ver, 'hl': 'es'}},
                        'continuation': tok,
                    }).encode('utf-8')
                    creq = urllib.request.Request(browse_url, data=payload, method='POST', headers={
                        'Content-Type': 'application/json',
                        'User-Agent': headers['User-Agent'],
                        'Cookie': headers['Cookie'],
                    })
                    with urllib.request.urlopen(creq, timeout=15) as cr:
                        cdata = json.loads(cr.read().decode('utf-8', errors='replace'))
                    _yt_recolectar_playlist(cdata, videos, vistos, estado)
                except Exception:
                    break

            if not videos:
                return {
                    'ok': False,
                    'error': 'No se encontraron videos públicos en esa playlist. Verificá que sea pública o no listada.'
                }

            canal = next((v['canal'] for v in videos if v.get('canal')), '')
            return {
                'ok': True,
                'listId': list_id,
                'titulo': titulo or 'Playlist de YouTube',
                'canal': canal,
                'videos': videos,
                'omitidos': estado['omitidos'],
            }
        except Exception as e:
            print('Error al leer playlist:', e)
            return {'ok': False, 'error': 'No se pudo conectar con YouTube. Revisá el link o tu conexión.'}

    # ── CURSOS: ANOTADOR DESACOPLADO & EXPORTACIÓN .MD ───────────────────────

    def _guardar_geom_anotador(self, win, pinned=None):
        if not win:
            return
        try:
            g = _anotador_geom_leer()
            x = getattr(win, 'x', None)
            y = getattr(win, 'y', None)
            w = getattr(win, 'width', None)
            h = getattr(win, 'height', None)
            if isinstance(w, (int, float)) and w >= 320:
                g['width'] = int(w)
            if isinstance(h, (int, float)) and h >= 320:
                g['height'] = int(h)
            if isinstance(x, (int, float)) and -10000 < x < 10000:
                g['x'] = int(x)
            if isinstance(y, (int, float)) and -10000 < y < 10000:
                g['y'] = int(y)
            if pinned is not None:
                g['pinned'] = bool(pinned)
            _anotador_geom_guardar(g)
        except Exception:
            pass

    def _programar_geom_anotador(self, win):
        if self._anotador_geom_timer:
            try:
                self._anotador_geom_timer.cancel()
            except Exception:
                pass
        t = threading.Timer(0.6, lambda: self._guardar_geom_anotador(win))
        t.daemon = True
        self._anotador_geom_timer = t
        t.start()

    def _cerrar_anotador_al_salir(self):
        win = self._anotador_win
        if win:
            self._guardar_geom_anotador(win)
            try:
                win.destroy()
            except Exception:
                pass
            self._anotador_win = None

    def anotador_abrir(self, estado_inicial=None):
        """Abre (o enfoca) la ventana independiente del Anotador de Cursos."""
        with self._anotador_lock:
            if estado_inicial is not None:
                self._anotador_estado = estado_inicial
            g = _anotador_geom_leer()
            pinned = bool(g.get('pinned', False))

            if self._anotador_win is not None:
                try:
                    self._anotador_win.show()
                except Exception:
                    pass
                try:
                    _enfocar_ventana_titulo(getattr(self._anotador_win, 'title', '') or f'Anotador — {APP_NAME}')
                except Exception:
                    pass
                if estado_inicial is not None:
                    msg = json.dumps({'type': 'host:state', 'payload': estado_inicial}, ensure_ascii=False)
                    _eval_async(self._anotador_win, f'window.__anotadorDesdeMain && window.__anotadorDesdeMain({msg})')
                return {'ok': True, 'yaAbierto': True, 'pinned': pinned}

            if not _SERVER_PORT:
                return {'ok': False, 'error': 'Servidor local no disponible.'}

            anotador_url = f'http://127.0.0.1:{_SERVER_PORT}/anotador.html'
            width = max(380, int(g.get('width') or 520))
            height = max(420, int(g.get('height') or 660))
            kwargs = dict(
                title=f'Anotador — {APP_NAME}',
                url=anotador_url,
                width=width,
                height=height,
                min_size=(380, 400),
                resizable=True,
                js_api=self,
                on_top=pinned,
            )
            if isinstance(g.get('x'), int) and isinstance(g.get('y'), int):
                kwargs['x'] = g['x']
                kwargs['y'] = g['y']

            try:
                win = webview.create_window(**kwargs)
            except Exception:
                kwargs.pop('x', None)
                kwargs.pop('y', None)
                win = webview.create_window(**kwargs)

            self._anotador_win = win

            def _on_geom(*_args):
                self._programar_geom_anotador(win)

            def _on_closing(*_args):
                self._guardar_geom_anotador(win)

            def _on_closed(*_args):
                with self._anotador_lock:
                    if self._anotador_win is win:
                        self._anotador_win = None
                _eval_async(self._window, 'window.__anotadorCerrado && window.__anotadorCerrado()')

            try:
                win.events.moved += _on_geom
                win.events.resized += _on_geom
                win.events.closing += _on_closing
                win.events.closed += _on_closed
            except Exception as e:
                print('Eventos anotador:', e)

            return {'ok': True, 'yaAbierto': False, 'pinned': pinned}

    def anotador_cerrar(self):
        """Cierra la ventana desacoplada para reacoplar el anotador en el Modo Aula."""
        win = self._anotador_win
        if not win:
            return {'ok': True}
        self._guardar_geom_anotador(win)
        try:
            win.destroy()
        except Exception as e:
            print('Error cerrando anotador:', e)
        return {'ok': True}

    def anotador_set_pin(self, pinned):
        """Activa o desactiva Siempre visible (on_top) en la ventana del anotador."""
        flag = bool(pinned)
        win = self._anotador_win
        if win:
            try:
                win.on_top = flag
            except Exception as e:
                print('Error cambiando on_top:', e)
        g = _anotador_geom_leer()
        g['pinned'] = flag
        _anotador_geom_guardar(g)
        return {'ok': True, 'pinned': flag}

    def anotador_estado_inicial(self):
        """Devuelve el último estado conocido y si está fijado al abrir anotador.html."""
        g = _anotador_geom_leer()
        return {'estado': self._anotador_estado, 'pinned': bool(g.get('pinned', False))}

    def anotador_a_main(self, msg_json):
        """Reenvía un mensaje JSON desde el anotador desacoplado hacia la ventana principal."""
        if not self._window:
            return False
        try:
            payload = json.dumps(json.loads(msg_json), ensure_ascii=False)
        except Exception:
            return False
        _eval_async(self._window, f'window.__anotadorDesdeVentana && window.__anotadorDesdeVentana({payload})')
        return True

    def main_a_anotador(self, msg_json):
        """Reenvía un mensaje JSON desde la ventana principal hacia el anotador desacoplado."""
        try:
            parsed = json.loads(msg_json)
            if isinstance(parsed, dict) and parsed.get('type') == 'host:state':
                self._anotador_estado = parsed.get('payload')
            payload = json.dumps(parsed, ensure_ascii=False)
        except Exception:
            return False
        win = self._anotador_win
        if not win:
            return False
        _eval_async(win, f'window.__anotadorDesdeMain && window.__anotadorDesdeMain({payload})')
        return True

    def cursos_exportar_apuntes(self, nombre_sugerido, contenido_md):
        """Abre un diálogo Guardar como y exporta los apuntes del curso en formato Markdown (.md)."""
        try:
            base = re.sub(r'[<>:"/\\|?*]+', '_', str(nombre_sugerido or 'apuntes_curso')).strip(' .') or 'apuntes_curso'
            if not base.lower().endswith('.md'):
                base += '.md'
            win = self._anotador_win or self._window
            destino = win.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=base,
                file_types=('Markdown (*.md)', 'Texto (*.txt)')
            )
            if not destino:
                return {'ok': False, 'cancelado': True}
            ruta = destino[0] if isinstance(destino, (list, tuple)) else destino
            _atomic_write(ruta, str(contenido_md or '').encode('utf-8'))
            return {'ok': True, 'ruta': ruta}
        except Exception as e:
            print('Error al exportar apuntes:', e)
            return {'ok': False, 'error': str(e)}

    def abrir_urls(self, urls):
        """Abre una o varias URLs http(s) en el navegador predeterminado (evita bloqueo de popups)."""
        try:
            if isinstance(urls, str):
                urls = [urls]
            abiertas = 0
            for u in (urls or [])[:25]:
                s = str(u or '').strip()
                if re.match(r'^https?://', s, re.I):
                    webbrowser.open(s)
                    abiertas += 1
            return {'ok': True, 'abiertas': abiertas}
        except Exception as e:
            print('Error al abrir URLs:', e)
            return {'ok': False, 'error': str(e)}

    # ── FINANZAS ─────────────────────────────────────────────────────────────

    def finanzas_cargar(self):
        """Abre al instante con la última copia de este equipo; finanzas_sincronizar trae lo nuevo."""
        movs, listas, cuotas, subs, plan = _fin_cache_leer()
        return _fin_resultado(movs, listas, cuotas, subs, plan, has_extras=False, extra={'desde_cache': True})

    def finanzas_guardar(self, mov):
        """Crea el movimiento (sin id) o actualiza el existente (con id), directo en la hoja de Google."""
        with _FIN_LOCK:
            try:
                nuevo = _fin_normalizar(mov)
                if nuevo['id'] in ('', None):
                    nuevo['id'] = None
                parsed, _ = _fin_remoto('guardar', mov=json.dumps(nuevo, ensure_ascii=False))
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al guardar movimiento:', e)
                return _fin_error(e)

    def finanzas_eliminar(self, mov_id):
        with _FIN_LOCK:
            try:
                parsed, _ = _fin_remoto('eliminar', id=int(mov_id))
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al eliminar movimiento:', e)
                return _fin_error(e)

    def finanzas_cuota_guardar(self, cuota):
        with _FIN_LOCK:
            try:
                parsed, _ = _fin_remoto_post({'accion': 'guardar_cuota', 'cuota': cuota})
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al guardar cuota:', e)
                return _fin_error(e)

    def finanzas_cuota_eliminar(self, cuota_id):
        with _FIN_LOCK:
            try:
                parsed, _ = _fin_remoto_post({'accion': 'eliminar_cuota', 'id': str(cuota_id or '')})
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al eliminar cuota:', e)
                return _fin_error(e)

    def finanzas_sub_guardar(self, sub):
        with _FIN_LOCK:
            try:
                parsed, _ = _fin_remoto_post({'accion': 'guardar_sub', 'sub': sub})
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al guardar suscripción:', e)
                return _fin_error(e)

    def finanzas_sub_eliminar(self, sub_id):
        with _FIN_LOCK:
            try:
                parsed, _ = _fin_remoto_post({'accion': 'eliminar_sub', 'id': str(sub_id or '')})
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al eliminar suscripción:', e)
                return _fin_error(e)

    def finanzas_plan_guardar(self, plan):
        with _FIN_LOCK:
            try:
                parsed, _ = _fin_remoto_post({'accion': 'guardar_plan', 'plan': plan})
                return _fin_resultado(*parsed)
            except Exception as e:
                print('Error al guardar plan:', e)
                return _fin_error(e)

    def finanzas_migrar_extras(self, cuotas=None, suscripciones=None, plan=None):
        """Sube cuotas, suscripciones y plan locales al Google Sheet sin duplicar ni pisar datos existentes."""
        with _FIN_LOCK:
            try:
                parsed, raw = _fin_remoto_post({
                    'accion': 'migrar_extras',
                    'cuotas': cuotas if isinstance(cuotas, list) else [],
                    'suscripciones': suscripciones if isinstance(suscripciones, list) else [],
                    'plan': plan if isinstance(plan, dict) else None,
                })
                return _fin_resultado(*parsed, extra={'migrados': raw.get('migrados')})
            except Exception as e:
                print('Error al migrar cuotas/suscripciones:', e)
                return _fin_error(e)

    def agente_consultar(self, payload):
        """Consulta unificada al Agente Kury v2 Turbo (texto, audio WAV, imagen o PDF + contexto vivo + historial)."""
        try:
            p = payload if isinstance(payload, dict) else {}
            cuerpo = {
                'accion': 'agente',
                'origen': str(p.get('origen') or 'texto'),
                'texto': str(p.get('texto') or '')[:6000],
                'historial': p.get('historial') if isinstance(p.get('historial'), list) else [],
                'contexto': p.get('contexto') if isinstance(p.get('contexto'), dict) else {},
            }
            if p.get('data'):
                mime = str(p.get('mime') or '').lower()
                if mime == 'image/jpg':
                    mime = 'image/jpeg'
                datos_b64 = str(p.get('data') or '')
                if len(datos_b64) > 14 * 1024 * 1024:
                    return {'ok': False, 'error': 'El archivo es muy grande (máximo 10 MB).'}
                cuerpo['mime'] = mime
                cuerpo['data'] = datos_b64
            return _fin_post(cuerpo, timeout=60)
        except Exception as e:
            print('Error en agente_consultar:', e)
            return _fin_error(e)

    def finanzas_preguntar(self, texto):
        """Pregunta en lenguaje libre (compatible con llamadas previas)."""
        try:
            return _fin_post({'accion': 'preguntar', 'texto': str(texto or '')[:6000]}, timeout=90)
        except Exception as e:
            print('Error al preguntar:', e)
            return _fin_error(e)

    def finanzas_elegir_comprobante(self):
        """📎 del asistente: elegís una foto o PDF y se devuelve al HTML para adjuntarlo (todavía no se envía)."""
        try:
            sel = self._window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False,
                file_types=('Comprobantes (*.jpg;*.jpeg;*.png;*.webp;*.pdf)',))
            if not sel:
                return None
            ruta = sel[0] if isinstance(sel, (list, tuple)) else sel
            if os.path.getsize(ruta) > 10 * 1024 * 1024:
                return {'ok': False, 'error': 'El archivo es muy grande (máximo 10 MB).'}
            mime = mimetypes.guess_type(ruta)[0] or ''
            import base64
            with open(ruta, 'rb') as f:
                datos = base64.b64encode(f.read()).decode('ascii')
            return {'ok': True, 'mime': mime, 'data': datos, 'nombre': os.path.basename(ruta)}
        except Exception as e:
            print('Error al elegir el comprobante:', e)
            return {'ok': False, 'error': str(e)}

    def finanzas_comprobante_datos(self, mime, datos, texto=''):
        """Envía el comprobante adjunto (pegado o elegido con 📎) con el texto que escribiste, si hay."""
        try:
            mime = str(mime or '').lower()
            if mime == 'image/jpg':
                mime = 'image/jpeg'
            if not datos or len(datos) > 14 * 1024 * 1024:
                return {'ok': False, 'error': 'La imagen es muy grande (máximo 10 MB).'}
            return _fin_post({'accion': 'comprobante', 'mime': mime, 'data': datos,
                              'texto': str(texto or '')[:6000]}, timeout=120)
        except Exception as e:
            print('Error con la imagen pegada:', e)
            return _fin_error(e)

    def finanzas_abrir_hoja(self):
        try:
            cfg = _fin_sync_cfg()
            webbrowser.open(_fin_http(cfg, 'info')['url'])
            return True
        except Exception as e:
            print('Error al abrir la hoja:', e)
            return False

    # ── CONEXIÓN CON LA HOJA DE GOOGLE (Apps Script) ─────────────────────────

    def finanzas_sync_config(self, url=None, token=None):
        """Guarda la URL y la clave si se pasan. Devuelve si está configurado (nunca la clave)."""
        cfg = _fin_sync_cfg()
        if url is not None:
            cfg['url'] = url.strip()
            if token:
                cfg['token'] = token.strip()
            _fin_sync_guardar(cfg)
        return {'configurado': bool(cfg.get('url') and cfg.get('token')), 'url': cfg.get('url', '')}

    def finanzas_sincronizar(self):
        """Trae la hoja completa (Movimientos, Cuotas, Suscripciones y Plan)."""
        cfg = _fin_sync_cfg()
        if not (cfg.get('url') and cfg.get('token')):
            return {'ok': False, 'error': 'no_configurado'}
        with _FIN_LOCK:
            try:
                antes, _, _, _, _ = _fin_cache_leer()
                ids_antes = {m['id'] for m in antes}
                parsed, _ = _fin_remoto('listar')
                movs = parsed[0]
                res = _fin_resultado(*parsed, extra={
                    'importados': len([m for m in movs if m['id'] not in ids_antes]) if antes else 0,
                    'remoto': True,
                })
                return res
            except Exception as e:
                print('Error al sincronizar:', e)
                return _fin_error(e)

    def abrir_carpeta_fondos(self):
        """Abre la carpeta local de fondos en el explorador del sistema."""
        try:
            ruta = backgrounds_dir()
            if sys.platform == 'win32':
                os.startfile(ruta)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', ruta])
            else:
                subprocess.Popen(['xdg-open', ruta])
            return {'ok': True, 'ruta': ruta}
        except Exception as e:
            print('Error al abrir carpeta de fondos:', e)
            return {'ok': False, 'error': str(e)}

    def abrir_carpeta_datos(self):
        """Abre la carpeta persistente de datos del usuario (%APPDATA%\Kury)."""
        try:
            ruta = user_data_dir()
            if sys.platform == 'win32':
                os.startfile(ruta)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', ruta])
            else:
                subprocess.Popen(['xdg-open', ruta])
            return {'ok': True, 'ruta': ruta}
        except Exception as e:
            print('Error al abrir carpeta de datos:', e)
            return {'ok': False, 'error': str(e)}

    def info_datos(self):
        """Devuelve información del almacenamiento local y los backups automáticos."""
        try:
            bdir = backups_dir()
            bks = sorted([fn for fn in os.listdir(bdir) if fn.startswith('datos_') and fn.endswith('.json')])
            return {
                'app_name': APP_NAME,
                'version': APP_VERSION,
                'data_dir': user_data_dir(),
                'backups_count': len(bks),
                'ultimo_backup': bks[-1] if bks else '',
                'migro_desde': _MIGRADO_DESDE or '',
            }
        except Exception as e:
            return {'app_name': APP_NAME, 'version': APP_VERSION, 'data_dir': user_data_dir(), 'backups_count': 0, 'error': str(e)}

    def respaldar_datos(self):
        """Exporta una copia de datos.json mediante diálogo Guardar como."""
        try:
            import datetime as _d
            sug = f"{APP_NAME}_respaldo_{_d.date.today().isoformat()}.json"
            destino = self._window.create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=sug,
                file_types=('JSON (*.json)',)
            )
            if not destino:
                return {'ok': False, 'cancelado': True}
            ruta = destino[0] if isinstance(destino, (list, tuple)) else destino
            src = data_path()
            if os.path.isfile(src):
                with open(src, 'rb') as f:
                    raw = f.read()
            else:
                raw = b'{}'
            _atomic_write(ruta, raw)
            return {'ok': True, 'ruta': ruta}
        except Exception as e:
            print('Error al respaldar datos:', e)
            return {'ok': False, 'error': str(e)}

    # ── ACTUALIZACIONES (GitHub Releases via latest.json) ────────────────────

    def get_version(self):
        return APP_VERSION

    def _descargar_manifest(self, url):
        req = urllib.request.Request(
            url,
            headers={
                'User-Agent': f'{APP_NAME}/{APP_VERSION}',
                'Accept': 'application/json',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read().decode('utf-8')), None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, '404'
            return None, f'HTTP {e.code}'
        except Exception as e:
            return None, str(e)

    def check_update(self, canal='stable', manual=False):
        try:
            # En modo codigo fuente (py main.py) no mostrar aviso automatico al iniciar
            if not getattr(sys, 'frozen', False) and not manual:
                return {'hay_update': False, 'modo_fuente': True, 'version_actual': APP_VERSION}

            canal_norm = 'beta' if str(canal or '').lower() == 'beta' else 'stable'
            base = f'https://github.com/{UPDATE_REPO}/releases'
            urls = [f'{base}/latest/download/latest.json']
            if canal_norm == 'beta':
                urls.insert(0, f'{base}/download/beta/latest-beta.json')

            candidatos = []
            errores = []
            vio_404 = False
            for u in urls:
                data, err = self._descargar_manifest(u)
                if data and data.get('version'):
                    candidatos.append(data)
                elif err == '404':
                    vio_404 = True
                elif err:
                    errores.append(err)

            if not candidatos:
                if vio_404 and not errores:
                    logging.info('check_update: aun sin Releases publicados en %s', UPDATE_REPO)
                    return {'hay_update': False, 'sin_releases': True, 'version_actual': APP_VERSION}
                err_msg = errores[0] if errores else 'Sin respuesta'
                logging.warning('check_update fallo: %s', err_msg)
                return {'hay_update': False, 'error': err_msg, 'version_actual': APP_VERSION}

            mejor = max(candidatos, key=lambda m: _ver(m.get('version', '0.0.0')))
            nueva = str(mejor.get('version', '')).strip().lstrip('vV')
            dl_url = mejor.get('download_url') or mejor.get('portable_url') or ''
            sha256 = mejor.get('installer_sha256') or mejor.get('sha256') or ''
            kind = mejor.get('kind') or ('installer' if 'instalador' in dl_url.lower() else 'portable')

            return {
                'hay_update': _ver(nueva) > _ver(APP_VERSION),
                'version_actual': APP_VERSION,
                'version_nueva': nueva,
                'channel': mejor.get('channel', canal_norm),
                'novedades': (mejor.get('novedades') or '')[:400],
                'download_url': dl_url,
                'sha256': sha256,
                'kind': kind,
                'modo_fuente': not getattr(sys, 'frozen', False),
            }
        except Exception as e:
            logging.warning('check_update excepcion: %s', e)
            return {'hay_update': False, 'error': str(e), 'version_actual': APP_VERSION}

    @staticmethod
    def _env_limpio_pyinstaller():
        """Construye un entorno limpio sin variables internas de PyInstaller para evitar
        errores de DLL o validacion de directorio al relanzar la app actualizada."""
        env = {}
        meipass = getattr(sys, '_MEIPASS', '') or ''
        meipass_norm = os.path.normcase(os.path.normpath(meipass)) if meipass else ''
        for k, v in os.environ.items():
            ku = k.upper()
            if ku.startswith('_PYI_') or ku in ('_MEIPASS2', 'PYINSTALLER_RESET_ENVIRONMENT'):
                continue
            if meipass_norm and ku in ('TCL_LIBRARY', 'TK_LIBRARY', 'SSL_CERT_FILE'):
                try:
                    if os.path.normcase(os.path.normpath(v)).startswith(meipass_norm):
                        continue
                except Exception:
                    pass
            if ku == 'PATH' and meipass_norm:
                partes = []
                for p in v.split(os.pathsep):
                    if not p:
                        continue
                    try:
                        if os.path.normcase(os.path.normpath(p)).startswith(meipass_norm):
                            continue
                    except Exception:
                        pass
                    partes.append(p)
                env[k] = os.pathsep.join(partes)
            else:
                env[k] = v
        env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
        return env

    def instalar_update(self, url, expected_sha256='', kind='installer'):
        """Descarga el instalador o ejecutable desde GitHub Releases, valida SHA-256 y actualiza."""
        import hashlib
        try:
            prefijo_valido = f'https://github.com/{UPDATE_REPO}/releases/download/'
            if not str(url or '').startswith(prefijo_valido):
                return {'ok': False, 'error': 'URL de descarga fuera del repositorio oficial'}

            if not getattr(sys, 'frozen', False) or not url.lower().endswith('.exe'):
                webbrowser.open(url)
                return {'ok': True, 'abrio_navegador': True}

            upd_dir = os.path.join(user_data_dir(), 'updates')
            os.makedirs(upd_dir, exist_ok=True)
            es_instalador = (str(kind).lower() == 'installer') or ('instalador' in url.lower())
            nombre_tmp = f'{APP_NAME}_setup_update.exe' if es_instalador else f'{APP_NAME}.nuevo.exe'
            destino = os.path.join(upd_dir, nombre_tmp)

            req = urllib.request.Request(url, headers={'User-Agent': f'{APP_NAME}/{APP_VERSION}'})
            h = hashlib.sha256()
            with urllib.request.urlopen(req, timeout=90) as resp, open(destino, 'wb') as out:
                while True:
                    bloque = resp.read(65536)
                    if not bloque:
                        break
                    h.update(bloque)
                    out.write(bloque)

            with open(destino, 'rb') as f:
                cabecera = f.read(2)
            if cabecera != b'MZ' or os.path.getsize(destino) < 1_000_000:
                os.remove(destino)
                return {'ok': False, 'error': 'El archivo descargado no es un ejecutable valido'}

            sha_esperado = str(expected_sha256 or '').strip().lower()
            if len(sha_esperado) == 64 and h.hexdigest().lower() != sha_esperado:
                os.remove(destino)
                return {'ok': False, 'error': 'La verificacion SHA-256 fallo (descarga corrupta)'}

            exe_actual = sys.executable
            dir_actual = os.path.dirname(exe_actual)
            local_appdata = os.environ.get('LOCALAPPDATA') or ''
            exe_instalado = os.path.join(local_appdata, 'Programs', APP_NAME, f'{APP_NAME}.exe') if local_appdata else exe_actual
            dir_instalado = os.path.dirname(exe_instalado)
            pid = os.getpid()
            bat = os.path.join(upd_dir, '_actualizar.bat')

            limpiar_env = (
                '@echo off\n'
                'set "_PYI_APPLICATION_HOME_DIR="\n'
                'set "_PYI_ARCHIVE_FILE="\n'
                'set "_PYI_PARENT_PROCESS_LEVEL="\n'
                'set "_PYI_SPLASH_IPC="\n'
                'set "_MEIPASS2="\n'
                'set "PYINSTALLER_RESET_ENVIRONMENT=1"\n'
            )

            if es_instalador:
                bat_code = (
                    limpiar_env
                    + 'set n=0\n'
                    ':waitpid\n'
                    f'tasklist /FI "PID eq {pid}" 2>nul | find /I "{pid}" >nul\n'
                    'if not errorlevel 1 (\n'
                    '  ping -n 2 127.0.0.1 >nul\n'
                    '  set /a n+=1\n'
                    '  if %n% lss 25 goto waitpid\n'
                    ')\n'
                    'ping -n 3 127.0.0.1 >nul\n'
                    f'"{destino}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /SP-\n'
                    'ping -n 2 127.0.0.1 >nul\n'
                    f'if exist "{exe_instalado}" (\n'
                    f'  start "" /D "{dir_instalado}" "{exe_instalado}"\n'
                    ') else (\n'
                    f'  start "" /D "{dir_actual}" "{exe_actual}"\n'
                    ')\n'
                    f'del /f /q "{destino}" >nul 2>&1\n'
                    'del "%~f0"\n'
                )
            else:
                bat_code = (
                    limpiar_env
                    + 'set n=0\n'
                    ':loop\n'
                    'ping -n 2 127.0.0.1 >nul\n'
                    f'move /y "{destino}" "{exe_actual}" >nul 2>&1\n'
                    'if not errorlevel 1 goto listo\n'
                    'set /a n+=1\n'
                    'if %n% lss 40 goto loop\n'
                    'exit\n'
                    ':listo\n'
                    'ping -n 2 127.0.0.1 >nul\n'
                    f'start "" /D "{dir_actual}" "{exe_actual}"\n'
                    'del "%~f0"\n'
                )

            with open(bat, 'w', encoding='mbcs') as f:
                f.write(bat_code)

            logging.info('Lanzando actualizacion (%s) desde %s', 'instalador' if es_instalador else 'portable', destino)
            env_limpio = self._env_limpio_pyinstaller()
            subprocess.Popen(
                ['cmd', '/c', bat],
                cwd=upd_dir,
                env=env_limpio,
                creationflags=0x08000000 | 0x00000200,
                close_fds=True,
            )
            threading.Timer(0.9, lambda: os._exit(0)).start()
            if self._window:
                self._window.destroy()
            return {'ok': True}
        except Exception as e:
            logging.error('instalar_update fallo: %s', e)
            return {'ok': False, 'error': str(e)}

if __name__ == '__main__':
    url = iniciar_servidor()

    api = Api()

    window = webview.create_window(
        title=f'{APP_NAME} v{APP_VERSION}',
        url=url,
        width=1100,
        height=700,
        min_size=(800, 550),
        resizable=True,
        js_api=api,
        on_top=False,
    )

    api._window = window  # con '_' pywebview no lo expone a JS (exponerlo cuelga el arranque)
    try:
        window.events.closed += api._cerrar_anotador_al_salir
    except Exception:
        pass

    _backup_datos_si_cambio()
    logging.info('Inicio %s v%s (datos: %s)', APP_NAME, APP_VERSION, user_data_dir())
    if _MIGRADO_DESDE:
        logging.info('Datos migrados automáticamente desde: %s', _MIGRADO_DESDE)
    _debug = '--debug' in sys.argv
    try:
        webview.start(debug=_debug, private_mode=False, storage_path=webview_storage_dir())
    except TypeError:
        webview.start(debug=_debug)
    logging.info('Cierre')
    os._exit(0)  # no quedar colgado en segundo plano por una llamada pendiente (sync de finanzas, update)
