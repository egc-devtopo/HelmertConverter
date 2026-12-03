"""
Script à lancer UNE SEULE FOIS pour convertir icon.svg en icon.png.
Lancer depuis le dossier helmert_converter/ avec Python (pas QGIS).
"""
import subprocess, sys

try:
    from PIL import Image
    import cairosvg
    cairosvg.svg2png(url='icon.svg', write_to='icon.png', output_width=64, output_height=64)
    print("icon.png généré avec cairosvg.")
except ImportError:
    # Fallback: créer un PNG simple avec PIL
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new('RGBA', (64, 64), (41, 128, 185, 255))
        draw = ImageDraw.Draw(img)
        draw.text((16, 10), 'H', fill='white')
        img.save('icon.png')
        print("icon.png généré avec Pillow (basique).")
    except ImportError:
        # Ultra-fallback: créer un PNG minimal valide (bleu 64x64)
        import struct, zlib

        def png_chunk(chunk_type, data):
            c = chunk_type + data
            return struct.pack('>I', len(data)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)

        width, height = 64, 64
        raw = b''
        for y in range(height):
            raw += b'\x00'  # filter type
            for x in range(width):
                # Blue circle background
                dx, dy = x - 32, y - 32
                if dx*dx + dy*dy <= 30*30:
                    raw += bytes([41, 128, 185, 255])  # #2980b9
                else:
                    raw += bytes([0, 0, 0, 0])  # transparent

        compressed = zlib.compress(raw)
        ihdr_data = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)
        png_data = (
            b'\x89PNG\r\n\x1a\n'
            + png_chunk(b'IHDR', ihdr_data)
            + png_chunk(b'IDAT', compressed)
            + png_chunk(b'IEND', b'')
        )
        with open('icon.png', 'wb') as f:
            f.write(png_data)
        print("icon.png généré (cercle bleu basique).")
