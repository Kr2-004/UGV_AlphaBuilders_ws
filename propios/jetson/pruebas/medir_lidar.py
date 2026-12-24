#!/usr/bin/env python3
"""Mide la distancia del LiDAR en una dirección. No mueve el robot.

Uso (en el contenedor, con el bringup corriendo):
    python3 medir_lidar.py [distancia_real_m] [etiqueta]

En base_lidar_link el frente del robot está en 270° (el URDF gira el LiDAR 90°).
La distancia real se mide con cinta desde el eje del LiDAR hasta la pared.
"""
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

BARRIDOS = 50
VENTANA = 2.0  # grados a cada lado
DIRECCIONES = {'frente': 270, 'izquierda': 0, 'atras': 90, 'derecha': 180}
CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lidar_distancias.csv')


def sector(msg, centro):
    validos, total = [], 0
    for i, r in enumerate(msg.ranges):
        ang = math.degrees(msg.angle_min + i * msg.angle_increment)
        if abs((ang - centro + 180) % 360 - 180) <= VENTANA:
            total += 1
            if math.isfinite(r) and msg.range_min <= r <= msg.range_max:
                validos.append(r)
    return validos, total


def main():
    real = float(sys.argv[1]) if len(sys.argv) > 1 else None
    etiqueta = sys.argv[2] if len(sys.argv) > 2 else ''
    rclpy.init()
    nodo = rclpy.create_node('medir_lidar')
    barridos = []
    nodo.create_subscription(LaserScan, '/scan', barridos.append, qos_profile_sensor_data)
    limite = time.time() + 20
    while len(barridos) < BARRIDOS and time.time() < limite:
        rclpy.spin_once(nodo, timeout_sec=0.5)
    nodo.destroy_node()
    rclpy.shutdown()
    if not barridos:
        sys.exit('No llegó ningún /scan')

    for nombre, centro in DIRECCIONES.items():
        datos, total = [], 0
        for msg in barridos:
            v, t = sector(msg, centro)
            datos += v
            total += t
        if not datos:
            print(f'{nombre:10s} sin lecturas válidas')
            continue
        print(f'{nombre:10s} mediana {statistics.median(datos):.3f} m, '
              f'desv {statistics.pstdev(datos) * 1000:.1f} mm, '
              f'válidas {100 * len(datos) / total:.0f} %')
        if nombre == 'frente' and real is not None:
            mediana = statistics.median(datos)
            error = (mediana - real) * 1000
            print(f'ERROR frente: {error:+.0f} mm (real {real:.3f} m)')
            nuevo = not os.path.exists(CSV)
            with open(CSV, 'a') as f:
                if nuevo:
                    f.write('fecha_utc,etiqueta,real_m,mediana_m,error_mm,desv_mm,validas_pct,barridos\n')
                f.write(f'{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ},{etiqueta},{real:.3f},'
                        f'{mediana:.3f},{error:+.0f},{statistics.pstdev(datos) * 1000:.1f},'
                        f'{100 * len(datos) / total:.0f},{len(barridos)}\n')


if __name__ == '__main__':
    main()
