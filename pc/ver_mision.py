#!/usr/bin/env python3
"""Crea informe.html de una misión y lo abre. Corre en el PC, sin internet.

Uso: pc/ver_mision.py DEMO-01        (o la ruta de la carpeta de la misión)
     --no-abrir   solo crea el archivo
"""
import base64
import glob
import html
import io
import json
import math
import os
import sys
import webbrowser

import numpy as np
from PIL import Image

FRENTE_LIDAR = 270.0  # ángulo del LiDAR que mira al frente del robot (medido el 2026-12-22)


def buscar(nombre):
    if os.path.isdir(nombre):
        return os.path.abspath(nombre)
    halladas = sorted(glob.glob(os.path.expanduser(f'~/Alpha_Builders_datos/*/datos/{nombre}')))
    if not halladas:
        raise SystemExit(f'No encuentro la misión {nombre}')
    return halladas[-1]


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return json.load(f)


def incrustar(imagen, formato='JPEG'):
    imagen.thumbnail((960, 960))
    memoria = io.BytesIO()
    imagen.save(memoria, formato, quality=85)
    return f'data:image/{formato.lower()};base64,{base64.b64encode(memoria.getvalue()).decode()}'


def colorear(mm, maximo):
    """Cerca en rojo, lejos en azul, negro sin dato."""
    t = np.clip(mm / maximo, 0, 1)
    paradas = [0, 0.25, 0.5, 0.75, 1]
    rgb = [np.interp(t, paradas, c) for c in ([200, 250, 240, 40, 30], [30, 140, 230, 180, 60], [30, 30, 40, 200, 180])]
    a = np.stack(rgb, axis=-1).astype(np.uint8)
    a[mm == 0] = 0
    return Image.fromarray(a)


def puntos_lidar(barrido, pos, yaw):
    for i, r in enumerate(barrido['rangos_m']):
        if not r:
            continue
        a = barrido['angulo_min'] + i * barrido['angulo_inc'] + math.radians(yaw - FRENTE_LIDAR)
        yield pos['x_m'] + r * math.cos(a), pos['y_m'] + r * math.sin(a)


