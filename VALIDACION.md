# Validación de Clipper Local v0.1

> Informe histórico de la versión original del 30 de octubre. El motor conserva su implementación. Consulta al final la validación de la versión renombrada.

Fecha: 30 de octubre de 2026. Windows 11 de 64 bits, Python 3.12.14, PySide6 6.12.0, NumPy 2.5.4 y FFmpeg/FFprobe 9.0.2 existentes en el equipo.

## Pruebas automatizadas

Orden: `probar.cmd -q --junitxml=temp/resultados-pruebas.xml`.

Resultado final: **43 aprobadas en 30,27 segundos**, sin fallos ni pruebas omitidas. `pip check` tampoco detectó dependencias incompatibles.

Cobertura funcional:

- Metadatos, videos cortos, rutas con espacios, acentos, `#` y corchetes.
- Videos sin audio, silencio, intensidad constante, eventos en ambos extremos y picos cercanos.
- Sensibilidad, límite de candidatos, reducción de solapamientos y validación de tiempos.
- Audio con inicio retrasado, pistas independientes y estéreo en fase opuesta.
- Errores de decodificación y de ejecución de FFmpeg.
- Cancelación previa y durante el procesamiento, incluso con un subproceso que no emite salida.
- Drenaje de grandes volúmenes de stderr sin bloqueo.
- Exportación rápida y precisa, exportación sin audio y selección de pista.
- Protección del original, archivos existentes y aparición concurrente de un destino.
- Limpieza de parciales propios tras error o cancelación.
- JSON: guardado, lectura, estados, ajustes, detección de cambios del original y archivos inválidos.
- Interfaz: importación y análisis asíncronos, edición, estados, reproducción, pausa, búsqueda temporal y parada al final del segmento.
- Exportación múltiple desde la interfaz, nombres sin sobrescritura, guardado y reapertura del mismo proyecto.
- Entrega de resultados en el hilo de interfaz y respuesta de la ventana durante el análisis.

Las pruebas de Qt se ejecutan sin una ventana visible. También se abrió la ventana real con la demo, se reprodujo y se ejecutó el análisis desde Windows: aparecieron tres candidatos y fue posible seleccionar uno para revisarlo.

## Demostración

`tools/crear_demo.py` genera `recordings/demo_reacciones.mkv`: 80 segundos, 640×360 a 30 FPS, con eventos sonoros conocidos.

`tools/verificar_demo.py` comprobó el ciclo análisis → detección → proyecto → exportación → sondeo del resultado:

| Resultado | Duración observada | Tamaño |
| --- | --- | --- |
| `exports/demo_preciso.mp4` | 10,432 s | 1.630.853 bytes |
| `exports/demo_rapido.mkv` | 25,216 s | 3.917.345 bytes |
| `projects/demo_revision.json` | Tres candidatos; primero aceptado | JSON con referencia al original |

La diferencia entre el tiempo seleccionado y el archivo exportado refleja granularidad de fotogramas/audio y, en modo rápido, los fotogramas clave. Los resultados fueron sondeados de nuevo y contienen video H.264 y audio.

## Escala y límites

Una envolvente sintética equivalente a cuatro horas (57.600 ventanas) ocupó 230.400 bytes y se procesó en 2,84 segundos para detectar 48 candidatos. Esto mide sólo la detección sobre niveles ya calculados; **no** mide decodificación de cuatro horas, consumo total de memoria, reproducción ni exportación de una grabación larga real.

Falta validar con las grabaciones reales del creador: 1080p60 de varias horas, utilidad de los candidatos, sincronía audiovisual, tasas variables y calidad final en TikTok, Shorts y Reels. No se han implementado transcripción, clasificación de risas/gritos, formato vertical, subtítulos, efectos ni CapCut.

## Correcciones comprobadas

- Publicación en Windows mediante renombrado exclusivo en lugar de enlaces duros que el entorno rechazaba.
- Entrega de señales mediante slots de la ventana y conexiones encoladas explícitas.
- Reutilización de la fuente al reabrir un proyecto del mismo video, evitando una recarga que bloqueaba Qt.
- Resolución de FFmpeg/FFprobe conservada durante la sesión para evitar búsquedas repetidas en PATH.
- Respeto de silencios iniciales, conservación de estéreo en fase opuesta y liberación del reproductor al cerrar.
- Exclusión de una `icuuc.dll` incompatible recogida por PyInstaller desde PATH. El ejecutable usa la API ICU de Windows 11 y pudo abrir su ventana y leer la demo tras esta corrección.

## Revalidación de Clipper Local (26 de diciembre de 2026)

- Entorno independiente, Python 3.15.3, PySide6 6.12.0 y NumPy 2.5.4.
- pip check: sin incompatibilidades.
- pytest: 43 pruebas aprobadas en 21.16 segundos. Se probaron archivos sintéticos, sin usar grabaciones privadas.
- La compilación histórica se copió a una ubicación aislada y arrancó con PATH restringido; conserva sus dependencias portables. El ejecutable renombrado se compiló con PyInstaller 6.22.3 y se abrió en otra carpeta con PATH restringido y datos vacíos. Se verificó la presencia de Python 3.15, FFmpeg y FFprobe propios y la creación de las carpetas locales. No equivale a pruebas de instalación en otra computadora.


## Preparación automática (26 de diciembre de 2026)

- Se descargó y verificó uv, Python, las cuatro dependencias y FFmpeg Essentials desde una carpeta vacía, con PATH limitado a Windows.
- Se comprobó la preparación posterior sin conexión. La aplicación arrancó con el entorno local.
- La demo sintética detectó tres candidatos, guardó y reabrió el proyecto, exportó un MP4 preciso de 10.432 s y un MKV rápido de 25.216 s.
- Al mover la carpeta completa, el entorno se reconstruyó a partir de sus propios archivos y caché con uv en modo sin conexión. Se verificaron las importaciones de NumPy y PySide6 en la nueva ruta.
- No se usaron grabaciones ni datos privados. Falta validar la preparación en otra PC limpia y compatibilidad con otros códecs.
- Revalidación con Windows PowerShell 5.1: detección automática de carpeta trasladada, reconstrucción con caché local y verificación correcta sin Internet.
