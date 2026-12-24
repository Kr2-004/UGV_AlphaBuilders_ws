#!/usr/bin/env python3
"""Reenvía /tf_grabado a /tf sin la transformada map->odom, que la calcula de nuevo slam_toolbox."""
import rclpy
from rclpy.qos import QoSProfile
from tf2_msgs.msg import TFMessage

rclpy.init()
nodo = rclpy.create_node('filtrar_tf')
pub = nodo.create_publisher(TFMessage, '/tf', QoSProfile(depth=100))


def reenviar(msg):
    resto = [t for t in msg.transforms if t.header.frame_id != 'map']
    if resto:
        pub.publish(TFMessage(transforms=resto))


nodo.create_subscription(TFMessage, '/tf_grabado', reenviar, QoSProfile(depth=100))
try:
    rclpy.spin(nodo)
except KeyboardInterrupt:
    pass
