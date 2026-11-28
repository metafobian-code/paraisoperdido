# Diablo futurista

Reinterpretación futurista de la ilustración de Gustave Doré para *El paraíso perdido* de John Milton (1866). El diablo aparece sentado sobre una pila de chatarra electrónica, mirando su celular. A su lado flota una pantalla holográfica que escribe la cita de Milton.

La imagen base se generó con Qwen. Toda la animación, el holograma y el sonido están hechos con código (Python + OpenCV + ffmpeg), sin IA generativa de video.

▶️ **Verlo en línea (con sonido):** https://metafobian-code.github.io/paraisoperdido/

![Imagen fija](output/diablo_holograma.png)

## Contenido

| Archivo | Descripción |
|---|---|
| `index.html` | Página para ver el video en el navegador. |
| `output/diablo_futurista.mp4` | Video final: 32 s, 1920×1072, 24 fps, con sonido. Se repite en loop sin cortes. |
| `output/diablo_holograma.png` | Imagen fija con la pantalla holográfica (2752×1536). |
| `output/diablo_limpio.png` | Imagen base sin la firma copiada de Doré. |
| `assets/diablo_qwen.png` | Imagen original generada con Qwen (entrada del proceso). |
| `src/` | Código fuente. |
| `fonts/` | Tipografías usadas (Inter Display y DejaVu Sans Mono, con sus licencias). |

## Qué pasa en el video

| Tiempo | Evento |
|---|---|
| 0–1.4 s | El holograma se enciende con un parpadeo y una línea de escaneo. |
| 1.4–13 s | La cita se escribe en el inglés original de Milton, con clics de teclado. |
| ~15 s | Falla de "traducción": el texto se rompe (EN → ES). |
| ~16–19 s | La cita en español aparece decodificándose carácter por carácter. |
| 19–29 s | La cita queda en pantalla con el cursor parpadeando. |
| 29–30 s | El holograma se apaga y el loop vuelve a empezar. |

**Efectos continuos:**
- **El diablo:** LEDs rojos que pulsan en las alas y luz del celular que parpadea.
- **Serpientes:** la serpiente de fibra óptica con pulsos de luz, y tres serpientes de cables trenzados que se arrastran por el suelo.
- **Monitores:** muestran estática, "666" e "INFIERNO".
- **Ambiente:** niebla, ceniza cayendo, brasas y polvo.
- **Fondo:** luces de aviso en la ciudad, drones, un satélite y hologramas urbanos que titilan.
- **Acabado:** grano de película, viñeta y aberración cromática.

## Cómo renderizar

Necesitas Python 3.9 o superior y `ffmpeg` instalado.

```bash
pip install -r requirements.txt
./render.sh
```

Con 2 núcleos, el render completo tarda unos 8–10 minutos. Los archivos intermedios se guardan en `build/`.

**Comandos sueltos** (ejecutar desde la raíz del repositorio):

```bash
python3 src/final.py events               # genera la línea de tiempo (build/events.json, build/snakes.json)
python3 src/final.py preview 6 14 20      # fotogramas de prueba en esos segundos -> build/preview_*.png
python3 src/sound.py                      # audio -> build/sound.wav
python3 src/hologram.py                   # imagen fija -> output/diablo_holograma.png
```

## Estructura del código

- **`src/animate.py`:** efectos base con un ciclo de 8 s (LEDs, luz del celular, serpiente de fibra óptica, hologramas de la ciudad, polvo). También quita la firma.
- **`src/final.py`:** compone el video completo de 32 s: niebla, monitores, luces del cielo, brasas, holograma EN→ES, ceniza y postproducción.
- **`src/final_snakes.py`:** serpientes de cables con movimiento serpentino.
- **`src/sound.py`:** diseño sonoro sintético, también en loop.
- **`src/hologram.py`:** imagen fija con la pantalla holográfica.

## Créditos

- **Obra original:** Gustave Doré, ilustración para *Paradise Lost* (1866), dominio público.
- **Texto:** John Milton, *Paradise Lost* (1667), libro IV, versos 75–78, dominio público. La traducción al español se usa como cita.
- **Tipografías:** [Inter](https://rsms.me/inter/) (SIL Open Font License) y [DejaVu](https://dejavu-fonts.github.io/) (licencia libre). Las licencias están en `fonts/`.
