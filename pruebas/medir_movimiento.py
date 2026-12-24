#!/usr/bin/env python3
"""Lecturas de IMU y encoders, recorridos de 1 m y giros de 90°.

Requiere en el contenedor: `ros2 launch ugv_bringup bringup_lidar.launch.py`.
Uso:
    python3 medir_movimiento.py lecturas     (60 s, NO mueve)
    python3 medir_movimiento.py avanzar      (1 m a 0,1 m/s)
    python3 medir_movimiento.py izquierda    (giro de 90°)
    python3 medir_movimiento.py derecha      (giro de 90°)

El robot solo se mueve después de presionar Enter. Ctrl+C lo detiene.
El avance se corta con los encoders y el giro con el giroscopio.
"""
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone

import rclpy
from geometry_msgs.msg import Twist
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Float32MultiArray

DISTANCIA = 1.0       # m
VELOCIDAD = 0.10      # m/s
ANGULO = 90.0         # grados
W = 1.4               # rad/s (unos 0,1 m/s en cada oruga)
LIBRE_PARA_AVANZAR = 1.4  # m desde el LiDAR
FRENO_FRENTE = 0.30       # m: si algo aparece más cerca, para
AQUI = os.path.dirname(os.path.abspath(__file__))


class Robot:
    def __init__(self):
        self.nodo = rclpy.create_node('medir_movimiento')
        self.pub = self.nodo.create_publisher(Twist, 'cmd_vel', 10)
        self.odo = None          # (izq, der) en m
        self.t_odo = 0.0
        self.n_odo = 0
        self.gz = []             # (t, rad/s)
        self.acc = []
        self.frente = None
        self.nodo.create_subscription(Float32MultiArray, 'odom/odom_raw', self._odo, qos_profile_sensor_data)
        self.nodo.create_subscription(Imu, 'imu/data_raw', self._imu, qos_profile_sensor_data)
        self.nodo.create_subscription(LaserScan, 'scan', self._scan, qos_profile_sensor_data)

    def _odo(self, m):
        self.odo, self.t_odo = (m.data[0], m.data[1]), time.time()
        self.n_odo += 1

    def _imu(self, m):
        self.gz.append((time.time(), m.angular_velocity.z))
        a = m.linear_acceleration
        self.acc.append(math.sqrt(a.x ** 2 + a.y ** 2 + a.z ** 2))

    def _scan(self, m):
        # el frente está en 270° del LiDAR; sector de ±20°
        v = [r for i, r in enumerate(m.ranges)
             if math.isfinite(r) and r > m.range_min
             and abs((math.degrees(m.angle_min + i * m.angle_increment) - 270 + 180) % 360 - 180) <= 20]
        self.frente = min(v) if v else None

    def girar_spin(self, segundos):
        fin = time.time() + segundos
        while time.time() < fin:
            rclpy.spin_once(self.nodo, timeout_sec=0.02)

    def orden(self, v=0.0, w=0.0):
        t = Twist()
        t.linear.x, t.angular.z = float(v), float(w)
        self.pub.publish(t)

    def parar(self):
        for _ in range(5):
            self.orden()
            time.sleep(0.05)


def integrar(muestras, sesgo):
    """Ángulo en grados a partir de (t, rad/s)."""
    total = sum((w - sesgo) * (t - t0) for (t0, _), (t, w) in zip(muestras, muestras[1:]))
    return math.degrees(total)


def guardar(nombre, cabecera, fila):
    ruta = os.path.join(AQUI, nombre)
    nuevo = not os.path.exists(ruta)
    with open(ruta, 'a') as f:
        if nuevo:
            f.write(cabecera + '\n')
        f.write(fila + '\n')


def pedir(texto):
    while True:
        r = input(texto).strip().replace(',', '.')
        if not r:
            return ''
        try:
            return float(r)
        except ValueError:
            print('Escribe un número, o Enter para dejarlo vacío.')


def lecturas(robot):
    print('Midiendo 60 s. No toques el robot...')
    robot.gz, robot.acc, robot.n_odo = [], [], 0
    odo0, t0 = robot.odo, time.time()
    robot.girar_spin(60)
    dur = time.time() - t0
    gz = [w for _, w in robot.gz]
    media = statistics.mean(gz)
    datos = dict(
        imu_hz=len(gz) / dur, odo_hz=robot.n_odo / dur,
        gz_media=math.degrees(media), gz_desv=math.degrees(statistics.pstdev(gz)),
        deriva=integrar(robot.gz, 0.0), acc=statistics.mean(robot.acc),
        d_izq=robot.odo[0] - odo0[0], d_der=robot.odo[1] - odo0[1])
    print(f"IMU {datos['imu_hz']:.1f} Hz, encoders {datos['odo_hz']:.1f} Hz")
    print(f"Giroscopio quieto: media {datos['gz_media']:+.3f} °/s, desviación {datos['gz_desv']:.3f} °/s")
    print(f"Deriva sin corregir en {dur:.0f} s: {datos['deriva']:+.1f}°")
    print(f"Aceleración total {datos['acc']:.3f} m/s² (ideal 9,81)")
    print(f"Cambio de encoders quieto: izq {datos['d_izq']:.3f} m, der {datos['d_der']:.3f} m")
    guardar('lecturas_imu.csv', 'fecha_utc,' + ','.join(datos),
            f'{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ},' + ','.join(f'{v:.4f}' for v in datos.values()))


