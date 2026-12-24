#!/usr/bin/env python3
""""Ping" serie a la placa del UGV: pide el estado ({"T":130}) y mide la respuesta.

No envía órdenes de movimiento.
Uso:  python3 ping_ugv.py [/dev/ttyUSB0]
"""
import json
import sys
import time

import serial

INTENTOS = 4


def esperar_estado(ser, limite=1.0):
    """Devuelve la primera línea de estado ("T":1001) o None si no llega a tiempo."""
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        linea = ser.readline().decode(errors='ignore').strip()
        try:
            dato = json.loads(linea)
        except ValueError:
            continue
        if isinstance(dato, dict) and dato.get('T') == 1001:
            return linea
    return None


def main():
    puerto = sys.argv[1] if len(sys.argv) > 1 else '/dev/ttyUSB0'
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout, ser.write_timeout = puerto, 115200, 0.1, 1
    ser.dtr = ser.rts = False  # para no reiniciar la ESP32
    ser.exclusive = True       # falla si otro programa bloqueó el puerto
    try:
        ser.open()
    except serial.SerialException as e:
        sys.exit(f'No se pudo abrir {puerto}: {e}')

    print(f'PING placa UGV en {puerto} (115200 baudios)')
    tiempos = []
    with ser:
        print("Esperando 10 s a que arranque la ESP32...")
        time.sleep(10.0)
        for n in range(1, INTENTOS + 1):
            ser.reset_input_buffer()
            inicio = time.monotonic()
            ser.write(b'{"T":130}\n')
            respuesta = esperar_estado(ser)
            if respuesta:
                tiempos.append((time.monotonic() - inicio) * 1000)
                print(f'respuesta {n}: tiempo={tiempos[-1]:.1f} ms  {respuesta}')
            else:
                print(f'respuesta {n}: sin respuesta')
            time.sleep(0.5)

    print(f'--- {INTENTOS} enviados, {len(tiempos)} recibidos ---')
    if tiempos:
        print(f'tiempo min/prom/max = {min(tiempos):.1f}/'
              f'{sum(tiempos) / len(tiempos):.1f}/{max(tiempos):.1f} ms')
    sys.exit(0 if tiempos else 1)


if __name__ == '__main__':
    main()
