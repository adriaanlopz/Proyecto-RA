# Resultados del pruebas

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

### P04 · Mini ronda (cámara quieta en el suelo)

Primeros intentos en una zona con sillas, y lo que se corrigió en cada uno:

| Problema | Causa | Arreglo |
|---|---|---|
| No veía la mochila | Al aprender el suelo había piernas en la franja de abajo: sus colores pasaron por suelo | No aprende el suelo mientras una persona tapa esa franja |
| La caja de cartón no se veía | El cartón tiene casi el color del suelo de madera | Limitación: las obras, de un color distinto al suelo |
| Faltas falsas en ruedas y patas de sillas | Trozos de 5 cm que aparecen y desaparecen | Se ignora lo de menos de 10 cm de ancho |
| Avisos falsos al pasar por delante | La persona tapa lo de detrás y sus piernas parecen objetos | No se compara mientras algo se mueve delante |
| Faltas repetidas | Se avisaba otra vez cada vez que volvía a verse | Cada falta se avisa una vez |
| R memorizaba 0 objetos | Se pulsaba con la persona delante | R espera a que no haya nadie moviéndose |
| La base de la pared, cortada por la mochila, salía como dos objetos | Cada trozo parecía un objeto | Se ignora lo tapado por algo más cercano y lo de menos de 5 cm de alto; en la misión, también lo que está a menos de 15 cm de una pared de museo.json |

Intento final, en una zona despejada (pared de madera, mochila negra y caja blanca):

| Paso | Aviso | Correcto |
|---|---|---|
| R con la mochila colocada | Memoriza 1 objeto | Sí |
| Quitar la mochila | FALTA: objeto de unos 65 cm de ancho que estaba a 1,6 m, de frente, con foto del hueco | Sí |
| Poner la caja blanca | NUEVO: objeto de unos 43 × 50 cm a 1,4 m, de frente, con foto | Sí |
| Pasar andando | PERSECUCIÓN | Sí |
| Falsas alarmas | Ninguna | Sí |

## 23/11/2026 · Sesión 3 · Navegación (empezada)

### P06 · Piloto

| Intento | Resultado |
|---|---|
| Sin obstáculo (1) | Ida a 145,2 cm (17 s) y vuelta a 4,9 cm (21,5 s): errores de 4,8 y 5,4 cm (objetivo < 8 cm) |
| Sin obstáculo (2) | Ida a 147,0 cm (16,6 s) y vuelta a 5,0 cm (19,9 s) |
| Con un cubo gris a unos 75 cm | **Mal**: llega al destino en línea recta (y = 0,1 cm) pero tarda 44 s, y en la vuelta se corta el Bluetooth. No rodea el cubo |

Problemas encontrados:
- Al volver al inicio quedaba mirando al revés, y la prueba siguiente salía en sentido contrario. Corregido: al final
  gira hasta mirar como al empezar (sin probar todavía con el robot).
- El Bluetooth se corta a menudo al empezar una prueba justo después de cerrar la anterior con Ctrl+C. Corregido:
  cada prueba se desconecta del robot al acabar y se cierra sola. Aun así se cortó una vez a mitad de prueba.
- **Pendiente:** el portátil es cuadrado y sobresale del robot redondo unos 5-10 cm por las esquinas. Hay que
  aumentar las distancias de seguridad (parada, frenada, radio del robot y persecución).
- **Pendiente:** revisar por qué no esquiva el cubo (los IR solo ven delante y el piloto parece frenar y esperar en
  vez de rodearlo).

## 24/11/2026 · Sesión 3 (continuación) · Esquivar obstáculos

Cambios en el piloto:
- Distancias de seguridad mayores por el portátil, que sobresale por las esquinas: parada a 20 cm (antes 12), frenada
  a 35 cm (antes 30) y distancia mínima al perseguir a 80 cm (antes 70).
- Rodeo: con un obstáculo justo delante, los campos de potencial se atascaban (atracción y repulsión se anulan). Ahora
  el robot se para, gira hacia el lado más libre hasta dejar de verlo, gira 15° más y avanza 35 cm vigilando con los IR.
