#!/usr/bin/env python3
"""Mide la profundidad de la OAK-D Lite en el centro de la imagen. No mueve el robot.

Uso (en el contenedor, con oak_d_lite.launch.py corriendo):
    python3 medir_oak.py <distancia_real_m> <etiqueta> [altura]

altura: posición vertical de la zona medida, 0 = arriba, 1 = abajo (0.5 = centro).
La imagen *_zona.jpg muestra el recuadro medido: comprobar que cae en el objetivo.

La distancia real se mide desde el frente de la OAK-D hasta la pared.
Guarda el resumen en oak_distancias.csv y, en oak_capturas/, la foto de color
y la profundidad (PNG de 16 bits, en milímetros; 0 = sin dato).
"""
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import rclpy
import io

from PIL import Image as PILImage
from PIL import ImageDraw
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image

CUADROS = 30
ZONA = 0.10  # fracción central de ancho y alto que se mide
AQUI = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(AQUI, 'oak_distancias.csv')
CAPTURAS = os.path.join(AQUI, 'oak_capturas')


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    real, etiqueta = float(sys.argv[1]), sys.argv[2]
    altura = float(sys.argv[3]) if len(sys.argv) == 4 else 0.5
    rclpy.init()
    nodo = rclpy.create_node('medir_oak')
    prof, color = [], []
    nodo.create_subscription(Image, '/oak/stereo/image_raw', prof.append, qos_profile_sensor_data)
    nodo.create_subscription(CompressedImage, '/oak/rgb/image_raw/compressed', color.append,
                             qos_profile_sensor_data)
    limite = time.time() + 30
    while (len(prof) < CUADROS or not color) and time.time() < limite:
        rclpy.spin_once(nodo, timeout_sec=0.5)
    nodo.destroy_node()
    rclpy.shutdown()
    if not prof:
        sys.exit('No llegó profundidad: ¿está corriendo oak_d_lite.launch.py?')

    zonas = []
    for msg in prof:
        d = np.frombuffer(msg.data, np.uint16).reshape(msg.height, msg.width)
        h, w = int(msg.height * ZONA / 2), int(msg.width * ZONA / 2)
        cy = min(max(int(msg.height * altura), h), msg.height - h)
        cx = msg.width // 2
        zonas.append(d[cy - h:cy + h, cx - w:cx + w])
    z = np.stack(zonas)
    validos = z[z > 0] / 1000.0
    validas_pct = 100 * validos.size / z.size
    if not validos.size:
        sys.exit('Sin datos de profundidad en el centro (0 % válidas). Anótalo.')
    mediana = float(np.median(validos))
    desv = float(np.std(validos)) * 1000
    error = (mediana - real) * 1000
    print(f'resolución {prof[0].width}x{prof[0].height}, cuadros {len(prof)}')
    print(f'mediana {mediana:.3f} m, desv {desv:.1f} mm, válidas {validas_pct:.0f} %')
    print(f'ERROR: {error:+.0f} mm ({100 * error / 1000 / real:+.1f} %) (real {real:.3f} m)')

    os.makedirs(CAPTURAS, exist_ok=True)
    ahora = datetime.now(timezone.utc)
    base = os.path.join(CAPTURAS, f'{ahora:%Y%m%dT%H%M%SZ}_{etiqueta}')
    ultimo = prof[-1]
    PILImage.fromarray(np.frombuffer(ultimo.data, np.uint16).reshape(ultimo.height, ultimo.width)
                       .astype(np.uint16)).save(base + '_profundidad.png')
    if color:
        with open(base + '_color.jpg', 'wb') as f:
            f.write(bytes(color[-1].data))
        img = PILImage.open(io.BytesIO(bytes(color[-1].data))).convert('RGB')
        cy = min(max(altura, ZONA / 2), 1 - ZONA / 2) * img.height
        dx, dy = img.width * ZONA / 2, img.height * ZONA / 2
        ImageDraw.Draw(img).rectangle(
            [img.width / 2 - dx, cy - dy, img.width / 2 + dx, cy + dy], outline=(255, 0, 0), width=4)
        img.save(base + '_zona.jpg')
    nuevo = not os.path.exists(CSV)
    with open(CSV, 'a') as f:
        if nuevo:
            f.write('fecha_utc,etiqueta,real_m,mediana_m,error_mm,desv_mm,validas_pct,cuadros,altura\n')
        f.write(f'{ahora:%Y-%m-%dT%H:%M:%SZ},{etiqueta},{real:.3f},{mediana:.3f},'
                f'{error:+.0f},{desv:.1f},{validas_pct:.0f},{len(prof)},{altura:.2f}\n')
    print(f'Guardado: {base}_*')


if __name__ == '__main__':
    main()
