# Clipper Local · v0.1

Aplicación local para Windows que propone momentos para revisar a partir de cambios en el audio de un stream. No usa cuentas, suscripciones, APIs ni modelos de IA. El análisis de volumen no determina si un momento es divertido: los candidatos necesitan revisión humana.

## Inicio rápido en Windows x64

1. Descarga el ZIP de código fuente de la release y descomprímelo en una carpeta donde puedas escribir.
2. Abre **Abrir-Clipper.cmd**. La primera vez necesita Internet para obtener uv 0.13.17 (Astral), Python 3.15.3, las cuatro dependencias fijadas de PyPI y FFmpeg/FFprobe 9.0.2 Essentials (Gyan).
3. Después abre el mismo archivo para iniciar Clipper sin Internet. No necesita Python instalado previamente, permisos de administrador ni cambiar PATH. Se guardan las herramientas en .clipper-runtime y tools, dentro de la carpeta; no compartas esos directorios ni tus grabaciones.
4. Para mover la instalación, cierra Clipper y mueve **toda** la carpeta. El preparador reconstruye el entorno local desde la caché cuando detecta el cambio de ruta. Si la caché se perdió, realiza una reparación en línea con `powershell -NoProfile -ExecutionPolicy Bypass -File .\Preparar-Clipper.ps1 -RepairOnline` desde la carpeta del proyecto.

El lanzador usa una política de ejecución limitada a su propio proceso para ejecutar el script local; no cambia la política permanente de Windows. El código de preparación es visible y verifica SHA-256 de los ZIP de uv y FFmpeg y los hashes de los paquetes de PyPI; uv verifica las descargas de Python. No distribuimos los binarios de terceros en GitHub. La descarga original de FFmpeg conserva su licencia y se extraen sus avisos a tools/ffmpeg-license. Las licencias de los paquetes están en sus metadatos o en la documentación de sus proveedores.

