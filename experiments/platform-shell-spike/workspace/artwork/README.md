# Training ward artwork

Original procedural Blender scenery. The scene is fixed across all cases, without patient likeness, measurements, physiological waveforms, diagnosis-dependent details, or identifying data. It is decorative only. The game remains a 2D browser interface; no 3D runtime or assets are downloaded.

- Render source: render_ward.py
- Renderer: Blender 5.2.4 Cycles, CPU, denoising, 24 samples, 1200 x 720.
- Conversion: ffmpeg 8.1, libwebp quality 83.
- ward-room.webp: 31,024 bytes; SHA-256 8603431b7514aa9a222c77c406bde0041de6c70498188e5bd234de19db7268d2.
- The original vector illustration is retained as a fallback if the local image cannot load.
- Reproduce: blender -b -t 6 --python render_ward.py -- ward-room.png
- Convert: ffmpeg -y -i ward-room.png -c:v libwebp -quality 83 ward-room.webp
- No external image, fonts, model, textures, or third-party assets.
