# TomaCut v0.2.0-beta · Windows x64

Clipper Local pasa a llamarse **TomaCut**. Esta beta amplía la vista de vídeo y reúne la búsqueda y la revisión en dos pestañas. La línea de tiempo muestra los candidatos, su intensidad y su estado. Puedes ajustar los cortes con el teclado y exportar en MP4 preciso o MKV rápido.

La búsqueda detecta picos de volumen. No analiza imágenes con IA ni identifica por sí sola los mejores momentos. El procesamiento se realiza en tu equipo.

## Instalación

1. Descarga **TomaCut-v0.2.0-beta.zip** y compara su SHA-256 con **TomaCut-v0.2.0-beta.zip.sha256** usando `Get-FileHash .\TomaCut-v0.2.0-beta.zip -Algorithm SHA256` en PowerShell.
2. Extrae todo en una carpeta nueva con permisos de escritura. Abre **Abrir-TomaCut.cmd** con Internet la primera vez para descargar y verificar las dependencias. Esta distribución ligera incluye el código fuente y el instalador local.
3. Después puedes iniciar y editar sin conexión. Para cambiar de ubicación mueve la carpeta completa con el programa cerrado.
4. Si ya usabas Clipper Local, conserva tu instalación anterior y una copia de tus proyectos. Puedes abrir sus JSON y seguir usando **Abrir-Clipper.cmd**.

## Límites de la beta

Los candidatos requieren revisión. El modo rápido depende de fotogramas clave y puede añadir tiempo al principio. La vista previa depende de los códecs disponibles. Comprueba los resultados antes de borrar originales. Consulta README.md para detalles y avisos de terceros.

Código propio bajo GPL-3.0-only. Copyright (C) 2026 noobcoder77-sys.
