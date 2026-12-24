#!/usr/bin/env python3
"""Compara T:13 (actual) con T:1 (corregido). ORUGAS LEVANTADAS."""
import json, time
import serial

ANCHO = 0.141
CASOS = [("avanzar", 0.1, 0.0), ("girar izquierda", 0.0, 1.5),
         ("girar derecha", 0.0, -1.5), ("curva izquierda", 0.1, 0.7)]

ser = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.2)

def enviar(d):
    ser.write((json.dumps(d) + '\n').encode())

def parar():
    for _ in range(5):
        enviar({"T": 1, "L": 0, "R": 0})
        time.sleep(0.05)

def medir(orden):
    ser.reset_input_buffer()
    t0, izq, der = time.monotonic(), [], []
    enviar(orden)
    while time.monotonic() - t0 < 2.5:
        try:
            d = json.loads(ser.readline().decode(errors='ignore'))
            if d.get('T') == 1001 and time.monotonic() - t0 > 1.0:
                izq.append(d['L']); der.append(d['R'])
        except (ValueError, KeyError, AttributeError, TypeError):
            continue
    parar()
    time.sleep(1.5)
    if not izq:
        return "sin datos"
    return f"izq={sum(izq)/len(izq):+.3f}  der={sum(der)/len(der):+.3f}"

try:
    for nombre, x, z in CASOS:
        l, r = x - z * ANCHO / 2, x + z * ANCHO / 2
        input(f"\n{nombre} (esperado izq={l:+.3f} der={r:+.3f}). Enter...")
        print("  T:13 ", medir({"T": "13", "X": x, "Z": z}))
        print("  T:1  ", medir({"T": 1, "L": float(l), "R": float(r)}))
finally:
    parar()
    ser.close()
