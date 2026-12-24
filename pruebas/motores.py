"""Orugas a máxima velocidad (ORUGAS EN EL AIRE) y servos a la vez. Para solo a los 180 s o con V<9.1."""
import math, time, rclpy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import JointState
from std_msgs.msg import Float32
from rclpy.qos import qos_profile_sensor_data as q
rclpy.init(); n=rclpy.create_node('prueba_motores')
pub=n.create_publisher(Twist,'/cmd_vel',10); srv=n.create_publisher(JointState,'ugv/joint_states',10)
v=[99.0]; n.create_subscription(Float32,'/voltage',lambda m:v.__setitem__(0,m.data),q)
t=time.time()
while time.time()-t<4: rclpy.spin_once(n,timeout_sec=0.1)
if pub.get_subscription_count()==0: raise SystemExit('ugv_driver no está corriendo')
fases=[(0.5,0.0),(-0.5,0.0),(0.0,7.0),(0.0,-7.0)]
servos=[(-90,-30),(90,60),(-90,60),(90,-30)]
t0=time.time(); vmin=99; sig=0; k=0
try:
    while time.time()-t0<180 and v[0]>=9.1:
        s=time.time()-t0; fase=int(s//5)%4
        m=Twist()
        if s%5>0.5: m.linear.x, m.angular.z = fases[fase][0], fases[fase][1]*1.0
        pub.publish(m)
        if s>=sig:
            j=JointState(); j.name=['pt_base_link_to_pt_link1','pt_link1_to_pt_link2']; j.position=[math.radians(a) for a in servos[k%4]]; srv.publish(j); k+=1; sig+=1.5
        rclpy.spin_once(n,timeout_sec=0.02); vmin=min(vmin,v[0]); time.sleep(0.08)
finally:
    for _ in range(10): pub.publish(Twist()); time.sleep(0.1)
    j=JointState(); j.name=['pt_base_link_to_pt_link1','pt_link1_to_pt_link2']; j.position=[0.0,0.0]; srv.publish(j); time.sleep(0.5)
    print(f'duró {time.time()-t0:.0f} s, voltaje mínimo {vmin:.2f} V')
