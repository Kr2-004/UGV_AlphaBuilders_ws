"""Guarda el barrido del LiDAR (en base_footprint) y las posiciones de /odom y del filtro. No mueve el robot.
Uso: python3 ruta.py inicio|fin"""
import json, math, sys, time
import numpy as np
import rclpy, tf2_ros
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Float32

rclpy.init()
n = rclpy.create_node('ruta')
buf = tf2_ros.Buffer(); tf2_ros.TransformListener(buf, n)
scans, pos, v = [], {}, [0.0]
def pose(k, m):
    p, q = m.pose.pose.position, m.pose.pose.orientation
    pos[k] = [p.x, p.y, 2 * math.atan2(q.z, q.w)]
for k, t in (('odom', '/odom'), ('a', '/fusion/a'), ('b', '/fusion/b')):
    n.create_subscription(Odometry, t, lambda m, k=k: pose(k, m), 10)
n.create_subscription(LaserScan, '/scan', scans.append, qos_profile_sensor_data)
n.create_subscription(Float32, '/voltage', lambda m: v.__setitem__(0, m.data), qos_profile_sensor_data)
fin = time.monotonic() + 6
while time.monotonic() < fin:
    rclpy.spin_once(n, timeout_sec=0.05)
if len(scans) < 20 or len(pos) < 3:
    raise SystemExit(f'Faltan datos: {len(scans)} barridos, posiciones {list(pos)}')
tf = buf.lookup_transform('base_footprint', scans[-1].header.frame_id, rclpy.time.Time()).transform
yaw = 2 * math.atan2(tf.rotation.z, tf.rotation.w)
pts = []
for m in scans[-10:]:
    r = np.array(m.ranges, float); a = m.angle_min + np.arange(len(r)) * m.angle_increment
    ok = np.isfinite(r) & (r > 0.2) & (r < 8)
    x, y = r[ok] * np.cos(a[ok]), r[ok] * np.sin(a[ok])
    pts.append(np.c_[math.cos(yaw) * x - math.sin(yaw) * y + tf.translation.x,
                     math.sin(yaw) * x + math.cos(yaw) * y + tf.translation.y])
json.dump({'pos': pos, 'pts': np.concatenate(pts).round(4).tolist(), 'v': v[0]}, open(f'/tmp/ruta_{sys.argv[1]}.json', 'w'))
print(f'{sys.argv[1]}: {len(scans)} barridos, V={v[0]:.2f}, TF del LiDAR yaw {math.degrees(yaw):.0f}°, posiciones',
      {k: [round(p[0], 2), round(p[1], 2), round(math.degrees(p[2]))] for k, p in pos.items()})
