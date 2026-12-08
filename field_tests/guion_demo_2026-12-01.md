# Guion de la demostración · martes 01/12/2026, A Coruña, 15:00 a 17:00

Demostración del producto funcional: es el 90 % de la nota del proyecto. Cada ronda tarda unos 6 minutos.

## Antes de las 15:00

| # | Qué | Cómo |
|---|---|---|
| 1 | Robot y portátil cargados | Robot en la base desde el principio. **Portátil al 100 % y enchufado hasta el último momento**: la ronda con cámara gasta mucho (el 30/11 se quedó sin batería a mitad de ronda: se apagó la webcam y se cortó el Bluetooth) |
| 2 | Circuito como en el plano | Mesas en su sitio, columna (cubo azul) en (103, 80), base pegada a la pared izquierda (y = 68). Si algo se ha movido, ver «Si algo falla» |
| 3 | Bluetooth limpio | Reiniciar el robot (botón central 10 s) y volver a ponerlo en la base. Ninguna app de iRobot conectada |
| 4 | Mapa en directo | En el portátil del robot, `ipconfig` para ver la IP; otro equipo de la misma red abre `http://<ip>:8001` en la misma red |
| 5 | Telegram | Chat de Telegram del proyecto abierto en un móvil para enseñar los avisos |
| 6 | Cuadrados negros (posibles explosivos) | En las salas, a más de 60 cm del centro de cada sala y a más de 5 cm de las paredes. En Da Vinci, en la esquina más alejada de la entrada |

## Orden de la demostración

| # | Qué se enseña | Comando (en `3. Desarrollo/Vigilante`) | Notas |
|---|---|---|---|
| 1 | El plano medido por el propio robot chocando con los bordes (P15) | Enseñar `field_tests/mapeos/plano_mesas_con_datos_2026-11-24.png` | No hace falta repetirlo en directo (tarda 25 min) |
| 2 | Ronda por el borde a 5 cm de las paredes, **sin el portátil encima** (portátil en la mesa) | `.\.venv\Scripts\python.exe -m field_tests.p16_ronda_borde --velocidad 15` | 16,9 m en unos 2,5 min, sin tocar nada. Con el portátil encima NO: sus esquinas sobresalen 6 cm |
| 3 | Vigilancia completa **con el portátil encima**, cámara y Telegram | `.\.venv\Scripts\python.exe -m field_tests.p17_vigilar_salas --con-portatil --camara --telegram` | Dinosaurios → detrás de la columna → Da Vinci → delante de la columna → base. Avisa de cada cuadrado negro como POSIBLE EXPLOSIVO; los mensajes llegan a Telegram al acoplarse |
| 4 | Esquivar un obstáculo nuevo | Repetir el 3 con una caja en el camino (por ejemplo, una baldosa delante de la base, hacia los dinosaurios) | La rodea, la apunta en el mapa y sigue |
| 5 | Acoplarse solo | Sale en el 3 y en el 4 | Desde una zona de espera a 1 m de la base |

## Si algo falla

| Problema | Qué hacer |
|---|---|
| «Unreachable» o se corta el Bluetooth | Coger el robot, reiniciarlo (botón central 10 s), ponerlo en la base y relanzar |
| No conecta tras reiniciar | Comprobar que ninguna otra app o portátil está conectado al robot |
| Se ha movido la tapa del portátil | Ajustar la cámara otra vez (2 min): papelera en una línea de baldosas a 2 baldosas, medir la altura de la webcam y `.\.venv\Scripts\python.exe -m field_tests.p18_ajustar_camara --altura <cm> --distancia 148` |
| La cámara no ve los cuadrados | Que estén a más de 60 cm del centro de la sala y que sean oscuros; el robot vigila igual sin cámara: quitar `--camara` |
| No llegan los mensajes de Telegram | Se ven igual en la consola y en el mapa en directo; comprobar la wifi del portátil |
| Se ha movido la base | Medirla con una foto con baldosas y cambiar `base` y `salida` en `museo.json` (salida = robot acoplado + 30 cm hacia la sala) |
