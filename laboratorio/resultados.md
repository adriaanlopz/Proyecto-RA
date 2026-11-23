# Resultados del laboratorio

Medidas reales con el robot (C3_UIEC_Grupo5) y el portátil encima. Sirven para el apartado de resultados del informe.

## 23/11/2026 · Sesión 1

### P01 · Conexión

| Medida | Resultado |
|---|---|
| Conexión por Bluetooth | Correcta |
| Batería al empezar | 46 % |
| Odometría al conectar | x = 0, y = 0, rumbo 89,9° (el Create 3 empieza en 90°; la misión lo fija como 0 del mapa) |
| Luces y sonidos | Se envían los seis estados de luz y los tres sonidos |
| IR | El sensor central ve un obstáculo a 20,6 cm; el resto, libre |

### P02 · Sensores IR (sensor central, caja de cartón de frente, distancia con regla)

| Real (cm) | Lectura del SDK | Calibración de la Lab 02 (cm) | Error | Calibración nueva (cm) | Error |
|---|---|---|---|---|---|
| 10,5 | 404 | 8,4 | −2,1 | 10,5 | 0,0 |
| 20 | 118 | 16,5 | −3,5 | 19,8 | −0,2 |
| 30 | 52 | 25,7 | −4,3 | 30,2 | +0,2 |
| 30 (comprobación) | 54 | | | 29,6 | −0,4 |

- Con la calibración de la Lab 02, el sensor central se queda corto, más cuanto más lejos (hasta −4,3 cm a 30 cm).
- Se recalibra con un ajuste potencial por mínimos cuadrados en escala logarítmica: distancia = 228,9 · lectura^−0,5129 (antes, 234,35 · lectura^−0,55373).
- Comprobación con la caja a 30 cm: 29,6 cm, error de −0,4 cm. Objetivo (< 3 cm) cumplido.
- Primer intento fallido: la caja estaba a unos 2 m, fuera del alcance de los IR (unos 35 cm), y se leía «libre».
- Los sensores laterales mantienen la calibración de la Lab 02: solo se ha medido el central.

### P03 · Odometría con el portátil encima

| Medida | Odometría | Observado |
|---|---|---|
| Avance pedido de 100 cm | 100,4 cm | Correcto a simple vista desde la junta de las baldosas (sin medir al milímetro) |
| Una vuelta (360°) | Desvío de +0,6° | Termina paralelo a la junta a simple vista |
| Portátil | | Se desliza un poco al moverse: hay que sujetarlo mejor (antideslizante o cinta) |

Como el portátil resbalaba, los giros y avances dejan de usar `turn_left` y `move` del SDK (van a la velocidad
interna del robot) y se hacen con las ruedas y la odometría: ronda a 10 cm/s (antes 15), giro en el sitio a
30°/s, arranques suaves (20 cm/s² y 90°/s²) y frenada inmediata. La persecución conserva 25 cm/s y 60°/s.

| Vuelta completa (360°) | Desvío según la odometría |
|---|---|
| Giro del SDK | +0,6° |
| Giro propio, primera versión | +5,8° (el retraso del Bluetooth hace que frene tarde) |
| Giro propio, frenando antes según el retraso y con corrección final | −0,1° |

Segundo ajuste, porque la pantalla temblaba en las frenadas: la frenada también es progresiva (40 cm/s² y 120°/s²),
el arranque más suave (10 cm/s² y 60°/s²) y el giro a 25°/s. Solo la parada de seguridad es inmediata. Con el
robot: sale de la base, avance de 50 cm → 49,6 cm según la odometría; vuelta completa → +0,4°.

### P07 · Base de carga con el portátil encima

Base contra un mueble, con el cable a un lado. Batería al empezar: 42 %.

| Intento | Desde dónde | Resultado | Tiempo |
|---|---|---|---|
| Inicial | A unos 2 m (3 baldosas de 60 cm), mirando a la base | Acoplado | 50 s |
| 1 | Sale, avanza 30 cm, gira 180° y vuelve | Acoplado | 18 s |
| 2 | Igual | Acoplado | 17 s |
| 3 | Igual | Acoplado | 19 s |

Resultado: 3 de 3 (objetivo 3 de 3), más el acoplamiento desde 2 m. No hace falta el plan B.

## 23/11/2026 · Sesión 2 · Cámara

### Altura de la cámara

Del suelo al centro de la webcam, con el portátil montado y la pantalla recta: **35 cm** (`CAMARA_ALTURA_CM`).

### Calibración (tablero OpenCV de 9 × 6 esquinas interiores, cuadros de 25 mm, captura automática de 15 fotos)

| Intento | Fotos | Error de reproyección | fx · fy (px) | Campo de visión horizontal | Válida |
|---|---|---|---|---|---|
| 1 | Tablero siempre de frente y en el centro | 1,07 px | 934 · 936 | 38° | No: sin fotos inclinadas, la focal no se puede separar de la distancia |
| 2 | Tablero inclinado 30-45° hacia los cuatro lados y en distintas zonas | **0,59 px** | **604 · 606** | **56°** | Sí (objetivo < 1 px) |

Centro óptico: cx = 304,4 px, cy = 247,4 px (imagen de 640 × 480). Se guarda en `vision/calibracion_camara.json`.

Lecciones: el tablero tiene que verse entero, a 50-80 cm y quieto; si está demasiado cerca o movido, no se detecta.

### P04 · Objetos sin nombre en el suelo (mochila negra, cámara a 35 cm, distancia hasta el centro del objeto)

| Real | Medido | Error de distancia | Tamaño medido |
|---|---|---|---|
| 1 m | No se mide | | La base queda fuera de la imagen |
| 1,5 m | 1,4 m | −10 cm | 36 cm de ancho (el alto no: se junta con lo de detrás) |
| 2 m | 1,9 m | −10 cm | 43 × 45 cm |

- Objetivo de distancia (< 20 cm) cumplido. El tamaño es aproximado, que es lo que se busca.
- Con la cámara recta a 35 cm, el suelo empieza a verse a unos 90 cm: lo que está más cerca no se puede situar
  (de 0 a 35 cm ya lo vigilan los IR).
- Fallos encontrados y corregidos en el momento: lo que tocaba el recuadro de una persona se descartaba como «sus
  pies» aunque estuviera delante (ahora solo si apoya a la misma altura que ella), y al ampliar un objeto con la
  caja de YOLO se actualizaba el alto pero no el ancho.
- Limitación vista: si una persona está tapada por abajo (sentada detrás de algo), su distancia sale mal (11 m),
  porque se calcula por donde apoya.
