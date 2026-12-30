# Prueba en obra 30/12: SLAM, barrido de cámara y obstáculos

## Antes de salir
- [ ] Baterías cargadas y repuesto (el ensayo terminó en 11,2 V)
- [ ] PC cargado, cable USB-C, cinta o láser, celular
- [ ] Robot ya actualizado (en `main`, 30/12)

## 1. Encender (en obra)
Conecta el PC a la red `AccessPopup` del robot.

**Terminal 1 – PC** (cada vez que se encienda el robot; pide la clave):

    cd ~/Alpha_Setup/UGV_AlphaBuilders_ws
    pc/pc.sh hora

**Terminal 2 – Robot** (sensores y mapa; déjala abierta):

    ssh jetson@192.168.50.5
    ./modo_robot.sh ros
    docker exec -it ugv_jetson_ros_humble bash
    bash /home/ws/UGV_AlphaBuilders_ws/robot/iniciar_robot.sh

Espera **`Listo: todos los sensores envían datos`**.

El mapa empieza donde está el robot al encender: **marca ese punto en el piso** con cinta.

## 2. Manejar

**Terminal 1 – PC**:

    pc/pc.sh rearmar
    pc/pc.sh teleop

`i` avanza, `,` retrocede, `j` / `l` giran, `k` para.

**No abras `pc/pc.sh mapa`** (RViz): en el ensayo se cayeron los sensores con él abierto.

## 3. En cada parada

**Terminal 3 – Robot** (cambia `P01`, la planta y la obra):

    ssh jetson@192.168.50.5
    docker exec -it ugv_jetson_ros_humble bash
    cd /home/ws/UGV_AlphaBuilders_ws/robot
    python3 captura.py P01 --mision OBRA-20261230 --planta "piso X" --proyecto "nombre de la obra"

| Tecla (y Enter) | Qué hace |
|---|---|
| `b` | Barrido automático, unos 40 s. Robot quieto. `Ctrl+C` lo detiene |
| `o` | Obstáculo o hueco: pide caso, distancia y altura o profundidad |
| `n` | Anotar observación |
| `g` | **Siguiente punto** (`P01` → `P02`), sin salir. Úsala antes de moverte |
| `q` | Terminar y salir |

Si sale `TOMA INCOMPLETA`, repite antes de moverte.

## 4. Obstáculos y huecos (`o`)
Robot quieto y mirando al objeto (la OAK-D solo mira al frente), a **50 cm o más**. **Dos tomas por caso.**

| Caso | Distancia (cm) | Altura o profundidad (cm) | Tomado |
|---|---|---|---|
| Escombro | | | |
| Ladrillo o bloque | | | |
| Tubo | | | |
| Cable | | | |
| Perfil metálico | | | |
| Escalón | | | |
| Borde de losa | | | |
| Ducto o hueco abierto | | | |
| Zona oscura | | | |

**Huecos y bordes:** el robot no frena solo. Déjalo a **1 m o más**, no avances hacia el borde y no lo pongas donde pueda caer sobre alguien.

## 5. Validar el mapa
Mide 5 o 6 distancias entre paredes o columnas y anótalas con una foto de dónde se midió.

| Entre qué | Medida (cm) |
|---|---|
| | |
| | |
| | |
| | |
| | |

## 6. Terminar
1. Vuelve al punto marcado.
2. El mapa se guarda solo en cada `g` o `q`. Para incluir la vuelta completa, pulsa `g` al volver y luego `q`.
3. Terminal 2: `Ctrl+C`.
4. Conecta el **USB-C** y en el PC (no copies por WiFi):

       ROBOT_IP=192.168.55.1 pc/pc.sh traer

   Si pregunta si confías en el equipo, responde `yes`.

5. Ver el mapa con los puntos y sus fotos:

       pc/ver_capturas.py OBRA-20261230

## Registros (se guardan solos y llegan con `traer`)
| Archivo | Para qué |
|---|---|
| `logs/<fecha>/fallos.log` | Sensores caídos y equipos USB visibles |
| `logs/<fecha>/bringup.log` | Bloqueos y rearmes del movimiento |
| `logs/<fecha>/kernel.log` | Fallos de USB del sistema |
| `logs/<fecha>/jetson.csv` | Batería, consumo, temperatura y memoria |
| `logs/<fecha>/bag` | LiDAR, odometría, IMU, órdenes de teleop y bloqueo |
| `datos/<misión>/captura.log` | Cada foto, intentos y lo que faltó |
| `wifi.csv` | Señal WiFi cada 2 s |

Si algo falla, **anota la hora** y lo que estabas haciendo. No apagues el robot sin hacer `Ctrl+C` en la terminal 2.

## Si algo falla
| Síntoma | Qué hacer |
|---|---|
| El teleop no mueve el robot | `pc/pc.sh rearmar` |
| `SIN DATOS de: ...` | Esperar `Listo`, rearmar y repetir la toma |
| `NO SE RECUPERA` | `Ctrl+C`, reiniciar el robot y volver a la sección 1 |
| Bloqueado por batería baja (9 V) | Cambiar baterías y reiniciar |
| Se corta el WiFi | Lo capturado queda guardado; volver a correr el mismo punto agrega |

Cada reinicio de sensores del paso 1 empieza un **mapa nuevo**.
