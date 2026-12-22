"""Prepara el proyecto Android generado por Capacitor durante el build de GitHub Actions:
1. Ajusta versionCode (incremental con GITHUB_RUN_NUMBER) y versionName en app/build.gradle.
2. Agrega permisos de audio en AndroidManifest.xml para notas de voz del Bot de recibos.
3. Configura barra de estado y navegacion en negro humo (#070709) en styles.xml.
4. Extrae el emblema real de ../logo.ico (sin su cuadrado negro) y genera iconos adaptativos
   con fondo grafito sutil para mantener la silueta redonda/squircle sobre fondos oscuros.
"""
import glob
import math
import os
import re

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
MOBILE_DIR = os.path.abspath(os.path.dirname(__file__))
ANDROID_APP_DIR = os.path.join(MOBILE_DIR, 'android', 'app')


def patch_build_gradle(version_name, version_code):
    gradle_path = os.path.join(ANDROID_APP_DIR, 'build.gradle')
    if not os.path.isfile(gradle_path):
        raise FileNotFoundError(f'No se encontro {gradle_path}')
    with open(gradle_path, 'r', encoding='utf-8') as f:
        txt = f.read()

    txt, n1 = re.subn(r'\bversionCode\s+\d+', f'versionCode {version_code}', txt, count=1)
    txt, n2 = re.subn(r'\bversionName\s+"[^"]*"', f'versionName "{version_name}"', txt, count=1)
    print(f'build.gradle actualizado: versionName={version_name} (n={n2}), versionCode={version_code} (n={n1})')

    with open(gradle_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(txt)


def patch_manifest_permissions():
    manifest_path = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'AndroidManifest.xml')
    if not os.path.isfile(manifest_path):
        return
    with open(manifest_path, 'r', encoding='utf-8') as f:
        xml = f.read()

    needed = [
        'android.permission.RECORD_AUDIO',
        'android.permission.MODIFY_AUDIO_SETTINGS',
    ]
    to_add = [p for p in needed if p not in xml]
    if not to_add:
        return

    lines = ''.join(f'    <uses-permission android:name="{p}" />\n' for p in to_add)
    idx = xml.find('<application')
    if idx != -1:
        xml = xml[:idx] + lines + xml[idx:]
        with open(manifest_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(xml)
        print(f'AndroidManifest.xml actualizado con permisos: {", ".join(to_add)}')


def patch_styles_and_colors():
    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    res_values = os.path.join(res_dir, 'values')
    os.makedirs(res_values, exist_ok=True)

    bg_hex = '#1E1F28'
    found_bg_color = False
    for xml_file in glob.glob(os.path.join(res_values, '*.xml')):
        with open(xml_file, 'r', encoding='utf-8') as f:
            content = f.read()
        if 'name="ic_launcher_background"' in content:
            found_bg_color = True
            nuevo = re.sub(
                r'(<color\s+name="ic_launcher_background">\s*)#[0-9A-Fa-f]{3,8}(\s*</color>)',
                r'\1' + bg_hex + r'\2',
                content,
            )
            with open(xml_file, 'w', encoding='utf-8', newline='\n') as f:
                f.write(nuevo)

    if not found_bg_color:
        ic_bg_xml = os.path.join(res_values, 'ic_launcher_background.xml')
        with open(ic_bg_xml, 'w', encoding='utf-8', newline='\n') as f:
            f.write(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<resources>\n'
                f'    <color name="ic_launcher_background">{bg_hex}</color>\n'
                '</resources>\n'
            )

    anydpi_dir = os.path.join(res_dir, 'mipmap-anydpi-v26')
    os.makedirs(anydpi_dir, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@mipmap/ic_launcher_background"/>\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
        '</adaptive-icon>\n'
    )
    for fname in ('ic_launcher.xml', 'ic_launcher_round.xml'):
        with open(os.path.join(anydpi_dir, fname), 'w', encoding='utf-8', newline='\n') as f:
            f.write(adaptive_xml)

    styles_path = os.path.join(res_values, 'styles.xml')
    if os.path.isfile(styles_path):
        with open(styles_path, 'r', encoding='utf-8') as f:
            st = f.read()
        dark_items = (
            '        <item name="android:statusBarColor">#070709</item>\n'
            '        <item name="android:navigationBarColor">#070709</item>\n'
            '        <item name="android:windowBackground">#070709</item>\n'
            '        <item name="android:windowLightStatusBar">false</item>\n'
        )
        if 'android:statusBarColor' not in st and 'AppTheme.NoActionBar"' in st:
            idx = st.find('</style>', st.find('AppTheme.NoActionBar"'))
            if idx != -1:
                st = st[:idx] + dark_items + st[idx:]
                with open(styles_path, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(st)
                print('styles.xml actualizado con barras negro humo #070709.')


def _build_vector_emblem(Image, ImageDraw, out_size=512):
    out = Image.new('RGBA', (out_size, out_size), (0, 0, 0, 0))
    mask = Image.new('L', (out_size, out_size), 0)
    s = out_size / 256.0
    ImageDraw.Draw(mask).polygon([
        (127.5 * s, 52.0 * s),
        (213.5 * s, 200.5 * s),
        (159.0 * s, 152.0 * s),
        (41.0 * s, 201.0 * s),
    ], fill=255)
    grad = Image.new('RGBA', (1, out_size))
    gpx = grad.load()
    y0, y1 = 52.0 * s, 201.0 * s
    for y in range(out_size):
        u = max(0.0, min(1.0, (y - y0) / max(1.0, y1 - y0)))
        gr = int(round(146 + (238 - 146) * u))
        gg = int(round(1 + (51 - 1) * u))
        gb = int(round(252 + (66 - 252) * u))
        gpx[0, y] = (gr, gg, gb, 255)
    grad_full = grad.resize((out_size, out_size), Image.Resampling.BILINEAR)
    out.paste(grad_full, (0, 0), mask)
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def _extract_emblem_from_ico(Image, ImageDraw, src_rgba, out_size=512):
    im = src_rgba.resize((out_size, out_size), Image.Resampling.LANCZOS)
    px = im.load()
    out = Image.new('RGBA', (out_size, out_size), (0, 0, 0, 0))
    opx = out.load()
    colored_count = 0
    for y in range(out_size):
        for x in range(out_size):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            chroma = max(abs(r - g), abs(b - g))
            if chroma <= 14:
                continue
            t = 1.0 if chroma >= 36 else (chroma - 14.0) / 22.0
            na = int(round(a * t))
            if na > 0:
                boost = 1.0 / max(0.38, t) if t < 0.92 else 1.0
                opx[x, y] = (
                    min(255, int(round(r * boost))),
                    min(255, int(round(g * boost))),
                    min(255, int(round(b * boost))),
                    na,
                )
                colored_count += 1
    if colored_count < 400:
        return _build_vector_emblem(Image, ImageDraw, out_size)
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def _make_graphite_bg(Image, sz):
    base = 108
    im = Image.new('RGBA', (base, base))
    px = im.load()
    for y in range(base):
        fy = y / (base - 1)
        for x in range(base):
            fx = x / (base - 1)
            diag = 1.0 - (0.55 * fx + 0.45 * fy)
            rad = math.hypot(fx - 0.46, fy - 0.38)
            glow = max(0.0, 1.0 - rad * 1.35)
            val = 25.0 + 21.0 * diag + 9.0 * glow
            r = min(255, int(round(val * 0.98)))
            g = min(255, int(round(val * 1.00)))
            b = min(255, int(round(val * 1.18)))
            px[x, y] = (r, g, b, 255)
    return im if sz == base else im.resize((sz, sz), Image.Resampling.BILINEAR)


def _paste_centered_contain(canvas, emblem, max_dim, y_bias=0):
    from PIL import Image
    ew, eh = emblem.size
    scale = max_dim / max(ew, eh)
    nw = max(8, int(round(ew * scale)))
    nh = max(8, int(round(eh * scale)))
    resized = emblem.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = (canvas.size[0] - nw) // 2
    oy = (canvas.size[1] - nh) // 2 + y_bias
    canvas.paste(resized, (ox, oy), resized)


def generate_icons():
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print('Pillow no disponible; se mantienen iconos por defecto.')
        return

    ico_path = os.path.join(ROOT_DIR, 'logo.ico')
    emblem = None
    if os.path.isfile(ico_path):
        try:
            im = Image.open(ico_path)
            best = im.copy()
            best_area = im.size[0] * im.size[1]
            for i in range(getattr(im, 'n_frames', 1)):
                im.seek(i)
                area = im.size[0] * im.size[1]
                if area >= best_area:
                    best_area = area
                    best = im.copy()
            emblem = _extract_emblem_from_ico(Image, ImageDraw, best.convert('RGBA'), 512)
            print(f'Emblema puro extraido desde logo.ico ({emblem.size[0]}x{emblem.size[1]})')
        except Exception as e:
            print(f'No se pudo abrir logo.ico ({e}); usando emblema vectorial exacto.')

    if emblem is None:
        emblem = _build_vector_emblem(Image, ImageDraw, 512)

    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    densities = [
        ('mipmap-mdpi',    48,  108),
        ('mipmap-hdpi',    72,  162),
        ('mipmap-xhdpi',   96,  216),
        ('mipmap-xxhdpi',  144, 324),
        ('mipmap-xxxhdpi', 192, 432),
    ]

    for folder, leg_sz, adp_sz in densities:
        out_dir = os.path.join(res_dir, folder)
        os.makedirs(out_dir, exist_ok=True)

        for old_ext in (
            'ic_launcher.webp',
            'ic_launcher_round.webp',
            'ic_launcher_foreground.webp',
            'ic_launcher_background.webp',
        ):
            p_old = os.path.join(out_dir, old_ext)
            if os.path.isfile(p_old):
                os.remove(p_old)

        adp_bg = _make_graphite_bg(Image, adp_sz)
        adp_bg.save(os.path.join(out_dir, 'ic_launcher_background.png'), format='PNG')

        fg_canvas = Image.new('RGBA', (adp_sz, adp_sz), (0, 0, 0, 0))
        _paste_centered_contain(fg_canvas, emblem, int(adp_sz * 0.44), y_bias=-int(adp_sz * 0.015))
        fg_canvas.save(os.path.join(out_dir, 'ic_launcher_foreground.png'), format='PNG')

        leg_bg = _make_graphite_bg(Image, leg_sz)
        _paste_centered_contain(leg_bg, emblem, int(leg_sz * 0.62), y_bias=-int(leg_sz * 0.02))

        sq_img = Image.new('RGBA', (leg_sz, leg_sz), (0, 0, 0, 0))
        sq_mask = Image.new('L', (leg_sz, leg_sz), 0)
        rad = max(8, int(leg_sz * 0.24))
        ImageDraw.Draw(sq_mask).rounded_rectangle((1, 1, leg_sz - 2, leg_sz - 2), radius=rad, fill=255)
        sq_img.paste(leg_bg, (0, 0), sq_mask)
        ImageDraw.Draw(sq_img).rounded_rectangle(
            (1, 1, leg_sz - 2, leg_sz - 2), radius=rad, outline=(255, 255, 255, 34), width=max(1, leg_sz // 64)
        )
        sq_img.save(os.path.join(out_dir, 'ic_launcher.png'), format='PNG')

        rnd_img = Image.new('RGBA', (leg_sz, leg_sz), (0, 0, 0, 0))
        rnd_mask = Image.new('L', (leg_sz, leg_sz), 0)
        ImageDraw.Draw(rnd_mask).ellipse((1, 1, leg_sz - 2, leg_sz - 2), fill=255)
        rnd_img.paste(leg_bg, (0, 0), rnd_mask)
        ImageDraw.Draw(rnd_img).ellipse(
            (1, 1, leg_sz - 2, leg_sz - 2), outline=(255, 255, 255, 38), width=max(1, leg_sz // 64)
        )
        rnd_img.save(os.path.join(out_dir, 'ic_launcher_round.png'), format='PNG')

    print('Iconos Android adaptativos y redondos (mdpi..xxxhdpi) generados correctamente.')


def main():
    ver_name = (os.environ.get('MOBILE_VERSION') or '1.0.2').strip()
    run_num = int(os.environ.get('GITHUB_RUN_NUMBER') or '2')
    ver_code = 10000 + run_num
    patch_build_gradle(ver_name, ver_code)
    patch_manifest_permissions()
    patch_styles_and_colors()
    generate_icons()


if __name__ == '__main__':
    main()
