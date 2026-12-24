#!/usr/bin/env python3
"""Cambia el temporizador de parada del ESP32 (T:136) y mide. ORUGAS LEVANTADAS.
Uso: prueba_heartbeat.py [milisegundos, defecto 500]"""
import json, sys, time
import serial

MS = int(sys.argv[1]) if len(sys.argv) > 1 else 500
ser = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.2)

def enviar(d):
    ser.write((json.dumps(d) + '\n').encode())

def parar():
    for _ in range(5):
        enviar({"T": 1, "L": 0, "R": 0})
        time.sleep(0.05)

try:
    enviar({"T": 136, "cmd": MS})
    time.sleep(1)
    input(f"Temporizador = {MS} ms. Mano en el interruptor y pulsa Enter...")
    ser.reset_input_buffer()
    t0 = time.monotonic()
    enviar({"T": 1, "L": 0.1, "R": 0.1})
    giro, parada = False, None
    while time.monotonic() - t0 < 6:
        try:
            d = json.loads(ser.readline().decode(errors='ignore'))
            if d.get('T') != 1001:
                continue
            v = max(abs(d['L']), abs(d['R']))
        except (ValueError, KeyError, AttributeError, TypeError):
            continue
        t = time.monotonic() - t0
        if v > 0.02:
            giro, parada = True, None
        elif giro and parada is None:
            parada = t
    if not giro:
        print("SIN DATOS: no se detecto giro")
    elif parada is None:
        print("NO SE DETUVO SOLO en 6 s")
    else:
        print(f"Se detuvo solo a los {parada:.2f} s")
finally:
    parar()
    enviar({"T": 136, "cmd": 3000})   # deja el valor original
    time.sleep(0.2)
    ser.close()
