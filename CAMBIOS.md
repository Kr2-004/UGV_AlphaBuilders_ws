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
| 2026-12-21 a 22 | `propios/jetson/pruebas/` | Pruebas de paradas, sensores y movimiento | Sí |
| 2026-12-23 | `propios/obra/` | Captura en obra y reinicio de sensores | Sí |
| 2026-12-23 | `motores.py`, `servos.py`, `vigilar.py` | Diagnóstico de la caída de sensores | Usados el 23 |
| 2026-12-24 | `propios/obra/mision.py` | Misión por puntos | No, pendiente |

El crontab y el servicio de Jupyter se guardan como referencia.