- Con algo al lado y el frente libre, avanza despacio aunque la meta quede a más de 45°: así bordea el obstáculo en vez
  de quedarse girando en el sitio.
- Si se queda bloqueado a menos de 28 cm de la meta (por ejemplo, con una pared justo detrás), cuenta como llegado.

Simulador: sin el rodeo se queda bloqueado delante del cubo; con él llega en 15 de 15 casos (obstáculo desplazado de
−12 a +12 cm y de 12 a 20 cm de radio), sin chocar.

| Prueba con el robot (cubo gris a unos 80 cm) | Resultado |
|---|---|
| Rodeo, primera versión (10° de más) | Lo rodea sin tocarlo, pero las esquinas del portátil pasan muy cerca. Se para a 15 cm de la meta, con una pared detrás |
| Rodeo con 15° de más y avance al bordear | Choque: la esquina del portátil toca el cubo. El portátil estaba girado y descentrado sobre el robot y sobresalía más de 10 cm |

Después del choque: margen mayor (parada a 25 cm, frenada a 40 cm, 25° de más al rodear y tramo de 45 cm) y el
portátil tiene que ir **recto y centrado**, con la pantalla en el borde de atrás: así las esquinas sobresalen unos 5 cm
y la cámara mira hacia donde avanza el robot. Sin probar todavía con el robot.

## 24/11/2026 · Sesión 4 · El circuito real (robot solo, sin el portátil encima)

Circuito montado con paredes de cartón y cajas grandes en los extremos de las paredes. Planta en L según el dibujo de
el operador (`museo.json`, imagen en `imagenes/plano_circuito_actual.png`). Pruebas con el robot solo, controlado por
Bluetooth desde el portátil en la mesa, en modo `--sin-portatil` (más rápido y con menos margen).

### P10 · Ruta por puntos (odometría y piloto) · NO FUNCIONA en el circuito real

| Intento | Resultado |
|---|---|
| Plano aproximado por fotos | Choca con paredes y con el cubo de agua: el plano no coincidía con el circuito |
| Ruta que evita el cubo | Se bloquea en el lado de las mesas: había paredes que no estaban en el plano |

Conclusión: ir a coordenadas fijas solo funciona si el plano es exacto y el punto de salida está bien colocado. Se
sustituye por la ruta guiada (P12).

### P11 · Mapa con los IR (rebote al estilo Roomba) · FUNCIONA, pero aporta poco

- Primero seguía la pared por la izquierda: con sol, los IR daban lecturas falsas cerca de su alcance máximo (unos
  28 cm) y el robot se quedaba girando en el sitio. Arreglo: solo se usan lecturas de 25 cm o menos.
- Seguir la pared se queda dando vueltas alrededor de un obstáculo suelto (el cubo): se cambió a rebotar.
- Con rebotes recorre la sala y marca paredes, pero en zigzag. el operador prefiere la ruta guiada.
- Un intento se colgó al salir de la base (el `undock` del SDK no respondía): ahora tiene un límite de 45 s.
- Se ve en directo: ventana en el portátil y web en `http://<ip del portátil>:8001` (`field_tests/en_directo.py`).

### P12 · Ruta guiada (girar 90° y avanzar recto hasta notar pared) · FUNCIONA, Da Vinci EN DESARROLLO

Órdenes de el operador: salir de la base; derecha y recto hasta pared; izquierda y recto hasta pared (sala de los
dinosaurios); volver por el mismo camino; recto hasta la pared de Da Vinci; izquierda, derecha y derecha, cada vez
hasta pared (sala de Da Vinci). Frena a 6 cm/s al ver algo a 30 cm y para a 10 cm.

| Tramo | Resultado real | Imagen |
|---|---|---|
| Base → sala de los dinosaurios | Bien: llega a (108, −140) cm | `imagenes/2026-11-24_ruta_guiada_completa.png` |
| Vuelta al inicio por el mismo camino | Bien: queda a 4 cm del punto de salida | Ídem |
| Recto hasta la pared de Da Vinci | Bien: la encuentra a 2,82 m (en el plano, 2,85) | Ídem |
| Subir junto a esa pared | Choca enseguida con la caja del extremo de la pared | Ídem |
| Desde la pared de Da Vinci, retrocediendo 40 cm antes de subir | Llega a (303, −40) según la odometría, pero **en la foto quedó fuera de la sala**, junto a la pared NIRYO. Por el camino rozó algo que sobresale de la pared de arriba hacia x = 310 | `imagenes/2026-11-24_ruta_guiada_da_vinci.png` |

