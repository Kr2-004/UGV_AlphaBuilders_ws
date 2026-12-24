#!/usr/bin/env python3
"""Orienta la cámara pan-tilt y toma una foto. Mueve SOLO los servos, no las orugas.

Requiere en el contenedor: `ros2 run ugv_bringup ugv_driver` y el nodo usb_cam.
Uso:
    python3 orientar_foto.py <pan_grados> <tilt_grados> <etiqueta>

pan: -90 a 90 (0 = al frente); tilt: -30 a 60 (0 = horizontal, positivo = arriba).
Guarda la foto en fotos_pt/ y la orientación ORDENADA en fotos_pt.csv
(el servo no informa a qué ángulo llegó realmente).
"""
import math
import os
import sys
import time
from datetime import datetime, timezone

import rclpy
from PIL import Image as PILImage
from sensor_msgs.msg import Image, JointState

ESPERA = 2.5  # s para que el servo llegue y la imagen se estabilice
MARGEN = 10  # grados antes del destino desde donde se hace la aproximación
AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.join(AQUI, 'fotos_pt')
CSV = os.path.join(AQUI, 'fotos_pt.csv')


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    pan, tilt, etiqueta = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
    if not (-90 <= pan <= 90 and -30 <= tilt <= 60):
        sys.exit('Fuera de límites: pan -90 a 90, tilt -30 a 60')

    rclpy.init()
    nodo = rclpy.create_node('orientar_foto')
    pub = nodo.create_publisher(JointState, 'ugv/joint_states', 10)
    limite = time.time() + 10
    while pub.get_subscription_count() == 0:
        if time.time() > limite:
            sys.exit('ugv_driver no está corriendo')
        rclpy.spin_once(nodo, timeout_sec=0.2)

    def mover(p, t, espera):
        orden = JointState()
        orden.header.stamp = nodo.get_clock().now().to_msg()
        orden.name = ['pt_base_link_to_pt_link1', 'pt_link1_to_pt_link2']
        orden.position = [math.radians(p), math.radians(t)]
        pub.publish(orden)
        fin = time.time() + espera
        while time.time() < fin:
            rclpy.spin_once(nodo, timeout_sec=0.1)

    # el servo tiene juego: se llega siempre desde la izquierda y desde abajo
    mover(max(pan - MARGEN, -90), max(tilt - MARGEN, -30), ESPERA)
    mover(pan, tilt, ESPERA)

    # se suscribe después de esperar para no tomar un cuadro viejo
    cuadros = []
    nodo.create_subscription(Image, '/image_raw', cuadros.append, 1)
    limite = time.time() + 10
    while len(cuadros) < 3 and time.time() < limite:
        rclpy.spin_once(nodo, timeout_sec=0.5)
    nodo.destroy_node()
    rclpy.shutdown()
    if not cuadros:
        sys.exit('No llegó imagen: ¿está corriendo usb_cam?')

    msg = cuadros[-1]
    ahora = datetime.now(timezone.utc)
    os.makedirs(CARPETA, exist_ok=True)
    archivo = f'{ahora:%Y%m%dT%H%M%SZ}_{etiqueta}.jpg'
    PILImage.frombytes('RGB', (msg.width, msg.height), bytes(msg.data)).save(
        os.path.join(CARPETA, archivo), quality=95)
    nuevo = not os.path.exists(CSV)
    with open(CSV, 'a') as f:
        if nuevo:
            f.write('fecha_utc,etiqueta,pan_ordenado,tilt_ordenado,ancho,alto,archivo\n')
        f.write(f'{ahora:%Y-%m-%dT%H:%M:%SZ},{etiqueta},{pan},{tilt},{msg.width},{msg.height},{archivo}\n')
    print(f'Guardada {archivo} ({msg.width}x{msg.height}), pan {pan}, tilt {tilt}')


if __name__ == '__main__':
    main()
