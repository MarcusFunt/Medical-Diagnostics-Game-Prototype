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

## Station artwork
The lab and reasoning desk use the same style, lighting and room scale. Generic blank screens, closed equipment, unlabelled binders and empty capped tubes are decorative, not a depiction of results or patient state.
Reproduce either with: blender -b -t 6 --python render_station.py -- lab output.png (replace lab with desk), followed by the same WebP conversion above. No external assets.
- ward-lab.webp: 26846 bytes, SHA-256 eca161ed88e46f326f59e142eede8c6d794b0d8b3840289c37246e40795dde7b
- ward-desk.webp: 30992 bytes, SHA-256 1517e56f1ad65ea27be87b3fe93fa19e0781b0e76e799e98901402bb5e6b78d9
