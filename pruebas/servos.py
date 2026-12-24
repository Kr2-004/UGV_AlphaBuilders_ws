import math, time, rclpy
from sensor_msgs.msg import JointState
rclpy.init(); n=rclpy.create_node('barrido_servos'); p=n.create_publisher(JointState,'ugv/joint_states',10)
time.sleep(3)
def mover(pan,tilt):
    m=JointState(); m.name=['pt_base_link_to_pt_link1','pt_link1_to_pt_link2']; m.position=[math.radians(pan),math.radians(tilt)]; p.publish(m)
fin=time.time()+90; k=0
while time.time()<fin:
    mover(*[(-90,-30),(90,60),(-90,60),(90,-30)][k%4]); k+=1; time.sleep(1.5)
mover(0,0); time.sleep(1); print('movimientos',k)
