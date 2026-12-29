"""Estimación de AMCL en coordenadas de las dos paredes de referencia. No mueve nada. Uso: medir.py ETIQUETA"""
import sys, json, math, time
import numpy as np, rclpy, tf2_ros
from geometry_msgs.msg import PoseWithCovarianceStamped
from sensor_msgs.msg import LaserScan
from std_srvs.srv import Empty
from rclpy.qos import QoSProfile, DurabilityPolicy, qos_profile_sensor_data
W = json.load(open('/tmp/loc/paredes.json'))
rclpy.init(); n = rclpy.create_node('medir_loc'); cov = []; sc = []
buf = tf2_ros.Buffer(); tf2_ros.TransformListener(buf, n)
n.create_subscription(PoseWithCovarianceStamped, '/amcl_pose', cov.append, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
n.create_subscription(LaserScan, '/scan', sc.append, qos_profile_sensor_data)
cli = n.create_client(Empty, '/request_nomotion_update'); cli.wait_for_service(timeout_sec=10)
def girar(s):
    fin = time.monotonic() + s
    while time.monotonic() < fin:
        rclpy.spin_once(n, timeout_sec=0.05)
for _ in range(10):
    cli.call_async(Empty.Request()); girar(0.5)
girar(2)
t = buf.lookup_transform('map', 'base_footprint', rclpy.time.Time()).transform
q = t.rotation; yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
base = np.array([t.translation.x, t.translation.y])
lidar = base + 0.044 * np.array([math.cos(yaw), math.sin(yaw)])
nf = np.array(W['fondo']['n']); ni = np.array(W['izquierda']['n'])
X = W['izquierda']['d'] - ni @ lidar; Y = W['fondo']['d'] - nf @ lidar
cero = math.atan2(nf[1], nf[0])
rumbo = lambda a: math.degrees(math.atan2(math.sin(a - cero), math.cos(a - cero)))
# rumbo real: se ajusta cada pared en el barrido actual y se compara su dirección con la del mapa
pts = []
for m in sc[-15:]:
    r = np.array(m.ranges); a = m.angle_min + m.angle_increment * np.arange(len(r)) + math.pi/2 + yaw
    ok = np.isfinite(r) & (r > 0.08) & (r < 6)
    pts.append(lidar + np.c_[r[ok]*np.cos(a[ok]), r[ok]*np.sin(a[ok])])
P = np.vstack(pts); err = []
for k in ('fondo', 'izquierda'):
    w = W[k]; nn, u, c = np.array(w['n']), np.array(w['u']), np.array(w['c'])
    s = (np.abs(P @ nn - w['d']) < 0.20) & (np.abs((P - c) @ u) < w['L']/2 + 0.05)
    Q = P[s]
    for lim in (0.20, 0.08, 0.04, 0.03):
        if len(Q) < 60: break
        med = Q.mean(0); v = np.linalg.svd(Q - med, full_matrices=False)[2][0]
        v = v if v @ u > 0 else -v
        Q = P[s][np.abs((P[s] - med) @ np.array([-v[1], v[0]])) < lim]
    if len(Q) >= 60 and np.ptp((Q - c) @ u) > 0.3:
        err.append((math.atan2(u[0]*v[1] - u[1]*v[0], float(u @ v)), len(Q)))
real = yaw - sum(e*k for e, k in err)/sum(k for _, k in err) if err else None
C = cov[-1].pose.covariance if cov else [float('nan')]*36
res = {'punto': sys.argv[1], 'X_cm': round(100*float(X), 1), 'Y_cm': round(100*float(Y), 1), 'rumbo_est': round(rumbo(yaw), 1),
       'rumbo_real': None if real is None else round(rumbo(real), 1), 'paredes_rumbo': len(err),
       'sigma_cm': round(100*math.sqrt(C[0] + C[7]), 1), 'sigma_deg': round(math.degrees(math.sqrt(C[35])), 1)}
print(json.dumps(res, ensure_ascii=False))
open('/tmp/loc/mediciones.jsonl', 'a').write(json.dumps(res) + '\n')
# coincidencia: fracción de lo que ve el LiDAR (a menos de 3 m) que cae a menos de 6 cm de una pared del mapa
from nav_msgs.msg import OccupancyGrid
from scipy.ndimage import distance_transform_edt
mp = []
n.create_subscription(OccupancyGrid, '/map', mp.append, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
while not mp:
    girar(0.2)
g = mp[-1]; res_m = g.info.resolution
D = distance_transform_edt(np.array(g.data, np.int8).reshape(g.info.height, g.info.width) < 50) * res_m
Q = P[np.linalg.norm(P - lidar, axis=1) < 3]
ij = np.floor((Q - [g.info.origin.position.x, g.info.origin.position.y]) / res_m).astype(int)
dentro = (ij[:, 0] >= 0) & (ij[:, 0] < g.info.width) & (ij[:, 1] >= 0) & (ij[:, 1] < g.info.height)
coin = float((D[ij[dentro, 1], ij[dentro, 0]] < 0.06).sum()) / len(Q)
print(f'coincidencia {sys.argv[1]}: {coin:.0%}')
open('/tmp/loc/coincidencia.txt', 'a').write(f'{sys.argv[1]} {coin:.3f}\n')
