"""Posición real final respecto al inicio (ICP de los barridos) contra /odom y el filtro."""
import json, math
import numpy as np
from scipy.spatial import cKDTree
A, B = (json.load(open(f'ruta_{x}.json')) for x in ('inicio', 'fin'))
P, Q = np.array(A['pts']), np.array(B['pts'])   # referencia y final
arbol = cKDTree(P)
_, vec = arbol.query(P, k=12)
normal = np.array([np.linalg.eigh(np.cov(P[i].T))[1][:, 0] for i in vec])
def R(a): return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
def icp(x, y, a):
    for d_max in [0.5]*15 + [0.2]*15 + [0.08]*20 + [0.04]*20:
        T = Q @ R(a).T + [x, y]
        d, i = arbol.query(T)
        s = d < d_max
        nn, t = normal[i[s]], T[s]
        e = ((P[i[s]] - t) * nn).sum(1)
        J = np.c_[nn, nn[:, 1] * (t[:, 0] - x) - nn[:, 0] * (t[:, 1] - y)]
        w = 1 / (1 + (e / 0.03) ** 2)
        dx, dy, da = np.linalg.lstsq(J * w[:, None], e * w, rcond=None)[0]
        x, y, a = x + dx, y + dy, a + da
    d, _ = arbol.query(Q @ R(a).T + [x, y])
    return (d < 0.03).mean(), x, y, a, np.median(d[d < 0.1])
mejor = max((icp(x, y, math.radians(g)) for x in (-0.2, 0, 0.2) for y in (-0.2, 0, 0.2) for g in range(-30, 31, 15)), key=lambda r: r[0])
f, x, y, a, res = mejor
print(f'REAL (LiDAR): x {100*x:+.1f} cm, y {100*y:+.1f} cm, rumbo {math.degrees(a):+.1f}°  (coincide {f:.0%}, residuo {1000*res:.0f} mm)')
for k in ('odom', 'a', 'b'):
    x0, y0, a0 = A['pos'][k]; x1, y1, a1 = B['pos'][k]
    rx, ry = R(-a0) @ [x1 - x0, y1 - y0]
    da = math.atan2(math.sin(a1 - a0), math.cos(a1 - a0))
    print(f'{k:5s}: x {100*rx:+.1f} cm, y {100*ry:+.1f} cm, rumbo {math.degrees(da):+.1f}°  -> error de posición '
          f'{100*math.hypot(rx-x, ry-y):.1f} cm, de rumbo {math.degrees(math.atan2(math.sin(da-a), math.cos(da-a))):+.1f}°')
