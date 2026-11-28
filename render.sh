#!/usr/bin/env bash
# Renderiza el video final (32 s, 1920x1072, 24 fps, en loop) y la imagen fija con el holograma.
# Uso:  ./render.sh            (desde la raíz del repositorio)
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build output

echo "1/5  Preparando imagen y línea de tiempo..."
python3 src/final.py events

echo "2/5  Generando diseño sonoro..."
python3 src/sound.py

echo "3/5  Renderizando fotogramas (2 procesos en paralelo, tarda varios minutos)..."
python3 src/final.py chunk 0 384 build/part1.mp4 &
python3 src/final.py chunk 384 768 build/part2.mp4 &
wait

echo "4/5  Uniendo video y audio..."
printf "file 'part1.mp4'\nfile 'part2.mp4'\n" > build/list.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i build/list.txt -i build/sound.wav \
  -map 0:v -map 1:a -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -shortest -movflags +faststart output/diablo_futurista.mp4

echo "5/5  Imagen fija con holograma..."
python3 src/hologram.py output/diablo_holograma.png
cp build/clean_full.png output/diablo_limpio.png

echo "Listo: output/diablo_futurista.mp4"
