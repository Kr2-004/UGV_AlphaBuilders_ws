#!/usr/bin/env python3
"""Deja la cámara de profundidad de Gazebo como la OAK-D: sin datos cerca, con ruido. Publica /oak/points."""
import numpy as np,rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2,PointField
MIN,MAX=0.35,2.5   # alcance útil (m)
rclpy.init(); nodo=rclpy.create_node('oak_sim'); pub=nodo.create_publisher(PointCloud2,'/oak/points',qos_profile_sensor_data)
azar=np.random.default_rng(1)
def llega(m):
    paso=m.point_step//4
    p=np.frombuffer(m.data,np.float32).reshape(m.height,m.row_step//4)[:,:m.width*paso].reshape(m.height,m.width,paso)[::2,::2,:3].reshape(-1,3)
    d=p[:,2]; ok=np.isfinite(d)&(d>MIN)&(d<MAX); p,d=p[ok],d[ok]     # ejes ópticos: x derecha, y abajo, z al frente
    p=p*(1+azar.normal(0,0.002+0.004*d*d,len(d))/d)[:,None]           # ~6 mm a 1 m, ~18 mm a 2 m
    q=np.c_[p[:,2],-p[:,0],-p[:,1]].astype(np.float32)                # ejes del robot
    o=PointCloud2(); o.header.stamp=m.header.stamp; o.header.frame_id='oak_sim'; o.height=1; o.width=len(q)
    o.fields=[PointField(name=n,offset=4*i,datatype=PointField.FLOAT32,count=1) for i,n in enumerate('xyz')]
    o.point_step=12; o.row_step=12*len(q); o.is_dense=True; o.data=q.tobytes(); pub.publish(o)
nodo.create_subscription(PointCloud2,'/camera/points',llega,qos_profile_sensor_data)
try: rclpy.spin(nodo)
except KeyboardInterrupt: pass
