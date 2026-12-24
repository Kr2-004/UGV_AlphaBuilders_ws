#!/usr/bin/env python3
"""Página web con el color y la profundidad de la OAK-D Lite. Solo lectura, no mueve nada.

Uso (en el contenedor, con oak_d_lite.launch.py corriendo): python3 oak_web.py
Abrir http://<IP del robot>:8080 . No tiene clave: cerrarlo (Ctrl+C) al terminar.
"""
import io
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import rclpy
from PIL import Image as PILImage
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CompressedImage, Image

MAX_M = 4.0  # profundidad que se pinta como la más lejana
ANCHO = 400   # poco ancho, calidad y cuadros por segundo para no saturar el WiFi
CALIDAD = 45
PERIODO = 0.25  # s entre cuadros
cuadros = {}
ultimo = {}


def toca(nombre):
    if time.time() - ultimo.get(nombre, 0) < PERIODO:
        return False
    ultimo[nombre] = time.time()
    return True


def guardar(nombre, img):
    buf = io.BytesIO()
    img.resize((ANCHO, ANCHO * img.height // img.width)).save(buf, 'JPEG', quality=CALIDAD)
    cuadros[nombre] = buf.getvalue()


def color(msg):
    if toca('color'):
        guardar('color', PILImage.open(io.BytesIO(bytes(msg.data))))


def profundidad(msg):
    if not toca('profundidad'):
        return
    d = np.frombuffer(msg.data, np.uint16).reshape(msg.height, msg.width)[::3, ::3]
    t = np.clip(d / (MAX_M * 1000.0), 0, 1)
    # cerca = rojo, medio = verde, lejos = azul; sin dato = negro
    rgb = np.stack([1 - 2 * t, 1 - np.abs(2 * t - 1), 2 * t - 1], axis=-1)
    rgb = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    rgb[d == 0] = 0
    guardar('profundidad', PILImage.fromarray(rgb))


class Pagina(BaseHTTPRequestHandler):
    def do_GET(self):
        nombre = self.path.strip('/')
        if not nombre:
            html = ('<meta charset="utf-8"><h3>OAK-D Lite</h3>'
                    '<p>Color</p><img src="/color" width="640" style="max-width:48%">'
                    f'<p>Profundidad (rojo cerca, azul {MAX_M:.0f} m o más, negro sin dato)</p>'
                    '<img src="/profundidad" width="640" style="max-width:48%">').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(html)
            return
        if nombre not in ('color', 'profundidad'):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=cuadro')
        self.end_headers()
        # cola de envío corta: si el WiFi va lento se saltan cuadros en vez de acumular retraso
        self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 32768)
        anterior = None
        try:
            while True:
                jpg = cuadros.get(nombre)
                if jpg and jpg is not anterior:
                    anterior = jpg
                    self.wfile.write(b'--cuadro\r\nContent-Type: image/jpeg\r\n\r\n' + jpg + b'\r\n')
                time.sleep(0.05)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


def main():
    rclpy.init()
    nodo = rclpy.create_node('oak_web')
    nodo.create_subscription(CompressedImage, '/oak/rgb/image_raw/compressed', color, qos_profile_sensor_data)
    nodo.create_subscription(Image, '/oak/stereo/image_raw', profundidad, qos_profile_sensor_data)
    servidor = ThreadingHTTPServer(('0.0.0.0', 8080), Pagina)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    print('Abierto en el puerto 8080. Ctrl+C para cerrar.')
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
