
Los comandos del PC se corren desde la carpeta del repo. En el robot, el repo está en `~/UGV_AlphaBuilders_ws` (dentro del contenedor, `/home/ws/UGV_AlphaBuilders_ws`).

## Antes de salir (con internet, una sola vez)
1. Encender el robot, conectar el PC a `AccessPopup` y correr `propios/obra/pc.sh actualizar` (hace `git pull` en el robot, que necesita internet)
2. Ensayo completo de la sección siguiente, con un punto P00.

`pc.sh` elige la IP según la red del PC. Si la del robot en GERENCIA cambia: `export ROBOT_IP=<IP>` en cada terminal del PC.

## En obra
| Terminal | Dónde | Comandos |
|---|---|---|
| 0 | PC | `propios/obra/pc.sh hora`. **Cada vez que se enciende el robot**, antes del paso 1 |
| 1 | Robot | `ssh jetson@192.168.50.5`, `UGV_AlphaBuilders_ws/propios/jetson/modo_robot.sh ros`, `docker exec -it ugv_jetson_ros_humble bash`, `bash /home/ws/UGV_AlphaBuilders_ws/propios/obra/iniciar_robot.sh` |
| 2 | PC | `propios/obra/pc.sh mapa` |
| 3 | Robot | `ssh`, `docker exec -it ugv_jetson_ros_humble bash`, `ros2 run ugv_tools keyboard_ctrl` (i adelante, coma atrás, j/l girar, espacio parar) |
| 4 | Robot | `ssh`, `docker exec -it ugv_jetson_ros_humble bash`, `cd /home/ws/UGV_AlphaBuilders_ws/propios/obra`, `python3 captura.py P01 --planta "<planta>"` |

## En cada punto
1. Llegar con el teleop y soltar las teclas. Orientar el **robot** hacia el elemento: la OAK-D es fija y solo mira al frente.
2. `p` panorámica, apuntar con `a d w s`, `e` dirigida.
3. En otra terminal del PC: `propios/obra/pc.sh ver P01`. Si una foto salió mal, corregir con `a d w s` y repetirla (no borra la anterior).
4. Acercarse, `t` detalle (la cámara no tiene zoom óptico).
5. `n` anotar lo que se ve a ojo, `q`.
6. Celular: las mismas 3 vistas; anotar la hora y el punto.
7. Medir con el láser la distancia a dos muros o ejes conocidos y anotarla (la posición del mapa parte de donde se encendió el SLAM, no de los ejes de obra).

## Al terminar
1. PC: `propios/obra/pc.sh guardar_mapa` (con el mapa todavía abierto).
2. Terminal 1: `Ctrl+C`.
3. PC: `propios/obra/pc.sh traer`

## Seguridad y fallos
- Interruptor del robot a mano. Sin órdenes, frena solo (1 s; si cae el WiFi puede tardar más). El LiDAR no ve obstáculos bajos (~6 cm) y el teleop no evade nada: mirar el piso, no solo la pantalla. Cuidado con bordes, huecos y escaleras.
- Si cae el WiFi, `captura.py` se corta con el SSH; lo ya capturado queda guardado. Volver a correr el mismo punto agrega, no borra.
- Si no hay mapa o RViz da errores de TF: apagar con `Ctrl+C`, correr `pc.sh hora` y volver a encender.
- Si el WiFi se pone lento: cerrar RViz (guardar antes el mapa).

## Mapa armado después (sin depender del WiFi)
`iniciar_robot.sh` graba el LiDAR en un rosbag en el robot; no hace falta `pc.sh mapa` durante el recorrido.
1. Recorrer despacio y volver al punto de partida.
2. Cerrar `iniciar_robot.sh` con `Ctrl+C` **antes** de apagar el robot.
3. PC, con el robot en red: `propios/obra/pc.sh traer`
4. PC: `propios/obra/rehacer_mapa.sh` (usa el bag más reciente; guarda el mapa junto a él).

## Si un sensor se cae
- `iniciar_robot.sh` lo detecta y reinicia solo ese programa. En su terminal se ve `SIN DATOS de: ...` y luego `recuperado`.
- `captura.py` espera y reintenta (3 intentos). Si al final falta algo muestra `TOMA INCOMPLETA`: **no dejar el punto**.
- Si aparece `NO SE RECUPERA`: `Ctrl+C`, apagar y encender el robot, `pc.sh hora` y volver a `iniciar_robot.sh`.
- Cada caída queda en `logs/<fecha>/fallos.log` (equipos USB visibles, voltaje y mensajes del sistema) y en `kernel.log`.
