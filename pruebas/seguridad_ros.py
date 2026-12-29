"""Pruebas de seguridad S1, S2, S3 y S5 con tiempos. ORUGAS LEVANTADAS.

Uso (dentro del contenedor, sin nada de ROS 2 corriendo): python3 seguridad_ros.py
"""
import json
import os
import signal
import subprocess
import threading
import time

import rclpy
import serial
from geometry_msgs.msg import Twist
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Float32, Float32MultiArray, String
from std_srvs.srv import Trigger

ROBOT = '/home/ws/UGV_AlphaBuilders_ws/robot'
VEL = 0.1

rclpy.init()
n = rclpy.create_node('seguridad_ros')
d = {'odom': None, 'cambio': 0.0, 'seg': None, 'seg_t': 0.0, 'sens': {}, 'sens_t': 0.0, 'v': 0.0}
moviendo = [False]


def odom(m):
    v = tuple(round(x, 4) for x in m.data)
    if d['odom'] is not None and v != d['odom']:
        d['cambio'] = time.monotonic()
    d['odom'] = v


n.create_subscription(Float32MultiArray, '/odom/odom_raw', odom, 10)
n.create_subscription(String, '/ugv/seguridad', lambda m: d.update(seg=m.data, seg_t=time.monotonic()), 10)
n.create_subscription(String, '/estado_sensores',
                      lambda m: d.update(sens=json.loads(m.data), sens_t=time.monotonic()), 10)
n.create_subscription(Float32, '/voltage', lambda m: d.update(v=m.data), qos_profile_sensor_data)
pub = n.create_publisher(Twist, '/cmd_vel', 10)
rearme = n.create_client(Trigger, '/ugv/rearmar')


def mandar():
    if moviendo[0]:
        t = Twist()
        t.linear.x = VEL
        pub.publish(t)


n.create_timer(0.1, mandar)


def esperar(seg):
    fin = time.monotonic() + seg
    while time.monotonic() < fin:
        rclpy.spin_once(n, timeout_sec=0.02)


def parar():
    moviendo[0] = False
    for _ in range(5):
        pub.publish(Twist())
        esperar(0.1)


