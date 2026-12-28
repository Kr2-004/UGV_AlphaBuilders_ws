#!/usr/bin/env python3
"""Captura periódica durante la prueba continua. Correr en el contenedor con iniciar_robot.sh activo.

Uso: python3 prueba_usb.py <minutos> <mision>. Centra la pan-tilt; no mueve las orugas.
"""
import argparse
import sys
import time

sys.path.insert(0, '/home/ws/UGV_AlphaBuilders_ws/robot')
import rclpy
from captura import Captura

minutos, mision = float(sys.argv[1]), sys.argv[2]
rclpy.init()
c = Captura(argparse.Namespace(punto='P01', mision=mision, planta='oficina', proyecto='Prueba USB'))

limite = time.time() + 180
while not all(c.sensores.get(n, {}).get('ok') for n in ('bringup', 'lidar', 'oak', 'pantilt')):
    if time.time() > limite:
        print('Los sensores no quedaron listos en 3 min:', c.sensores, flush=True)
        break
    c.girar(1)
c.mover(0, 0)

inicio, n = time.time(), 0
while time.time() - inicio < minutos * 60:
    n += 1
    c.capturar('continua')
    r = {k: v['reinicios'] for k, v in c.sensores.items() if isinstance(v, dict)}
    print(f'min {(time.time() - inicio) / 60:.1f} captura {n} reinicios {r} '
          f'V={c.sensores.get("voltaje")}', flush=True)
    c.girar(max(0, inicio + n * 60 - time.time()))
print(f'FIN: {n} capturas, incompletas: {len(c.incompletas)}', c.incompletas, flush=True)
