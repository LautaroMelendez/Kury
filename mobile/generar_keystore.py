"""Genera la llave de firma (Keystore PKCS#12) para Kury Mobile Android
sin necesitar Java ni Android Studio instalados en Windows.

Crea:
  - mobile/_keystore_privado/kury-release-key.p12
  - mobile/_keystore_privado/GITHUB_SECRETS.txt (con los 2 valores listos para copiar a GitHub)
  - Copia de seguridad automatica en %APPDATA%\Kury\android_keystore\
"""
import base64
import datetime
import os
import secrets
import shutil
import string
import sys

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
except ImportError:
    print('Error: falta la libreria "cryptography". Instala con: py -3.11 -m pip install cryptography')
    sys.exit(1)


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.join(base_dir, '_keystore_privado')
    os.makedirs(out_dir, exist_ok=True)

    p12_path = os.path.join(out_dir, 'kury-release-key.p12')
    secrets_txt_path = os.path.join(out_dir, 'GITHUB_SECRETS.txt')

    if os.path.isfile(p12_path):
        print(f'Ya existe una llave en:\n  {p12_path}')
        print(f'Revisa {secrets_txt_path} para ver los valores de GitHub Secrets.')
        print('(No se sobreescribe para no romper actualizaciones futuras del APK en tu celular).')
        return

    alphabet = string.ascii_letters + string.digits
    password = ''.join(secrets.choice(alphabet) for _ in range(24))

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, 'Kury Mobile'),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, 'Kury'),
        x509.NameAttribute(NameOID.COUNTRY_NAME, 'AR'),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=365 * 25))
        .sign(key, hashes.SHA256())
    )

    p12_bytes = pkcs12.serialize_key_and_certificates(
        name=b'kury',
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(password.encode('utf-8')),
    )

    with open(p12_path, 'wb') as f:
        f.write(p12_bytes)

    b64_str = base64.b64encode(p12_bytes).decode('ascii')

    guide = (
        '=== KURY MOBILE: VALORES PARA GITHUB SECRETS ===\n'
        'En tu repositorio de GitHub entra a:\n'
        'Settings -> Secrets and variables -> Actions -> New repository secret\n\n'
        '1) Nombre del Secret:\n'
        'ANDROID_KEYSTORE_PASSWORD\n'
        'Valor:\n'
        f'{password}\n\n'
        '2) Nombre del Secret:\n'
        'ANDROID_KEYSTORE_BASE64\n'
        'Valor (copiar toda la linea entera):\n'
        f'{b64_str}\n'
    )
    with open(secrets_txt_path, 'w', encoding='utf-8') as f:
        f.write(guide)

    # Copia de seguridad en %APPDATA%\Kury\android_keystore si estamos en Windows
    appdata = os.environ.get('APPDATA')
    if appdata:
        try:
            bk_dir = os.path.join(appdata, 'Kury', 'android_keystore')
            os.makedirs(bk_dir, exist_ok=True)
            shutil.copy2(p12_path, os.path.join(bk_dir, 'kury-release-key.p12'))
            shutil.copy2(secrets_txt_path, os.path.join(bk_dir, 'GITHUB_SECRETS.txt'))
            print(f'Respaldo automatico guardado en: {bk_dir}')
        except Exception as e:
            print(f'Aviso: no se pudo copiar respaldo a APPDATA ({e})')

    print('\nListo! Llave generada correctamente.')
    print(f'Se abrio/guardo el archivo con los 2 Secrets en:\n  {secrets_txt_path}\n')
    if os.name == 'nt':
        try:
            os.startfile(secrets_txt_path)
        except Exception:
            pass


if __name__ == '__main__':
    main()
