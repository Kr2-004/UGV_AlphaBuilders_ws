#!/usr/bin/env python3
"""Ejecuta una misión de inspección a partir de una orden. Mueve SOLO los servos.

Uso (dentro del contenedor, con iniciar_robot.sh corriendo):
    python3 mision.py orden.json

El robot se conduce con el teleop (otra terminal). En cada punto:
  Enter    ya llegué / capturar / pasar al siguiente
  a d w s  mover la cámara antes de capturar
  r        repetir la foto            n  anotar observación
  x        cancelar la misión
"""
import argparse
import hashlib
import json
import math
import os
import time
from datetime import datetime
from types import SimpleNamespace

import rclpy

from captura import AQUI, BOGOTA, NO, Captura

QUIETO_M, QUIETO_GRADOS, QUIETO_S = 0.01, 1.0, 1.5
PASOS = {'a': (-15, 0), 'd': (15, 0), 'w': (0, 10), 's': (0, -10)}


class Cancelada(Exception):
    pass


def ahora():
    return datetime.now(BOGOTA).isoformat(timespec='seconds')


def pedir(texto):
    k = input(texto).strip().lower()
    if k == 'x':
        raise Cancelada
    return k


def esta_quieto(c):
    """True o False según cambie la posición; None si no hay posición."""
    c.girar(2)  # pone al día la posición después de esperar el teclado
    p1, y1 = c.pose()
    c.girar(QUIETO_S)
    p2, y2 = c.pose()
    if p1 == NO or p2 == NO:
        return None
    giro = abs((y2 - y1 + 180) % 360 - 180)
    return math.hypot(p2['x_m'] - p1['x_m'], p2['y_m'] - p1['y_m']) < QUIETO_M and giro < QUIETO_GRADOS


def manifiesto(carpeta):
    """Huella de cada archivo, para que el PC verifique que llegó íntegro."""
    lineas = []
    for nombre in sorted(os.listdir(carpeta)):
        if nombre != 'manifiesto.sha256':
            with open(os.path.join(carpeta, nombre), 'rb') as f:
                lineas.append(f'{hashlib.sha256(f.read()).hexdigest()}  {nombre}\n')
    with open(os.path.join(carpeta, 'manifiesto.sha256'), 'w') as f:
        f.writelines(lineas)


def inspeccionar(c, punto):
    inicio = time.time()
    pedir(f"\nLleva el robot a {punto['point_id']} ({punto.get('elemento', NO)}), suelta el teleop y da Enter. ")
    llegada = ahora()
    while (quieto := esta_quieto(c)) is False:
        pedir('El robot se está moviendo. Detenlo y da Enter. ')
    if quieto is None:
        print('Sin posición: no se puede comprobar que esté quieto; se guardará como "no disponible".')
    c.mover(punto.get('pan', 0), punto.get('tilt', 0), compensar=True)
    while (k := pedir('a d w s para ajustar la cámara, Enter para capturar: ')):
        if k in PASOS:
            c.mover(c.pan + PASOS[k][0], c.tilt + PASOS[k][1])
    while True:
        t0 = time.time()
        c.incompletas = []
        c.capturar('dirigida')
        duracion = time.time() - t0
        k = pedir('Enter para seguir, r repetir, n anotar: ')
        while k == 'n':
            c.nota = input('Observación (qué se ve): ').strip()
            c.evidencias[-1]['observation'] = c.nota or NO
            c.guardar()
            k = pedir('Enter para seguir, r repetir, n anotar: ')
        if k != 'r':
            break
    manifiesto(c.carpeta)
    return {'point_id': punto['point_id'], 'elemento': punto.get('elemento', NO), 'llegada': llegada,
            'quieto_comprobado': quieto is True, 'tiempo_captura_s': round(duracion, 1),
            'tiempo_total_s': round(time.time() - inicio, 1), 'incompleto': c.incompletas or False}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('orden')
    with open(ap.parse_args().orden) as f:
        orden = json.load(f)
    carpeta = os.path.join(AQUI, 'datos', orden['mission_id'])
    if os.path.exists(os.path.join(carpeta, 'mision.json')):
        raise SystemExit(f"La misión {orden['mission_id']} ya existe. Cambia mission_id en la orden.")

    rclpy.init()
    estado = {'mission_id': orden['mission_id'], 'project_id': orden['project_id'],
              'floor_id': orden['floor_id'], 'estado': 'en curso', 'inicio': None, 'fin': None, 'puntos': []}

    def guardar():
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, 'mision.json')
        with open(ruta + '.tmp', 'w') as f:
            json.dump(estado, f, ensure_ascii=False, indent=2)
        os.replace(ruta + '.tmp', ruta)

    c = None
    try:
        for punto in orden['puntos']:
            c = Captura(SimpleNamespace(punto=punto['point_id'], mision=orden['mission_id'],
                                        planta=orden['floor_id'], proyecto=orden['project_id']))
            c.girar(2)
            if c.pub.get_subscription_count() == 0:
                raise SystemExit('ugv_driver no está corriendo (¿iniciar_robot.sh?)')
            if estado['inicio'] is None:
                print(__doc__)
                estado['inicio'] = ahora()
                guardar()
            estado['puntos'].append(inspeccionar(c, punto))
            guardar()
            c.mover(0, 0)
            c.nodo.destroy_node()
        estado['estado'] = ('con tomas incompletas' if any(p['incompleto'] for p in estado['puntos'])
                            else 'completa')
    except (Cancelada, KeyboardInterrupt, EOFError):
        estado['estado'] = 'cancelada'
        if c and os.path.isdir(c.carpeta):
            manifiesto(c.carpeta)
    if estado['inicio']:
        estado['fin'] = ahora()
        guardar()
        print(f"Misión {estado['estado']}: {len(estado['puntos'])} de {len(orden['puntos'])} puntos en {carpeta}")


if __name__ == '__main__':
    main()
