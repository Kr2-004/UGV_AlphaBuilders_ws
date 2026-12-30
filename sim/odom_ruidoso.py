#!/usr/bin/env python3
"""Imita la odometría real: toma la posición exacta de Gazebo (/odom_real) y publica /odom y su TF con error."""
import math,os,rclpy
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster
DIST=float(os.environ.get('ERROR_DIST','0.95')); GIRO=float(os.environ.get('ERROR_GIRO','1.08'))
INI=[float(v) for v in os.environ['INI'].split()]   # donde el robot CREE que arranca
rclpy.init(); nodo=rclpy.create_node('odom_ruidoso'); pub=nodo.create_publisher(Odometry,'/odom',20); tf=TransformBroadcaster(nodo)
antes=None; x,y,a=INI
def yaw(q): return 2*math.atan2(q.z,q.w)
def llega(m):
    global antes,x,y,a
    p=m.pose.pose; ahora=(p.position.x,p.position.y,yaw(p.orientation))
    if antes:
        dx,dy=ahora[0]-antes[0],ahora[1]-antes[1]; da=(ahora[2]-antes[2]+math.pi)%(2*math.pi)-math.pi
        av=dx*math.cos(antes[2])+dy*math.sin(antes[2]); la=-dx*math.sin(antes[2])+dy*math.cos(antes[2])
        x+=DIST*(av*math.cos(a)-la*math.sin(a)); y+=DIST*(av*math.sin(a)+la*math.cos(a)); a+=GIRO*da
    antes=ahora
    o=Odometry(); o.header.stamp=m.header.stamp; o.header.frame_id='odom'; o.child_frame_id='base_footprint'; o.twist=m.twist
    o.pose.pose.position.x,o.pose.pose.position.y=x,y; o.pose.pose.orientation.z,o.pose.pose.orientation.w=math.sin(a/2),math.cos(a/2)
    pub.publish(o)
    t=TransformStamped(); t.header=o.header; t.child_frame_id='base_footprint'; t.transform.translation.x,t.transform.translation.y=x,y; t.transform.rotation=o.pose.pose.orientation
    tf.sendTransform(t)
nodo.create_subscription(Odometry,'/odom_real',llega,20)
try: rclpy.spin(nodo)
except KeyboardInterrupt: pass