- [uv / Astral](https://docs.astral.sh/uv/)
- [Python administrado por uv](https://docs.astral.sh/uv/guides/install-python/)
- [PyPI](https://pypi.org/)
- [FFmpeg para Windows (Gyan)](https://www.gyan.dev/ffmpeg/builds/)

## Preparación manual para desarrollo

Haz doble clic en **iniciar.cmd** dentro de la carpeta donde descomprimiste el proyecto.

El entorno de Python está en `.venv`. FFmpeg y FFprobe se buscan en `tools`, en las variables `CLIPPER_FFMPEG` / `CLIPPER_FFPROBE` o en PATH. No se instala nada globalmente. La primera preparación de dependencias sí requiere Internet; el uso posterior es local.

Si compilas localmente el ejecutable, abre `dist\Clipper-Local\Clipper-Local.exe`. Conserva **toda esa carpeta**, incluido `_internal` y `tools`; no basta con copiar el EXE. Puedes colocar la carpeta en D: y no requiere activar Python.

## Flujo de uso

1. Pulsa **Importar video** o arrastra un MP4, MKV o MOV. Se admite una grabación por proyecto.
2. Revisa los metadatos y elige la pista de audio: por ejemplo, la mezcla del stream o el micrófono si fue grabado por separado. Esa pista se usa para análisis, escucha y exportación.
3. Pulsa **Buscar candidatos**. La sensibilidad alta incluye cambios menores; puede producir más falsos positivos. Por defecto se incluyen 15 segundos antes y 10 después. Los cambios en estos controles se aplican al siguiente análisis.
4. Selecciona una fila y pulsa **Reproducir**. La reproducción del candidato se pausa al alcanzar su final. La barra y los botones ±5 s permiten recorrer el archivo completo. El reproductor incluye volumen.
5. Edita Inicio/Final en **segundos desde el comienzo de la grabación**, o usa los botones para marcar la posición actual. Pulsa **Aplicar** para conservar los cambios. La tabla muestra tiempos `hh:mm:ss.mmm`.
6. Marca **Aceptar**, **Descartar** o **Pendiente**. Ctrl y Mayús permiten seleccionar varias filas. Pulsa una cabecera para ordenar numéricamente por tiempos, duración o intensidad.
7. Exporta las filas seleccionadas o todos los aceptados. Cada exportación usa un nombre nuevo si ya existe uno igual.
8. Guarda el proyecto JSON para continuar después. El JSON referencia el video; no lo incluye ni lo modifica. Al abrirlo, si falta la grabación se puede localizar de nuevo. Si cambió su tamaño o fecha, se pide verificar que sea el mismo archivo.

Atajos: **K** reproduce o pausa, **J** y **L** mueven 5 segundos, **I** y **O** marcan inicio y final, y **A**, **D** y **P** aceptan, descartan o dejan pendiente la selección. Los controles de búsqueda están en la pestaña **Buscar**; la lista y la exportación, en **Revisar y exportar**. La barra bajo el video muestra los candidatos: el alto es su intensidad y el color su estado.

También puedes añadir segmentos con **Añadir manual**, incluso en videos sin audio. Un nuevo análisis reemplaza los candidatos existentes sólo después de confirmar y terminar correctamente. Cancelar conserva los candidatos anteriores. Los cambios sin guardar se consultan antes de cerrar o cambiar de grabación.

## Exportación

- **Preciso / MP4:** recodifica con CPU a H.264 (`libx264`, CRF 18, preset fast, hasta 4 hilos) y AAC 192 kb/s. Conserva resolución y cadencia; añade como máximo un píxel de relleno para dimensiones impares. Busca cortes a la precisión de fotogramas y muestras que permite el archivo. No conserva HDR, subtítulos, adjuntos ni todas las pistas del original; revisa material HDR antes de usar este modo.
- **Rápido / MKV:** copia el video y la pista de audio elegida sin recodificar. El inicio depende de fotogramas clave y puede incluir tiempo adicional; la duración puede diferir de la selección. MKV admite más códecs de origen; para plataformas sociales usa normalmente el modo preciso.

Se procesa un clip a la vez. Los originales se abren sólo como entrada. Nunca se sobrescribe una exportación existente, incluso si aparece mientras FFmpeg está trabajando. Si un lote falla o se cancela, los clips ya terminados permanecen en su carpeta; sólo se elimina el archivo parcial de la operación actual. En Windows se publica el resultado con un renombrado atómico que falla si ya existe el destino.

## Dónde se guardan los archivos

| Carpeta | Contenido |
| --- | --- |
| `app/core` | Metadatos, decodificación, detección, exportación y proyectos, independientes de Qt |
| `app/ui` | Interfaz y trabajos de fondo |
| `recordings` | Grabaciones o ejemplos; puedes importar desde otras ubicaciones |
| `projects` | Proyectos JSON |
| `exports` | Clips terminados |
| `temp` | Caché, temporales y resultados sintéticos de pruebas |
| `tests` | Pruebas del motor y de la interfaz |
| `tools` | Opcional: FFmpeg / FFprobe portables |

Las rutas se resuelven desde la carpeta del proyecto, no desde la carpeta actual de Windows. Puedes mover el proyecto y volver a crear `.venv` (los entornos virtuales no son portables). Los JSON usan rutas relativas cuando los discos lo permiten. Para elegir otra carpeta de datos, configura `CLIPPER_HOME`; para el ejecutable se usa su propia carpeta por defecto. No apuntes esta variable a C: si quieres evitar llenar ese disco.

Los scripts dirigen TEMP, TMP y cachés de Python a `temp` dentro del proyecto. No se genera WAV completo: FFmpeg transmite PCM estéreo a 16 kHz por una tubería con búfer acotado. Sólo se conserva un nivel RMS cada 250 ms (225 KiB de niveles para cuatro horas). Esto no incluye la memoria de Python, Qt, NumPy, FFmpeg ni el reproductor. Windows y los controladores pueden mantener sus propios archivos de sistema en C:.

## Preparación en otro equipo

Requiere Windows de 64 bits, Python 3.15.3 (3.12.14 en la validación histórica) y FFmpeg/FFprobe con libx264 y AAC. Comprueba primero `python --version`, `ffmpeg -version` y `ffprobe -version`. Si Python no está en PATH, utiliza la ruta de un intérprete existente.

Desde PowerShell, situado en la carpeta del proyecto:

```powershell
New-Item -ItemType Directory -Force temp | Out-Null
$env:TEMP = "$PWD\temp"
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = "$PWD\temp\pip-cache"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\iniciar.cmd
```

`requirements.txt` contiene sólo dependencias de ejecución. Los paquetes modulares PySide6-Essentials y PySide6-Addons proporcionan PySide6 sin descargar WebEngine, que no usa esta aplicación. El desarrollo y las pruebas usan además `requirements-dev.txt`.

Para anular las herramientas detectadas en una sesión:

```powershell
$env:CLIPPER_FFMPEG = 'D:\herramientas\ffmpeg.exe'
$env:CLIPPER_FFPROBE = 'D:\herramientas\ffprobe.exe'
```

## Pruebas y empaquetado

La validación de esta entrega está en [VALIDACION.md](VALIDACION.md): 43 pruebas aprobadas, demo exportada y límites pendientes de revisión con grabaciones reales.

Ejecuta `probar.cmd`. Los videos sintéticos son pequeños, se generan con FFmpeg dentro de `temp\pytest`, y cubren rutas especiales, archivos sin audio, extremos, picos cercanos, cancelación, errores, exportación, persistencia y operaciones de interfaz. Las pruebas de UI usan la plataforma offscreen de Qt; la reproducción usa el backend real de Qt Multimedia.

Para una demostración visible, ejecuta:

```powershell
.\.venv\Scripts\python.exe tools\crear_demo.py
.\iniciar.cmd recordings\demo_reacciones.mkv
```

La demo dura 80 segundos y tiene señales sintéticas cerca de 0,5 s, 39–40 s y 79 s. Deben aparecer tres candidatos con los valores iniciales.

Para crear la carpeta ejecutable:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\empaquetar.ps1
```

El permiso de ejecución de esa orden sólo afecta a ese proceso; no cambia la política del sistema. PyInstaller escribe en `build`, `dist` y `temp` dentro del proyecto. Se usa una carpeta portable en lugar de un EXE autoextraíble para evitar descomprimir dependencias grandes en C:. Incluye FFmpeg/FFprobe desde el equipo; revisa sus licencias si vas a redistribuir la carpeta a terceros.

## Algoritmo y límites de la v0.1

Se obtiene RMS por canal y se conserva el canal más intenso para no cancelar señales estéreo de fase opuesta. En cada ventana se compara el nivel con el percentil 35 de un vecindario de ±30 segundos, limitado por una referencia global. La sensibilidad controla el contraste requerido y un suelo mínimo. Las ventanas consecutivas se agrupan en eventos, se priorizan los contrastes mayores y se suprimen candidatos cuyo contexto solape con otro ya elegido. La puntuación 0–100 mide contraste de intensidad; no es una probabilidad, ni una etiqueta de grito o risa. El límite de candidatos por defecto es 100.

La música y los efectos del juego pueden provocar falsos positivos. Reacciones silenciosas o audio constantemente fuerte pueden pasar desapercibidos. La mezcla de más de dos canales se convierte a estéreo; no se separa voz del juego. Se usa el reloj del audio con remuestreo asíncrono para respetar silencios de inicio y discontinuidades. Grabaciones con sincronización dañada, tasas variables, HDR o códecs inusuales necesitan revisión manual.

El motor no depende de servicios externos ni de aceleración GPU. La vista previa también usa decodificación por CPU por defecto: se desactivan los backends de hardware de Qt mediante su configuración documentada. Los trabajos de análisis, sondeo y exportación van en un hilo aparte. Los subprocesos drenan sus salidas y se pueden cancelar incluso si dejan de emitir datos. La interfaz espera la cancelación antes de cerrar, sin abandonar FFmpeg en segundo plano.

Pendiente para versiones futuras: transcripción local, detección semántica de risas/gritos, separación de voz, clips verticales, subtítulos, efectos, CapCut y análisis por lotes de grabaciones. No están implementados en esta versión. Antes de uso habitual conviene probar tus grabaciones reales de varias horas y comprobar calidad, sincronía y compatibilidad del reproductor en tus códecs habituales.

Referencias técnicas: [Qt Multimedia](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaPlayer.html), [configuración de hardware de Qt](https://doc.qt.io/qt-6/advanced-ffmpeg-configuration.html) y [FFmpeg: búsqueda y stream copy](https://www.ffmpeg.org/ffmpeg.html).


## Estado de la publicación

Pre-release de código fuente: no incluye .venv, ejecutables precompilados, dependencias de terceros ni grabaciones o proyectos del autor. El lanzador los obtiene desde sus proveedores oficiales al primer arranque, o puedes prepararlos manualmente siguiendo esta guía. Las 43 pruebas del código renombrado pasaron en Python 3.15.3. El ejecutable renombrado arrancó correctamente en una carpeta aislada, con su propio Python y herramientas FFmpeg/FFprobe locales. La distribución pública de binarios aún requiere revisión de licencias.

## Dependencias de terceros

- [Qt for Python / PySide6](https://doc.qt.io/qtforpython-6/): LGPLv3/GPLv3 o comercial según componente.
- [NumPy](https://numpy.org/): BSD-3-Clause.
- [FFmpeg / FFprobe](https://ffmpeg.org/download.html): revisar licencia de la compilación adquirida ([información de licencias](https://ffmpeg.org/legal.html)).

No se redistribuyen estos binarios en este repositorio. Toda futura distribución portable requerirá revisión de los avisos y obligaciones de las versiones incluidas.

## Licencia

Copyright (C) 2026 noobcoder77-sys. El código propio de Clipper Local se distribuye bajo GNU General Public License v3.0 (GPL-3.0-only). Consulta [LICENSE](LICENSE). Las dependencias externas conservan sus licencias originales.