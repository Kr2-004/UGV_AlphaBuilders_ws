import rclpy, time, datetime
from rclpy.qos import qos_profile_sensor_data as q
from sensor_msgs.msg import Image, LaserScan, Imu
from std_msgs.msg import Float32
rclpy.init(); n=rclpy.create_node('vigilar_usb'); c={}; v=[0.0]
for nom,tipo,top,qos in (('lidar',LaserScan,'/scan',q),('pantilt',Image,'/image_raw',1),('oak',Image,'/oak/rgb/image_raw',1),('prof',Image,'/oak/stereo/image_raw',1),('imu',Imu,'/imu/data_raw',q)):
    c[nom]=0
    n.create_subscription(tipo,top,lambda m,k=nom:c.__setitem__(k,c[k]+1),qos)
n.create_subscription(Float32,'/voltage',lambda m:v.__setitem__(0,m.data),q)
def tick():
    h=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5)))
    print(f'{h:%H:%M:%S} '+' '.join(f'{k}={x}' for k,x in c.items())+f' V={v[0]:.2f}',flush=True)
    for k in c: c[k]=0
n.create_timer(1.0,tick); rclpy.spin(n)
