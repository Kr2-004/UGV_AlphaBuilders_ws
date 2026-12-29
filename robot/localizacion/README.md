# Localización sobre un mapa (AMCL)
Se usa con `vigilante.py` ya corriendo. Dentro del contenedor:

1. Copiar a `/tmp/loc/` estos archivos, el mapa (`area_toolbox.pgm` y `.yaml`, guardado con `map_saver_cli`) y `paredes.json`.
2. En `amcl.yaml`, `initial_pose` es la marca de salida del primer mapa: cambiarla para otro mapa.
3. `bash /tmp/loc/arrancar.sh`
4. `python3 medir.py ETIQUETA`: estimación respecto a dos paredes de referencia, duda (sigma) y coincidencia del barrido con el mapa. No mueve el robot.

Sin posición inicial: `ros2 service call /reinitialize_global_localization std_srvs/srv/Empty`.

`paredes.json` describe las dos paredes de referencia del área medida (normal `n`, distancia `d`, dirección `u`, centro `c`, largo `L`); es propio de cada mapa y no se guarda aquí.
