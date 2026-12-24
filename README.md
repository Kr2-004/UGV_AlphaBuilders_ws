# UGV Beast de Alpha Builders: cambios sobre el software del robot

Aquí está lo que difiere del software con el que viene el Waveshare UGV Beast. No incluye el código completo de terceros.

| Carpeta | Contenido |
|---|---|
| `base.txt` | Repos de terceros y commit sobre el que se aplica cada parche |
| `parches/` | Líneas cambiadas en `ugv_ws` y `ugv_jetson` |
| `propios/` | Scripts nuestros (robot y PC) |
| `sistema/` | Regla de la cámara, servicio de Jupyter y crontab |
| `herramientas/` | `recoger.sh` (robot → repo) y `verificar.sh` (¿falta algo?) |

El detalle de cada cambio está en `CAMBIOS.md`.

## Después de cambiar algo en el robot
1. `herramientas/verificar.sh` muestra qué es distinto.
2. `herramientas/recoger.sh` actualiza parches, base y sistema. Los scripts propios se editan en el PC y llegan al robot con `git pull`.
3. Anotar la fila en `CAMBIOS.md`, hacer commit en una rama y abrir un Pull Request.

## Scripts en el robot
El repo está clonado en `~/UGV_AlphaBuilders_ws`, sin credenciales (solo permite leer). Los scripts se usan desde ahí, salvo `modo_robot.sh`, que tiene un enlace en la carpeta personal:

    ln -s UGV_AlphaBuilders_ws/propios/jetson/modo_robot.sh ~/modo_robot.sh

    git -C ~/UGV_AlphaBuilders_ws pull

El `pull` no aplica los parches ni los archivos de `sistema/`.

## Restaurar (sin probar)
En cada repo de terceros, en el commit de `base.txt` y sin cambios locales:

    git apply --check ~/parches/ugv_ws.patch && git apply ~/parches/ugv_ws.patch

Los parches ya incluyen los cambios que traía el robot. Después hay que recompilar `ugv_ws`.

Los archivos de `sistema/` se copian a mano. No incluyen claves: la contraseña de Jupyter hay que ponerla de nuevo (pedir a Carlos).

## No se incluye
Compilados (`build/`, `install/`, `.pyc`), entorno de Python, registros, datos de obra, copias `.bak`, claves, y los archivos sin seguimiento que ya venían en el robot (`stereo.launch.py`, `stereo.yaml`, `joy_ctrl(1).py`, `joy_ctrl.py.1`).
