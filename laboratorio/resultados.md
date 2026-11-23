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
