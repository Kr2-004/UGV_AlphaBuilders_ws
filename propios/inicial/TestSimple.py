#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teleoperación de orugas UGV Beast desde Ubuntu/Linux (General Driver for Robots Rev1.2).

!!! ADVERTENCIA DE SEGURIDAD !!!
  La PRIMERA prueba hazla con las orugas EN EL AIRE (chasis levantado, sin tocar el suelo).
  Mantén la mano lejos de las orugas. Para parar: ESPACIO, o cierra con Q / Ctrl+C.
  Empieza con velocidad baja y sube poco a poco con las teclas + y -.

Teclas: W adelante | S atrás | A giro izq | D giro der | ESPACIO parar | + / - velocidad | Q salir

Protocolo (JSON por serie, 115200, una línea por orden):
  modo pwm   (por defecto): {"T":11,"L":pwm,"R":pwm}   pwm entero, límite +-255
  modo speed              : {"T":1,"L":m/s,"R":m/s}    usa el encoder (lazo cerrado)
La placa frena sola si no recibe órdenes (heartbeat), por eso la orden se reenvía en bucle.
Nota: la terminal no avisa al soltar una tecla; si no llega la tecla en HOLD segundos, se para.
"""
import argparse
import json
import os
import re
import select
import signal
import sys
import termios
import time
import tty

PERIOD = 0.1   # s -> reenvío a 10 Hz
HOLD = 0.6     # s sin tecla -> parar (cubre el retardo inicial de repetición del teclado)
PWM_MAX = 255


def leer_tecla():
    """Devuelve la tecla pulsada en minúscula o None (no bloqueante).

    Lee con os.read para no dejar bytes en el búfer de sys.stdin. Si llegan varias
    teclas juntas, ESPACIO y Q tienen prioridad; si no, gana la última.
    """
    fd = sys.stdin.fileno()
    datos = b''
    while select.select([fd], [], [], 0)[0]:
        try:
            trozo = os.read(fd, 1024)
        except OSError:  # terminal cerrada
            break
        if not trozo:
            break
        datos += trozo
    # quitar las secuencias de escape completas (flechas, F1...)
    texto = re.sub(r'\x1b(?:[\[O][0-9;]*[A-Za-z~])?', '', datos.decode(errors='ignore')).lower()
    for urgente in (' ', 'q'):
        if urgente in texto:
            return urgente
    return texto[-1] if texto else None


def interrumpir(signum, frame):
    """Cierre de terminal o kill: salir por el mismo camino que Ctrl+C."""
    raise KeyboardInterrupt


def main():
    ap = argparse.ArgumentParser(description='Teleop orugas UGV Beast (Ubuntu)')
    ap.add_argument('port', nargs='?', help='puerto, ej. /dev/ttyUSB0 (no necesario con --dry-run)')
    ap.add_argument('--baud', type=int, default=115200)
    ap.add_argument('--mode', choices=['pwm', 'speed'], default='pwm',
                    help='pwm: {"T":11} directo (defecto) | speed: {"T":1} en m/s con encoder')
    ap.add_argument('--speed', type=float, default=None,
                    help='velocidad inicial: PWM (defecto 60, máx 255) o m/s (defecto 0.1)')
    ap.add_argument('--dry-run', action='store_true', help='no abre el puerto; imprime el JSON')
    a = ap.parse_args()

    if not a.dry_run and not a.port:
        ap.error('indica el puerto (ej. /dev/ttyUSB0) o usa --dry-run')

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
            sys.exit('Falta pyserial. Ejecuta: sudo apt install python3-serial')
        # DTR/RTS en False ANTES de abrir, para que no reinicie el ESP32 al conectar
        ser = serial.Serial()
        ser.port = a.port
        ser.baudrate = a.baud
        ser.timeout = 1
        ser.dtr = False
        ser.rts = False
        try:
            ser.open()
        except serial.SerialException as e:
            sys.exit(f'No se pudo abrir {a.port}: {e}\n'
                     '¿Estás en el grupo dialout (sudo usermod -aG dialout $USER y reiniciar sesión)?')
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
            print('[dry-run]', linea, end='\r\n')

    interactivo = sys.stdin.isatty()
    viejo = termios.tcgetattr(sys.stdin) if interactivo else None

    print(__doc__.split('Teclas:')[1].split('\n')[0].strip(), end='\r\n')
    print(f'Modo {a.mode}, velocidad inicial {speed}. Orugas en el aire en la primera prueba!',
          end='\r\n')
    if not interactivo:
        if not a.dry_run:
            sys.exit('Se necesita una terminal interactiva para leer el teclado.')
        print('(sin teclado interactivo: se envía una secuencia de prueba)')

    direccion = (0, 0)   # (izq, der) en -1/0/1
    t_tecla = 0.0
    secuencia = [(1, 1), (-1, -1), (-1, 1), (1, -1), (0, 0)]  # solo dry-run sin terminal
    n = 0
    try:
        signal.signal(signal.SIGHUP, interrumpir)
        signal.signal(signal.SIGTERM, interrumpir)
        if interactivo:
            tty.setcbreak(sys.stdin.fileno())
        while True:
            k = leer_tecla() if interactivo else None
            if not interactivo:
                if n < len(secuencia) * 3:
                    direccion = secuencia[n // 3]
                    t_tecla = time.monotonic()
                    n += 1
                else:
                    break
            if k == 'q':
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
                print(f'velocidad = {speed}', end='\r\n')
            elif k in ('-', '_'):
                speed = max(0, speed - paso)
                print(f'velocidad = {speed}', end='\r\n')

            if direccion != (0, 0) and time.monotonic() - t_tecla > HOLD:
                direccion = (0, 0)   # tecla soltada -> parar
            enviar(direccion[0] * speed, direccion[1] * speed)
            time.sleep(PERIOD)
    except KeyboardInterrupt:
        pass
    finally:
        # parada al salir (Q, Ctrl+C, errores, cierre de terminal o kill)
        for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, signal.SIG_IGN)  # que nada interrumpa la parada
        try:
            for _ in range(5):
                enviar(0, 0)
                time.sleep(0.05)
        finally:
            if ser:
                ser.close()
            if viejo is not None:
                try:
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, viejo)
                except termios.error:
                    pass  # la terminal ya no existe
        try:
            print('Parado y puerto cerrado.')
        except OSError:
            pass


if __name__ == '__main__':
    main()