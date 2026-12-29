#!/usr/bin/env python3
"""Compara el rumbo de /odom, /fusion/a y /fusion/b en cada giro con el ángulo medido con las paredes.
Uso (con la reproducción en marcha): evaluar.py giros.jsonl segundos [args de ROS]. Ctrl+C o fin: imprime."""
import json
import math
import sys
import time

import rclpy
from nav_msgs.msg import Odometry
from std_msgs.msg import Float32MultiArray

rclpy.init()
n = rclpy.create_node('fusion_evaluar')
reales = [json.loads(l)['lidar'] for l in open(sys.argv[1])]
rumbo, hist, enc = {}, {k: [] for k in ('odom', 'a', 'b')}, []


def t():
    return n.get_clock().now().nanoseconds * 1e-9


def guarda(k, m):
    y = math.degrees(2 * math.atan2(m.pose.pose.orientation.z, m.pose.pose.orientation.w))
    if k in rumbo:
        y = rumbo[k] + (y - rumbo[k] + 180) % 360 - 180
    rumbo[k] = y
    hist[k].append((t(), y))


for k, topico in (('odom', '/odom'), ('a', '/fusion/a'), ('b', '/fusion/b')):
    n.create_subscription(Odometry, topico, lambda m, k=k: guarda(k, m), 50)
n.create_subscription(Float32MultiArray, '/odom/odom_raw', lambda m: enc.append((t(), *m.data)), 50)
fin = time.monotonic() + float(sys.argv[2])
try:
    while time.monotonic() < fin:
        rclpy.spin_once(n, timeout_sec=0.05)
except KeyboardInterrupt:
    pass
tramos = []  # [inicio, fin, izq0, der0, izq1, der1]
for a, b in zip(enc, enc[1:]):
    if a[1:] != b[1:]:
        if tramos and b[0] - tramos[-1][1] < 1.5:
            tramos[-1][1], tramos[-1][4:] = b[0], b[1:]
        else:
            tramos.append([b[0], b[0], *a[1:], *b[1:]])
giros = [x for x in tramos if (x[4] - x[2]) * (x[5] - x[3]) < 0 and abs((x[5] - x[3]) - (x[4] - x[2])) > 0.2]
print(f'giros encontrados: {len(giros)} (medidos: {len(reales)})')


def en(k, instante):
    v = [y for s, y in hist[k] if s <= instante]
    return v[-1] if v else float('nan')


errores = {k: [] for k in hist}
for g, real in zip(giros, reales):
    fila = []
    for k in hist:
        e = en(k, g[1] + 1.2) - en(k, g[0] - 0.4) - real
        errores[k].append(e)
        fila.append(f'{k} {e:+5.1f}')
    print(f'real {real:8.1f}   error: ' + '  '.join(fila))
for k, e in errores.items():
    if e:
        print(f'{k}: error medio absoluto {sum(map(abs, e)) / len(e):.2f}°, máximo {max(map(abs, e)):.2f}°')
