#!/usr/bin/env python3
"""Repite cada segundo el último ángulo ordenado a la pan-tilt, para que no quede fuera del árbol TF.

Lo arranca vigilante.py. El ángulo es el ordenado, no el medido (los servos no lo informan).
Hasta que alguien ordene otro, supone la cámara centrada (0, 0).
"""
import rclpy
from sensor_msgs.msg import JointState

UNIONES = ['pt_base_link_to_pt_link1', 'pt_link1_to_pt_link2']
PROPIO = 'pantilt_tf'  # marca de sus mensajes, para no tomarlos como una orden nueva


def main():
    rclpy.init()
    nodo = rclpy.create_node('pantilt_tf')
    angulos = [0.0, 0.0]
    pub = nodo.create_publisher(JointState, 'ugv/joint_states', 10)

    def orden(m):
        if m.header.frame_id != PROPIO and all(u in m.name for u in UNIONES):
            angulos[:] = [m.position[m.name.index(u)] for u in UNIONES]

    def repetir():
        m = JointState()
        m.header.stamp, m.header.frame_id = nodo.get_clock().now().to_msg(), PROPIO
        m.name, m.position = UNIONES, list(angulos)
        pub.publish(m)

    nodo.create_subscription(JointState, 'ugv/joint_states', orden, 10)
    nodo.create_timer(1.0, repetir)
    rclpy.spin(nodo)


if __name__ == '__main__':
    main()
