# Cambios
"Ya venía" significa que la fecha del archivo es anterior a la llegada del robot (2026-12-17). No se sabe quién lo cambió.
Las fechas de los archivos salen del reloj del robot.

## ugv_ws
| Fecha del archivo | Archivo | Cambio | Origen | Probado |
|---|---|---|---|---|
| 2026-12-22 | `ugv_bringup/ugv_driver.py` | Frenado: `T:1` y temporizador del ESP32 a 1 s | Nosotros | Sí, orugas levantadas |
| 2026-12-22 | `ugv_vision/config/params.yaml` | Cámara pan-tilt por nombre fijo | Nosotros | Sí |
| 2024-10-25 | `ros2_humble.sh` | Script de ROS 2 | Ya venía | No revisado |
| 2024-10-26 | `ugv_bringup/ugv_bringup.py` | Arranque del robot | Ya venía | No revisado |
| 2024-10-26 | `ugv_vision/launch/oak_d_lite.launch.py` | Arranque de la OAK-D | Ya venía | No revisado |
| sin fecha | `ugv_vision/launch/ugv_bringup.py` | Borrado | Por confirmar | No |
| 2025-02-28 | `ugv_tools/joy_ctrl.py` | Control con mando | Ya venía | No |
| 2026-12-29 | `ldlidar/launch/ld19.launch.py` | Puerto del LiDAR por nombre fijo `/dev/ugv_lidar` (con `fabrica/sistema/99-ugv-lidar.rules`) | Nosotros | Sí: recupera tras unbind/bind del concentrador USB (volvió como ttyACM0; cambio de nombre sin probar) |
| 2026-12-29 | `ugv_description/urdf/ugv_beast.urdf` | OAK-D a 11,5 cm del piso (decía 15,9) e inclinada 2° abajo, medido con regla y con el piso | Nosotros | Sí: piso a +0,1 cm a 1 m |

## ugv_jetson
| Fecha del archivo | Archivo | Cambio | Origen | Probado |
|---|---|---|---|---|
| 2026-12-22 | `os_info.py` | Fuga de conexiones de la app web | Nosotros | Sí |
| 2024-05-16 | `app.py` | Puerto serie `/dev/ttyTHS1` | Ya venía | No revisado |
| 2025-03-05 | `config.yaml` | Modelo UGV Beast (`main_type: 3`) | Ya venía | No revisado |

## Scripts y sistema
| Fecha | Elemento | Para qué | Probado |
|---|---|---|---|
| 2026-12-21 | `modo_robot.sh` | Alternar el puerto serie entre app web y ROS 2 | Sí |
| 2026-12-21 | `99-ugv-camara.rules` | Nombre fijo `/dev/ugv_ptcam` | Sí |
| 2026-12-21 | Jupyter | Se le puso contraseña (fuera del repo) | Sí |
| 2026-12-21 a 22 | `pruebas/` | Pruebas de paradas, sensores y movimiento | Sí |
| 2026-12-23 | `robot/` y `pc/` | Captura en obra y reinicio de sensores | Sí |
| 2026-12-23 | `motores.py`, `servos.py`, `vigilar.py` | Diagnóstico de la caída de sensores | Usados el 23 |
| 2026-12-24 | `robot/mision.py` | Misión por puntos | Sí, DEMO-01 y DEMO-02, teleoperado |
| 2026-12-29 | `robot/pantilt_tf.py` (lo arranca `vigilante.py`) | Repite cada segundo el último ángulo ordenado: la pan-tilt queda en el árbol TF | Sí: pan +30° y tilt +20° reflejados en TF |
| 2026-12-29 | `robot/slam/` (`scan_fijo.py`, `slam.yaml`) | Deja cada barrido del LiDAR en 500 puntos para que `slam_toolbox` no los descarte; configuración del mapa | Sí: dos recorridos, error medio 1,9 y 2,9 cm |
| 2026-12-29 | `robot/localizacion/` | AMCL sobre el mapa guardado y programa de medida contra paredes de referencia | Sí: 10 de 10 posiciones bajo 20 cm (media 3,4 cm) |

El crontab y el servicio de Jupyter se guardan como referencia.

## 2026-12-28 (seguridad probada en el robot con las orugas en el aire)
- `ugv_driver.py`: arranca bloqueado; bloquea al perder `/scan` 0,6 s; rearme con el servicio `/ugv/rearmar`; batería bajo 9 V durante 1 s bloquea sin frenar el hilo.
- `pc/pc.sh rearmar`.
- `pruebas/prueba_usb.sh` y `.py`: prueba continua de sensores.
- Las pruebas con movimiento (`pruebas/parada_ros.py`, `medir_*.py`) necesitan rearmar antes.
- `robot/vigilante.py`: guarda cada segundo en `jetson.csv` voltaje de batería, consumo, temperatura, memoria e intercambio de la Jetson (probado 60 s en el robot).
- `ugv_bringup.py`: parámetro `factor_odometria` = 0,901 sobre los encoders (medido con el LiDAR en un solo piso; por verificar en obra).
