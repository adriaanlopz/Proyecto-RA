# Field test scripts

Scripts that exercise one part of the system at a time with the real robot and camera. Run them from the repository root, for example `python -m field_tests.p01_conexion`.

| Script | Purpose |
|---|---|
| `p01_conexion` | Connection, battery, lights, sound and infrared readings |
| `p02_ir` | Infrared sensor readings at known distances |
| `p03_odometria` | Odometry: straight-line distance and turn accuracy |
| `p04_camara` | Camera calibration and object height and size estimates |
| `p05_relocalizacion` | Relocalisation from a known marker |
| `p06_piloto` | Reactive driving and obstacle avoidance |
| `p07_acoplar` | Docking to the charging base |
| `p08_telegram` | Telegram setup: prints the chat ID |
| `p09_persecucion` | Chase protocol |
| `p12_ruta_guiada` | Guided route around the circuit |
| `p15_bordes` | Drives along the walls to record collision data for the floor plan |
| `p16_ronda_borde` | Patrol along the edge of the floor plan |
| `p17_vigilar_salas` | Room-by-room surveillance with the planned route |
| `p18_ajustar_camara` | Camera height and tilt adjustment |
| `plano_circuito` | Draws `museo.json` over the floor grid |
| `mapa_bordes`, `mapa_choques` | Build a floor plan from collision data |
| `ruta_ensenada`, `vigilancia_camara`, `navegacion`, `gemelo_directo`, `en_directo` | Shared helpers: routes, camera surveillance, navigation and live views |

Results and known issues are summarised in [`docs/field-tests.md`](../docs/field-tests.md). Images from the tests are in `imagenes/`.
