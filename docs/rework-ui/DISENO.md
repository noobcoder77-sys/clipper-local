# Rework visual de Clipper Local: diseño e informe

Rama `rework/ui-claude`, sobre `7af44ea`. Validado el 27 de diciembre de 2026 en Windows 11, con Python 3.15.3 y PySide6 6.12.0. Solo cambia `app/ui`; el motor (`app/core`) queda igual.

## Antes y después

A 1366 × 768, revisando un candidato:

| Antes | Después |
| --- | --- |
| ![Antes](antes/4_revisar_1366x768.png) | ![Después](despues/4_revisar_1366x768.png) |

Pantalla inicial:

| Antes | Después |
| --- | --- |
| ![Antes](antes/1_vacio_1366x768.png) | ![Después](despues/1_vacio_1366x768.png) |

Tamaño mínimo de cada versión (1060 × 720 y 1000 × 520), con un ajuste sin aplicar y un error:

| Antes | Después |
| --- | --- |
| ![Antes](antes/5_error_y_ajuste_1000x520.png) | ![Después](despues/5_error_y_ajuste_1000x520.png) |

En `antes/` y `despues/` hay seis estados: vacío, importado, trabajando, revisar, error con ajuste, y exportado. Cada uno está en tres tamaños.

## Qué cambió

| Problema en la original | Cambio |
| --- | --- |
| Los ajustes de análisis le quitan sitio al video durante toda la revisión | Pestaña Buscar; al terminar el análisis se abre Revisar y exportar |
| Cuatro botones primarios a la vez | Uno por paso. Aplicar se resalta solo si hay cambios pendientes |
| El corte está lejos del reproductor | Inicio, final y Aplicar quedan bajo el video |
| La barra de tiempo no muestra los candidatos | Los dibuja: alto = intensidad, color = estado, marco azul = corte en edición |
| Las flechas del teclado movían la barra, pero no el video | También buscan en el video |
| Al empezar hay una tabla vacía sin explicación | Pantalla para soltar el video, y textos para «sin analizar», «sin resultados» y «sin audio» |
| Progreso y Cancelar siempre visibles | Solo durante una operación |
| Errores y éxitos se ven igual | Color distinto, además del texto |
| La lista se abría del último candidato al primero | Orden ascendente por número |
| Las flechas de los campos numéricos casi no se ven | Flechas propias y texto con margen |
| Mínimo de 1060 × 720, aunque el contenido pide 741 px de alto | Mínimo de 1000 × 520; el contenido pide como máximo 950 × 412 |
| Al importar no se ve el video hasta reproducirlo | Muestra el primer fotograma |

Atajos nuevos: K reproduce, J y L mueven 5 s, I y O marcan el corte, A, D y P cambian el estado.

## Decisiones visuales

- **Grises sin tinte:** no alteran cómo se percibe el color del video.
- **El color solo comunica algo:** estado, foco, progreso o error. Los estados llevan también icono y texto.
- **Botón primario claro:** deja libre el acento para la identidad, aún sin aprobar.
- **Contraste, calculado a mano:** texto 14:1, texto secundario 7:1, borde de controles 3,3:1, «Descartado» sobre fila seleccionada 4,8:1.
- **Iconos SVG propios** en `theme.py`, sin dependencias nuevas.

## Dónde conectar la identidad

`MainWindow._build_brand()` devuelve el widget de la cabecera, hoy el texto «Clipper Local». Los colores `PRIMARY`, `ON_PRIMARY` y `FOCUS` están en `app/ui/theme.py`. El título de la ventana no cambia. La cabecera ya no muestra «v0.1» ni el morado anterior.

## Validación

| Comprobación | Resultado |
| --- | --- |
| `python -m pytest --basetemp=temp/pytest` | 47 aprobadas en 26,07 s: 43 existentes, sin modificar, y 4 nuevas |
| `python -m compileall -q app tests tools` | Sin errores |
| `tools/verificar_demo.py`, solo motor | 3 candidatos; MP4 de 10,400 s y MKV de 25,216 s |
| Flujo desde la ventana, con `tools/capturar_ui.py` | Importa, detecta 3 candidatos en menos de 1 s, recorta y exporta |
| Recorte de 25 a 20 s, modo preciso | El MP4 dura 20,000 s |
| El mismo recorte, modo rápido | El MKV dura 20,224 s; la diferencia es la esperada por los fotogramas clave |
| Tamaños | 1000 × 520, 1366 × 768 y 1920 × 1061 |

Guardar y reabrir proyectos, cancelar y exportar por lotes lo cubren las pruebas existentes.

Para repetirlo, con `.venv/Scripts/python.exe`:

```text
-m pytest --basetemp=temp/pytest
tools/crear_demo.py
tools/capturar_ui.py docs/rework-ui/antes 7af44ea
tools/capturar_ui.py docs/rework-ui/despues
```

## Limitaciones

- Las capturas salen de la ventana real de Qt, pero el fotograma del video se dibuja encima porque `grab()` no incluye esa superficie. Los tamaños se piden por código; Windows limitó el de 1080 px de alto a 1061.
- El tamaño mínimo se comprueba en el script de capturas, no en pytest: el modo offscreen usa fuentes más anchas y allí el contenido pedía 1230 px.
- En las capturas el error es simulado, y el estado «trabajando» usa una tarea de ejemplo.
- No se probó con ratón a mano, con lector de pantalla, con escalas de Windows distintas a la de este equipo, ni arrastrando un archivo real.
- No se probó con grabaciones reales de varias horas ni con el ejecutable empaquetado.
- Al cambiar el estado de varias filas a la vez, la selección vuelve a la fila actual. Ya ocurría en la original.

## Skills y herramientas

| Recurso | Resultado |
| --- | --- |
| `claude-code-setup:claude-automation-recommender` | Usada primero |
| Awesome Design y design-md | No aparecen entre las skills de la sesión; no se instaló nada |
| `taste-skill:design-taste-frontend` | Usada en la segunda ronda, solo sus criterios. Sus scripts son para HTML |
| `frontend-design:frontend-design` | Usada en el primer diseño |
| `ponytail` | Usada, por la configuración global |

Recomendaciones para el repo, sin aplicar: un hook que ejecute `tests/test_ui.py` al editar `app/ui`, y una skill «validar-ui» con los comandos de arriba. Playwright no sirve aquí porque controla navegadores.
