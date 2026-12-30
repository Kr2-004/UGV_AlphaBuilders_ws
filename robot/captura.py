#!/usr/bin/env python3
"""Captura las evidencias de un punto de inspección. Mueve SOLO los servos.

Uso (dentro del contenedor, con iniciar_robot.sh corriendo):
    python3 captura.py P01 --planta "piso 3"

Teclas (letra y Enter):
  a / d  girar pan-tilt a la izquierda / derecha 15°
  w / s  subir / bajar 10°          c  centrar
  p      panorámica (pan -60, 0, 60)
  e      foto dirigida al elemento  t  foto de detalle
  b      barrido automático (pan -60 a 60, tilt 0 y 30); Ctrl+C lo detiene
  o      obstáculo o hueco: pide el caso y las medidas y toma la foto
  n      anotar observación
  g      guardar y pasar al siguiente punto (P01 -> P02)
  q      terminar y salir
"""
import argparse
import json
import math
import os
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import rclpy
from PIL import Image as PILImage
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CompressedImage, Image, JointState, LaserScan
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

BOGOTA = timezone(timedelta(hours=-5))
AQUI = os.path.dirname(os.path.abspath(__file__))
NO = 'no disponible'
INTENTOS = 3
ESPERA_RECUPERACION = 45  # s
BARRIDO_PAN, BARRIDO_TILT = (-60, -30, 0, 30, 60), (0, 30)
# dato que se pide -> programa que lo entrega
FUENTE = {'pantilt': 'pantilt', 'oak_color': 'oak', 'oak_profundidad': 'oak', 'lidar': 'lidar'}


def anotar(carpeta, texto):
    """Una línea en captura.log de la misión: qué se hizo y qué falló."""
    with open(os.path.join(carpeta, '..', 'captura.log'), 'a') as f:
        f.write(f'{datetime.now(BOGOTA):%H:%M:%S} {os.path.basename(carpeta)} {texto}\n')