Mejora que sí funciona: **cuadrarse con la pared**. Al llegar a una pared gira poco a poco hasta que los IR de +25° y
−25° miden lo mismo y corrige el rumbo al múltiplo de 90° más cercano (las paredes son rectas). En el robot corrigió
9° y 6°; en el simulador, con el robot esquinado hasta 15°, entra en Da Vinci 6 de 6 veces.

### Problemas del día y cómo se resolvieron

| Problema | Solución |
|---|---|
| Choca con una caja a 20 cm/s | La frenada suave necesitaba unos 20 cm; en modo sin portátil la frenada es casi inmediata y va a 15 cm/s |
| Bluetooth «Unreachable» después de cortar una prueba | Reiniciar el robot (botón central 10 s y volver a la base) |
| Bluetooth perdido a mitad de prueba | El portátil estaba lejos: dejarlo cerca del centro del circuito |

### Pendiente

1. Saber por dónde se entra a la sala de Da Vinci y corregir esa zona del plano y la ruta.
2. Centrar las salas: ir hasta la pared de cada lado y quedarse en el medio (los papeles del suelo marcan el centro).
3. Pasar por detrás del cubo de agua como por un pasillo y entrar en las salas sin bloquearse.
4. Que se separe unos 15 cm de la pared después de cuadrarse, para no rozar al avanzar paralelo a ella.
5. Repetir todo con el portátil encima (más margen) y después las marcas ArUco.

## 24/11/2026 · Sesión 5 · Entrada a Da Vinci, piloto nuevo y recorrido completo (robot solo, sin el portátil encima)

Trabajo de a team member con ayuda de una IA, probado con el robot real. Todo con `--sin-ventana` (ver «Problemas»).

### Coordenadas medidas (odometría, cm; origen = robot recién salido de la base mirando a la sala)

| Punto | Medida | Comentario |
|---|---|---|
| Sala de los dinosaurios | (110, −144) y (112, −122) | La segunda vez el primer tramo paró antes (117 cm en vez de 135); dentro de la sala igualmente |
| Sala de Da Vinci | (348, −29), (357, 11) y (347, 3) | Entra de verdad: se confirma que **se entra por arriba de la caja de la punta de NIRYO** |
| Pared de arriba (la del aula, madera) | Tocada con el parachoques en y ≈ 99-115 | Está más lejos que en el plano (102); la madera brillante engaña a los IR |
| Cubo de agua | Hacia (95, 50) | Los IR casi no lo ven (plástico azul brillante): en el mapa apenas deja puntos |

### P11 · Mapa con los IR

Con el robot en la base: 2 min, 10 rebotes y 68 puntos de pared. Las paredes de abajo coinciden con el plano, pero se
queda rebotando en el centro de la sala principal (entre x = 140 y 215) y **no entra en ninguna sala**. Para mapear
las salas sirve P12.

### P12 · Ruta a Da Vinci: qué falló y qué se cambió

| Intento | Qué pasó | Causa | Cambio |
|---|---|---|---|
| 1 | Bajando a Da Vinci rozó algo por la derecha y llegó torcido 18° | Se paró en x = 349 en vez de 356: más lejos de la pared del fondo y cerca de lo que hay dentro de la sala. «Recto hasta pared» solo mira de frente (±25°) | `acercarse(8)`: antes de bajar avanza a 4 cm/s hasta tener la pared del fondo a 8 cm. `hasta_pared("derecha")`: al bajar para si algo queda a menos de 5 cm por la derecha |
| 2 | Chocó con la pared del aula yendo hacia la derecha por arriba (x ≈ 323) | Tras subir quedó pegado a esa pared (y = 88-94) y, con 2° de desvío, la rozó | Retroceder después de cuadrarse |
| 3 | Ida bien; a la vuelta tiró la caja de la punta de NIRYO | Con 20 cm de separación iba demasiado bajo, casi rozando la caja (hueco pared-caja de unos 60 cm) | `acercarse(0)` + `retroceder(7)`: toca la pared del aula a 4 cm/s con el parachoques (**toque intencionado**) y se queda a unos 10 cm |
| 4-6 | Ida y vuelta sin choques | | Es la ruta actual |

