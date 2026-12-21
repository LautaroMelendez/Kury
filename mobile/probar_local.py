"""Servidor local liviano para previsualizar Kury Mobile (mobile/www) en la PC
antes de empaquetarlo como APK con Capacitor."""
import functools
import http.server
import os
import webbrowser

PORT = 47830
WWW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'www')


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=WWW_DIR)
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), handler)
    url = f'http://127.0.0.1:{PORT}/index.html'
    print(f'Kury Mobile corriendo en: {url}')
    print('Tip: en el navegador toca F12 -> Ctrl+Shift+M para verlo en formato celular.')
    print('Presiona Ctrl+C para detener el servidor.')
    webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\nServidor detenido.')


if __name__ == '__main__':
    main()
