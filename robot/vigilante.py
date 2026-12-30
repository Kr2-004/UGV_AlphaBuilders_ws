#!/usr/bin/env python3
"""Arranca los sensores y reinicia el que deje de enviar datos o se cierre. No mueve el robot.

Uso (lo llama iniciar_robot.sh): python3 vigilante.py <carpeta_de_registros>
Publica el estado en /estado_sensores (JSON) y guarda en fallos.log, en cada caída,
qué equipos USB se ven, el voltaje y los últimos mensajes del sistema.
Cada segundo guarda en jetson.csv el consumo, la temperatura y la memoria de la Jetson.
"""
import glob
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Imu, LaserScan
from std_msgs.msg import Float32, String

LOG = sys.argv[1]
BOGOTA = timezone(timedelta(hours=-5))
SIN_DATOS = 5.0  # s sin mensajes para dar un sensor por caído
USB = {'0abd:8050': 'pantilt', '03e7:': 'oak-d', '1a86:55d3': 'lidar'}


def anotar(texto, detalle=''):
    linea = f'{datetime.now(BOGOTA):%H:%M:%S} {texto}'
    print(linea, flush=True)
    with open(os.path.join(LOG, 'fallos.log'), 'a') as f:
        f.write(linea + '\n' + detalle)


def senal_wifi():
    """dBm de la red inalámbrica; vacío si no está conectada."""
    try:
        with open('/proc/net/wireless') as f:
            return f.readlines()[2].split()[3].rstrip('.')
    except (OSError, IndexError):
        return ''


def equipos_usb():
    vistos = []
    for d in glob.glob('/sys/bus/usb/devices/*'):
        try:
            with open(d + '/idVendor') as v, open(d + '/idProduct') as p:
                codigo = f'{v.read().strip()}:{p.read().strip()}'
        except OSError:
            continue
        vistos += [f'{n} en {os.path.basename(d)}' for c, n in USB.items() if codigo.startswith(c)]
    return ', '.join(sorted(vistos)) or 'ninguno'


def _leer(ruta):
    with open(ruta) as f:
        return f.read().strip()


def _carpeta(patron, archivo, inicio):
    for d in glob.glob(patron):
        try:
            if _leer(f'{d}/{archivo}').startswith(inicio):
                return d
        except OSError:
            pass
    return None


INA = _carpeta('/sys/class/hwmon/hwmon*', 'name', 'ina3221')
TJ = _carpeta('/sys/class/thermal/thermal_zone*', 'type', 'tj')


