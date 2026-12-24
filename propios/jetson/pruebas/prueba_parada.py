#!/usr/bin/env python3
"""Prueba del temporizador de parada del ESP32. ORUGAS LEVANTADAS.
Envia UNA orden de movimiento, calla 8 s y mide cuando dejan de girar."""
import json, sys, time
import serial

VEL = 0.1        # m/s, baja
ESPERA = 8.0     # s; pasado esto se envia "parar" siempre

ser = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.2)

def enviar(d):
    ser.write((json.dumps(d) + '\n').encode())

def parar():
    for _ in range(5):
        enviar({"T": 1, "L": 0, "R": 0})
        time.sleep(0.05)

def prueba(nombre, orden):
    time.sleep(5)                      # mas de 3 s sin ordenes
    input(f"\n{nombre}: mano en el interruptor y pulsa Enter...")
    ser.reset_input_buffer()
    t0 = time.monotonic()
    enviar(orden)
    giro, parada = False, None
    while time.monotonic() - t0 < ESPERA:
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
    parar()
    if not giro:
        print("SIN DATOS: no se detecto giro. Anota lo que viste.")
    elif parada is None:
        print(f"NO SE DETUVO SOLO en {ESPERA:.0f} s")
    else:
        print(f"Se detuvo solo a los {parada:.1f} s")

try:
    prueba("A (orden directa T:1, control)", {"T": 1, "L": VEL, "R": VEL})
    prueba("B (orden de ROS T:13)", {"T": "13", "X": VEL, "Z": 0.0})
finally:
    parar()
    ser.close()
