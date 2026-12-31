#!/usr/bin/env python3
"""Imita la odometría real: toma la posición exacta de Gazebo (/odom_real) y publica /odom y su TF con error.

Con ERROR_VARIABLE=1 el error cambia cada medio metro o 45 grados, hay deriva y a veces patina (SEMILLA lo repite)."""
import math,os,random,rclpy
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster
DIST=float(os.environ.get('ERROR_DIST','0.95')); GIRO=float(os.environ.get('ERROR_GIRO','1.08'))
INI=[float(v) for v in os.environ['INI'].split()]   # donde el robot CREE que arranca
rclpy.init(); nodo=rclpy.create_node('odom_ruidoso'); pub=nodo.create_publisher(Odometry,'/odom',20); tf=TransformBroadcaster(nodo)
antes=None; x,y,a=INI
VAR=bool(os.environ.get('ERROR_VARIABLE')); azar=random.Random(int(os.environ.get('SEMILLA','1')))
fd,fg,deriva,recorrido,girado=DIST,GIRO,0.0,9.0,0.0
def sortear():
    global fd,fg,deriva,recorrido,girado
    fd=DIST+azar.gauss(0,0.04); fg=GIRO+azar.gauss(0,0.05); deriva=azar.gauss(0,math.radians(3))   # deriva: rad por metro
    if azar.random()<0.05: fd*=1.4; print('patina: cree avanzar de más',flush=True)   # las orugas giran y el robot no avanza tanto
    recorrido=girado=0.0
def yaw(q): return 2*math.atan2(q.z,q.w)
def llega(m):
    global antes,x,y,a
    p=m.pose.pose; ahora=(p.position.x,p.position.y,yaw(p.orientation))
    if antes:
        dx,dy=ahora[0]-antes[0],ahora[1]-antes[1]; da=(ahora[2]-antes[2]+math.pi)%(2*math.pi)-math.pi
        av=dx*math.cos(antes[2])+dy*math.sin(antes[2]); la=-dx*math.sin(antes[2])+dy*math.cos(antes[2])
        global recorrido,girado
        recorrido+=abs(av); girado+=abs(da)
        if VAR and (recorrido>0.5 or girado>math.pi/4): sortear()
        x+=fd*(av*math.cos(a)-la*math.sin(a)); y+=fd*(av*math.sin(a)+la*math.cos(a)); a+=fg*da+deriva*av
    antes=ahora
    o=Odometry(); o.header.stamp=m.header.stamp; o.header.frame_id='odom'; o.child_frame_id='base_footprint'; o.twist=m.twist
    o.pose.pose.position.x,o.pose.pose.position.y=x,y; o.pose.pose.orientation.z,o.pose.pose.orientation.w=math.sin(a/2),math.cos(a/2)
    pub.publish(o)
    t=TransformStamped(); t.header=o.header; t.child_frame_id='base_footprint'; t.transform.translation.x,t.transform.translation.y=x,y; t.transform.rotation=o.pose.pose.orientation
    tf.sendTransform(t)
nodo.create_subscription(Odometry,'/odom_real',llega,20)
try: rclpy.spin(nodo)
except KeyboardInterrupt: pass