class Captura:
    def __init__(self, a):
        self.a = a
        self.nodo = rclpy.create_node('captura')
        self.pub = self.nodo.create_publisher(JointState, 'ugv/joint_states', 10)
        self.tf = Buffer()
        self.oyente = TransformListener(self.tf, self.nodo)
        self.pan = self.tilt = 0.0
        self.sensores = {}
        self.incompletas = []
        self.nodo.create_subscription(String, '/estado_sensores',
                                      lambda m: setattr(self, 'sensores', json.loads(m.data)), 10)
        self.abrir(a.punto)

    def abrir(self, punto):
        """Empieza o retoma un punto."""
        a = self.a
        a.punto = punto
        self.incompletas = []
        self.nota = ''
        self.carpeta = os.path.join(AQUI, 'datos', a.mision, a.punto)
        os.makedirs(self.carpeta, exist_ok=True)
        self.json = os.path.join(self.carpeta, 'evidencias.json')
        self.evidencias = []
        if os.path.exists(self.json):  # repetir un punto no borra lo anterior
            with open(self.json) as f:
                self.evidencias = json.load(f)

    def girar(self, segundos):
        fin = time.time() + segundos
        while time.time() < fin:
            rclpy.spin_once(self.nodo, timeout_sec=0.1)

    def mover(self, pan, tilt, compensar=False):
        pan, tilt = max(-90, min(90, pan)), max(-30, min(60, tilt))
        # el servo tiene juego: en la panorámica se llega desde la izquierda y desde abajo;
        # al apuntar a mano es un solo movimiento
        previo = [(max(pan - 10, -90), max(tilt - 10, -30))] if compensar else []
        for p, t in previo + [(pan, tilt)]:
            orden = JointState()
            orden.name = ['pt_base_link_to_pt_link1', 'pt_link1_to_pt_link2']
            orden.position = [math.radians(p), math.radians(t)]
            self.pub.publish(orden)
            self.girar(1.5)
        self.pan, self.tilt = pan, tilt
        print(f'pan {pan:.0f}°, tilt {tilt:.0f}°')

    def uno(self, tipo, topico, cuantos=1, qos=qos_profile_sensor_data):
        """Espera mensajes nuevos de un tópico y devuelve el último."""
        llegados = []
        sub = self.nodo.create_subscription(tipo, topico, llegados.append, qos)
        limite = time.time() + 10
        while len(llegados) < cuantos and time.time() < limite:
            rclpy.spin_once(self.nodo, timeout_sec=0.2)
        self.nodo.destroy_subscription(sub)
        return llegados[-1] if llegados else None

    def pose(self):
        for marco in ('map', 'odom'):
            try:
                t = self.tf.lookup_transform(marco, 'base_footprint', Time()).transform
            except TransformException:
                continue
            q = t.rotation
            yaw = math.degrees(math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z)))
            return {'sistema': marco, 'x_m': round(t.translation.x, 3),
                    'y_m': round(t.translation.y, 3)}, round(yaw, 1)
        return NO, NO

    def esperar(self, nombres):
        """Espera a que el vigilante dé por buenos los programas indicados."""
        self.girar(2)  # da tiempo a que el vigilante note la caída
        limite = time.time() + ESPERA_RECUPERACION
        while time.time() < limite:
            if all(self.sensores.get(n, {}).get('ok') for n in nombres):
                self.girar(2)
                return True
            self.girar(1)
        return False

    def barrido(self):
        """Recorre las posiciones de la pan-tilt y captura en cada una."""
        t0 = time.time()
        total = len(BARRIDO_PAN) * len(BARRIDO_TILT)
        for tilt in BARRIDO_TILT:
            for pan in BARRIDO_PAN:
                self.mover(pan, tilt, compensar=True)
                self.capturar(f'barrido_pan{pan:+d}_tilt{tilt:+d}')
        self.mover(0, 0)
        print(f'Barrido de {total} posiciones en {time.time() - t0:.0f} s')

    def capturar(self, tipo, extra=None):
        t0 = time.time()
        ahora = datetime.now(BOGOTA)
        base = f'{self.a.punto}_{ahora:%Y%m%dT%H%M%S}_{tipo}'
        ruta = lambda sufijo: os.path.join(self.carpeta, base + sufijo)
        archivos = {k: NO for k in FUENTE}

        for intento in range(1, INTENTOS + 1):
            faltan = [k for k, v in archivos.items() if v == NO]
            if 'pantilt' in faltan:
                pt = self.uno(Image, '/image_raw', 3, qos=1)  # fiable: la imagen es grande
                if pt:
                    PILImage.frombytes('RGB', (pt.width, pt.height), bytes(pt.data)).save(
                        ruta('_pantilt.jpg'), quality=95)
                    archivos['pantilt'] = base + '_pantilt.jpg'
            if 'oak_color' in faltan:
                color = self.uno(CompressedImage, '/oak/rgb/image_raw/compressed')
                if color:
                    with open(ruta('_oak.jpg'), 'wb') as f:
                        f.write(bytes(color.data))
                    archivos['oak_color'] = base + '_oak.jpg'
            if 'oak_profundidad' in faltan:
                prof = self.uno(Image, '/oak/stereo/image_raw')
                if prof:
                    d = np.frombuffer(prof.data, np.uint16).reshape(prof.height, prof.width)
                    PILImage.fromarray(d.copy()).save(ruta('_profundidad.png'))
                    archivos['oak_profundidad'] = base + '_profundidad.png'
            if 'lidar' in faltan:
                scan = self.uno(LaserScan, '/scan')
                if scan:
                    with open(ruta('_lidar.json'), 'w') as f:
                        json.dump({'angulo_min': scan.angle_min, 'angulo_inc': scan.angle_increment,
                                   'rangos_m': [round(r, 3) if math.isfinite(r) else None for r in scan.ranges]}, f)
                    archivos['lidar'] = base + '_lidar.json'

            faltan = [k for k, v in archivos.items() if v == NO]
            if not faltan or intento == INTENTOS:
                break
            print(f'Falta {", ".join(faltan)}. Esperando a que se recupere (intento {intento + 1} de {INTENTOS})...')
            if not self.esperar({FUENTE[k] for k in faltan}):
                print('No se recuperó a tiempo.')
            self.mover(self.pan, self.tilt)  # por si el reinicio movió la cámara

        posicion, yaw = self.pose()
        self.evidencias.append({
            'project_id': self.a.proyecto,
            'floor_id': self.a.planta,
            'mission_id': self.a.mision,
            'point_id': self.a.punto,
            'element_id': NO,
            'tipo_foto': tipo,
            'timestamp': ahora.isoformat(timespec='seconds'),
            'position': posicion,
            'orientation': {'robot_yaw_grados': yaw, 'pan_ordenado_grados': self.pan,
                            'tilt_ordenado_grados': self.tilt},
            'rgb_image': archivos['pantilt'],
            'rgb_image_oak': archivos['oak_color'],
            'depth_image': archivos['oak_profundidad'],
            'depth_unidad': 'mm (0 = sin dato)',
            'lidar_scan': archivos['lidar'],
            'source': 'robot',
            'sensor_id': ['pantilt', 'oak-d-lite', 'lidar-d500'],
            'observation': self.nota or NO,
            **(extra or {}),
        })
        self.guardar()
        faltan = [k for k, v in archivos.items() if v == NO]
        anotar(self.carpeta, f'{tipo}: {time.time() - t0:.1f} s, intentos {intento}, '
               f'faltan: {", ".join(faltan) or "nada"}')
        print(f'Guardado {base} en {time.time() - t0:.1f} s. Posición: {posicion}')
        if faltan:
            self.incompletas.append(f'{tipo}: sin {", ".join(faltan)}')
            print('\a*** TOMA INCOMPLETA ***  sin datos de:', ', '.join(faltan))
            print('No dejes el punto: repite la foto. Si sigue igual, reinicia iniciar_robot.sh.')

    def guardar(self):
        with open(self.json, 'w') as f:
            json.dump(self.evidencias, f, ensure_ascii=False, indent=2)


