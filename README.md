# UGV Beast de Alpha Builders

Scripts para usar el Waveshare UGV Beast en obra y registro de lo que cambia frente al software de fábrica.

| Carpeta | Contenido |
|---|---|
| `robot/` | Lo que se usa en el robot |
| `pc/` | Lo que se usa en el PC |
| `pruebas/` | Mediciones y diagnósticos de una sola vez |
| `fabrica/` | Cambios sobre el software original: commits base, parches y configuración del sistema |
| `herramientas/` | `recoger.sh` (robot → repo) y `verificar.sh` (¿falta algo?) |

El detalle de cada cambio está en `CAMBIOS.md`.

## El repo en el robot
Está clonado en `~/UGV_AlphaBuilders_ws`, sin credenciales (solo permite leer). Dentro del contenedor es `/home/ws/UGV_AlphaBuilders_ws`.

    git -C ~/UGV_AlphaBuilders_ws pull

`modo_robot.sh` tiene además un enlace en la carpeta personal:

    ln -s UGV_AlphaBuilders_ws/robot/modo_robot.sh ~/modo_robot.sh

## Uso en obra
Los comandos del PC se corren desde la carpeta del repo.

### Antes de salir (con internet, una sola vez)
1. Encender el robot, conectar el PC a `AccessPopup` y correr `pc/pc.sh actualizar` (hace `git pull` en el robot, que necesita internet)
2. Ensayo completo de la sección siguiente, con un punto P00.

`pc.sh` elige la IP según la red del PC. Si la del robot en GERENCIA cambia: `export ROBOT_IP=<IP>` en cada terminal del PC.

### En obra
| Terminal | Dónde | Comandos |
|---|---|---|
| 0 | PC | `pc/pc.sh hora`. **Cada vez que se enciende el robot**, antes del paso 1 |
| 1 | Robot | `ssh jetson@192.168.50.5`, `./modo_robot.sh ros`, `docker exec -it ugv_jetson_ros_humble bash`, `bash /home/ws/UGV_AlphaBuilders_ws/robot/iniciar_robot.sh` |
| 2 | PC | No abrir `pc/pc.sh mapa` mientras se maneja: con RViz por WiFi se cayeron los sensores (una prueba, causa sin confirmar). El mapa lo arma el robot |
| 3 | Robot | `ssh`, `docker exec -it ugv_jetson_ros_humble bash`, `ros2 run ugv_tools keyboard_ctrl` (i adelante, coma atrás, j/l girar, espacio parar) |
| 4 | Robot | `ssh`, `docker exec -it ugv_jetson_ros_humble bash`, `cd /home/ws/UGV_AlphaBuilders_ws/robot`, `python3 captura.py P01 --planta "<planta>"` |

### En cada punto
1. Llegar con el teleop y soltar las teclas. Orientar el **robot** hacia el elemento: la OAK-D es fija y solo mira al frente.
2. `p` panorámica, apuntar con `a d w s`, `e` dirigida.
3. En otra terminal del PC: `pc/pc.sh ver P01`. Si una foto salió mal, corregir con `a d w s` y repetirla (no borra la anterior).
   - `b` barre y fotografía sola 10 posiciones (robot quieto). `o` toma un obstáculo o hueco con su caso y medidas.
4. Acercarse, `t` detalle (la cámara no tiene zoom óptico).
5. `n` anotar lo que se ve a ojo, `q`.
6. Celular: las mismas 3 vistas; anotar la hora y el punto.
7. Medir con el láser la distancia a dos muros o ejes conocidos y anotarla (la posición del mapa parte de donde se encendió el SLAM, no de los ejes de obra).

### Al terminar
1. PC: `pc/pc.sh guardar_mapa` (con el mapa todavía abierto).
2. Terminal 1: `Ctrl+C`.
3. PC: `pc/pc.sh traer`

### Seguridad y fallos
- Interruptor del robot a mano. Sin órdenes, frena solo (1 s; si cae el WiFi puede tardar más). El LiDAR no ve obstáculos bajos (~6 cm) y el teleop no evade nada: mirar el piso, no solo la pantalla. Cuidado con bordes, huecos y escaleras.
- El robot arranca **bloqueado**: antes del teleop, `pc/pc.sh rearmar`. Se vuelve a bloquear si pierde el LiDAR (hay que rearmar) o con la batería bajo 9 V (cambiar baterías y reiniciar). Estado en `/ugv/seguridad`.
- Si cae el WiFi, `captura.py` se corta con el SSH; lo ya capturado queda guardado. Volver a correr el mismo punto agrega, no borra.
- Si no hay mapa o RViz da errores de TF: apagar con `Ctrl+C`, correr `pc.sh hora` y volver a encender.
- Si el WiFi se pone lento: cerrar RViz (guardar antes el mapa).

### Mapa armado después (sin depender del WiFi)
`iniciar_robot.sh` graba el LiDAR en un rosbag en el robot; no hace falta `pc.sh mapa` durante el recorrido.
1. Recorrer despacio y volver al punto de partida.
2. Cerrar `iniciar_robot.sh` con `Ctrl+C` **antes** de apagar el robot.
3. PC, con el robot en red: `pc/pc.sh traer`
4. PC: `pc/rehacer_mapa.sh` (usa el bag más reciente; guarda el mapa junto a él).

### Si un sensor se cae
- `iniciar_robot.sh` lo detecta y reinicia solo ese programa. En su terminal se ve `SIN DATOS de: ...` y luego `recuperado`.
- `captura.py` espera y reintenta (3 intentos). Si al final falta algo muestra `TOMA INCOMPLETA`: **no dejar el punto**.
- Si aparece `NO SE RECUPERA`: `Ctrl+C`, apagar y encender el robot, `pc.sh hora` y volver a `iniciar_robot.sh`.
- Cada caída queda en `logs/<fecha>/fallos.log` (equipos USB visibles, voltaje y mensajes del sistema) y en `kernel.log`.

### Misión por puntos (probada con DEMO-01 y DEMO-02)
1. PC: `pc/pc.sh orden robot/orden_demo.json` y, en otra terminal, `pc/pc.sh recibir robot/orden_demo.json`.
2. Contenedor, con `iniciar_robot.sh` corriendo: `cd /home/ws/UGV_AlphaBuilders_ws/robot`, `python3 mision.py orden.json`.

### Ver los resultados de una misión
Para que el informe muestre el mapa: con `iniciar_robot.sh` corriendo, abrir `pc/pc.sh mapa` **antes** de la misión y, al terminar, `pc/pc.sh guardar_mapa DEMO-01` con el mapa todavía abierto.

En el PC: `pc/ver_mision.py DEMO-01` crea `informe.html` en la carpeta de la misión y lo abre. Necesita `numpy` y `Pillow`.

## Cambios sobre el software de fábrica
Después de cambiar algo en `ugv_ws`, `ugv_jetson` o el sistema del robot:
1. `herramientas/verificar.sh` muestra qué es distinto.
2. `herramientas/recoger.sh` actualiza `fabrica/`.
3. Anotar la fila en `CAMBIOS.md`, hacer commit en una rama y abrir un Pull Request.

## Restaurar (sin probar)
En cada repo de terceros, en el commit de `fabrica/base.txt` y sin cambios locales:

    git apply --check ~/UGV_AlphaBuilders_ws/fabrica/parches/ugv_ws.patch && git apply ~/UGV_AlphaBuilders_ws/fabrica/parches/ugv_ws.patch

Los parches incluyen los cambios que ya traía el robot. Después hay que recompilar `ugv_ws`. Los archivos de `fabrica/sistema/` se copian a mano y no incluyen claves (pedir a Carlos).
