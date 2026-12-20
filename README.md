# Kury — Dashboard Personal de Productividad

Aplicación de escritorio en Python (`pywebview`) + HTML/CSS/JS modular con panel de inicio, tareas, itinerario, notas en Markdown, accesos directos, cursos con Modo Aula y anotador desacoplable, finanzas (movimientos, cuotas/suscripciones y plan de ahorro), cronómetro de trabajo y bóveda local cifrada.

## Requisitos
- Python 3.11 o superior (con "Add Python to PATH")
- Dependencias:
  ```cmd
  pip install -r requirements.txt
  ```

## Cómo probar en desarrollo
```cmd
python main.py
```
Para abrir DevTools:
```cmd
python main.py --debug
```

## Cómo generar el ejecutable (.exe)
Hacé doble clic en **`compilar.bat`** (o corré `py -m PyInstaller Kury.spec --noconfirm --clean`).
El ejecutable queda en `dist\Kury.exe`.

## Dónde se guardan tus datos
Los datos del usuario se guardan separados del ejecutable en:
```
%APPDATA%\Kury\
├── datos.json
├── passwords.enc
├── finanzas_cache.json
├── finanzas_sync.json
├── anotador_geom.json
├── kury.log
├── backgrounds\
├── backups\          (rotación automática de los últimos 10)
└── webview_data\     (persistencia del navegador embebido)
```

## Estructura del proyecto
```
Kury/
├── main.py            <- Backend Python, servidor local HTTP y ventana nativa
├── Kury.spec          <- Configuración de PyInstaller
├── compilar.bat       <- Compilación local del .exe
├── instaler.iss       <- Instalador de Windows (Inno Setup)
├── requirements.txt   <- Dependencias
└── assets/
    ├── index.html     <- Interfaz principal
    ├── store.js       <- Capa de datos única y migraciones de esquema
    ├── anotador.html  <- Ventana desacoplable de apuntes
    └── *.css / *.js   <- Módulos de estilos y lógica
```