def procesos(patron):
    r = subprocess.run(['pgrep', '-f', patron], capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def senal(patron, s):
    for p in procesos(patron):
        try:
            os.kill(p, s)
        except ProcessLookupError:
            pass


VIG, DRV = r'python3 .*vigilante\.py', 'lib/ugv_bringup/ugv_driver'


def encender():
    subprocess.Popen(['bash', f'{ROBOT}/iniciar_robot.sh'], stdout=open('/tmp/seguridad_vig.log', 'a'),
                     stderr=subprocess.STDOUT, start_new_session=True)
    d.update(seg=None, sens={}, odom=None)


def listo(limite=120):
    t0 = time.monotonic()
    while time.monotonic() - t0 < limite:
        esperar(0.5)
        s, ahora = d['sens'], time.monotonic()
        if (ahora - d['sens_t'] < 2 and ahora - d['seg_t'] < 1 and d['odom'] is not None and
                all(s.get(x, {}).get('ok') for x in ('bringup', 'lidar', 'oak', 'pantilt'))):
            return
    raise SystemExit('Los sensores no quedaron listos')


def rearmar_y_mover():
    f = rearme.call_async(Trigger.Request())
    rclpy.spin_until_future_complete(n, f, timeout_sec=5)
    if not f.done() or not f.result().success:
        raise SystemExit(f'No se pudo rearmar: {f.result().message if f.done() else "sin respuesta"}')
    moviendo[0] = True
    esperar(4)
    if time.monotonic() - d['cambio'] > 0.5:
        raise SystemExit('Las orugas no se mueven')


def s1_s2(i):
    listo()
    esperar(20)  # vigilante solo reinicia el bringup pasados 30 s desde su arranque
    rearmar_y_mover()
    senal(VIG, signal.SIGSTOP)  # que no apague la odometria mientras se mide (menos de 5 s)
    try:
        t0 = time.monotonic()
        senal(DRV, signal.SIGKILL)
        esperar(3)
        parada, fresco = d['cambio'] - t0, d['odom']
    finally:
        senal(VIG, signal.SIGCONT)
    print(f'S1.{i}: parada {parada:.2f} s tras matar ugv_driver ({"NO PARO" if parada > 2.8 else "paro"}), '
          f'V={d["v"]:.2f}', flush=True)
    t1 = time.monotonic()
    while d['seg_t'] < t0 + 4 or d['seg'] is None:  # primer mensaje del driver nuevo
        esperar(0.2)
        if time.monotonic() - t1 > 90:
            raise SystemExit('El driver no volvio')
    volvio = d['seg_t'] - t0
    listo()
    antes, cambio_antes = d['odom'], d['cambio']
    esperar(10)  # las ordenes siguen llegando
    quieto = d['odom'] == antes
    print(f'S2.{i}: driver de vuelta a los {volvio:.0f} s; estado "{d["seg"]}"; con ordenes 10 s: '
          f'{"quieto" if quieto else "SE MOVIO"}', flush=True)
    parar()


def s3(i):
    listo()
    rearmar_y_mover()
    crudo, fin = [], threading.Event()

    def leer():
        s = serial.Serial('/dev/ttyTHS1', 115200, timeout=0.05)
        buf = b''
        while not fin.is_set():
            buf += s.read(max(1, s.in_waiting))
            while b'\n' in buf:
                linea, buf = buf.split(b'\n', 1)
                try:
                    j = json.loads(linea)
                    if j['T'] == 1001:
                        crudo.append((time.monotonic(), j['odl'], j['odr'], j['L'], j['R']))
                except (ValueError, KeyError, TypeError):
                    pass
        s.close()

    hilo = threading.Thread(target=leer)
    t0 = time.monotonic()
    senal(VIG, signal.SIGINT)  # igual que Ctrl+C en iniciar_robot.sh
    hilo.start()
    esperar(6)
    fin.set()
    hilo.join()
    moviendo[0] = False
    por_ros = d['cambio'] - t0
    cambios = [b[0] - t0 for a, b in zip(crudo, crudo[1:]) if a[1:3] != b[1:3]]
    ultima = max([por_ros] + cambios)
    primera = crudo[0][0] - t0 if crudo else None
    print(f'S3.{i}: ultimo movimiento visto a {ultima:.2f} s (ROS {por_ros:.2f} s; serie '
          f'{len(crudo)} lecturas desde {primera if primera is None else round(primera, 2)} s, '
          f'ultimo cambio {max(cambios) if cambios else "ninguno"}); velocidad final '
          f'{crudo[-1][3:] if crudo else "?"}', flush=True)
    t1 = time.monotonic()
    while procesos(VIG) or procesos('lib/ugv_bringup/'):
        esperar(0.5)
        if time.monotonic() - t1 > 30:
            raise SystemExit('ROS 2 no termino de cerrar')


def s5():
    listo()
    with open(f'{ROBOT}/orden_demo.json') as f:
        orden = json.load(f)
    orden['mission_id'] = time.strftime('SEG-S5-%H%M%S')
    with open('/tmp/orden_s5.json', 'w') as f:
        json.dump(orden, f)
    rearmar_y_mover()
    p = subprocess.Popen(['python3', 'mision.py', '/tmp/orden_s5.json'], cwd=ROBOT, text=True,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    p.stdin.write('x\n')
    p.stdin.close()
    t0 = time.monotonic()
    while p.poll() is None and time.monotonic() - t0 < 30:
        esperar(0.2)
    salida = p.stdout.read() if p.poll() is not None else 'no termino'
    antes = d['odom']
    esperar(3)
    sigue = d['odom'] != antes
    parar()
    ultimas = salida.strip().splitlines()[-1] if salida.strip() else ''
    print(f'S5: "{ultimas}"; tras cancelar las orugas {"SIGUEN moviendose" if sigue else "quedaron quietas"}',
          flush=True)


try:
    if procesos(VIG) or procesos('lib/ugv_bringup/'):
        raise SystemExit('Ya hay ROS 2 corriendo: cierralo antes')
    encender()
    for i in (1, 2, 3):
        s1_s2(i)
    s5()
    for i in (1, 2, 3):
        if i > 1:
            encender()
        s3(i)
finally:
    senal(VIG, signal.SIGCONT)
    parar()
    senal(VIG, signal.SIGINT)
    print('FIN', flush=True)
