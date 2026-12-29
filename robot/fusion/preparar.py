#!/usr/bin/env python3
"""Prepara las fuentes para robot_localization. No mueve el robot ni publica TF.

/odom/odom_raw  -> /fusion/ruedas  velocidad de avance (encoders, ya con factor_odometria)
/imu/data_raw   -> /fusion/giro    velocidad de giro sin sesgo (se mide con el robot quieto)
rumbo de rf2o   -> /fusion/rf2o    velocidad de giro según el LiDAR (parámetro topico_rumbo)
"""
import math

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Imu
from std_msgs.msg import Float32MultiArray

QUIETO_S = 2.0   # s sin cambios en los encoders para dar el robot por quieto
MUESTRAS = 60    # lecturas del giroscopio por cada medida del sesgo (unos 3 s)


class Preparar(Node):
    def __init__(self):
        super().__init__('fusion_preparar')
        self.declare_parameter('topico_rumbo', '/odom_rf2o')
        self.sesgo, self.muestras = None, []
        self.enc, self.ult_cambio = None, None
        self.avance = None  # (t, distancia media) de la última velocidad publicada
        self.rumbo = None
        self.ruedas = self.create_publisher(Odometry, '/fusion/ruedas', 10)
        self.giro = self.create_publisher(Imu, '/fusion/giro', 10)
        self.rf2o = self.create_publisher(Odometry, '/fusion/rf2o', 10)
        self.create_subscription(Float32MultiArray, '/odom/odom_raw', self.encoders, 10)
        self.create_subscription(Imu, '/imu/data_raw', self.imu, 50)
        self.create_subscription(Odometry, self.get_parameter('topico_rumbo').value, self.lidar, 10)

    def ahora(self):
        return self.get_clock().now()

    def seg(self, t):
        return t.nanoseconds * 1e-9

    def odometria(self, t, hijo='base_footprint'):
        m = Odometry()
        m.header.stamp, m.header.frame_id, m.child_frame_id = t.to_msg(), 'odom', hijo
        return m

    def encoders(self, msg):
        t = self.ahora()
        v = tuple(msg.data)
        if self.enc is None or v != self.enc:
            self.ult_cambio = self.seg(t)
        self.enc = v
        d = (v[0] + v[1]) / 2
        if self.avance is None:
            self.avance = (self.seg(t), d)
            return
        dt = self.seg(t) - self.avance[0]
        if dt < 0.2:  # la distancia llega en cm: con intervalos cortos la velocidad salta
            return
        m = self.odometria(t)
        m.twist.twist.linear.x = (d - self.avance[1]) / dt
        cov = [0.0] * 36
        cov[0], cov[7], cov[35] = 2e-3, 1e-4, 1e6
        m.twist.covariance = cov
        self.ruedas.publish(m)
        self.avance = (self.seg(t), d)

    def imu(self, msg):
        t = self.ahora()
        z = msg.angular_velocity.z
        quieto = self.ult_cambio is not None and self.seg(t) - self.ult_cambio > QUIETO_S
        if quieto and abs(z) < math.radians(2):
            self.muestras.append(z)
            if len(self.muestras) >= MUESTRAS:
                nuevo = sum(self.muestras) / len(self.muestras)  # media: el giroscopio salta de 0,06 en 0,06 °/s y la mediana se queda en un escalón
                if self.sesgo is None:
                    self.get_logger().info(f'Sesgo del giroscopio: {math.degrees(nuevo):.3f} °/s')
                self.sesgo = nuevo if self.sesgo is None else 0.8 * self.sesgo + 0.2 * nuevo
                self.muestras = []
        else:
            self.muestras = []
        if self.sesgo is None:  # sin sesgo medido no se publica
            return
        m = Imu()
        m.header.stamp, m.header.frame_id = t.to_msg(), 'base_footprint'
        m.angular_velocity.z = z - self.sesgo
        m.angular_velocity_covariance = [1e6, 0.0, 0.0, 0.0, 1e6, 0.0, 0.0, 0.0, 1e-4]
        self.giro.publish(m)

    def lidar(self, msg):
        t = self.seg(self.ahora())
        q = msg.pose.pose.orientation
        y = 2 * math.atan2(q.z, q.w)
        if self.rumbo is None:
            self.rumbo = (t, y)
            return
        dt = t - self.rumbo[0]
        if dt < 0.09:
            return
        m = self.odometria(self.ahora())
        m.twist.twist.angular.z = math.atan2(math.sin(y - self.rumbo[1]), math.cos(y - self.rumbo[1])) / dt
        cov = [0.0] * 36
        cov[35] = 4e-3
        m.twist.covariance = cov
        self.rf2o.publish(m)
        self.rumbo = (t, y)


def main():
    rclpy.init()
    rclpy.spin(Preparar())


if __name__ == '__main__':
    main()