def estado_jetson():
    """[V, A, W, °C, MB de RAM usados, MB de intercambio usados]; vacío lo que no se pueda leer."""
    datos = [''] * 6
    try:
        v, a = int(_leer(INA + '/in1_input')) / 1000, int(_leer(INA + '/curr1_input')) / 1000
        datos[:3] = [f'{v:.3f}', f'{a:.3f}', f'{v * a:.2f}']
    except (OSError, TypeError, ValueError):
        pass
    try:
        datos[3] = f"{int(_leer(TJ + '/temp')) / 1000:.1f}"
    except (OSError, TypeError, ValueError):
        pass
    try:
        with open('/proc/meminfo') as f:
            m = {linea.split(':')[0]: int(linea.split()[1]) for linea in f}
        datos[4:] = [str((m['MemTotal'] - m['MemAvailable']) // 1024), str((m['SwapTotal'] - m['SwapFree']) // 1024)]
    except (OSError, KeyError, ValueError):
        pass
    return datos


class Unidad:
    """Un programa que se vigila por los datos que entrega."""

    def __init__(self, nombre, orden, topicos, arranque, procesos=()):
        self.nombre, self.orden, self.topicos, self.arranque = nombre, orden, topicos, arranque
        self.procesos = procesos  # además de los datos, estos procesos deben seguir vivos
        self.proc = None
        self.ultimo = {}
        self.inicio = self.matar_en = 0.0
        self.intentos = self.reinicios = 0

    def lanzar(self):
        salida = open(os.path.join(LOG, f'{self.nombre}.log'), 'a')
        self.proc = subprocess.Popen(self.orden, stdout=salida, stderr=subprocess.STDOUT, start_new_session=True)
        self.inicio, self.matar_en, self.ultimo = time.time(), 0.0, {}

    def senal(self, s):
        if self.proc:
            try:
                os.killpg(self.proc.pid, s)
            except ProcessLookupError:
                pass

    def parar(self):
        self.senal(signal.SIGINT)
        self.matar_en = time.time() + 5

    def ok(self):
        ahora = time.time()
        return all(ahora - self.ultimo.get(t, 0) < SIN_DATOS for t in self.topicos)

    def falla(self):
        """Motivo por el que hay que reiniciar, o None."""
        if self.proc.poll() is not None:
            return 'el programa se cerró'
        # tras varios intentos seguidos sin éxito se espera más entre uno y otro
        if time.time() - self.inicio < self.arranque + (30 if self.intentos >= 3 else 0):
            return None
        for p in self.procesos:
            if subprocess.run(['pgrep', '-f', p], stdout=subprocess.DEVNULL).returncode:
                return f'se cerró {p}'
        return None if self.ok() else 'dejó de enviar datos'


def main():
    cam = ['ros2', 'run', 'usb_cam', 'usb_cam_node_exe', '--ros-args', '--params-file',
           '/home/ws/ugv_ws/src/ugv_main/ugv_vision/config/params.yaml', '-p', 'video_device:=/dev/ugv_ptcam',
           '-p', 'image_width:=2592', '-p', 'image_height:=1944', '-p', 'framerate:=15.0']
    base = Unidad('bringup', ['ros2', 'launch', 'ugv_bringup', 'bringup_lidar.launch.py'],
                  {'/imu/data_raw': Imu}, 30, procesos=('lib/ugv_bringup/ugv_driver',))
    # el LiDAR arranca dentro del bringup; si falla se relanza solo él, para no reiniciar la odometría
    lidar = Unidad('lidar', ['ros2', 'launch', 'ldlidar', 'ldlidar.launch.py'], {'/scan': LaserScan}, 25)
    oak = Unidad('oak', ['ros2', 'launch', 'ugv_vision', 'oak_d_lite.launch.py'],
                 {'/oak/rgb/camera_info': CameraInfo, '/oak/stereo/camera_info': CameraInfo}, 35)
    pantilt = Unidad('pantilt', cam, {'/camera_info': CameraInfo}, 15)
    bag = subprocess.Popen(
        ['ros2', 'bag', 'record', '-o', os.path.join(LOG, 'bag'), '/scan', '/tf', '/tf_static', '/odom',
         '/odom/odom_raw', '/imu/data_raw', '/voltage', '/estado_sensores', '/cmd_vel', '/ugv/seguridad', '/ugv/joint_states'],
        stdout=open(os.path.join(LOG, 'rosbag.log'), 'w'), stderr=subprocess.STDOUT, start_new_session=True)
    # mensajes del sistema guardados mientras corre: la Jetson no los conserva al apagarse
    nucleo = subprocess.Popen(['dmesg', '--follow'], stdout=open(os.path.join(LOG, 'kernel.log'), 'w'),
                              stderr=subprocess.STDOUT, start_new_session=True)

    # sin esto la pan-tilt queda desconectada del árbol TF hasta que alguien la mueve
    pt_tf = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pantilt_tf.py')],
                             stdout=open(os.path.join(LOG, 'pantilt_tf.log'), 'w'), stderr=subprocess.STDOUT,
                             start_new_session=True)

    # mapa en el robot: scan_fijo deja siempre 500 puntos, si no slam_toolbox descarta barridos
    aqui = os.path.dirname(os.path.abspath(__file__))
    slam = [subprocess.Popen(orden, stdout=open(os.path.join(LOG, f'{nombre}.log'), 'w'),
                             stderr=subprocess.STDOUT, start_new_session=True)
            for nombre, orden in (
                ('scan_fijo', [sys.executable, os.path.join(aqui, 'slam', 'scan_fijo.py')]),
                ('slam', ['ros2', 'run', 'slam_toolbox', 'async_slam_toolbox_node', '--ros-args',
                          '--params-file', os.path.join(aqui, 'slam', 'slam.yaml')]))]

    jetson = open(os.path.join(LOG, 'jetson.csv'), 'w', buffering=1)  # línea a línea: sobrevive a un apagado
    jetson.write('hora,v_bateria,v_jetson,a_jetson,w_jetson,tj_c,ram_mb,swap_mb,wifi_dbm\n')

    rclpy.init()
    nodo = rclpy.create_node('vigilante')
    estado_pub = nodo.create_publisher(String, '/estado_sensores', 10)
    voltaje = [0.0]
    nodo.create_subscription(Float32, '/voltage', lambda m: voltaje.__setitem__(0, m.data), qos_profile_sensor_data)
    for u in (base, lidar, oak, pantilt):
        for topico, tipo in u.topicos.items():
            nodo.create_subscription(tipo, topico, lambda m, u=u, t=topico: u.ultimo.__setitem__(t, time.time()),
                                     qos_profile_sensor_data)

    def quitar_jsp():
        # el bringup trae un nodo que ordena a la cámara volver al centro 10 veces por segundo
        subprocess.run(['pkill', '-f', 'lib/joint_state_publisher/'])

    salir = []
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: salir.append(1))

    base.lanzar(); oak.lanzar(); pantilt.lanzar()
    lidar.inicio = time.time()  # al principio lo trae el bringup
    anotar(f'Arrancando. USB: {equipos_usb()}')
    listo, proximo = False, 0.0
    while rclpy.ok() and not salir:
        rclpy.spin_once(nodo, timeout_sec=0.1)
        if time.time() < proximo:
            continue
        proximo = time.time() + 1
        jetson.write(','.join([f'{datetime.now(BOGOTA):%H:%M:%S}', f'{voltaje[0]:.2f}', *estado_jetson(), senal_wifi()]) + '\n')
        quitar_jsp()
        for u in (base, lidar, oak, pantilt):
            if u.matar_en:  # se está cerrando
                if time.time() >= u.matar_en:
                    u.senal(signal.SIGKILL)
                    if u is base:
                        subprocess.run(['pkill', '-9', '-f', 'lib/ugv_bringup/|lib/ldlidar/|lib/rf2o|lib/ugv_base_node'])
                        lidar.senal(signal.SIGKILL)
                        lidar.proc, lidar.inicio, lidar.matar_en = None, time.time(), 0.0
                    if u is lidar:
                        subprocess.run(['pkill', '-9', '-f', 'lib/ldlidar/'])
                    u.lanzar()
                continue
            if u is lidar and u.proc is None:  # sigue siendo el del bringup
                if base.matar_en or time.time() - u.inicio < u.arranque or u.ok():
                    if u.ok():
                        u.intentos = 0
                    continue
                motivo = 'dejó de enviar datos'
                subprocess.run(['pkill', '-INT', '-f', 'lib/ldlidar/'])
            else:
                motivo = u.falla()
                if motivo is None:
                    if u.ok() and u.intentos:
                        anotar(f'{u.nombre}: recuperado')
                        u.intentos = 0
                    continue
            u.intentos += 1
            u.reinicios += 1
            sistema = subprocess.run(['dmesg'], capture_output=True, text=True).stdout.splitlines()[-25:]
            anotar(f'{u.nombre}: {motivo}; reinicio {u.reinicios}. USB: {equipos_usb()}. V={voltaje[0]:.2f}',
                   ''.join(f'    {x}\n' for x in sistema))
            if u is lidar and u.proc is None:
                u.proc = subprocess.Popen(['true'])  # desde ahora lo maneja el vigilante
                u.matar_en = time.time() + 3
            else:
                u.parar()
        estado = {u.nombre: {'ok': u.ok() and not u.matar_en, 'reinicios': u.reinicios, 'intentos': u.intentos}
                  for u in (base, lidar, oak, pantilt)}
        estado['voltaje'] = round(voltaje[0], 2)
        estado_pub.publish(String(data=json.dumps(estado)))
        todo = all(estado[n]['ok'] for n in ('bringup', 'lidar', 'oak', 'pantilt'))
        if todo != listo:
            listo = todo
            caidos = [n for n in ('bringup', 'lidar', 'oak', 'pantilt') if not estado[n]['ok']]
            anotar('Listo: todos los sensores envían datos.' if todo else f'SIN DATOS de: {", ".join(caidos)}')
        for u in (base, lidar, oak, pantilt):
            if u.intentos == 3 and not u.ok() and u.matar_en:
                anotar(f'{u.nombre}: NO SE RECUPERA tras 3 intentos. Reinicia el robot si sigue así.')

    anotar('Apagando')
    todos = [u.proc for u in (lidar, pantilt, oak, base) if u.proc] + [bag, nucleo, pt_tf, *slam]
    for s, espera in ((signal.SIGINT, 8), (signal.SIGTERM, 3), (signal.SIGKILL, 1)):
        for p in todos:
            try:
                os.killpg(p.pid, s)
            except (ProcessLookupError, PermissionError):
                pass
        limite = time.time() + espera
        while time.time() < limite and any(p.poll() is None for p in todos):
            time.sleep(0.2)


if __name__ == '__main__':
    main()