def guardar_mapa(salida):
    """Guarda el mapa del SLAM junto a las capturas; cada punto lo actualiza."""
    try:
        ok = subprocess.run(['ros2', 'run', 'nav2_map_server', 'map_saver_cli', '-f', salida],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=40).returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    print('Mapa guardado.' if ok else '*** No se pudo guardar el mapa (queda grabado el recorrido) ***')
    return ok


def siguiente(punto):
    """P01 -> P02; si el nombre no acaba en número, le añade -2."""
    m = re.search(r'\d+$', punto)
    if not m:
        return punto + '-2'
    return punto[:m.start()] + str(int(m.group()) + 1).zfill(len(m.group()))


def cerrar_punto(c):
    ok = guardar_mapa(os.path.join(os.path.dirname(c.carpeta), 'mapa'))
    anotar(c.carpeta, 'mapa guardado' if ok else 'NO se pudo guardar el mapa')
    print(f'{len(c.evidencias)} evidencias en {c.carpeta}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('punto')
    ap.add_argument('--planta', default=NO)
    ap.add_argument('--mision', default=f'TE-{datetime.now(BOGOTA):%Y%m%d}')
    ap.add_argument('--proyecto', default='Thomas Edison')
    a = ap.parse_args()
    rclpy.init()
    c = Captura(a)
    c.girar(2)
    if c.pub.get_subscription_count() == 0:
        raise SystemExit('ugv_driver no está corriendo (¿iniciar_robot.sh?)')
    c.mover(0, 0)
    print(__doc__)
    pasos = {'a': (-15, 0), 'd': (15, 0), 'w': (0, 10), 's': (0, -10)}
    while True:
        k = input(f'[{a.punto}] > ').strip().lower()
        if k == 'q':
            if c.incompletas:
                print('Tomas incompletas en este punto:', *c.incompletas, sep='\n  ')
                if input('¿Salir igual? (s/n) ').strip().lower() != 's':
                    continue
            break
        if k == 'g':
            if c.incompletas:
                print('Tomas incompletas en este punto:', *c.incompletas, sep='\n  ')
                if input('¿Pasar igual? (s/n) ').strip().lower() != 's':
                    continue
            c.mover(0, 0)
            cerrar_punto(c)
            c.abrir(siguiente(a.punto))
            print(f'Ahora en {a.punto}. Mueve el robot y sigue.')
        elif k in pasos:
            c.mover(c.pan + pasos[k][0], c.tilt + pasos[k][1])
        elif k == 'c':
            c.mover(0, 0)
        elif k == 'p':
            for pan in (-60, 0, 60):
                c.mover(pan, c.tilt, compensar=True)
                c.capturar(f'panoramica{pan:+d}')
            c.mover(0, c.tilt)
        elif k == 'e':
            c.capturar('dirigida')
        elif k == 't':
            c.capturar('detalle')
        elif k == 'b':
            try:
                c.barrido()
            except KeyboardInterrupt:
                print('\nBarrido detenido; lo capturado queda guardado.')
                c.mover(0, 0)
        elif k == 'o':
            caso = input('Caso (p. ej. escombro, cable, borde de losa): ').strip()
            if not caso:
                print('Sin caso no se toma la foto.')
                continue
            c.capturar('obstaculo', {
                'caso': caso,
                'distancia_real_cm': input('Distancia desde el frente del robot, cm: ').strip() or NO,
                'altura_o_profundidad_cm': input('Altura o profundidad real, cm: ').strip() or NO})
        elif k == 'n':
            c.nota = input('Observación (qué se ve): ').strip()
            for ev in c.evidencias:
                ev['observation'] = c.nota or NO
            c.guardar()
    c.mover(0, 0)
    cerrar_punto(c)


if __name__ == '__main__':
    main()
