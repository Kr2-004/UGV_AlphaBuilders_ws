# Simulación de navegación (Gazebo, RViz, SLAM y Nav2)

El piso se simula solo con los muros ya construidos. El robot arma su propio mapa y va a puntos sacados del plano.

## Cómo ejecutar las pruebas

En una terminal del PC (con pantalla, para ver Gazebo y RViz):

    cd ~/Alpha_Setup/UGV_AlphaBuilders_ws/sim

| Prueba | Comando | Resultados en `~/Alpha_Builders_datos/sim/` |
|---|---|---|
| 9 puntos, caso ideal | `./probar.sh` | `mision.out`, `mapa_sim.pgm` |
| Las 14 paradas de la obra del 30/12, caso ideal | `ESCENARIO=escenario_obra14.json ./probar.sh` | los mismos (se sobrescriben) |
| Con errores de obra, **alineando** con el plano | `./probar_alineado.sh` | `alineado.out`, `mapa_alineado.pgm` |
| Con los mismos errores, **sin** alinear | `./probar_alineado.sh sin-alinear` | `sin-alinear.out`, `mapa_sin-alinear.pgm` |
| Manual, sin misión | `./lanzar.sh` | destinos con **Nav2 Goal** en RViz |

- Corre **una a la vez**. Cada una tarda entre 7 y 15 minutos.
- El robot empieza a moverse unos 30 segundos después de abrir las ventanas. No uses **Nav2 Goal** durante una misión.
- Para detener: `Ctrl+C` y espera unos 30 segundos a que se cierre todo.
- Si dice que ya hay una simulación corriendo: `pgrep -af 'slam_toolbox|gzserver'` y ciérrala antes.
- El aviso de Gazebo sobre el fin de soporte es normal.

`ESCENARIO` también funciona con `probar_alineado.sh`.

## Qué dio (30/12/2026)

| Prueba | Resultado |
|---|---|
| 9 puntos, ideal | 9 de 9, dos veces |
| 14 paradas, ideal | 14 de 14 |
| Alineando | 9 de 9 a menos de 0,5 m del punto real (mediana 0,23 m) |
| Sin alinear | 2 de 9 (mediana 0,79 m) |

## Cadenas de humedad y OAK-D

Las cadenas miden 15 cm y el LiDAR (17,7 cm) pasa por encima. Si el escenario tiene la clave `cadenas` (archivo de segmentos, fuera del repo), se agregan al mundo. Con `OAK=1` se simula la cámara de profundidad y sus obstáculos van a una capa aparte de Nav2.

    ESCENARIO=escenario_cadenas.json ./probar.sh          # sin cámara
    OAK=1 ESCENARIO=escenario_cadenas.json ./probar.sh    # con cámara

Resultado (31/12/2026, caso ideal): sin cámara 2 de 7 y atascado; con cámara 8 de 9 en dos corridas, con un fallo distinto en cada una. La capa de la cámara no borra obstáculos, así que una persona quedaría marcada.

## Escenario realista

- `ERROR_VARIABLE=1`: el error de odometría cambia cada medio metro o 45 grados, hay deriva y patinadas (`SEMILLA` cambia la secuencia).
- El escenario puede traer `obstaculos` (`[x, y, giro, ancho, fondo, alto]`) y `huecos` (`[x, y, ancho, largo]`).
- Con `OAK=1`, lo que la cámara ve bajo el piso se marca como obstáculo. Esto solo existe en la simulación.

    OAK=1 ERROR_VARIABLE=1 ESCENARIO=escenario_realista.json ./probar_alineado.sh

Resultados (31/12/2026, una corrida de cada caso):

| Prueba | Resultado |
|---|---|
| Alineando con error variable | 8 de 9; al final el error de ubicación saltó a 1,06 m |
| Además cadenas, 14 obstáculos, 4 huecos y cámara | 5 de 8 probados; atascado en una tabla de 5 cm |

**Los huecos no quedaron verificados:** no hubo caídas, pero la cámara no marcó ninguno de los 4 y no se comprobó que llegara a verlos de frente.

## Errores de obra

`lanzar_alineado.sh` coloca el robot corrido de donde cree estar y mide mal su odometría. Se pueden cambiar:

| Variable | Por defecto | Qué es |
|---|---|---|
| `ERROR_X` | `0.3` | Metros corridos al arrancar |
| `ERROR_GIRO_INICIAL` | `10` | Grados girados al arrancar |
| `ERROR_DIST` | `0.95` | Distancia medida / real |
| `ERROR_GIRO` | `1.08` | Giro medido / real |

Ejemplo: `ERROR_X=0.6 ERROR_GIRO_INICIAL=15 ./probar_alineado.sh`

## Qué hace cada archivo

| Archivo | Qué hace |
|---|---|
| `lanzar.sh`, `lanzar_alineado.sh` | Abren Gazebo, el robot, SLAM, Nav2 y RViz |
| `probar.sh`, `probar_alineado.sh` | Lanzan, recorren los puntos y guardan el mapa |
| `mision.py`, `mision_alineada.py` | Mandan al robot punto por punto |
| `alinear.py` | Acomoda el mapa del robot sobre el plano |
| `odom_ruidoso.py` | Mete el error de odometría |
| `mundo.py` | Construye el piso en 3D |
| `oak_sim.py` | Deja la cámara simulada como la OAK-D: alcance y ruido |
| `nav2_oak.py` | Agrega a `nav2.yaml` la capa de la cámara |
| `modelo.py` | Adapta el modelo de Waveshare (LiDAR de 270° y 8 m, movimiento plano) |
| `nav2.yaml`, `slam.yaml` | Ajustes de navegación y SLAM |

## Lo que hace falta en el PC

ROS 2 Humble con Nav2, slam_toolbox, Gazebo Classic y el paquete `ugv_gazebo` de Waveshare ya compilado (`UGV_WS`, por defecto `~/Alpha_Builders/ugv_ws`).

Los muros, puntos y coordenadas de la obra **no están en este repo** (es público). Se leen de `~/Alpha_Builders_datos/`:

- `sim/escenario.json`: arranque, puntos, escombro, vista de la cámara y rutas de los datos (ver `escenario.ejemplo.json`).
- `sim/escenario_obra14.json`: las 14 paradas de la obra.
- Corte del modelo IFC (muros y columnas como segmentos) y lista de muros construidos.

## Límites

Sin personas. La detección de huecos no está verificada. Sin `ERROR_VARIABLE`, el error de odometría es un factor constante. Nada de esto se ha probado en el robot real.
