"""Copia el modelo de Waveshare y le cambia: LiDAR (270 grados, 8 m), movimiento en ROS 2 y colision simple."""
import os,re
WS=os.environ.get('UGV_WS',os.path.expanduser('~/Alpha_Builders/ugv_ws'))
SIM=os.environ.get('DATOS',os.path.expanduser('~/Alpha_Builders_datos'))+'/sim/'
s=open(WS+'/src/ugv_main/ugv_gazebo/models/ugv_beast/model.sdf').read()
def lidar(m):
    b=m.group(0)
    for a,v in (('samples','375'),('min_angle','-2.356'),('max_angle','2.356'),('max','8.0'),('min','0.15')): b=re.sub(f'<{a}>[^<]*</{a}>',f'<{a}>{v}</{a}>',b)
    return re.sub(r'<pose>[^<]*</pose>','<pose>0 0 0 0 0 0</pose>',b,1)
s,n1=re.subn(r"<sensor name='hls_lfcd_lds'.*?</sensor>",lidar,s,flags=re.S)
s,n2=re.subn(r'<plugin name="object_controller".*?</plugin>','',s,flags=re.S)
s,n3=re.subn(r'<collision.*?</collision>','',s,flags=re.S)
caja='<collision name="caja"><pose>0 0 0.07 0 0 0</pose><geometry><box><size>0.23 0.23 0.12</size></box></geometry><surface><friction><ode><mu>0</mu><mu2>0</mu2></ode></friction></surface></collision>'
s,n4=re.subn(r"(<link name=['\"]base_footprint['\"][^>]*?)(/>|>)",lambda m:m.group(1)+'>'+caja+('</link>' if m.group(2)=='/>' else ''),s,1)
mover='<plugin name="mover" filename="libgazebo_ros_planar_move.so"><update_rate>50</update_rate><publish_rate>30</publish_rate><publish_odom>true</publish_odom><publish_odom_tf>true</publish_odom_tf><odometry_frame>odom</odometry_frame><robot_base_frame>base_footprint</robot_base_frame></plugin>'
if os.environ.get('OAK'):   # OAK-D como en el robot: 11,5 cm, 2 grados abajo, 73 x 58 grados
    s,a1=re.subn(r"(<joint name='3d_camera_link_joint'[^>]*>\s*<pose[^>]*>)[^<]*",r"\g<1>0.070335 0 0.115 0 0.0349 0",s)
    def oak(m):
        b=m.group(0)
        for k,v in (('horizontal_fov','1.274'),('width','320'),('height','240'),('update_rate','10'),('near','0.05'),('far','10')): b=re.sub(f'<{k}>[^<]*</{k}>',f'<{k}>{v}</{k}>',b)
        return b
    s,a2=re.subn(r'<sensor name="camera" type="depth">.*?</sensor>',oak,s,flags=re.S)
    print('oak: posicion',a1,'camara',a2)
i=s.rindex('</model>'); s=s[:i]+mover+s[i:]
open(SIM+'robot.sdf','w').write(s); print('lidar',n1,'mover quitado',n2,'colisiones quitadas',n3,'caja',n4)