### Piloto (`robot/piloto.py`) · se quedaba girando sobre sí mismo

Al salir de Da Vinci con la meta detrás y paredes cerca a los dos lados, la atracción hacia la meta y la repulsión de
los IR se anulaban: giraba a un lado y a otro sin salir y devolvía «bloqueado» en cada punto. Cambios:

1. La repulsión solo se aplica cuando avanza: girar en el sitio no puede chocar (el Create 3 es redondo).
2. Si la meta está a más de 30°, primero gira en el sitio y luego avanza.
3. «Obstáculo delante» solo cuenta lo que está en el pasillo que barre el robot (radio + 4 cm). Una pared paralela a
   pocos centímetros ya no le hace frenar ni rodear.
4. Solo intenta rodear si va casi derecho a la meta (menos de 20°).

| Simulador: volver de Da Vinci a la base (7 casos) | Antes | Ahora |
|---|---|---|
| Plano tal cual, caja a 2 cm, caja a 6 cm, pasillo de 60 cm | 2 de 4 (con 2 cm, girando sin fin) | 4 de 4 |
| Pasillos de 44 y 50 cm con cajas en las puntas, y 44 cm con otra caja | 0 de 3 (choques) | 0 de 3 (a veces «bloqueado» o roce suave) |

Con el robot real salió de Da Vinci sin quedarse girando en todos los intentos. Tests: 61 de 61 (2 nuevos en
`tests/test_logica.py`).

### Vuelta a la base y acoplamiento

| Intento | Resultado | Causa / cambio |
|---|---|---|
| Vuelta recta por y = 0 | Choque con el cubo de agua en x ≈ 125 | Deriva de la odometría tras muchos giros. Ahora baja en diagonal por debajo del cubo: (130, −20) |
| Acoplarse desde (31, −7) | No se acopla; la orden del robot retrocede buscando la base y acaba a 1,2 m | Llega cerca (40-60 cm) y de lado. Desde 1,2 m y de frente sí se acopla a la primera |
| Barrido con los IR para encarar la base | No sirve: la base queda fuera del alcance de los IR (unos 30 cm) | Quitado |
| Ahora en P12 (`--tramo completo`) | **Sin probar todavía con el robot** | Punto de espera a 1,5 m, (100, −15), mirar a la base, acoplarse y, si falla, retroceder 30 cm y reintentar (3 veces) |

### Recorrido completo con el robot real (base → dinosaurios → inicio → Da Vinci → base)

Sin choques en todo el recorrido (solo el toque intencionado en la pared del aula). El acoplamiento final falló
dos veces y al final se acopló solo. Imágenes en `datos/recorridos/` del portátil de a team member (no se suben).

### Problemas del día

| Problema | Solución |
|---|---|
| P11 y P12 se cortan a los pocos segundos con un error de `imshow` | OpenCV no lee imágenes en rutas con tildes o «º» (p. ej. «Primer cuatri 3º»). Lanzarlas con `--sin-ventana`; el mapa en directo sigue en :8001 |
| El robot fue a la sala de los dinosaurios creyendo que iba a Da Vinci | No estaba acoplado al empezar: P12 da por hecho que sale de la base. Empezar siempre acoplado |
| Al cortar el programa con el robot en marcha siguió moviéndose unos segundos | Parar primero los motores y después desconectar (o levantar el robot) |

### Pendiente (en este orden)

1. **En el pasillo de entrada a Da Vinci va demasiado pegado a la pared exterior de cartón** (la del fondo). Idea:
   centrarlo midiendo los dos lados con los IR al bajar, o cambiar `acercarse(8)` por una distancia mayor y comprobar
   que no vuelve a rozar lo que hay a la derecha.
