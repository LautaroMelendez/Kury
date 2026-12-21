"""Prepara el proyecto Android generado por Capacitor durante el build de GitHub Actions:
1. Ajusta versionCode (incremental con GITHUB_RUN_NUMBER) y versionName en app/build.gradle.
2. Configura barra de estado y barra de navegacion oscuras (#0C0C14) en styles.xml.
3. Convierte ../logo.ico en todos los iconos mipmap de Android (clasicos, redondos y adaptive).
"""
import glob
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


def patch_styles_and_colors():
    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    res_values = os.path.join(res_dir, 'values')
    os.makedirs(res_values, exist_ok=True)

    # Asegurar color ic_launcher_background sin duplicar recursos en aapt2
    found_bg_color = False
    for xml_file in glob.glob(os.path.join(res_values, '*.xml')):
        with open(xml_file, 'r', encoding='utf-8') as f:
            content = f.read()
        if 'name="ic_launcher_background"' in content:
            found_bg_color = True
            nuevo = re.sub(
                r'(<color\s+name="ic_launcher_background">\s*)#[0-9A-Fa-f]{3,8}(\s*</color>)',
                r'\1#0C0C14\2',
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
                '    <color name="ic_launcher_background">#0C0C14</color>\n'
                '</resources>\n'
            )

    # Apuntar adaptive icons a @color/ic_launcher_background y @mipmap/ic_launcher_foreground
    anydpi_dir = os.path.join(res_dir, 'mipmap-anydpi-v26')
    os.makedirs(anydpi_dir, exist_ok=True)
    adaptive_xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background"/>\n'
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
            '        <item name="android:statusBarColor">#0C0C14</item>\n'
            '        <item name="android:navigationBarColor">#0E0E16</item>\n'
            '        <item name="android:windowBackground">#0C0C14</item>\n'
            '        <item name="android:windowLightStatusBar">false</item>\n'
        )
        if 'android:statusBarColor' not in st and 'AppTheme.NoActionBar"' in st:
            idx = st.find('</style>', st.find('AppTheme.NoActionBar"'))
            if idx != -1:
                st = st[:idx] + dark_items + st[idx:]
                with open(styles_path, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(st)
                print('styles.xml actualizado con barras oscuras #0C0C14.')


def generate_icons():
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        print('Pillow no disponible; se mantienen iconos por defecto.')
        return

    ico_path = os.path.join(ROOT_DIR, 'logo.ico')
    src_img = None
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
            src_img = best.convert('RGBA')
            print(f'Icono base cargado desde logo.ico ({src_img.size[0]}x{src_img.size[1]})')
        except Exception as e:
            print(f'No se pudo abrir logo.ico ({e}); generando icono geometrico de respaldo.')

    if src_img is None:
        src_img = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
        d = ImageDraw.Draw(src_img)
        d.polygon([(256, 56), (456, 430), (325, 348), (256, 430), (187, 348), (56, 430)], fill=(129, 140, 248, 255))

    res_dir = os.path.join(ANDROID_APP_DIR, 'src', 'main', 'res')
    densities = [
        ('mipmap-mdpi',    48,  108),
        ('mipmap-hdpi',    72,  162),
        ('mipmap-xhdpi',   96,  216),
        ('mipmap-xxhdpi',  144, 324),
        ('mipmap-xxxhdpi', 192, 432),
    ]
    bg_color = (12, 12, 20, 255)

    for folder, leg_sz, fg_sz in densities:
        out_dir = os.path.join(res_dir, folder)
        os.makedirs(out_dir, exist_ok=True)

        for old_ext in ('ic_launcher.webp', 'ic_launcher_round.webp', 'ic_launcher_foreground.webp'):
            p_old = os.path.join(out_dir, old_ext)
            if os.path.isfile(p_old):
                os.remove(p_old)

        inner = max(16, int(leg_sz * 0.72))
        logo_resized = src_img.resize((inner, inner), Image.Resampling.LANCZOS)
        off = (leg_sz - inner) // 2

        canvas = Image.new('RGBA', (leg_sz, leg_sz), bg_color)
        canvas.paste(logo_resized, (off, off), logo_resized)
        canvas.save(os.path.join(out_dir, 'ic_launcher.png'), format='PNG')

        round_img = Image.new('RGBA', (leg_sz, leg_sz), (0, 0, 0, 0))
        mask = Image.new('L', (leg_sz, leg_sz), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, leg_sz - 1, leg_sz - 1), fill=255)
        round_img.paste(canvas, (0, 0), mask)
        round_img.save(os.path.join(out_dir, 'ic_launcher_round.png'), format='PNG')

        fg_canvas = Image.new('RGBA', (fg_sz, fg_sz), (0, 0, 0, 0))
        fg_inner = max(24, int(fg_sz * 0.54))
        fg_logo = src_img.resize((fg_inner, fg_inner), Image.Resampling.LANCZOS)
        fg_off = (fg_sz - fg_inner) // 2
        fg_canvas.paste(fg_logo, (fg_off, fg_off), fg_logo)
        fg_canvas.save(os.path.join(out_dir, 'ic_launcher_foreground.png'), format='PNG')

    print('Iconos Android (mdpi..xxxhdpi) generados correctamente.')


def main():
    ver_name = (os.environ.get('MOBILE_VERSION') or '1.0.0').strip()
    run_num = int(os.environ.get('GITHUB_RUN_NUMBER') or '1')
    # Monotonicamente creciente en cada ejecucion de GitHub Actions: permite actualizar siempre encima
    ver_code = 10000 + run_num
    patch_build_gradle(ver_name, ver_code)
    patch_styles_and_colors()
    generate_icons()


if __name__ == '__main__':
    main()
