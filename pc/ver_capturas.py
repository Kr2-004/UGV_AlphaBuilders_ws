#!/usr/bin/env python3
"""Crea informe.html de las capturas de captura.py: mapa con los puntos y sus fotos.

Uso: pc/ver_capturas.py OBRA-20261230   (o la ruta de la carpeta)
     --no-abrir   solo crea el archivo
"""
import glob
import html
import math
import os
import sys
import webbrowser

import numpy as np
from PIL import Image

from ver_mision import colorear, incrustar, leer, mapa, tabla


def buscar(nombre):
    if os.path.isdir(nombre):
        return os.path.abspath(nombre)
    halladas = sorted(glob.glob(os.path.expanduser(f'~/Alpha_Builders_datos/*/datos/{nombre}')))
    if not halladas:
        raise SystemExit(f'No encuentro la carpeta {nombre}')
    return halladas[-1]


def figura(carpeta, ev, clave, pie):
    ruta = os.path.join(carpeta, ev['point_id'], ev.get(clave) or '')
    if not os.path.isfile(ruta):
        return f'<figure>{html.escape(pie)}: no disponible</figure>'
    if clave == 'depth_image':
        imagen, formato = colorear(np.array(Image.open(ruta)).astype(float), 4000), 'PNG'
    else:
        imagen, formato = Image.open(ruta).convert('RGB'), 'JPEG'
    imagen.thumbnail((640, 640))
    return f'<figure><img src="{incrustar(imagen, formato)}"><figcaption>{html.escape(pie)}</figcaption></figure>'


def posicion(ev):
    p = ev['position']
    if not isinstance(p, dict):
        return p
    return f"x {p['x_m']}, y {p['y_m']} ({p['sistema']}), robot a {ev['orientation']['robot_yaw_grados']}°"


def informe(carpeta):
    puntos = {os.path.basename(os.path.dirname(r)): leer(r)
              for r in sorted(glob.glob(os.path.join(carpeta, '*', 'evidencias.json')))}
    puntos = {k: v for k, v in puntos.items() if v}
    if not puntos:
        raise SystemExit(f'No hay capturas en {carpeta}')

    marcas, secciones, con_marca = [], [], set()
    for pid, evidencias in puntos.items():
        sitios = []  # primera foto de cada sitio: más de 30 cm es otro sitio
        for e in evidencias:
            p = e['position']
            if isinstance(p, dict) and p['sistema'] == 'map' and all(
                    math.hypot(p['x_m'] - q['position']['x_m'], p['y_m'] - q['position']['y_m']) > 0.3
                    for q in sitios):
                sitios.append(e)
        for n, e in enumerate(sitios, 1):
            nombre = f'{pid}.{n}' if len(sitios) > 1 else pid
            marcas.append((nombre, e['position'], e['orientation']['robot_yaw_grados']))
        con_marca.update([pid] if sitios else [])
        s = [f'<h2>{html.escape(pid)}</h2><p>{html.escape(posicion(evidencias[0]))}. '
             f'{html.escape(evidencias[0]["timestamp"])}. Observación: {html.escape(evidencias[-1]["observation"])}</p>']
        fotos = []
        for e in evidencias:
            if e['tipo_foto'] != 'obstaculo':
                o = e['orientation']
                fotos.append(figura(carpeta, e, 'rgb_image',
                                    f"{e['tipo_foto']} (pan {o['pan_ordenado_grados']}, tilt {o['tilt_ordenado_grados']})"))
        if fotos:
            s.append(f'<div class="fotos">{"".join(fotos)}</div>')
        for e in evidencias:
            if e['tipo_foto'] == 'obstaculo':
                s.append(f'<h3>{html.escape(e["caso"])}</h3><div class="fotos">'
                         + figura(carpeta, e, 'rgb_image_oak', 'OAK-D, color')
                         + figura(carpeta, e, 'depth_image', 'OAK-D, profundidad') + '</div>'
                         + tabla([('Distancia real (cm)', e['distancia_real_cm']),
                                  ('Altura o profundidad real (cm)', e['altura_o_profundidad_cm']),
                                  ('Posición', posicion(e)), ('Hora', e['timestamp'])]))
        secciones.append(''.join(s))

    dibujo = mapa(carpeta, marcas)
    sin = [p for p in puntos if p not in con_marca]
    recorrido = (dibujo or '<p>No hay mapa.yaml en la carpeta.</p>') + \
        (f'<p><b>Sin posición en el mapa: {html.escape(", ".join(sin))}</b></p>' if sin else '')
    nombre = os.path.basename(carpeta)
    doc = f'''<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(nombre)}</title>
<style>body{{font-family:sans-serif;max-width:1200px;margin:auto;padding:16px}}table{{border-collapse:collapse}}
th,td{{border:1px solid #999;padding:4px 10px;text-align:left}}.fotos{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}}
figure{{margin:0;flex:0 1 360px}}img{{width:100%}}</style></head><body>
<h1>Capturas {html.escape(nombre)}</h1>{recorrido}
<p>Profundidad: cerca en rojo, lejos en azul (4 m o más), negro sin dato.</p>{"".join(secciones)}</body></html>'''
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
