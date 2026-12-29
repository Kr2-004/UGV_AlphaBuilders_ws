#!/usr/bin/env python3
"""Republica /scan en /scan_fijo con siempre 500 puntos.

El LD19 entrega 502 a 504 puntos según la vuelta y slam_toolbox descarta los barridos
que no traen la misma cantidad que el primero.
"""
import math

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

N = 500
PASO = 2 * math.pi / N


def main():
    rclpy.init()
    nodo = rclpy.create_node('scan_fijo')
    pub = nodo.create_publisher(LaserScan, '/scan_fijo', qos_profile_sensor_data)

    def cb(m):
        salida = [math.inf] * N
        for i, r in enumerate(m.ranges):
            if math.isfinite(r) and m.range_min <= r <= m.range_max:
                k = round((m.angle_min + i * m.angle_increment) / PASO) % N
                salida[k] = min(salida[k], r)
        m.angle_min, m.angle_increment, m.angle_max = 0.0, PASO, PASO * (N - 1)
        m.ranges, m.intensities = salida, []
        pub.publish(m)

    nodo.create_subscription(LaserScan, '/scan', cb, qos_profile_sensor_data)
    rclpy.spin(nodo)


if __name__ == '__main__':
    main()