def plano(capas):
    """Vista desde arriba. capas: (nombre, posición, giro, puntos del LiDAR)."""
    xs = [x for _, p, _, pts in capas for x in [p['x_m']] + [q[0] for q in pts]]
    ys = [y for _, p, _, pts in capas for y in [p['y_m']] + [q[1] for q in pts]]
    x0, x1, y0, y1 = math.floor(min(xs)) - 0.2, math.ceil(max(xs)) + 0.2, math.floor(min(ys)) - 0.2, math.ceil(max(ys)) + 0.2
    esc = 900 / max(x1 - x0, y1 - y0)
    X = lambda x: (x - x0) * esc
    Y = lambda y: (y1 - y) * esc
    ancho, alto = X(x1), Y(y0)
    s = [f'<svg viewBox="0 0 {ancho:.0f} {alto:.0f}" style="max-width:900px;width:100%;border:1px solid #999">']
    for m in range(math.ceil(x0), math.floor(x1) + 1):
        s.append(f'<line x1="{X(m):.1f}" y1="0" x2="{X(m):.1f}" y2="{alto:.0f}" stroke="#ddd"/>')
    for m in range(math.ceil(y0), math.floor(y1) + 1):
        s.append(f'<line x1="0" y1="{Y(m):.1f}" x2="{ancho:.0f}" y2="{Y(m):.1f}" stroke="#ddd"/>')
    for n, (nombre, p, yaw, pts) in enumerate(capas):
        relleno = 'fill="#000"' if n % 2 == 0 else 'fill="none" stroke="#777"'
        s += [f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="2" {relleno}/>' for x, y in pts]
    camino = ' '.join(f'{X(p["x_m"]):.1f},{Y(p["y_m"]):.1f}' for _, p, _, _ in capas)
    s.append(f'<polyline points="{camino}" fill="none" stroke="#000" stroke-dasharray="6 6"/>')
    for nombre, p, yaw, _ in capas:
        cx, cy, a = X(p['x_m']), Y(p['y_m']), math.radians(yaw)
        punta = [(cx + 22 * math.cos(a + d) * f, cy - 22 * math.sin(a + d) * f) for d, f in ((0, 1), (2.5, 0.7), (-2.5, 0.7))]
        s.append('<polygon points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in punta) + '" fill="#000"/>')
        s.append(f'<text x="{cx + 14:.1f}" y="{cy - 14:.1f}" font-size="20" font-weight="bold" '
                 f'stroke="#fff" stroke-width="4" paint-order="stroke">{html.escape(nombre)}</text>')
    s.append(f'<line x1="10" y1="{alto - 12:.0f}" x2="{10 + esc:.0f}" y2="{alto - 12:.0f}" stroke="#000" stroke-width="3"/>'
             f'<text x="10" y="{alto - 20:.0f}" font-size="16">1 m</text></svg>')
    return ''.join(s)


def mapa(carpeta, puntos):
    """El mapa del SLAM con los puntos encima. puntos: (nombre, posición, giro). None si no hay mapa."""
    ruta = os.path.join(carpeta, 'mapa.yaml')
    if not os.path.isfile(ruta):
        return None
    with open(ruta) as f:
        meta = dict(linea.split(':', 1) for linea in f if ':' in linea)
    res = float(meta['resolution'])
    ox, oy = json.loads(meta['origin'])[:2]
    im = Image.open(os.path.join(carpeta, meta['image'].strip())).convert('L')
    alto_m = im.height * res
    conocido = np.argwhere(np.array(im) != 205)  # 205 = sin explorar
    (f0, c0), (f1, c1) = conocido.min(axis=0), conocido.max(axis=0)
    margen = 10
    caja = (max(c0 - margen, 0), max(f0 - margen, 0), min(c1 + margen, im.width), min(f1 + margen, im.height))
    recorte = im.crop(tuple(int(v) for v in caja))
    esc = 900 / max(recorte.size)
    grande = recorte.resize((round(recorte.width * esc), round(recorte.height * esc)), Image.NEAREST)
    memoria = io.BytesIO()
    grande.save(memoria, 'PNG')
    X = lambda x: ((x - ox) / res - caja[0]) * esc
    Y = lambda y: ((alto_m - (y - oy)) / res - caja[1]) * esc
    w, h = grande.size
    s = [f'<svg viewBox="0 0 {w} {h}" style="max-width:900px;width:100%;border:1px solid #999">',
         f'<image width="{w}" height="{h}" href="data:image/png;base64,{base64.b64encode(memoria.getvalue()).decode()}"/>']
    for nombre, p, yaw in puntos:
        cx, cy, a = X(p['x_m']), Y(p['y_m']), math.radians(yaw)
        punta = [(cx + 24 * math.cos(a + d) * f, cy - 24 * math.sin(a + d) * f) for d, f in ((0, 1), (2.5, 0.7), (-2.5, 0.7))]
        s.append('<polygon points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in punta) + '" fill="#000" stroke="#fff" stroke-width="2"/>')
        s.append(f'<text x="{cx + 16:.1f}" y="{cy - 16:.1f}" font-size="24" font-weight="bold" '
                 f'stroke="#fff" stroke-width="5" paint-order="stroke">{html.escape(nombre)}</text>')
    metro = esc / res
    s.append(f'<line x1="12" y1="{h - 14}" x2="{12 + metro:.0f}" y2="{h - 14}" stroke="#000" stroke-width="4"/>'
             f'<text x="12" y="{h - 24}" font-size="18" stroke="#fff" stroke-width="4" paint-order="stroke">1 m</text></svg>')
    return ''.join(s)


def tabla(filas):
    return '<table>' + ''.join(f'<tr><th>{html.escape(str(a))}</th><td>{html.escape(str(b))}</td></tr>'
                               for a, b in filas) + '</table>'


def informe(carpeta):
    mision = leer(os.path.join(carpeta, 'mision.json'))
    tomas = []  # la última toma de cada punto
    for p in mision['puntos']:
        evidencias = leer(os.path.join(carpeta, p['point_id'], 'evidencias.json'))
        tomas.append((p, evidencias[-1]))

    def ruta(ev, clave):
        nombre = ev.get(clave)
        r = os.path.join(carpeta, ev['point_id'], nombre or '')
        return r if nombre and os.path.isfile(r) else None

    profundidades = {p['point_id']: np.array(Image.open(ruta(e, 'depth_image'))).astype(float)
                     for p, e in tomas if ruta(e, 'depth_image')}
    datos = [d[d > 0] for d in profundidades.values() if (d > 0).any()]
    maximo = float(np.percentile(np.concatenate(datos), 95)) if datos else 5000.0

    capas, secciones = [], []
    for p, e in tomas:
        pid = p['point_id']
        pos, orient = e['position'], e['orientation']
        barrido = leer(ruta(e, 'lidar_scan')) if ruta(e, 'lidar_scan') else None
        if isinstance(pos, dict):
            yaw = orient['robot_yaw_grados']
            capas.append((pid, pos, yaw, list(puntos_lidar(barrido, pos, yaw)) if barrido else []))
        figuras = []
        for clave, titulo in (('rgb_image', 'Cámara pan-tilt'), ('rgb_image_oak', 'OAK-D, color')):
            r = ruta(e, clave)
            figuras.append(f'<figure><img src="{incrustar(Image.open(r).convert("RGB"))}"><figcaption>{titulo}</figcaption></figure>'
                           if r else f'<figure>{titulo}: no disponible</figure>')
        if pid in profundidades:
            d = profundidades[pid]
            figuras.append(f'<figure><img src="{incrustar(colorear(d, maximo), "PNG")}"><figcaption>OAK-D, profundidad '
                           f'({100 * (d > 0).mean():.0f} % con dato)</figcaption></figure>')
        else:
            figuras.append('<figure>Profundidad: no disponible</figure>')
        filas = [('Elemento', p['elemento']), ('Fecha y hora', e['timestamp']),
                 ('Posición (m desde el arranque)', f"x {pos['x_m']}, y {pos['y_m']} ({pos['sistema']})" if isinstance(pos, dict) else pos),
                 ('Giro del robot (grados)', orient['robot_yaw_grados']),
                 ('Cámara pan / tilt ordenados (grados)', f"{orient['pan_ordenado_grados']} / {orient['tilt_ordenado_grados']}"),
                 ('Tiempo de captura (s)', p['tiempo_captura_s']), ('Tiempo en el punto (s)', p['tiempo_total_s']),
                 ('Robot quieto comprobado', 'sí' if p['quieto_comprobado'] else 'no'),
                 ('Observación', e['observation'])]
        secciones.append(f'<h2>{html.escape(pid)}</h2><div class="fotos">{"".join(figuras)}</div>{tabla(filas)}')

    escala = incrustar(colorear(np.tile(np.linspace(1, maximo, 300), (14, 1)), maximo), 'PNG')
    resumen = [('Misión', mision['mission_id']), ('Proyecto', mision['project_id']), ('Planta', mision['floor_id']),
               ('Estado', mision['estado']), ('Inicio', mision['inicio']), ('Fin', mision['fin']),
               ('Puntos', len(tomas))]
    recorrido = (plano(capas) + '<p>Flecha: hacia dónde mira el robot. Puntos: lo que detectó el LiDAR a 17,7 cm de altura '
                 '(negros en el 1.er punto, huecos en el 2.º, alternando). La posición sale de encoders e IMU y acumula error: '
                 'no es un mapa.</p>') if capas else '<p>Sin datos de posición.</p>'
    en_mapa = [(e['point_id'], e['position'], e['orientation']['robot_yaw_grados']) for _, e in tomas
               if isinstance(e['position'], dict) and e['position']['sistema'] == 'map']
    dibujo = mapa(carpeta, en_mapa)
    if dibujo:
        faltan = len(tomas) - len(en_mapa)
        recorrido = (dibujo + '<p>Mapa del LiDAR (SLAM). Negro: obstáculo a 17,7 cm de altura; blanco: libre; gris: sin explorar. '
                     'Flecha: dónde se tomaron las fotos y hacia dónde miraba el robot.</p>'
                     + (f'<p><b>{faltan} punto(s) sin posición en el mapa; no se dibujan.</b></p>' if faltan else ''))

    doc = f'''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Misión {html.escape(mision['mission_id'])}</title>
<style>body{{font-family:sans-serif;max-width:1200px;margin:auto;padding:16px}}table{{border-collapse:collapse}}
th,td{{border:1px solid #999;padding:4px 10px;text-align:left}}.fotos{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}}
figure{{margin:0;flex:1 1 360px}}img{{width:100%}}</style></head><body>
<h1>Informe de la misión {html.escape(mision['mission_id'])}</h1>
<h2>Recorrido</h2>{recorrido}
<h2>Resumen</h2>{tabla(resumen)}
{"".join(secciones)}
<p>Escala de profundidad: 0 m <img src="{escala}" style="width:300px;vertical-align:middle"> {maximo / 1000:.1f} m o más. Negro: sin dato.</p>
</body></html>'''
    salida = os.path.join(carpeta, 'informe.html')
    with open(salida, 'w', encoding='utf-8') as f:
        f.write(doc)
    return salida


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--no-abrir']
    if len(args) != 1:
        raise SystemExit(__doc__)
    salida = informe(buscar(args[0]))
    print(salida)
    if '--no-abrir' not in sys.argv:
        webbrowser.open('file://' + salida)
