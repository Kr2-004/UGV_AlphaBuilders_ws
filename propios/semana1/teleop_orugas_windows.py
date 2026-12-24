#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teleoperación de orugas UGV Beast desde Windows 11 (General Driver for Robots Rev1.2).

!!! ADVERTENCIA DE SEGURIDAD !!!
  La PRIMERA prueba hazla con las orugas EN EL AIRE (chasis levantado, sin tocar el suelo).
  Mantén la mano lejos de las orugas. Para parar: ESPACIO, o cierra con Q / Ctrl+C.
  Empieza con velocidad baja y sube poco a poco con las teclas + y -.

INSTRUCCIONES (Windows 11)
  1. Instalar pyserial (una sola vez), en PowerShell:
         py -m pip install pyserial
  2. Conectar la placa por USB-C al puerto marcado "ESP32" y encender con el cargador de 12,6 V.
  3. Ver el puerto COM: Administrador de dispositivos > "Puertos (COM y LPT)"
     (ej. "USB-SERIAL CH340 (COM5)"), o en PowerShell:
         py -m serial.tools.list_ports
  4. Probar SIN hardware:
         py teleop_orugas_windows.py --dry-run
  5. Ejecutar con el robot (orugas en el aire):
         py teleop_orugas_windows.py COM5

Teclas: W adelante | S atrás | A giro izq | D giro der | ESPACIO parar | + / - velocidad | Q salir

Protocolo (JSON por serie, 115200, una línea por orden):
  modo pwm   (por defecto): {"T":11,"L":pwm,"R":pwm}   pwm entero, límite +-255
  modo speed              : {"T":1,"L":m/s,"R":m/s}    usa el encoder (lazo cerrado)
La placa frena sola si no recibe órdenes (heartbeat), por eso la orden se reenvía en bucle.
Nota: la terminal no avisa al soltar una tecla; si no llega la tecla en HOLD segundos, se para.
"""
import argparse
import json
import sys
import time

try:
    import msvcrt  # solo existe en Windows
except ImportError:  # permite probar el dry-run en otros sistemas
    msvcrt = None

PERIOD = 0.1   # s -> reenvío a 10 Hz
HOLD = 0.6     # s sin tecla -> parar (cubre el retardo inicial de repetición de Windows)
PWM_MAX = 255


def leer_tecla():
    """Devuelve una tecla en minúscula o None (no bloqueante)."""
    if msvcrt is None:
        return None
    ultima = None
    while msvcrt.kbhit():          # vaciar el búfer; quedarse con la última
        ch = msvcrt.getwch()
        if ch in ('\x00', '\xe0'):  # teclas especiales (flechas): descartar el 2.º código
            msvcrt.getwch()
            continue
        ultima = ch.lower()
    return ultima


def main():
    ap = argparse.ArgumentParser(description='Teleop orugas UGV Beast (Windows)')
    ap.add_argument('port', nargs='?', help='puerto COM, ej. COM5 (no necesario con --dry-run)')
    ap.add_argument('--baud', type=int, default=115200)
    ap.add_argument('--mode', choices=['pwm', 'speed'], default='pwm',
                    help='pwm: {"T":11} directo (defecto) | speed: {"T":1} en m/s con encoder')
    ap.add_argument('--speed', type=float, default=None,
                    help='velocidad inicial: PWM (defecto 60, máx 255) o m/s (defecto 0.1)')
    ap.add_argument('--dry-run', action='store_true', help='no abre el puerto; imprime el JSON')
    a = ap.parse_args()

    if not a.dry_run and not a.port:
        ap.error('indica el puerto COM (ej. COM5) o usa --dry-run')

    pwm_mode = a.mode == 'pwm'
    if pwm_mode:
        speed = int(a.speed if a.speed is not None else 60)
        speed = max(0, min(PWM_MAX, speed))
        paso, tope = 10, PWM_MAX
    else:
        speed = float(a.speed if a.speed is not None else 0.1)
        speed = max(0.0, min(1.0, speed))
        paso, tope = 0.05, 1.0

    ser = None
    if not a.dry_run:
        try:
            import serial
        except ImportError:
            sys.exit('Falta pyserial. Ejecuta: py -m pip install pyserial')
        # DTR/RTS en False ANTES de abrir, para que no reinicie el ESP32 al conectar
        ser = serial.Serial()
        ser.port = a.port
        ser.baudrate = a.baud
        ser.timeout = 1
        ser.dtr = False
        ser.rts = False
        ser.open()
        time.sleep(0.3)

    def enviar(l, r):
        if pwm_mode:
            d = {"T": 11, "L": int(l), "R": int(r)}
        else:
            d = {"T": 1, "L": round(l, 3), "R": round(r, 3)}
        linea = json.dumps(d, separators=(',', ':'))
        if ser:
            ser.write((linea + '\n').encode())
        else:
            print('[dry-run]', linea)

    print(__doc__.split('Teclas:')[1].split('\n')[0].strip())
    print(f'Modo {a.mode}, velocidad inicial {speed}. ¡Orugas en el aire en la primera prueba!')
    if a.dry_run and msvcrt is None:
        print('(dry-run fuera de Windows: no hay teclado, se envía una secuencia de prueba)')

    direccion = (0, 0)   # (izq, der) en -1/0/1
    t_tecla = 0.0
    secuencia = [(1, 1), (-1, -1), (-1, 1), (1, -1), (0, 0)]  # solo para dry-run sin teclado
    n = 0
    try:
        while True:
            k = leer_tecla()
            if msvcrt is None and a.dry_run:
                if n < len(secuencia) * 3:
                    direccion = secuencia[n // 3]
                    t_tecla = time.monotonic()
                    n += 1
                else:
                    break
            if k == 'q' or k == '\x03':
                break
            if k == ' ':
                direccion = (0, 0)
            elif k == 'w':
                direccion, t_tecla = (1, 1), time.monotonic()
            elif k == 's':
                direccion, t_tecla = (-1, -1), time.monotonic()
            elif k == 'a':
                direccion, t_tecla = (-1, 1), time.monotonic()
            elif k == 'd':
                direccion, t_tecla = (1, -1), time.monotonic()
            elif k in ('+', '='):
                speed = min(tope, speed + paso)
                print(f'velocidad = {speed}')
            elif k in ('-', '_'):
                speed = max(0, speed - paso)
                print(f'velocidad = {speed}')

            if direccion != (0, 0) and time.monotonic() - t_tecla > HOLD:
                direccion = (0, 0)   # tecla soltada -> parar
            enviar(direccion[0] * speed, direccion[1] * speed)
            time.sleep(PERIOD)
    except KeyboardInterrupt:
        pass
    finally:
        # parada garantizada al salir (también ante errores)
        try:
            for _ in range(5):
                enviar(0, 0)
                time.sleep(0.05)
        finally:
            if ser:
                ser.close()
        print('Parado y puerto cerrado.')


if __name__ == '__main__':
    main()
