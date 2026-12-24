#!/usr/bin/env python3
"""Mide si las dos orugas giran igual ante la misma orden T:1. ORUGAS LEVANTADAS.
Uso (ROS 2 y app web detenidos): ~/ugv_jetson/ugv-env/bin/python medir_recto.py
Cada medición: una orden T:1, se promedia la velocidad reportada por el ESP32 (T:1001)
entre 1,0 s y 2,5 s, y se frena. Dura menos que el temporizador por defecto (3 s)."""
import json, time, statistics
import serial

REPETICIONES = 3
ser = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.2)


def enviar(d):
    ser.write((json.dumps(d) + '\n').encode())


def parar():
    for _ in range(5):
        enviar({"T": 1, "L": 0, "R": 0})
        time.sleep(0.05)


def medir(l, r):
    ser.reset_input_buffer()
    t0, izq, der = time.monotonic(), [], []
    enviar({"T": 1, "L": l, "R": r})
    while time.monotonic() - t0 < 2.5:
        try:
            d = json.loads(ser.readline().decode(errors='ignore'))
            if d.get('T') == 1001 and time.monotonic() - t0 > 1.0:
                izq.append(d['L'])
                der.append(d['R'])
        except (ValueError, KeyError, AttributeError, TypeError):
            continue
    parar()
    time.sleep(1.5)
    if not izq:
        return None
    return statistics.mean(izq), statistics.mean(der)


CASOS = []
for v in (0.1, 0.2):
    CASOS += [(f"ambas +{v}", v, v), (f"ambas -{v}", -v, -v)]
for v in (0.1, 0.2):
    CASOS += [(f"solo izq +{v}", v, 0.0), (f"solo der +{v}", 0.0, v)]

try:
    print(f"{'caso':16} {'ordenado':>9} | {'izq medida':>10} {'der medida':>10} | {'der/izq':>7}")
    for nombre, l, r in CASOS:
        filas = [medir(l, r) for _ in range(REPETICIONES)]
        filas = [f for f in filas if f]
        if not filas:
            print(f"{nombre:16} sin datos")
            continue
        for i, (a, b) in enumerate(filas):
            rel = f"{b / a:7.2f}" if abs(a) > 0.02 else "    ---"
            print(f"{nombre if i == 0 else '':16} {l if i == 0 else '':>9} | {a:+10.3f} {b:+10.3f} | {rel}")
finally:
    parar()
    ser.close()