2. Probar con el robot el acoplamiento nuevo (`--tramo completo`).
3. Centrar las salas (los papeles del suelo marcan el centro).
4. Pasillos estrechos (44-50 cm) en el piloto.
5. Repetir con el portátil encima (más margen), poner las marcas ArUco y hacer la misión completa.

## 24/11/2026 · Sesión 5 · Circuito con mesas: plano por choques (P15)

el operador rehízo el circuito con mesas tumbadas y cajas (misma forma en L, otras medidas). Lo medido antes en el circuito
de cartón ya no vale.

| Prueba | Resultado |
|---|---|
| P15 siguiendo la pared con los IR a 3 cm (circuito de cartón) | Vuelta completa, 21 m en 11 min, 78 roces. Solo guardó la imagen: se recuperó y digitalizó (`field_tests/mapeos/bordes_3cm_2026-11-24.*`) |
| P15 con los IR a 6 cm (mesas) | ❌ No pegaba bien a las mesas; descartado por el operador |
| P15 chocando por la derecha (mesas) | ✅ 36 m en 25 min, 271 choques; se acabó el tiempo antes de cerrar la vuelta |
| P15 `--continuar` desde donde se quedó | ✅ 6 m, 44 choques. Empezó con el rumbo girado 22° y paró antes de tiempo |
| Plano (`mapa_choques` + `mapeos/plano_mesas.py`) | ✅ Validado por el operador. Cada vuelta enderezada por separado (+2,2° y −22,2°), paredes rectas |

Problemas: la orden de salir de la base del SDK no hacía nada cuando el robot no notaba los contactos (ahora sale con
30 cm marcha atrás y media vuelta); con Ctrl-C la librería del robot corta sin guardar (ahora guarda cada 20 s); el
Bluetooth se cortó varias veces con el portátil lejos y el robot siguió empujando la pared.

![Plano del circuito con mesas](mapeos/plano_mesas_2026-11-24.png)

### P16 · Ronda por el borde con el plano medido, a 5 cm · FUNCIONA a 15 cm/s

| Intento | Resultado |
|---|---|
| 30 cm/s, solo odometría | ❌ El bucle iba cada 0,36 s por el Bluetooth: se desviaba 8 cm y tocaba en la sala de los dinosaurios |
| 15 cm/s, con retraso compensado | ❌ Chocaba al rodear el extremo de la pared central de Da Vinci (la posición se desviaba 5-8 cm) |
| 15 cm/s, +6 cm en extremos, IR de la derecha con mucho peso y escudo de IR a 4 cm | ✅ Vuelta completa: 16,9 m en 153 s, 0 paradas, bucle cada 0,32 s |

Datos e imagen: `mapeos/ronda_5cm_2026-11-24.*`. A 30 cm/s no se ha vuelto a probar con estos cambios.

![Ronda a 5 cm](mapeos/ronda_5cm_2026-11-24.png)


### P17 · Vigilar las salas con el plano (A*, sin seguir los bordes) · EN DESARROLLO

| Intento | Resultado |
|---|---|
| 1.º | Dinosaurios bien; chocó con el extremo de la caja de los dinosaurios (lo tomó por obstáculo y tapó la entrada) |
| 2.º | Dinosaurios bien; tocó la esquina de la pared central de Da Vinci y no entró; volvió a la base pero no se acopló |
| 3.º (escudo de IR que manda sobre la ruta, margen extra en esa esquina, cubo en el plano) | Ronda completa: dinosaurios, detrás del cubo, Da Vinci y vuelta. Fallos: dos falsos obstáculos dentro de Da Vinci y **no se acopla** |

Datos: `datos/recorridos/vigilancia_*.json` (no se suben). Pendiente: acoplarse al volver y que la posición no se desvíe dentro de Da Vinci.

## 27/11/2026 · Base nueva y vigilancia con el portátil encima