def mover(robot, modo):
    avance = modo == 'avanzar'
    if avance:
        if robot.frente is None or robot.frente < LIBRE_PARA_AVANZAR:
            sys.exit(f'No avanzo: el LiDAR ve algo a {robot.frente} m al frente '
                     f'(se piden {LIBRE_PARA_AVANZAR} m libres).')
        print(f'El LiDAR ve {robot.frente:.2f} m libres al frente (no ve objetos bajos).')
        input('Revisa que pueda avanzar 1 m. ENTER para AVANZAR (Ctrl+C cancela): ')
    else:
        input(f'Revisa que haya espacio alrededor. ENTER para GIRAR a la {modo} (Ctrl+C cancela): ')

    robot.gz = []
    robot.girar_spin(2.0)                    # sesgo del giroscopio, quieto
    sesgo = statistics.mean(w for _, w in robot.gz)
    odo0 = robot.odo
    robot.gz = []
    inicio = time.time()
    limite = 18 if avance else 8
    motivo = 'objetivo'

    def encoders():
        return robot.odo[0] - odo0[0], robot.odo[1] - odo0[1]

    try:
        while True:
            if avance:
                robot.orden(v=VELOCIDAD)
            else:
                robot.orden(w=W if modo == 'izquierda' else -W)
            robot.girar_spin(0.05)
            izq, der = encoders()
            if avance and (izq + der) / 2 >= DISTANCIA:
                break
            if not avance and abs(integrar(robot.gz, sesgo)) >= ANGULO:
                break
            if time.time() - inicio > limite:
                motivo = 'tiempo'
            elif time.time() - robot.t_odo > 0.5:
                motivo = 'sin_encoders'
            elif avance and robot.frente is not None and robot.frente < FRENO_FRENTE:
                motivo = 'obstaculo'
            elif time.time() - inicio > 3 and abs(izq) + abs(der) < 0.01:
                motivo = 'encoders_no_cambian'
            if motivo != 'objetivo':
                break
    finally:
        robot.parar()

    duracion = time.time() - inicio
    robot.girar_spin(1.5)                    # termina de detenerse
    izq, der = encoders()
    giro_imu = integrar(robot.gz, sesgo)
    giro_enc = math.degrees((der - izq) / 0.175)   # 0,175 m: ancho que usa base_node
    print(f'\nParó por: {motivo} ({duracion:.1f} s)')
    print(f'Encoders: izq {izq:.3f} m, der {der:.3f} m, media {(izq + der) / 2:.3f} m')
    print(f'Giro según giroscopio {giro_imu:+.1f}°, según encoders {giro_enc:+.1f}°')
    print('\nAhora mide en el piso (Enter deja el dato vacío).')
    if avance:
        real = pedir('Avance real en cm: ')
        lateral = pedir('Desviación lateral en cm (positivo = izquierda, negativo = derecha): ')
    else:
        real = pedir('Ángulo real girado en grados: ')
        lateral = ''
    guardar('movimientos.csv',
            'fecha_utc,prueba,motivo,duracion_s,enc_izq_m,enc_der_m,giro_imu_grados,giro_enc_grados,real,lateral_cm',
            f'{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ},{modo},{motivo},{duracion:.1f},{izq:.3f},{der:.3f},'
            f'{giro_imu:.1f},{giro_enc:.1f},{real},{lateral}')
    print('Guardado en movimientos.csv')


def main():
    modo = sys.argv[1] if len(sys.argv) == 2 else ''
    if modo not in ('lecturas', 'avanzar', 'izquierda', 'derecha'):
        sys.exit(__doc__)
    # sin el manejador de rclpy, para poder enviar "parar" después de Ctrl+C
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    robot = Robot()
    limite = time.time() + 15
    while (robot.odo is None or not robot.gz or robot.frente is None) and time.time() < limite:
        rclpy.spin_once(robot.nodo, timeout_sec=0.2)
    if robot.odo is None or not robot.gz:
        sys.exit('No llegan encoders o IMU: ¿está corriendo bringup_lidar.launch.py?')
    try:
        if modo == 'lecturas':
            lecturas(robot)
        else:
            robot.girar_spin(0.5)
            mover(robot, modo)
    except KeyboardInterrupt:
        robot.parar()
        print('\nCancelado.')


if __name__ == '__main__':
    main()