| Prueba | Resultado |
|---|---|
| Base movida (pegada por dentro a la pared izquierda, y = 68), medida con fotos | ✅ P16 desde ahí: vuelta completa, 16,9 m en 147 s, 0 paradas |
| P17 sin portátil, acoplándose desde una zona de espera a 1 m (idea de P12) | ✅ Misión completa y acoplado al primer intento |
| P17 con una caja delante de la base | ✅ La esquivó sin tocarla |
| P17 con el portátil encima (`--con-portatil`, 8 cm/s) | ✅ Misión completa (dinosaurios, detrás del cubo, Da Vinci, delante del cubo) y acoplado al primer intento. A punto de rozar con el portátil al salir de los dinosaurios: entrada muy justa |

Falsos obstáculos en Da Vinci: ruido de los IR (16-28 cm sin nada cerca, por la luz). Umbral de obstáculo a 12 cm
(14 con portátil) y escudo a 8 cm (11 con portátil). Datos: `mapeos/ronda_5cm_base_nueva_2026-11-27.*` y
`mapeos/vigilancia_portatil_2026-11-27.*`.

![Vigilancia con el portátil encima](mapeos/vigilancia_portatil_2026-11-27.png)

### 27/11 tarde · Vigilancia con la cámara y avisos por Telegram (P17 `--camara`)

| Prueba | Resultado |
|---|---|
| Ajuste de la cámara con el soporte (P18), tapa recta | 44,5 cm y 1°: solo veía el suelo desde 1,1 m y en Da Vinci solo paredes |
| Ajuste con la tapa bajada | ✅ 43,5 cm y 16,3°; la junta de baldosas a 88 cm sale a 89 cm. Ve el suelo desde 57 cm |
| Rondas con cámara y portátil encima | ✅ Navegación y acople perfectos en todas (salvo dos cortes de Bluetooth) |
| Falsos «se mueve» | Temblor del portátil tras girar: ahora espera 1,2 s y, si se mueven más de 3 zonas a la vez, es la cámara |
| Personas fuera del circuito | Se veían por encima de los cartones y por los huecos: ahora solo cuenta lo que cae dentro del plano |
| Objetos blancos o negros no detectados | El suelo se aprendía una vez al salir y la luz cambia por zonas: ahora se aprende en cada sala y sin contar lo muy oscuro |
| Ronda final (museo vacío como referencia) | ✅ **POSIBLE EXPLOSIVO** en la sala de los dinosaurios (cuadrado negro, 12 × 18 cm a 0,8 m) y **mensaje con foto en Telegram**. Se cortó el Bluetooth justo después |

![Aviso de posible explosivo](imagenes/posible_explosivo_2026-11-27.jpg)

## 01/12/2026 · Roces con la papelera (columna) con el portátil encima

Las esquinas del portátil (23 cm del centro) pasaban a 4-6 cm de la papelera al rodearla y al girar en la zona de
espera, y los IR casi no la ven: con el error del plano (unos 5 cm) acababa rozándola. Cambios en P17, **sin probar**:

| Cambio | Hueco de la esquina con la papelera (en el plano) |
|---|---|
| Margen de 6 cm más alrededor de la papelera (`--margen-papelera`, solo con `--con-portatil`) | Rodeándola: de 4-6 cm a 7-9 cm. Más de 6 la empuja hacia la pared de arriba en el paso de detrás |
| Si un destino cae dentro del margen, se para en el punto libre más cercano | Detrás y delante de la columna: se mueven 2 cm |
| Zona de espera alejada de la papelera (gira ahí para encarar la base) | Al girar: de 5,6 a 12 cm. Ahora acopla desde 90 cm (antes 96) |
| Reintentos de acople: retroceden solo lo que deja el plano | Antes retrocedía 30 cm a ciegas y desde la zona de espera se metía en la papelera |

También se acercaba demasiado a otras cosas: el lazo de P17 lee los sensores cada 0,3 s (hasta 1 s cuando el
Bluetooth va lento, datos del 27/11) y desde el 30/11 iba a 30 cm/s con el portátil. A esa velocidad recorre todo el
alcance de los IR (30 cm) entre dos lecturas. Cambios, **sin probar**:

| Cambio | En una simulación con una caja fuera del plano |
|---|---|
| Con el portátil, 15 cm/s por defecto (antes 30) | Antes: choca en 6 de 15 pasadas con el lazo lento |
| Frena según lo que ven los IR de delante, no solo según el plano (mínimo 8 cm/s) | Ahora: 0 choques; se para a 5-10 cm |
| Se para con una sola lectura si algo está a menos de 10 cm o el lazo va lento (más de 0,5 s) | |

## 01/12/2026 · Rondas con el portátil encima en el portátil de a team member

| Prueba o cambio | Resultado |
|---|---|
| Al salir de los dinosaurios giraba en el sitio a 90°/s, se pasaba unos 60° y arrancaba girando: el portátil tocó la pared de cajas | Con el portátil: giro en el sitio a 45°/s como mucho, más lento al acercarse al rumbo, no anda hasta estar a menos de 15°, aceleración 25 cm/s² (antes 45) |
| Tocó la pared de arriba yendo a Da Vinci: la posición se había desviado 12 cm y solo se corregía con los IR de la derecha | Corrige también con los IR de la izquierda (lecturas de 15 cm o menos). Con los datos de esa ronda habría corregido 12-14 cm |
| «No hay camino libre hasta Da Vinci»: apuntó la pared como obstáculo justo en el único paso | Lo que está a menos de 25 cm de una pared del plano no se apunta; si aun así no hay camino, olvida los obstáculos de la ronda |
| Tocó la esquina de la pared central de Da Vinci al salir de la sala | En 8 rondas (27/11 y 01/12) los IR ven una pieza inclinada de (252, 92) a (281, 54) que no está en el plano: añadida en `paredes_extra` de `museo.json` (solo la usa P17). Antes el portátil pasaba a 3,8 cm de ella; ahora, a 10,8 cm |
| Ronda 1 con `--memorizar` (12:15) | ✅ Acoplado en 273 s. Memoriza el cuadrado de Da Vinci en (356, 26) |
| Ronda 2 (12:21) | ✅ Acoplado en 268 s, sin choques. Cuadrado de dinosaurios en (144, -131) y obra robada en Da Vinci. Dos avisos eran la misma caja: en el mensaje se juntan los de la misma sala a menos de 60 cm |
| Cámara sin imagen a las 10:19 («can't grab frame») y Bluetooth caído | No se ha repetido. Sin causa confirmada (alimentación o USB). Si pasa otra vez, guardar la consola |
| Mensajes de Telegram | Uno por ronda con bombas, obras robadas e intrusos con su ubicación, y las fotos en un álbum. 🟡 Sin probar |
| Persecución por tramos y paradas a mirar en la vuelta | 🟡 Sin probar en el robot. En simulación: persona quieta alcanzada a 78 cm, persona en la vuelta detectada y perseguida, persona andando seguida 53 s, siempre a más de 25 cm de las paredes |

## Próximo día

| # | Qué | Por qué |
|---|---|---|
| 1 | Repetir la ronda con cámara y Telegram completa (las dos salas) | Comprobar los últimos arreglos: filtro de paredes a 3 cm (Da Vinci) y no aprender lo oscuro como suelo; y el resumen final por Telegram |
| 2 | Bluetooth estable | Se cortó 3 veces el 27/11, una justo después de mandar la foto por Telegram: probar a mandar los avisos con el robot parado y reintentar la conexión sin abortar la ronda |
| 3 | Persecución de verdad | Ahora solo avisa «activaría la persecución»: ir hacia el intruso con el plano y los IR (`persecucion/protocolo.py` ya existe y está probado en el simulador) |
| 4 | Fotos de la ronda en el mapa del compañero | Que el mapa en directo enseñe la última foto de cada aviso, no solo la marca |
| 5 | Comparar rondas de verdad (obras) | Hacer una ronda de referencia con obras y otra quitando una: probar el «POSIBLE ROBO» |
| 6 | Velocidad con portátil a 12 cm/s y 5 cm/s en pasos estrechos | Ajuste hecho, sin probar en el robot |
| 7 | Misión completa con `main.py` (gemelo y visor 3D) usando P17 y el plano nuevo | Juntar todo como en el simulador; marcas ArUco solo si hacen falta para relocalizarse |
| 8 | Informe final | Entrega el 08/12/2026 a las 14:00 |

