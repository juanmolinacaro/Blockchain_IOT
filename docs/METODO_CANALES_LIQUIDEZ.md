# Método de Juan: canales + absorción de liquidez

Método de trading de Juan Molina, tal como lo explicó y aplicó en vivo sobre
BTC/USDT del 28 al 30 de octubre de 2026. Está escrito para poder programarlo y
medirlo con backtest.

## Principios

1. **El precio se mueve dentro de canales.** Se trazan los canales que forma el
   precio (alcistas, bajistas o triángulos) en 4H y 1D. Los extremos del canal son
   las zonas de reacción.
2. **El precio va a buscar la liquidez.** Las zonas de liquidaciones (mapa de
   calor rojo/amarillo/verde) funcionan como imanes. El precio "absorbe" esa
   liquidez antes de girarse.
3. **Una entrada es buena cuando coinciden las dos cosas:** un extremo del canal
   **y** una zona de liquidez. Si además coincide una EMA importante (p. ej. la
   EMA diaria), la zona es todavía más fuerte.
4. **La estructura manda sobre la dirección:** con máximos decrecientes, precio
   por debajo de las EMAs y rechazo en la parte alta del canal, el sesgo es
   bajista hasta que se demuestre lo contrario.
5. **Paciencia:** "solo es cuestión de tiempo". Si la estructura y la liquidez
   apuntan al mismo sitio, el precio termina llegando; no hace falta perseguirlo.

## Proceso

1. Revisar la estructura en 1D y 4H: canal vigente, máximos/mínimos, EMAs.
2. Revisar el mapa de liquidez del día: dónde están las zonas rojas arriba y abajo.
3. Marcar la zona objetivo donde coinciden extremo del canal + liquidez (+ EMA).
4. Operar a favor de la estructura hacia esa zona; buscar el giro en ella.

## Caso real: BTC, 28–30 de octubre de 2026

| Momento | Precio | Lectura de Juan | Resultado |
|---|---|---|---|
| 28 oct | ~80.500 | "Va a barrer los 79.100" (zona roja de longs, estructura bajista) | Rechazó en la EMA de 4H (~81.566) y bajó |
| 29 oct | ~81.000 | Estructura bajista clara desde hace días, imanes de longs abajo | Rompió el triángulo y barrió 79.134 (mínimo 78.548) |
| 29 oct | ~79.000 | Parte baja del canal + liquidez coinciden en ~77.000 | Llegó a **76.968** el 30 oct |
| 29 oct | — | En el diario irá a buscar la EMA (~76.400) para rebotar con fuerza | Pendiente |

Mapa real de Hyperliquid del 30 oct (BTC 77.188): longs en 74.900–75.300 (coincide
con el imán de 75.514 del mapa de TradingDifferent) y shorts nuevos en 78.000–79.100.

## Gestión acordada

- Entradas escalonadas en la zona de confluencia, no todo de golpe.
- Stop por cierre (4H o 1D) fuera de la zona, no por mecha, porque el precio
  suele perforar el canal para absorber la liquidez que hay justo debajo.
- Tomar ganancias por partes en las siguientes zonas de liquidez.

## Próximo paso

Programar el método (detección de canales + mapa de liquidez + confirmación) y
medir con el histórico qué porcentaje de veces funciona y con qué
relación beneficio/riesgo.

## Backtest (primera versión automática, 30 oct 2026)

Código: `copytrading/method/` · Comando: `python -m copytrading metodo --coin BTC --interval 4h`

Cómo se automatizó:

* **Canal**: regresión lineal de las últimas 60 velas de 4H; bordes donde quedan el 90 % de máximos/mínimos.
* **Liquidez**: mapa estimado (apalancamientos 10/25/50/100x proporcionales al volumen), porque
  no existe un histórico de posiciones reales. Un nivel cruzado por el precio cuenta como absorbido.
* **Entrada larga**: el mínimo toca el borde inferior + se absorbe liquidez de longs (≥ 1,5 velas
  de volumen) + la vela cierra dentro del canal. Corto simétrico. Filtro: largos solo con canal
  alcista, cortos solo con canal bajista.
* **Gestión**: stop por **cierre** bajo el mínimo de la vela (emergencia a 2R), mitad en el centro del
  canal y stop a la entrada, resto en el borde opuesto. Comisiones y slippage incluidos.
* Datos: ~2,3 años de velas de 4H de Hyperliquid (jul 2024 – oct 2026). 70 % para ajustar,
  30 % final para validar.

Resultados (expectativa en R por operación; validación = datos no usados para ajustar):

| Moneda | Canal + liquidez (validación) | Solo canal (validación) |
|---|---|---|
| BTC | 18 trades, 44 % aciertos, **−0,51 R** | 73 trades, −0,32 R |
| ETH | 21 trades, 57 % aciertos, **+0,87 R** | 65 trades, +0,12 R |
| SOL | 25 trades, 48 % aciertos, **+0,81 R** | 67 trades, +0,14 R |

Conclusiones:

1. **Añadir la liquidez mejora al canal solo** en casi todas las combinaciones: filtra muchas
   operaciones malas.
2. **El stop por cierre (regla de Juan) es mejor que el stop por mecha** en la mayoría de casos.
3. **Todavía no hay una ventaja estable demostrada**: positiva en ETH y SOL, negativa en BTC en el
   último tramo, y con pocas operaciones (18–25) el resultado tiene mucho ruido.
4. La versión automática no captura todo el método discrecional: canales trazados a mano desde
   pivotes, varias temporalidades a la vez y la EMA diaria como confluencia.

Siguientes pasos: canales por pivotes (como se trazan a mano), confluencia con la EMA diaria y
el mapa real de Hyperliquid, y un diario de las operaciones discrecionales de Juan para medir
su ventaja real con el tiempo.

## Versión 2: canales por pivotes + EMA diaria (30 oct 2026)

* **Las EMAs de Juan**: su línea roja diaria (76.438) es la **EMA 200 diaria** (calculada: 76.437)
  y la verde (~80.400) es la **EMA 50 diaria**.
* **Canales por pivotes** (`--channel pivots`): línea superior por los dos últimos máximos
  confirmados y línea inferior por los dos últimos mínimos (salen canales, triángulos y cuñas);
  un canal deja de valer cuando un cierre queda claramente fuera.
* **EMA**: `confluence` = la vela de entrada además toca la EMA y cierra del lado correcto;
  `filter` = largos solo por encima de la EMA y cortos solo por debajo.

Resultado agregado (BTC + ETH + SOL, entrenamiento + validación = 6 tramos, 4H, stop por cierre):

| Variante | Trades | Expectativa | Tramos positivos |
|---|---|---|---|
| Regresión + liquidez + **confluencia EMA 50d** | 27 | **+0,68 R** | 5/6 |
| Regresión + liquidez + **filtro EMA 200d** | 74 | **+0,33 R** | 4/6 |
| Regresión + liquidez (sin EMA) | 173 | +0,15 R | 4/6 |
| Regresión sin liquidez ni EMA | 618 | −0,14 R | 2/6 |
| Pivotes k3 + liquidez (sin EMA) | 89 | −0,12 R | 2/6 |
| Pivotes k5 sin liquidez | 323 | −0,24 R | 0/6 |

Conclusiones:

1. **La EMA diaria suma**: con liquidez, la confluencia con la EMA 50d o el filtro de la EMA 200d
   mejoran a la versión sin EMA. Las tres capas juntas (canal + liquidez + EMA) dan lo mejor.
2. **Los toques de la EMA 200 diaria son raros**: en 2,3 años de 4H casi no hay casos con canal +
   liquidez + EMA 200 a la vez (2–4), así que el setup actual de BTC no se puede validar con
   estadística; habrá que seguirlo en vivo.
3. **Los pivotes automáticos funcionan peor que la regresión**: los canales que traza Juan a mano
   eligen los giros relevantes en varias temporalidades, y eso el algoritmo aún no lo replica.
4. **Cuidado con el sobreajuste**: se probaron 36 combinaciones; la mejor puede serlo en parte por
   suerte. Las muestras son pequeñas (27–74 trades). El siguiente paso es validarla hacia delante
   (paper trading / diario de señales) antes de usar dinero.
5. BTC sigue siendo la moneda más débil en todas las variantes.

## Monitor en vivo y diario de señales

```bash
python -m copytrading monitor                  # revisa BTC, ETH y SOL con la última vela de 4H cerrada
python -m copytrading diario add --coin BTC --side long --entry 77000 --stop 75800 \
       --tp1 79100 --tp2 80400 --nota "EMA 200 diaria + parte baja del canal"
python -m copytrading diario report            # resultados: sistema-A, sistema-B y juan
```

* **SEÑAL** 🚨: se cumplen todas las reglas en la última vela cerrada.
  * `sistema-A` = canal + liquidez + confluencia con la EMA 50/200 diaria.
  * `sistema-B` = canal + liquidez + filtro de la EMA 200 diaria.
* **VIGILAR** 👀: el precio está a menos de 1,5 % de un borde del canal que coincide con una EMA
  diaria o con liquidez fuerte justo detrás.
* Cada señal (y cada lectura manual de Juan) se guarda en `data/diario.jsonl` y su resultado se
  actualiza solo en cada ejecución, con la misma gestión que el backtest (TP1 en el centro del
  canal con stop a la entrada, TP2, stop por cierre). Así, con las semanas, se compara el
  porcentaje de aciertos del sistema con el de las lecturas de Juan.

## Estudio de pools: carga, liquidación, rebote, trampas e imán (30 oct 2026)

Comando: `python -m copytrading pools --coins BTC,ETH,SOL --interval 1h` (o `4h`).

Pool = pico de concentración del mapa estimado (una "franja roja"): ≥ 2,5x la densidad mediana,
ancho máximo ±0,75 %, tamaño ≥ 5 velas de volumen. Liquidado = el precio llega a su centro.
Datos: BTC + ETH + SOL, 1H (7 meses, 399 pools) y 4H (2,3 años, 597 pools).

| Pregunta | 1H | 4H |
|---|---|---|
| Tiempo de carga (edad media de la liquidez al volverse relevante) | mediana 62 h (27–167) | mediana 120 h (83–170) |
| Tiempo hasta la liquidación (mediana) | 62 h | 152 h |
| Pools a < 2 % del precio que se liquidan | 74 % | 87 % |
| Pools a > 4 % que se liquidan | 31 % | 63 % |
| Rebote mediano tras el barrido (24 h / 72 h) | 2,2 % / 3,2 % | 2,2 % / 3,4 % |
| Rebote ≥ 2 % en 24 h | 55 % | 55 % |
| Cuánto se pasa del centro antes de girar (mediana, 24 h) | 2,1 % | 2,4 % |
| Rebote si la vela del barrido **cierra de vuelta** (rechazo) | 2,5 % (59 % ≥ 2 %) | **2,9 % (67 % ≥ 2 %)** |
| Rebote si cierra más allá | 2,0 % (49 %) | 1,2 % (41 %) |
| Toca antes el pool más cercano | 78 % | 74 % |
| Toca antes el pool más grande | 60 % | 61 % |
| **Con un pool ≥ 2x mayor que el otro, va primero al grande** | **66 %** | **88 %** |
| Si el grande está más lejos (sin exigir 2x), va primero al grande | 26 % | 35 % |

Reglas que salen de los datos:

1. **Confirmación por cierre**: el rebote es mucho mejor cuando la vela que barre el pool cierra de
   vuelta (4H: 2,9 % frente a 1,2 %). Entrar solo tras ese cierre.
2. **Stop fuera del pool, no dentro**: el precio se pasa de mediana un 2–2,5 % del centro del pool
   antes de girar. Un stop ajustado dentro de esa distancia se lo lleva el barrido.
3. **El imán funciona cuando un lado domina claramente**: con un pool ≥ 2x mayor, el precio va
   primero a él 2 de cada 3 veces (1H) y 9 de cada 10 (4H). Si los pools son parecidos, manda la
   distancia: va antes al más cercano (~75 %).
4. **Paciencia medida**: un pool tarda de mediana 2,5–5 días en cargarse y otros 2,5–6 días en
   liquidarse. Los cercanos (< 2 %) casi siempre se liquidan; los lejanos (> 4 %), menos de la mitad.
5. **Trampas**: en 1H, el 72 % de los barridos tuvo antes una absorción fuerte al lado contrario y
   esos barridos rebotan algo mejor (2,5 % frente a 2,0 %). Pero la trampa así definida (una vela
   que absorbe liquidez contraria y cierra en contra) **todavía no sirve para anticipar** el barrido:
   pocos casos (7) y no mejora a la base. Falta definirla como la ve Juan: dos o más empujes fuertes
   al lado contrario que fallan (máximos que no continúan) justo antes de ir a por el pool grande.

El monitor ahora indica en cada aviso los pools más cercanos y si hay un imán dominante.

## Alertas al móvil

Las notificaciones de la plataforma (push/correo de las tareas programadas) no llegaban, así que
el monitor envía sus propias alertas con **ntfy** (app gratuita, sin cuenta):

* App ntfy (Philipp Heckel) suscrita al tema privado de Juan (no se publica aquí).
* `python -m copytrading monitor --notify --ntfy-topic <tema>` avisa solo si hay novedades:
  🚨 SEÑAL (prioridad urgente), ✅ operación cerrada, 👀 VIGILAR.
* `python -m copytrading aviso-prueba --ntfy-topic <tema>` envía una prueba.
* La tarea programada corre cada 4 h (00:05, 04:05, … UTC) y requiere `ntfy.sh` en los dominios
  permitidos del entorno. Alternativa: Telegram (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).
* Verificado el 30 oct 2026: la alerta llegó al móvil.

## Billeteras validadas: quién compró el suelo y vendió el techo (30 oct 2026)

Idea de Juan: en vez de fiarse del PnL del mes (en un mes bajista premia a cualquiera que estuviera
corto), marcar suelos y techos reales y buscar las billeteras que compraron en unos y vendieron en
otros. Código: `copytrading/smartwallets.py`. Lista: `data/ballenas.json`.

* Candidatos: 1.500 traders de swing (ganancias históricas, poco volumen respecto a su capital) +
  1.200 de mayor PnL. Hyperliquid solo guarda las 10.000 operaciones más recientes de cada cuenta,
  así que los bots/market makers no tienen historial hasta julio (de todos modos no interesan).
* 281 billeteras operaron BTC/ETH en el periodo; 115 con historial hasta el suelo de julio.
* Suelo 1 jul (57.768) + techo 21 sep–6 oct (87.471): **11 "maestras"** (compraron y vendieron).
  Las 4 más grandes compraron ~11,8M cada una a 58.600–59.600, mantuvieron y vendieron 19–35M a
  86.900–87.400. Dos de ellas son gemelas (mismo operador probable).
* Con 6 giros (3 suelos, 3 techos): nadie acierta más de 3; 11 billeteras aciertan 3, casi todas
  pequeñas. Las grandes aciertan el giro principal (2/6): son de mantener posición, no de cazar
  cada giro.

Posición actual de las maestras grandes: **largos** (BTC 47M @82.098; ETH ~76M @2.420–2.719, en
pérdidas) frente a un **corto** grande (BTC 63M @79.051). Es decir, **no hay consenso bajista**
entre las validadas, al contrario que el "dinero inteligente por PnL del mes" (12:1 corto): el
filtro de Juan elimina ese sesgo.

### Validación con 8 giros y prueba contra el azar (30 oct 2026)

Juan añadió el techo de mayo (6 may, 82.799) y el suelo de junio (5 jun, 59.100). Con 8 giros de
BTC (4 techos y 4 suelos, mayo–octubre) y 211 billeteras de swing (75 con historial hasta mayo):

* **Acierto** = compra neta en suelo / venta neta en techo (≥ 50k USD, cerca del extremo).
  **Error** = lo contrario (vender en suelo o comprar en techo).
* Nadie acierta más de 4 de 8. **11 billeteras** tienen aciertos − errores ≥ 3.
* **Prueba contra el azar**: con 8 fechas aleatorias (200 repeticiones), la mediana es 1 billetera
  con neto ≥ 3 y el máximo 6. Con los giros reales salen 11 → **0 de 200** veces el azar iguala lo
  real: hay habilidad real de timing en este grupo, no solo suerte.
* Son cuentas pequeñas o medianas (30k–1,1M USD): traders de swing con buen timing, no ballenas.
* Posición al 30 oct (BTC 78.300): 4 cortos (5,4M) frente a 3 largos (2,5M), 4 sin posición.
  Los largos entraron cerca del suelo de ayer (76.939 y 78.114, EMA 200 diaria).

Lista en `data/ballenas.json` → `nivel_1_validadas_8_giros` (las del timing) y
`nivel_2_maestras_grandes` (las que compraron el suelo de julio y vendieron el techo con tamaño).

### ETH: 6 giros marcados por Juan (30 oct 2026)

Compras: 6 jun (1.504), 26 jun (1.511), acumulación 25 jul–18 ago (1.821). Ventas: 21–31 ago
(2.566), 3–14 sep (2.666), 18 sep–2 oct (2.810).

* 2 billeteras con neto ≥ 3 en ETH; con fechas al azar, mediana 0 y máximo 3 (26 de 200 veces el
  azar iguala o supera) → en ETH **la evidencia es débil** (pocos giros y pocas billeteras con
  historial suficiente). En BTC sí fue clara.
* Destaca `0x6ea486…`: 4 aciertos y 0 errores en ETH; hoy **corto en ETH 9,4M desde 2.602**
  (vendió cerca del techo y mantiene).
* Combinando BTC + ETH se repiten `0x92ae42…`, `0x6041f8…`, `0xbe4e91…`, `0xf89993…`,
  `0x9a9917…`: la mayoría hoy cortas (en BTC y ETH) o sin posición.

### ETH 2025: 5 giros más (30 oct 2026)

Compras: 9 abr 2025 (1.382), may–jun 2025 (2.317), 22 jun 2025 (2.113). Ventas: 28 jul 2025
(3.946), ago–sep 2025 (4.960). 77 de las billeteras actuales tienen historial de 2025, pero **no hay
evidencia de habilidad** en esos giros (1 billetera con neto ≥ 2, igual que con fechas al azar): la
mayoría de las validadas en 2026 no operaba ETH entonces. Ranking total de 19 giros en
`data/ballenas.json` → `ranking_19_giros`. Destaca `0xdbd1ba…` (acierta en 2025 y 2026; hoy corto
en ETH desde 3.031).

Conclusión del filtro de billeteras: el núcleo fiable sigue siendo el grupo validado en BTC 2026
(prueba contra el azar clara); ETH aporta poco por sí solo.

### Giros automáticos en temporalidades bajas (30 oct 2026)

Propuesta de Juan: bajar de temporalidad para tener más giros. `swing_events()` detecta techos y
suelos con un zigzag en velas de 1H (BTC y ETH, 28 abr–12 oct 2026), ventana ±8 h, precio a menos
de un 2 % del extremo.

* Giros de 6 % (38 giros): 2 billeteras con aciertos − errores ≥ 5 (`0x585f4f…` 6/1,
  `0x63d417…` 5/0); desplazando los giros al azar, mediana 0 y máximo 2 → **señal moderada**.
* Giros de 4 % (130 giros): aparecen más aciertos pero también más errores; nadie supera
  claramente al azar. **Cuanto más pequeño el giro, más ruido**: el timing fiable está en giros
  medianos y grandes.
* Repiten en varios análisis: `0x8f8d2d…` (10/4 en giros de 4 % y acertó el corto ene–feb),
  `0x0423b4…`, `0x63d417…`.

## Indicador de billeteras (30 oct 2026)

Regla de Juan: las billeteras de **largo plazo** son un indicador de fondo; las de **corto plazo**
solo sirven para ver el movimiento inmediato.

* `data/indicador_billeteras.json`: `tendencia` (validadas en 8 giros de BTC, maestras grandes y
  las mejores en ETH; 17 grupos) y `corto_plazo` (giros del 6 % en 1H).
* Un voto por grupo (las gemelas cuentan como una). ALCISTA si (largos − cortos)/(con posición)
  ≥ +0,34; BAJISTA si ≤ −0,34; si no, MIXTO.
* Uso: **tendencia ALCISTA** → confirma estructura alcista y buscar largos a largo plazo;
  **BAJISTA** → los rebotes son tácticos; **MIXTO** → sin confirmación. El corto plazo no genera
  señales.
* Sale en cada ejecución del monitor y en cada aviso; `python -m copytrading billeteras` lo muestra
  a demanda.

## Fin de semana en BTC (30 oct 2026)

Intuición de Juan: el fin de semana (mercado tradicional cerrado) BTC hace rango o arma una
estructura para engañar. Medido con 119 fines de semana (velas de 4H, jul 2024 – oct 2026);
viernes = 00:00–20:00 UTC, fin de semana = viernes 20:00 – domingo 24:00 UTC.

| Dato | Valor |
|---|---|
| Rango mediano del viernes (20 h) | 3,45 % |
| Rango mediano de todo el fin de semana (52 h) | **2,98 %** (más comprimido) |
| Fines de semana que se quedan dentro del rango del viernes | 18 % |
| Rompen solo por arriba / solo por abajo / ambos | 47 / 45 / 6 |
| Rompe arriba y el lunes cierra de vuelta bajo el máximo del viernes (trampa) | **45 %** |
| Rompe abajo y el lunes cierra de vuelta sobre el mínimo del viernes (trampa) | **49 %** |
| El lunes revierte el movimiento del fin de semana | 56 % |
| Si el fin de semana se movió > 2 %, el lunes lo revierte | **60 %** |

Lectura: el fin de semana se mueve menos (rango), casi siempre rompe un lado del viernes, pero
**la mitad de esas rupturas son trampas** y los movimientos grandes del fin de semana se revierten
el lunes 6 de cada 10 veces. Regla: no perseguir rupturas de fin de semana; esperar el lunes o
operar el regreso al rango del viernes.

### Regla: BTC primero · horario del fin de semana (30 oct 2026)

* **Revisar siempre BTC antes que cualquier altcoin**: BTC mueve el mercado cripto (regla de Juan).
* Rango mediano de una vela de 4H de BTC (2,3 años): media 1,09 %. **Sábado: 0,54–0,68 %**
  (acumulación). **Domingo 20–24 h UTC (15–19 h Colombia): 1,42 %**, el tramo más volátil del fin
  de semana, seguido de lunes 00–04 h UTC (1,55 %).
* El pequeño rango del sábado se rompe ya el domingo antes de las 16 h UTC en el 85 % de los casos;
  el movimiento fuerte llega el domingo por la tarde/noche (apertura de los mercados tradicionales).
* Regla: no operar el ruido del sábado; esperar el cierre de la vela de 4H del domingo
  (00 h UTC, 19 h Colombia) para confirmar dirección, recordando que el lunes revierte el 60 % de
  los movimientos de fin de semana > 2 %.

## Reglas operativas (30 oct 2026)

1. **No perseguir el precio.** Se entra solo en las zonas preparadas (canal + liquidez + EMA) y con
   confirmación por cierre.
2. **BTC primero**: se revisa BTC antes que cualquier altcoin.
3. **Viernes y sábado no se opera.** Se sigue el mercado para tener contexto de cómo abrirá la
   semana. El monitor marca sus avisos como "📵 solo contexto".
4. **Domingo desde las 13:00 (Colombia)** se buscan operaciones: el tramo más volátil del fin de
   semana es de 15 a 19 h, cuando se mueve el precio antes de abrir los mercados tradicionales.
5. Las billeteras de tendencia confirman la dirección de fondo; las de corto plazo solo dan contexto.
6. Toda idea se apunta en el diario **antes** de que ocurra (nivel, dirección, stop, objetivos).

## Consolidación tras un movimiento fuerte (31 oct 2026)

Enseñanza de Juan: tras una caída o subida grande, el precio a veces consolida, en triángulo
(se comprime) o en canal. Medido en BTC + ETH + SOL (4H, 2,3 años): impulso = movimiento ≥ 6 % en
24 h; consolidación = las 36 h siguientes en un rango ≤ 60 % del impulso sin devolver más del 61,8 %;
ruptura = primer cierre de 4H fuera de ese rango en las 72 h siguientes.

| Dato | Valor |
|---|---|
| Impulsos ≥ 6 % en 24 h | 264 |
| Seguidos de consolidación estrecha | 42 (16 %): "no siempre, pero algunas veces" |
| La consolidación rompe **a favor del impulso** | **61 %** (sin consolidación, solo 43 %) |
| Triángulo (se comprime) | 83 % a favor (solo 6 casos) |
| Canal / rango | 57 % a favor (36 casos) |
| Recorrido mediano tras la ruptura (48 h) | 2,9 % ≈ 39 % del impulso |

Lectura: cuando tras un impulso el precio consolida en vez de devolverlo, lo más probable es que
siga en la dirección del impulso (continuación). El objetivo típico tras la ruptura es ~40 % del
impulso. Muestras pequeñas en triángulos y en caídas: tomarlo como inclinación, no como certeza.

## Trampas: rupturas falsas frente a reales (31 oct 2026)

Objetivo de Juan: descubrir las trampas del precio. Ruptura = cierre fuera del rango de las últimas
24 h; trampa = vuelve a cerrar dentro en las 6 h (1H) / 12 h (4H) siguientes. BTC + ETH + SOL.
Comando: `python -m copytrading trampas --interval 1h` (o `4h`).

| Rasgo de la vela de ruptura | 1H (679 rupturas) | 4H (1.874 rupturas) |
|---|---|---|
| **Todas** | 56 % trampas | 47 % trampas |
| Cierra **apenas fuera** (< 0,2 % del nivel) | **76 %** | **69 %** |
| Cierra **claramente fuera** (> 0,6 %) | **29 %** | **33 %** |
| Volumen bajo (tercio inferior) | 68 % | 55 % |
| Volumen alto (tercio superior) | 43 % | 33 % |
| Mecha larga en contra (> 40 % de la vela) | 66 % | 56 % |
| Cierre en el extremo de la vela (mecha < 15 %) | 47 % | 40 % |
| Fin de semana / entre semana | 50 % / 59 % | 51 % / 45 % |
| **Combinación trampa**: volumen bajo + mecha en contra > 30 % | **74 %** | **59 %** |
| **Combinación real**: volumen alto + cierre en el extremo + a favor de la EMA 50d | **32 %** | **27 %** |
| Tras una trampa, llega al otro extremo del rango | 20 % (24 h) | 44 % (4 días) |
| Recorrido mediano de una ruptura real | 2,0 % (24 h) | 3,8 % (4 días) |

Reglas para detectar trampas:

1. **La señal más fuerte es cuánto cierra fuera**: si la vela cierra apenas por encima/debajo del
   nivel (< 0,2 %), es trampa 7 de cada 10 veces. Exigir un cierre claro (≥ 0,5–0,6 %) más allá.
2. **Volumen**: ruptura con volumen bajo → sospechosa; con volumen alto → mucho más fiable.
3. **Mecha en contra**: si la vela de ruptura deja mecha larga de vuelta hacia el rango, es rechazo.
4. Con las tres señales malas a la vez, 3 de cada 4 rupturas fallan; con las buenas, 3 de cada 4
   aguantan.
5. **Operar la trampa**: cuando una ruptura de 4H falla y vuelve dentro, el precio cruza hasta el
   otro extremo del rango el 44 % de las veces: es una operación en sí misma.

Aplicación: los niveles de activación de los planes ya se colocan claramente fuera del rango (p. ej.
78.000 frente al techo del triángulo en ~77.300, +0,9 %), lo que filtra las rupturas débiles.

### Calificación de rupturas en vivo (1 nov 2026)

El monitor revisa en cada ejecución las rupturas del rango de 24 h (velas de 1H) de BTC, ETH y SOL y
las califica con las señales del estudio (validado sobre el histórico):

* 🪤 **Perfil de trampa** (cierre apenas fuera — señal doble —, volumen bajo, mecha en contra):
  76 % de las históricas fallaron.
* ✅ **Perfil real** (cierre claro fuera, volumen alto, cierre en el extremo, a favor de la EMA 50d,
  sin señales de trampa): 26 % fallaron.
* ⚖️ **Dudosa** (el resto): 52 % fallaron.
* 🪤 **Falló**: una ruptura reciente volvió a cerrar dentro del rango. No implica giro inmediato
  (solo ~20 % llega al otro extremo en 24 h en 1H; 44 % en 4H).

Volumen relativo de la vela de ruptura frente a la media de las 24 h previas: bajo < 1,73x,
alto > 3,13x (tercios del estudio). Los avisos entran en la notificación de ntfy; el fin de semana
llegan como "solo contexto".

### Hueco del CME el fin de semana (1 nov 2026)

El CME cierra el viernes (17:00 hora de Nueva York) y reabre el domingo (18:00 hora de Nueva York;
en invierno, 18:00 en Colombia). Si cripto se movió durante el fin de semana, queda un "hueco" entre
el cierre del viernes y la apertura. Medición en BTC 1H (Hyperliquid como referencia, últimos ~7
meses, fines de semana con hueco > 0,3 %; 23 casos):

| Se cierra el hueco (el precio vuelve al cierre del viernes) | BTC | Base: cualquier nivel a ~1,1 % |
|---|---|---|
| En 24 h | 61 % (hueco al alza: 65 %) | 48 % |
| En 3 días | 87 % (hueco al alza: 88 %) | 73 % |

Hay algo de ventaja sobre lo normal, pero con pocos casos: sirve como imán de contexto, no como
señal sola. En ETH el efecto es más débil (54 % en 24 h, 71 % en 3 días).

### ¿Se puede operar el rebote tras liquidar un pool? (2 nov 2026)

Idea de Juan: después de que el precio liquida el pool inferior, rebota más de un 2 % (ejemplo:
BTC 76.385 → 78.566, +2,86 % en 16 velas de 4H). Se probó como operación con reglas fijas, en BTC,
ETH y SOL, sin operar de viernes a domingo antes de las 13:00 (COT), comparando cada resultado con
entradas al azar del mismo tamaño de stop y objetivo.

| Regla | Ops | Aciertos | Media por op. | PF | 1.ª mitad / 2.ª mitad | Azar |
|---|---|---|---|---|---|---|
| 1H, entrar al cierre de la vela que barre (con rechazo), stop bajo la mecha, objetivo +2 % | 60 | 40 % | +0,13R | 1,22 | +0,09 / +0,18 | +0,03 |
| 4H, lo mismo | 144 | 44 % | −0,03R | 0,95 | −0,01 / −0,04 | −0,05 |
| 1H, esperar cierre por encima del máximo de la vela del barrido (≤ 24 h), objetivo +2 % | 50 | 54 % | −0,03R | 0,94 | −0,22 / +0,17 | −0,02 |
| **4H, esperar cierre por encima del máximo de la vela del barrido (≤ 48 h), stop bajo el mínimo del barrido, objetivo 2R** | **81** | **52 %** | **+0,13R** | **1,35** | **+0,15 / +0,12** | +0,03 |

Conclusiones:

* El rebote existe (mediana 2,2 % en 24 h), pero **ese 2 % se mide desde el fondo, y el fondo solo
  se conoce después**: antes de girar, el precio suele pasarse otro ~2 % del centro del pool. Entrar
  en la misma vela del barrido apenas deja ventaja.
* La versión que aguanta en las dos mitades del histórico es la **confirmada en 4H**: tras el
  barrido, esperar a que una vela de 4H cierre por encima del máximo de la vela que barrió (hasta
  48 h), entrar en ese cierre, stop por debajo del mínimo del barrido (−0,3 %) y objetivo 2R.
  Ventaja modesta (+0,13R por operación, ~3 al mes entre las tres monedas), no un sistema solo.
* En 1H el ruido se come la ventaja: mejor como alerta temprana que como gatillo.

### Aviso con imagen (2 nov 2026)

Pedido de Juan: el aviso de texto traía demasiados datos y porcentajes; sin ver el gráfico confunde.
Ahora, cuando hay novedades, llega **un aviso por moneda (BTC primero) con una imagen**:

* Arriba, un **semáforo**: ENTRADA (azul), VIGILAR (amarillo), CALMA (gris) o FIN DE SEMANA.
* **Qué pasó** (1–2 frases): "Rompió hacia abajo (77.231): parece TRAMPA", "Plan D ACTIVADO: venta
  en 77.077".
* **Qué vigilar**: los planes del diario en palabras ("Plan D en curso: stop 78.100 · objetivo
  74.800") y hacia dónde tira la liquidez.
* El **gráfico de 4H** (7 días) con el canal, la EMA 50 y 200 diaria, las zonas de más liquidez
  estimada (morado) y los niveles de los planes (amarillo = entrada, rojo = stop, verde = objetivo).

Canales: ntfy (imagen adjunta) y Telegram (foto con el texto; en iPhone muestra el banner). Si la
imagen falla, se manda el aviso de texto de antes. El servidor gratuito de ntfy.sh limita los
mensajes diarios por conexión; Telegram no tiene ese problema.

### El imán de 2x: ¿se puede operar? (3 nov 2026)

Pregunta de Juan: si con un pool ≥ 2 veces mayor que el del otro lado el precio va primero al
grande, ¿cómo usarlo a favor? Prueba: cada vez que los dos pools más cercanos (uno arriba, uno
abajo) cumplen la condición, entrar hacia el grande con objetivo en su centro. BTC + ETH + SOL, sin
solapar operaciones.

| 4H (2,3 años) | Ops | Aciertos | Media por op. | 1.ª mitad / 2.ª mitad |
|---|---|---|---|---|
| **Hacia el pool grande (≥ 2x), stop en el pool pequeño** | 25 | **80 %** | +0,27R | +0,30 / +0,25 |
| Hacia el pool grande (≥ 2x), stop a la mitad de la distancia al objetivo (2R) | 25 | 72 % | **+1,02R** | +1,22 / +0,83 |
| Hacia el pool pequeño (en contra del imán) | 11 | 36 % | −0,34R | −0,71 / −0,04 |
| Pools parecidos (< 1,5x), hacia el mayor | 154 | 55–57 % | +0,07 a +0,23R | flojo |

En 1H el efecto es más débil y solo aparece con pools ≥ 3x (20 ops, +0,30R con stop en el pool
pequeño).

Cómo usarlo:

1. **Filtro de dirección**: con un imán ≥ 2x en 4H, operar solo hacia él. Ir en contra perdió.
2. **Objetivo natural**: el centro del pool grande es el objetivo (TP).
3. **Es poco frecuente** (~25 veces en 2,3 años entre las tres monedas, aprox. una al mes): cuando
   aparece, la imagen del monitor lo marca como "IMÁN FUERTE" y el semáforo pasa a VIGILAR.
4. Muestra pequeña: 25 casos. Tomarlo como ventaja a confirmar con el diario, no como certeza.

### Capas nuevas del mapa (3 nov 2026)

* **Corto plazo (lila)**: posiciones de 25x–100x abiertas en los últimos días (velas de 1H, vida
  media de 24 h). Captura los cortos/largos apalancados recientes que el mapa de 4H no ve.
  Validación: marcó cortos en 78.114 / 78.309 frente a 78.137 / 78.353 de La Ruta del Precio, y
  largos en 75.431–76.188 frente a su bloque 75.000–76.270.
* **Ballenas (naranja)**: liquidaciones REALES de las 500 cuentas más grandes de Hyperliquid (cada
  posición publica su precio de liquidación). El 3 nov: una ballena con $40M de largos que se
  liquida en ~75.800 (dentro del bloque grande de BTC) y otra con $33M en ~2.149 en ETH (el imán
  de abajo de ETH). La mayoría de las ballenas opera con poco apalancamiento, así que pocas tienen
  la liquidación cerca del precio: cuando una aparece, es un nivel a vigilar.

Los planes del diario se dibujan como la herramienta **Posición larga/corta** de TradingView: caja
verde de la entrada al objetivo, caja roja de la entrada al stop, con el porcentaje de cada lado y el
R/R. Los planes pendientes salen más tenues, con su condición ("si cierra 4H < 77.250").

## 4 nov 2026: "El Promediador" en seguimiento y por qué no aflojar las entradas

### Ballenas en seguimiento (con alias)

La "ballena de $40M" de BTC y la de $33M de ETH resultaron ser **la misma cuenta**
(`0xf081…e39e`, margen cruzado). Perfil: solo largos, promedia a la baja y vende en pérdidas
cuando el margen aprieta. PnL realizado desde el 16 oct: **−$6,3M**.

* 3 nov 01:07: vendió $74,6M de BTC a 76.489 con −$4,4M (mínimo de la noche: 76.342; después el
  precio subió a 78.046).
* 3 nov 07:16: volvió a comprar $36M a 77.238.
* 3 nov 22:09: vendió $27,4M a 75.852 con −$0,5M, dentro de su zona de liquidación (mínimo 75.687).
  Le quedan 155 BTC (liquidación 74.685) y 14.583 ETH (liquidación 2.152).

**Solo seguimiento, no se usa como señal para operar** (decisión de Juan). Alias: **El Promediador**.
Todas las billeteras seguidas tienen ahora un alias (Águila, Lobo, Oso…; corto plazo: Colibrí,
Liebre…) y el indicador de billeteras dice cuáles están largas y cuáles cortas.

Medición hasta hoy (episodios ≥ $1M, 72 h después): aperturas **8 a favor / 7 en contra** (aún no
falla de forma clara); capitulaciones (cierres en pérdida) **2 de 2 justo antes de un rebote**.
Muestra mínima: se sigue midiendo. `python -m copytrading ballena` muestra el historial y lo guarda
en `data/ballenas_historial.jsonl`; el monitor avisa cuando abre o cierra algo grande.

### ¿Aflojar el barrido para no perder entradas por poco?

El 3 nov el plan E no se activó: el precio llegó a 78.046 y el barrido pedía 78.150 (además, el
plan empezaba el miércoles por las elecciones). Se probó en BTC + ETH + SOL (1H, 7 meses) vender
tras barrer los cortos de 25-100x y volver a cerrar dentro, objetivo 2R:

| Barrido exigido | Ops | Media por op. | 1.ª / 2.ª mitad |
|---|---|---|---|
| Exacto (tocar la zona) | 282 | +0,07R | +0,12 / +0,02 |
| A 0,2 % de la zona | 326 | −0,01R | +0,07 / −0,08 |
| A 0,5 % | 388 | +0,02R | +0,09 / −0,05 |
| **Exacto + imán a favor (≥ 1,5x más liquidez abajo)** | 115 | **+0,11R** | **+0,12 / +0,11** |
| Exacto + imán, a 0,2 % | 139 | 0,00R | −0,01 / +0,01 |
| Acercarse a la zona + cierre bajo la EMA 50 de 1H | 124–180 | −0,14 a −0,18R | negativo |

Lectura: **aflojar el barrido no ayuda**; mete más operaciones malas. Lo que sí mejora es operar
solo a favor del imán. Comprar tras barrer los largos de 100x (el espejo) fue negativo: cuando se
barren, el precio suele seguir hacia el pool grande. Ajustes aplicados:

1. Barrido **exacto**, pero solo **a favor del imán**.
2. La imagen marca **"⚠ CONTRA EL IMÁN"** en cualquier plan que vaya contra la liquidez dominante
   (el largo del 30 oct salía así y terminó en stop).
3. Las restricciones de horario (elecciones, fin de semana) cuestan entradas: decidirlas plan por plan.

### Billeteras de tendencia + pools y canales (4 nov 2026)

Se reconstruyó la posición histórica de las billeteras de tendencia a partir de sus fills (≈ 12
meses; se pierde lo anterior a sus 10.000 fills más recientes) y se cruzó con la estrategia:

| BTC | Resultado |
|---|---|
| Rendimiento de las 72 h siguientes con billeteras **BAJISTA** | −0,79 % (sube 43 % de las veces) |
| … con billeteras **ALCISTA** / **MIXTO** | −0,16 % / +0,02 % |
| Imán de pools (≥ 1,5x, objetivo 2R) **a favor** de las billeteras | +0,07R (23 ops) |
| Imán de pools **en contra** de las billeteras | **−0,32R** (12 ops) |
| Imán de pools con billeteras MIXTO | +0,13R (39 ops) |

En ETH no hay señal útil (las billeteras se validaron con giros de BTC y casi siempre salen
BAJISTA). En el método de canales hay muy pocas operaciones para concluir.

Cuidado: las billeteras se eligieron con giros de este mismo periodo (sesgo de selección); la
prueba real será su comportamiento de aquí en adelante.

Uso: las billeteras de tendencia funcionan como **veto**, no como gatillo. En BTC, evitar operar el
imán o un canal **en contra** de ellas; la imagen lo marca como "⚠ CONTRA LAS BILLETERAS". Los
nombres de las billeteras no se muestran en el aviso; se guardan sus cambios de posición en
`data/billeteras_actividad.jsonl` para ver en unos meses cuáles son las más activas.

### Regla de tendencia: solo operar a favor (4 nov 2026)

Regla de Juan: con tendencia de corto plazo bajista, buscar solo cortos; con alcista, solo largos.
Se probó con la regla de rebote tras barrer un pool (4H, confirmación, objetivo 2R; BTC + ETH +
SOL, 2,3 años):

| Cómo medir la tendencia | A favor | En contra |
|---|---|---|
| **Pendiente de la EMA 50 diaria (6 días)** | **+0,43R (68 %, 38 ops)** | −0,10R (39 %, 76 ops) |
| Precio por encima/debajo de la EMA 50 diaria | +0,42R (68 %, 28 ops) | −0,04R (43 %, 87 ops) |
| Precio frente a la EMA 50 y 200 diarias | +0,41R (70 %, 20 ops) | **−0,34R** (30 %, 47 ops) |
| Estructura de 4H (máximos/mínimos de 5 días) | −0,62R (5 ops) | +0,13R (92 ops) |

La pendiente de la EMA 50 diaria separa mejor: a favor gana, en contra pierde. La estructura de 4H
de pocos días no sirve (tras un barrido el precio suele ir contra la estructura reciente). El
monitor muestra la tendencia de cada moneda ("buscar solo cortos/largos") y marca **"⚠ CONTRA LA
TENDENCIA"** en cualquier plan que vaya en contra. 4 nov: BTC, ETH y SOL en tendencia BAJISTA.

### Quién ganó la semana (4 nov 2026)

Ranking semanal de Hyperliquid (48.542 cuentas): las 15 cuentas de alta frecuencia (> $1.000M de
volumen) ganaron +$31,9M sobre $72.000M de volumen (~0,1 % por operación); el HLP (liquidador de
Hyperliquid) solo +$0,15M. Las ballenas que más ganaron con poco volumen estaban **cortas a favor de
la tendencia**. Se añadieron 5 al seguimiento (solo información): **El Gran Corto**, **Bobby**,
**El Francotirador**, **El Martillo** y **Cuervo**. El monitor muestra sus posiciones en BTC/ETH/SOL
y sus movimientos ≥ $5M; al móvil solo llegan los ≥ $10M.

### Radar de alta frecuencia (5 nov 2026)

`python -m copytrading hft` busca en el ranking las cuentas con volumen semanal ≥ $1.000M (o que
mueven ≥ 50 veces su capital), lee sus ~2.000 fills más recientes y sus órdenes abiertas, y las
clasifica:

* **Cazador**: ≤ 35 % maker (cruza el precio), muchos fills por hora, tamaños pequeños.
* **Creador de mercado**: ≥ 70 % maker y, a menudo, cientos de órdenes abiertas.
* **Ejecutor**: tamaño casi fijo y ritmo regular (una ballena troceando una orden).

Primera pasada (semana al 4 nov, 25 cuentas): 14 creadores de mercado (+$21,5M, $43.000M de
volumen), 5 cazadores (+$13,0M; uno solo, `0xf5d8…`, +$14,2M con ~12.000 fills por hora y 17 %
maker) y 6 mixtos (−$0,8M). Se guarda en `data/alta_frecuencia.json`.

Siguiente paso: cada operación pública de Hyperliquid trae las dos direcciones (comprador y
vendedor), así que con el canal en vivo se puede medir **hacia dónde empujan los cazadores** y
**si los creadores de mercado retiran órdenes** cerca de un pool, antes del barrido.

**Escucha 24/7 (5 nov 2026):** `copytrading/escucha.py` (en Windows, `windows/escuchar_hft.bat`;
instrucciones en `windows/LEEME_ESCUCHA.md`) se conecta al canal en vivo de Hyperliquid, clasifica
al agresor de cada operación de BTC/ETH (cazador, creador de mercado u otros), guarda el flujo por
minuto y la liquidez de los creadores a ±1 %, y avisa por ntfy cuando los cazadores empujan muy por
encima de lo normal (≥ 3σ y ≥ $300k en 5 min) o los creadores retiran > 60 % de un lado del libro.
Probado en vivo: el volumen captado por minuto coincide con el de Hyperliquid.

**Radar afinado (5 nov 2026).** Para no etiquetar mal, una cuenta solo se marca como alta frecuencia
si cumple todas las señales: rotación ≥ 20x su capital en la semana, compra ≈ vende (desequilibrio
≤ 35 %), vuelve a quedar sin posición en ≤ 2 h, no usa el TWAP de Hyperliquid y sus fills cuadran
con su volumen semanal. Creador de mercado: además ≥ 70 % maker y ≤ 3 fills por orden. Cazador:
≤ 35 % taker-maker, ≥ 100 fills/h, tamaño mediano ≤ $5.000 y rotación ≥ 50x. Ejecutor: TWAP o todo
en un sentido. El resto queda "sin confirmar" y la escucha no lo usa. Pasada del 5 nov (30 cuentas):
4 cazadores, 3 creadores de mercado y 1 ejecutor confirmados; 22 sin confirmar. `hft --detalle`
muestra qué señal falla en cada cuenta.

Límites que no se pueden eliminar: solo se ven los ~2.000 fills más recientes de cada cuenta y las
órdenes abiertas en el momento (no cada cancelación); algunas cuentas operan por subcuentas o
bóvedas y sus datos no cuadran con su volumen (se descartan).

**Horarios de los robots (5 nov 2026).** Con el historial disponible (últimos 10.000 fills):
los robots más rápidos (el cazador principal y 3 creadores de mercado) solo dejan ver 1,6–6,4 h, y
estaban activos a las 20:46 hora Colombia (fuera del horario de EE. UU.). Cazador `0x4b62…`: activo
los 7 días y casi todas las horas, con picos a las 20:00 (13 %) y 18:00 (9 %). Cazador `0xa4de…`:
7 días pero mucho menos el fin de semana, quieto de 2 a 5 am, pico a las 8 am (14 %). Ejecutor
`0x4e23…`: solo de 9 am a 5 pm (opera acciones; sigue la bolsa de EE. UU.). La escucha guarda desde
ahora `data/hft_horario.csv` (operaciones por robot y hora) para completar el horario de los rápidos.

**Cohorte de 30 cuentas (decisión de Juan, 5 nov 2026).** Más datos es mejor: la escucha estudia
durante un mes las 30 cuentas de más volumen (confirmadas o no), fijas en `data/hft_cohorte.json`.
Cada hora guarda por cuenta: operaciones, volumen, cuánto empujó comprando/vendiendo (taker),
cuánta liquidez puso (maker) y el precio (`data/hft_cuentas_hora.csv`). Cada mes se revisa quién es
más activo y quién mueve el precio, y se descarta a las que no aportan. El flujo por minuto y los
avisos siguen usando solo las confirmadas.

**Binance en la escucha (5 nov 2026).** Binance no publica quién es quién ni los precios de
liquidación (los mapas de liquidez con datos de Binance son estimaciones), pero sí datos agregados.
La escucha del computador de Juan guarda cada minuto en `data/binance_minuto.csv`, para BTC y ETH:
volumen, compra/venta agresiva, interés abierto, funding, liquidaciones reales de largos y cortos
(canal `forceOrder`; Binance publica como mucho una por segundo, así que es un mínimo) y proporción
largos/cortos de los top traders y de todas las cuentas. Aviso "💥" si en un minuto se liquidan
≥ $5M (BTC) o ≥ $2M (ETH) de un lado: barrido confirmado. Desde los servidores de la nube Binance
está bloqueado ("ubicación restringida"); si no responde, la escucha de Hyperliquid sigue igual.

### Gestión de Juan: asegurar y dejar correr (5 nov 2026)

"Esa operación es para tomar ganancia, asegurar la operación y dejarla correr." Desde ahora, un plan
sin segundo objetivo (`--tp2` vacío) se gestiona así: **mitad en TP1, stop a la entrada, y la otra
mitad corre con stop móvil** sobre el máximo (corto) o mínimo (largo) de las últimas 6 velas de 1H
(planes de 1H) o 3 de 4H (planes de 4H). Sale por el stop móvil o por tiempo. El plan J (5 nov) se
apuntó con un solo objetivo y queda registrado así (+0,36R); la nueva gestión se aplica a los planes
nuevos para no medir con lo que ya se sabe.

### Primera revisión de la escucha: caída del 5 nov 2026

Datos del PC de Juan (`data/escucha_pc/2026-11-05/`). Cobertura: 4 nov 21:01–23:41 y 5 nov
09:51–11:09 (el equipo se suspendió de madrugada: se perdió la ruptura de las 7 am).

* **Binance**: el volumen por minuto de BTC pasó de ~$3M a $100–220M; el interés abierto cayó de
  95.800 a 91.200 BTC (−4,8 %, ~$350M en posiciones cerradas). La proporción largos/cortos de
  **todas las cuentas** subió de 1,38 a 2,37 mientras caía: el público compró la caída (combustible
  para más bajada), los top traders apenas cambiaron (1,93 → 2,05).
* **Hyperliquid, cuentas en estudio (hora 10–11 am)**: vendedores netos agresivos `0xfc66…` (−$19M;
  ya vendía en la hora anterior), `0xecb6…` (−$13M), `0x4e23…` (−$6,6M); compradores netos que
  absorbieron la caída `0xb1ec…` (+$20M), `0xbf73…` (+$7,6M), `0xf71a…` (+$6,8M). El cazador
  principal `0xf5d8…` movió $52M pero equilibrado (compra ≈ vende): ruido para la dirección.
* El flujo de "otros" (no robots) fue mucho mayor que el de los robots: la caída la movieron cuentas
  normales y liquidaciones, no la alta frecuencia.
* Avisos: 🤖 "cazadores venden" a las 11:01 (tarde, cerca del mínimo). La mayoría de avisos 🏦 de
  "retiro" fueron **falsos**: la API devolvía error en plena caída y el programa lo tomaba como
  liquidez cero (corregido: un fallo ya no cuenta como cero).

Errores corregidos tras la revisión: velas de Binance repetidas (se pide la vela exacta del minuto
cerrado), liquidaciones de Binance en cero (canal de todo el mercado con dirección alternativa y
contador de mensajes), avisos falsos de retiro, y el equipo ya no se suspende solo mientras corre la
escucha (no evita la suspensión al cerrar la tapa).

## Memoria de patrones (6 nov 2026)

Idea de Juan: el mercado repite comportamientos humanos; lo que falla es la memoria.

**Lo que NO funcionó (medido):** buscar "el momento del pasado más parecido" combinando a la vez
tendencia, EMAs, canal, imán, movimiento, volumen y rupturas (BTC + ETH + SOL, 4H, 2,3 años; cada
consulta solo con datos anteriores). La dirección de las 72 h siguientes acertó un 48–51 % frente a
un 49 % de base, y los casos "muy claros" acertaron menos. El parecido general no predice.

**Lo que sí hace la memoria** (`python -m copytrading memoria`, y en el monitor y la imagen con 🧠):

1. **Patrones medidos activos ahora**, con su número: tendencia (a favor +0,43R / en contra
   −0,10R), trampa reciente, imán ≥ 2x (8 de cada 10), pérdida o recuperación de la EMA 200 diaria,
   movimiento ≥ 4 % en 24 h (no perseguir).
2. **Casos anotados** (`data/casos.json`): momentos reales con lo que pasó. Si el momento actual
   comparte ≥ 2 patrones con un caso de hace más de 3 días, aparece "Se parece a …".
3. **Se llena sola:** cada movimiento ≥ 4 % en 24 h se anota como caso con los patrones que había
   justo antes. Con los meses, cada patrón acumula sus casos y se podrá decir cuántas veces se repitió.

Casos iniciales: 2 nov (falsa ruptura en la apertura del CME), 3 nov (barrido de la ballena y
rebote +7,3 %), 5 nov (trampa alcista en la línea de tendencia y caída −6 %), 4–5 nov ETH y SOL.

**Segunda revisión (datos del 5 nov, 16:00–21:23, sin huecos).** El barrido de las 6 pm se ve en
las cuentas: `0xf71a…` vendió agresivo $22M entre las 5 y las 6 pm (precio ~75.700) y `0x4b62…`
otros $13M; el precio barrió hasta 75.189 (debajo del mínimo anterior y de los largos de 100x) y en
la hora siguiente `0xf71a…` **compró** $11M y `0xfc66…` $2,5M en el mínimo: vender para tumbar el
precio hasta los stops y comprar abajo, la conducta de "cazador" que describió Juan.

**Corrección (7 nov, con sus operaciones reales de Hyperliquid):** `0xf71a…` **no** cazó stops. Había
comprado la caída de la mañana (~100 BTC entre 77.250 y 78.730) y a las 17:39 **cerró esos largos a
mercado en ~75.800 perdiendo ~$336k**: los $22M de "venta agresiva" fueron su capitulación, que ayudó a
empujar el barrido. Luego abrió un corto en 75.850 y lo cerró en 75.200–75.430 (+$22k): esa es la
"compra en el mínimo". Semana (31 oct–6 nov): **−$1,17M realizado** (−$1,37M contando lo abierto),
con −$766k solo el jueves; histórico −$1,49M sobre $1.580M de volumen. Lección: el radar mide
**cómo** opera una cuenta (agresiva, mucha rotación), no si gana. Volumen agresivo ≠ dinero listo. Binance no
guardó filas desde las 11:09: los datos por minuto dependían de que el canal de liquidaciones en vivo
estuviera conectado; ahora van por separado.

## ¿La bolsa o la disculpa? (6 nov 2026)

Idea de Juan: siempre que hay una caída la culpa es "de las noticias" (la del 5 nov se achacó al
desplome de las tecnológicas), pero parece más una disculpa. Para medirlo en vez de opinar, la escucha
guarda desde ahora el futuro del Nasdaq 100 minuto a minuto (`data/nasdaq_minuto.csv`) y
`python -m copytrading causa` compara cada movimiento fuerte de BTC (≥ 1,5 % en menos de 60 min)
con lo que hizo el Nasdaq:

* **la bolsa se movió primero**: el Nasdaq ya iba en la misma dirección ≥ 0,3 % en los 30 min previos;
* **a la vez**: el Nasdaq se movió ≥ 0,4 % en la misma dirección durante el movimiento;
* **solo cripto**: el Nasdaq no acompañó (si culpan a la bolsa, es disculpa);
* **bolsa sin datos**: el futuro no cotizaba o faltan datos.

Marca además si la bolsa de Nueva York estaba en sesión (9:30–16:00 hora de NY; en Colombia 9:30 en
invierno y 8:30 en verano) y si el movimiento empezó antes de que la escucha grabara.

Con los datos del 5 nov (sin Nasdaq todavía): la caída grabada (−6,15 % desde las 9:51) **empezó antes
de grabar** (el equipo se despertó a las 9:51), así que no se sabe si arrancó antes o después de la
apertura de Nueva York. El barrido de las 5–6 pm (−1,1 %) y el rebote (+1,4 %) fueron con la bolsa ya
cerrada. Umbrales a revisar con un mes de datos.

## Rendimiento de la cohorte: una buena ballena es la que gana (7 nov 2026)

Regla de Juan: no seguimos a cuentas que solo mueven dinero y pierden; esas salen en la primera
revisión mensual. `python -m copytrading rendimiento` revisa las 30 cuentas en estudio
(`data/hft_cohorte.json`) con su portafolio público de Hyperliquid: ganancia desde que entraron al
estudio, de la semana y de 30 días (incluye lo abierto), volumen y **ganancia por cada $10.000
movidos**. Veredicto: *se queda* (gana en el estudio), *sale (mueve dinero y pierde)*, *sale (pierde)*
o *sin actividad*. Cada consulta se guarda en `data/hft_rendimiento.jsonl` para ver el mes completo.

Primera foto (estudio desde el 4 nov, 3 días): **5 ganan, 24 pierden, 1 sin actividad.**

* `0xfc66…`: +$1,26M en el estudio, +$24,4M en 30 días y **+$39 por cada $10.000 movidos**, la más
  eficiente. Es la que **vendía antes y durante la caída del 5 nov**: el dinero listo estaba del lado
  de la tendencia.
* `0xecb6…` (creadora de mercado): +$1,44M en el estudio, +$19M en 30 días.
* `0xb1ec…`, la que "absorbió" la caída comprando +$20M: −$2,52M en el estudio. Comprar la caída
  contra la tendencia perdió, como dice la regla de tendencia.
* Todas las marcadas "cazador" por el radar pierden (`0x4b62…` −$1,08M, `0xf5d8…`, `0xa4de…`,
  `0xf84d…`), y `0xf71a…` −$940k. La peor, `0x4e23…`: −$4,03M en el estudio, −$14,4M en 30 días.

Es provisional (3 días). La decisión se toma en la revisión mensual (~4 dic).

**Ajuste del radar (7 nov):** la alerta de empuje de la escucha ya no sigue a los "cazadores" (pierden)
sino a **las cuentas de la cohorte que ganan desde que entraron al estudio** y operan (≥ $1M en 30 días).
Se recalcula cada 6 h junto con el radar; el aviso es "💰 BTC: las cuentas que ganan VENDEN agresivo".
`hft_flujo.csv` añade las columnas `ganadoras_compra` / `ganadoras_venta` (el archivo con el formato
anterior se guarda como `hft_flujo_hasta_<fecha>.csv`). Revisión semanal los domingos, no solo mensual.

**Margen de tolerancia (7 nov, acordado con Juan):** para **entrar** a la alerta 💰 una cuenta tiene que
ganar más de $100k en el estudio; para **salir**, perder la mitad de lo mejor que llegó a ganar (pico) o
quedar en pérdidas. Así no se cuela una mala por un día de suerte ni sale una buena por una mala racha,
y no entra y sale por ruido. El pico se mide con **cierres diarios**: `0xfc66…` llegó a +$4,7M a media
tarde del 5 nov con lo que tenía abierto y cerró el día en +$2,6M; medido dentro del día habría salido
por un vaivén. Al reiniciar la escucha se recuerdan las cuentas de la última revisión. Las 30 cuentas
se siguen guardando completas (hora a hora y cada 6 h): la alerta solo decide a quién escuchar.

### Barrido del domingo 8 nov (16:45–16:57), visto por la escucha

Datos del PC de Juan (`data/escucha_pc/2026-11-08/`; la escucha estuvo apagada del 7 nov 10:58 al
8 nov 11:05 y Binance sigue sin guardar filas desde el 5 nov 11:09).

* **Los creadores de mercado retiraron la liquidez antes de la caída.** Sus órdenes a ±1 % del precio
  pasaron de ~$9,5M por lado a **~$0 a las 16:52–16:53**, 2–3 minutos antes de la mecha de las 16:55
  (75.030 → 73.457), y siguieron en ~0 hasta las 16:57. Son ceros reales, no fallos de la API. Es
  justo lo que vigila el aviso 🏦 de retiro: el libro se vació y el precio cayó por el hueco.
* **La venta vino de fuera de la cohorte**: en el minuto 16:55 "otros" vendieron agresivo $160M
  (compraron $46M). Las 30 cuentas en estudio apenas participaron.
* **Las cuentas que ganan compraron el mínimo**: +$1,8M netos en el minuto 16:55 y +$1,5M en el
  16:56, y vendieron ~$1,8M en el rebote de 17:00–17:02 (hasta 74.715). Compra en la mecha y venta en
  el rebote: una operación de corto plazo, no un cambio de tendencia. En la hora, `0xfc66…` vendió
  −$0,43M antes y compró +$1,6M después; `0xf71a…` compró +$2,5M.
* Fue antes de reabrir el CME y los futuros del Nasdaq (17:00 hora Colombia): movimiento solo cripto.

**Los avisos del domingo llegaron al móvil, en este orden (hora Colombia):**

| Hora | Aviso | Precio | Después |
|---|---|---|---|
| 16:48 | 💰 ETH: las cuentas que ganan VENDEN (−$0,6M, −21,5σ) | 2.210 | mínimo 2.13x |
| 16:52 | 💰 BTC: las cuentas que ganan VENDEN (−$0,3M, −8σ) | 75.222 | mínimo 73.457 (−2,3 %) |
| 16:52 | 💥 ETH: Binance liquidó largos $8,2M en 1 min | 2.191 | |
| 16:53 | 🏦 BTC: los creadores retiran compras ($0,02M frente a $9,3M) | 75.108 | "camino libre abajo" |
| 16:55 | 💥 BTC: Binance liquidó largos $9,3M en 1 min | 74.870 | |
| 16:56 | 💰 BTC: las cuentas que ganan COMPRAN (+$1,2M, +15,3σ) | 73.796 | 75.500 a las 18:15 (+2,3 %) |
| 17:02 | 💰 ETH: las cuentas que ganan COMPRAN (+$1,0M) | 2.136 | |

Secuencia: las ganadoras venden → los creadores vacían el libro → liquidaciones en cascada → las
ganadoras compran el mínimo → rebote. Las dos alertas 💰 de BTC acertaron la dirección del movimiento
siguiente (un solo caso; hay que medirlo con muchos). El resumen de la escucha mostraba Binance vivo
(OI 94.254, liquidaciones $177,9M), así que los datos de Binance llegan; si `binance_minuto.csv` no
cambia, lo más probable es que el archivo esté abierto en Excel desde el 5 nov (se guardan en memoria).

### ¿Aciertan los avisos? (primera medición, 8 nov)

`python -m copytrading avisos --archivo data/hft_eventos.jsonl` mide cada aviso con el precio 15 y
60 minutos después. Con los 35 avisos del 5 al 8 nov:

| Aviso | Casos | Acierto 15 min | Acierto 60 min |
|---|---|---|---|
| 💰 empuje de las cuentas que ganan | 5 | 3/5 (60 %) | 3/4 (75 %) |
| 🤖 empuje de los cazadores (antiguo) | 6 | 3/6 (50 %) | 2/6 (33 %) |
| 🏦 retiro de un solo lado | 9 | 4/9 (44 %) | 4/8 (50 %) |
| 💥 liquidaciones de Binance (¿sigue el barrido?) | 3 | 2/3 | 2/3 |

Retiro de los dos lados a la vez (sin dirección): 7 de 12 seguidos de un movimiento mayor que 1,5 veces
lo normal en 15 minutos. Lectura provisional: el empuje de los cazadores y el retiro de un solo lado
son una moneda al aire (confirma el cambio a las cuentas que ganan); el retiro de los dos lados avisa
de **volatilidad**, no de dirección. Muy pocos casos: se repite cada domingo.

### Ficha de operación en el aviso 💰 (8 nov)

Idea de Juan: si las cuentas que ganan saben lo que va a pasar, la ventaja es de ~2 minutos (el
domingo vendieron a las 16:52 y la mecha llegó a las 16:55), así que la operación tiene que llegar
**armada** en el aviso. `trade_card` (escucha) añade al aviso 💰:

* solo **a favor de la tendencia** (EMA 50 diaria); en contra: "no abrir; si tienes una posición a
  favor de la tendencia, asegura". Viernes/sábado: "hoy no se opera";
* **stop** 0,15 % más allá del extremo de los últimos 30 minutos (fuera del pool);
* **TP1** en el siguiente pool de liquidez que pague ≥ 1,5R, **0,4 % antes de su centro**: los barridos
  se quedan cortos del núcleo (vie 6 nov 74.842 frente a 74.711; dom 8 nov 73.457 frente a ~73.2xx);
* en TP1 asegurar y dejar correr con el stop en la entrada.

Ejemplo, domingo 16:52: CORTO 75.222 · stop 75.885 · TP1 73.497 (2,6R); el mínimo fue 73.457 a las
16:55 → +2,6R. **Ojo:** el 0,4 % se eligió mirando estos mismos dos casos, así que este resultado no
prueba nada; la prueba es el mes. `copytrading avisos` simula cada ficha (TP1 antes que el stop = +R;
stop = −1R; si en la misma vela se tocan los dos, cuenta el stop) y da el total en R.

**Binance en el barrido del domingo (ya se guarda, desde el 7 nov 09:01).** Minuto 16:55: volumen BTC
$877M, venta agresiva $632M y **$70,8M de largos liquidados en un solo minuto** (mínimo registrado). El
interés abierto cayó de 96.600 a 94.339 BTC (−2,3 %) en 15 minutos. Antes, de 16:45 a 16:50, había
**subido** (96.183 → 96.600): se abrían posiciones metiéndose en la caída. Proporción largos/cortos de
**todas las cuentas**: 1,38 (4 nov, 80.500) → 2,37 (5 nov) → **3,07** (7–8 nov, ~75.900), y solo bajó a
2,80 tras el barrido. La de los **top traders** bajó de 2,05 a 1,86. El público compró toda la bajada
mientras los grandes reducían: hay combustible para más barridos abajo (73.2xx, 71.888), a favor de la
tendencia bajista. Lo que estaba en memoria del 5 al 7 nov se perdió al reiniciar.

**¿Cuánto se liquidó y cuánto ganaron los que vendieron? (dom 8 nov, 16:40–17:10).** Binance (mínimo:
publica como mucho una liquidación por segundo): largos liquidados **BTC $88,5M + ETH $177,4M = $266M**,
cortos solo $1,7M. Contratos abiertos: BTC −2.111 BTC (~$158M), ETH −113.700 ETH (~$245M). En
Hyperliquid, las 30 cuentas del estudio **cerraron cortos con +$292k de ganancia realizada** en esa hora
(y −$46k cerrando largos): `0xfc66…` +$162k (cerró cortos de BTC y ETH entre 16:51 y 17:23, en el
mínimo), `0xf71a…` +$48k, `0x3bca…` +$37k (compró 67 veces directamente a cuentas liquidadas),
`0x4b62…` +$21k. La ganancia total de todos los que vendieron no se puede saber; por cada $1M en corto
desde el inicio, BTC pagaba hasta ~$26k (−2,6 %) y ETH hasta ~$53k (−5,3 %).

**Abrir no es lo mismo que cerrar (9 nov).** Aviso 💰 de las 12:08: "las cuentas que ganan VENDEN
$22,5M" con ficha CORTO 74.780 · stop 75.180 · TP1 73.497 (3,2R). Revisadas sus operaciones: fue una
sola cuenta (`0xbf73…`) **cerrando largos**, no abriendo cortos. Salir de una posición no es apostar en
contra. Desde ahora el aviso consulta las operaciones de las cuentas que ganan y dice "🔎 abren
cortos $X" (apuestan a la baja, señal fuerte) o "🔎 sobre todo cierran largos $X (señal más débil)";
`avisos` lo guarda para medir por separado cuál acierta más.

**Revisión diaria automática (9 nov).** Para no esperar al mes: cada día a las 20:00 (hora Colombia) la
escucha mide los avisos con el precio 60 minutos después, guarda cada aviso medido una sola vez en
`data/avisos_medidos.jsonl` y manda al móvil "📊 Revisión del día": acierto de hoy y acumulado por tipo
(💰abren, 💰cierran, 🤖, 🏦 un lado, 🏦 dos lados, 💥), resultado de las fichas en R y qué cuentas
entraron o salieron de las que ganan. El domingo se decide qué umbral ajustar con esos números.

## Biblioteca de episodios: qué hacen antes de cada movimiento (9 nov 2026)

Idea de Juan (con BTC en un triángulo de 1H a 75.100): "se está gestando un movimiento; necesitamos datos
de lo que hacen en estos casos: acumulaciones antes de subir o bajar, subidas fuertes…". Teníamos sobre
todo caídas. `python -m copytrading episodios` detecta solo, en los datos por minuto de la escucha:

* **caída fuerte / subida fuerte** (≥ 1 % en < 60 min) y **rebote tras caída / recaída tras subida**
  (el movimiento contrario que llega en los 30 min siguientes: es reacción, no movimiento propio);
* **compresión → arriba / abajo / nada**: 60 min con rango < 0,4 % y hacia dónde se aleja 0,7 % en las
  2 horas siguientes.

Para cada episodio mide los **30 minutos anteriores**: empuje neto de las cuentas que ganan, del resto y
de los creadores; liquidez de los creadores a cada lado frente a la hora previa; y en Binance, cambio
del interés abierto, empuje agresivo neto y cambio de la proporción largos/cortos. El resumen por tipo
da la media y en cuántos casos fue positivo. La revisión diaria (20:00) dice cuántos episodios de cada
tipo hay guardados, y la escucha avisa **🗜 precio comprimido** en cuanto se aprieta (60 min < 0,4 %),
con lo que hacen las ganadoras y el libro en ese momento.

Primera foto (4–8 nov): 3 caídas fuertes, 3 rebotes tras caída, 1 compresión → abajo y 7 compresiones
sin ruptura. **Aún no hay ninguna subida fuerte propia ni compresión → arriba**: justo lo que falta.
En los rebotes tras caída, los creadores ya habían quitado liquidez (libro ×0,46 y ×0,11) y en Binance el
interés abierto bajaba (−1 % a −2 %): rebota cuando se limpian los apalancados.

## Ruptura de compresión a favor de la tendencia (10 nov 2026)

Crítica de Juan: "no podemos secarnos en no perseguir el precio; hay estructuras que se repiten y se veía
claro el short" (el triángulo de 1H del 9 nov rompió hacia abajo y cayó −2,7 % sin que ningún plan
entrara, porque todos esperaban un retesteo). Medido en velas de 1H de BTC, ETH y SOL (~208 días):
caja = 12 velas con el rango entre el 20 % más estrecho; entrada al cierre de la vela que rompe la
caja; stop al otro lado de la caja; 48 h de margen; sin comisiones.

| Ruptura | Casos | TP 1R | TP 1,5R | TP 2R | Regla de Juan (mitad en 1R, stop a la entrada, resto 2R) |
|---|---|---|---|---|---|
| **a favor de la tendencia** | 156 | **+0,11R** (54 %) | **+0,17R** | +0,13R | **+0,13R** |
| en contra | 123 | +0,02R (48 %) | 0,00R | −0,10R | −0,02R |

Ventaja pequeña pero positiva y, otra vez, solo a favor de la tendencia. No es "perseguir": se entra al
cierre de la ruptura con el stop en la estructura. Las comisiones (~0,1 % ida y vuelta) se comen parte
cuando la caja es estrecha. La escucha avisa al cerrar cada hora ("📉 BTC: rompe la compresión hacia
abajo a favor de la tendencia") con la ficha, y `avisos` la mide aparte como "ruptura".

### Primera semana completa de datos (revisión del 10 nov)

Archivos del PC hasta el 10 nov 14:33 (`data/escucha_pc/2026-11-10/`: Binance continuo desde el 8 nov
11:04, Nasdaq desde el 2 nov, 171 avisos). Falta `hft_flujo.csv` para la biblioteca de episodios.

**¿La bolsa o la disculpa?** (`causa`, movimientos de BTC ≥ 1,2 % en < 60 min, 5 con datos del Nasdaq):
la bolsa se movió primero en 2 y a la vez en 3; solo cripto, 0. La caída del 5 nov **sí vino de la
bolsa**: el Nasdaq ya caía −2,17 % en los 30 min anteriores y −3,0 % durante (la venta de tecnológicas
fue real, no disculpa). El barrido del domingo 8 nov fue con la bolsa cerrada (sin datos del futuro).

**Avisos** (`avisos`, precio 60 min después):

| Aviso | Casos | Acierto 15 min | Acierto 60 min |
|---|---|---|---|
| 💰 las que ganan (todas) | 21 | 57 % | 43 % |
| 💰 … abren posición | 7 | 29 % | 43 % |
| 💰 … solo cierran | 5 | 60 % | 40 % |
| 🏦 retiro de un lado | 35 | 43 % | 42 % |
| 💥 liquidaciones Binance (sigue el barrido) | 8 | 62 % | 75 % |

Retiro de los dos lados: 15 de 30 con movimiento > 1,5× lo normal. **La dirección del aviso 💰 no
acierta más que una moneda al aire**; lo de los primeros días (4 de 5) fue suerte de muestra pequeña.

**Fichas** (14, todas cerradas): 4 ganadoras, 10 al stop, **+5,95R** sin comisiones; con comisiones
(~0,09 % ida y vuelta, stops de 0,3–1 %) ≈ **+3,4R**. El resultado depende de una sola: ETH 9 nov 10:51
(+8,3R); sin ella, −2,4R. Lo que ayuda es la forma (a favor de la tendencia, stop corto, objetivo en el
pool ≥ 1,5R), no acertar la dirección. Con stops tan cortos, las comisiones pesan 0,1–0,3R por operación.

**Rendimiento**: la alerta 💰 queda en 2 cuentas: `0xecb6…` (+$5,8M en el estudio) y `0xfc66…`
(+$2,0M; su pico fue +$3,2M). `0xbf73…` salió (devolvió más de la mitad de su pico), como prevé la
regla de tolerancia.

### Biblioteca de episodios con la primera semana (10 nov): el público llega del lado equivocado

Con `hft_flujo.csv` y Binance del 4 al 10 nov (`episodios`, 30 min antes de cada episodio):

| Antes de… | Casos | Empuje agresivo del resto ("público") | Otros datos |
|---|---|---|---|
| **caída fuerte** | 6 | **compra** en 4 de 5 (media +$11M) | largos/cortos de las cuentas de Binance sube en 3 de 4 |
| **subida fuerte** | 5 | **vende** en 5 de 5 (media −$25M) | el interés abierto de Binance sube en 4 de 5: se abren cortos que luego se exprimen |
| **compresión → abajo** | 4 | compra en 3 de 4 | L/C de las cuentas sube 4 de 4; libro de compras de los creadores ×1,05 (4/4) |
| compresión → arriba | 2 | mixto | Binance agresivo vendedor 2 de 2, interés abierto sube 2 de 2 |
| rebote tras caída | 4 | vende fuerte (−$120M) | creadores quitan liquidez de los dos lados; interés abierto cae (limpieza) |

Antes de los movimientos fuertes, el empuje agresivo del público fue **en contra** del movimiento que
venía en 12 de 14 casos: compra y es absorbido antes de caer, vende y es absorbido antes de subir. Es la
idea de los pools vista en el flujo: el público es el combustible. (No es ir contra una ballena; es leer
dónde queda atrapado el apalancamiento.) Pocos casos: se sigue midiendo. El aviso 🗜 de compresión
muestra desde ahora el empuje del público y el cambio del interés abierto de Binance en 30 minutos, con la
pista "ojo ruptura ABAJO/ARRIBA" cuando el público empuja ≥ $2M hacia un lado.

La caída de Juan del 10 nov encaja: a las 11:19 el resto compraba +$13M, Binance agresivo +$116M, el
interés abierto subía +0,62 % y las cuentas se ponían más largas (+0,10)… y cayó −1,1 % más.

**Decisión (10 nov):** el aviso 💰 ya no trae ficha de operación (su dirección acertó 43 % a 60 min en 21
casos). Sigue como información de qué hacen las cuentas que ganan. Las fichas quedan en las rupturas de
compresión a favor de la tendencia (📉/📈), que sí tienen ventaja medida.

### Tipos de ruptura, medidos por separado (10 nov)

Idea de Juan: "hay varias rupturas: de canal, de acumulación…". `copytrading/method/rupturas.py` detecta
cinco tipos solo con velas cerradas y mide cada ruptura en R **ya descontada la comisión** (0,09 % ida y
vuelta). BTC + ETH + SOL, 5.000 velas por moneda (1H ≈ 208 días; 4H ≈ 2,3 años), 48 velas (1H) o 30 (4H)
de margen. R por operación con objetivo a 1R (y la regla de Juan: mitad en 1R, stop a la entrada, resto 2R):

| Ruptura | 1H a favor | 1H en contra | 4H a favor | 4H en contra |
|---|---|---|---|---|
| compresión (12 velas) | **+0,03 / Juan +0,08** (116) | −0,04 / −0,11 (99) | −0,15 / −0,16 (152) | +0,06 / +0,01 (164) |
| acumulación (36 velas, 2+2 toques) | +0,03 / −0,04 (27) | −0,05 / −0,18 (30) | +0,15 / +0,11 (12) | +0,19 / +0,09 (19) |
| canal de regresión (48 velas) | −0,06 / −0,12 (113) | +0,10 / +0,02 (115) | 0,00 / −0,01 (113) | −0,09 / −0,12 (233) |
| triángulo (pivotes) | **−0,33 / −0,32** (108) | +0,02 / −0,03 (113) | −0,02 / −0,01 (125) | −0,19 / −0,15 (110) |
| línea de tendencia | −0,23 / −0,23 (215) | −0,11 / −0,13 (251) | **+0,06 / +0,06** (281) | −0,12 / −0,14 (274) |

Lectura honesta: **la ruptura mecánica, sola, casi no tiene ventaja** después de comisiones. Lo único
positivo con muestra grande es la compresión de 1H a favor de la tendencia (+0,08R con la regla de Juan,
+0,14R con objetivo 1,5R) y la línea de tendencia de 4H a favor (+0,06R). **Los triángulos de 1H que rompen
a favor de la tendencia pierden −0,33R**: muchos son falsas rupturas (encaja con la idea de Juan de la
trampa). La acumulación tiene pocos casos. Siguiente paso: combinar la ruptura con el filtro del flujo
(el público empujando en contra) y con los pools, que es donde la escucha ve ventaja; y probar a operar la
falsa ruptura del triángulo en vez de la ruptura.

## Confirmación: juntar lo que mide el radar (10 nov 2026)

Idea de Juan: "integrar los datos del radar: acumulación, lo que hace la mayoría, ballenas vendiendo y en
corto; esos datos nos confirman posibles movimientos". `confirmation()` (escucha) hace votar cada pieza
−1 (bajista), +1 (alcista) o 0:

1. **Tendencia** (EMA 50 diaria).
2. **La mayoría**: si el público empuja ≥ $2M en 30 min, vota **en contra** de su empuje (compra →
   bajista), porque antes de los movimientos fuertes empujó en contra en 12 de 14 casos.
3. **Las ballenas que ganan**: su posición neta en la moneda (corto → bajista, ≥ $1M), y si
   aumentan, mantienen o reducen en las últimas 6 h (se consulta cada 15 min).
4. **Binance**: interés abierto subiendo > 0,3 % en 60 min con las cuentas más largas (los largos se
   amontonan → bajista) o más cortas (→ alcista).
5. **Imán de liquidez**: pools de liquidación a ±3 %; si un lado pesa 1,5 veces el otro, vota hacia él.

Resultado: "🎯 Confirmación BAJISTA 4/5: …" con el detalle. Va en el aviso 🗜 de compresión y en el de
ruptura, que además dice "✅ los datos confirman la ruptura" o "⚠ no la confirman: más riesgo de falsa
ruptura". `avisos` mide aparte las rupturas confirmadas y sin confirmar, para saber con números si
confirmar mejora el resultado (los triángulos de 1H a favor perdieron −0,33R sin este filtro).

Foto del 10 nov 15:18 (BTC 73.569): tendencia bajista; las que ganan, netas en corto en BTC (~−$7,8M:
`0xfc66…` −153 BTC, `0xecb6…` +47 BTC) y las dos en corto en ETH (`0xecb6…` −16.667 ETH, ~$34M); imán
abajo (largos 72.476 y 71.936 frente a cortos 74.124). Confirmación bajista 3 de 3 sin contar el flujo
del público ni Binance, que solo ve la escucha.

**Sexto voto: la mayoría sobreapalancada (10 nov).** Juan: "la mayoría sobreapalancada en compras ya
nos dice hacia dónde va el precio". Si en Binance hay ≥ 2 largos por corto entre todas las cuentas y el
funding es positivo, vota bajista (≤ 0,8 y funding negativo, alcista). Datos del 8 al 10 nov: las
cuentas pasaron de 2,8 a **3,08 largos por corto**, el interés abierto de **95.162 a 100.653 BTC
(+5,8 %)** mientras el precio bajaba de 74.750 a 72.950, y el funding siguió positivo. Se abrieron
posiciones (sobre todo largas) en plena bajada: más combustible abajo. Ojo: dice **hacia dónde** está el
combustible, no **cuándo** se quema; la mayoría lleva días cargada de largos mientras el precio baja
por escalones.

## Planes vigilados en tiempo real: que todo coordine (10 nov 2026)

Juan: "la idea de la operación ya está; lo que falta es que cuando el precio llegue a esas zonas todo
coordine". La escucha lee `data/vigilar.json` de GitHub cada 15 min (los planes se añaden sin reiniciar)
y, para cada plan, avisa: 👀 el precio entra en la zona; 🧹 barre el pool; ✅/⚠ se activa al cerrar la
hora al otro lado del gatillo (con la ficha); ❌ se anula si supera el stop. Cada aviso trae la
confirmación del radar y el veredicto **"✅ TODO COORDINA"** solo si la confirmación va a favor con al
menos 3 votos netos **y** la mayoría está del lado contrario (el público empujando en contra o
sobreapalancado), que es el combustible; si no, "⚠ NO todo coordina (falta: …)".

Primer plan vigilado: **K3** (corto BTC): zona 73.950–74.300, barrido 74.124, gatillo cierre 1H < 73.900,
stop 74.900, TP1 72.230, hasta el 12 nov 15:40. También K2 (zona 76.000–76.600).

## Correcciones tras el K3 (11 nov 2026)

El K3 barrió 74.124 (máximo 74.150) a las 3 am y la vela de 1H cerró en 73.700: entramos 450 puntos
más abajo, en el **soporte** del canal alcista de 1H, mientras el pool grande seguía arriba (74.868–75.055).
El precio subió a 74.750. Juan: "fue una muy mala entrada porque solo nos casamos con la liquidez".
Reglas nuevas (diario y escucha):

1. **Entrar cerca del nivel**: si el cierre de activación queda **más de 0,15 % más allá del gatillo**, no
   se entra a mercado: **orden límite en el gatillo**; si el precio llega al TP1 sin volver, no hay entrada
   (no se persigue). (Se mide desde el gatillo y no desde el extremo del barrido porque con barrido 74.124 y
   gatillo 73.900 cualquier cierre ya estaría a ≥ 0,3 % del barrido.)
2. **Liquidez + estructura**: cada aviso de plan dice dónde está el precio en el canal de regresión de 1H
   (48 velas, ±2 desviaciones): parte alta, mitad o baja. Un corto en la parte baja (< 40 %) o un largo en la
   alta (> 60 %) no da "TODO COORDINA" ("falta: ubicación").
3. **Confirmación en 15m** cuando el barrido es rápido: los planes de `vigilar.json` aceptan
   `"intervalo": "15m"` (y el diario `--intervalo 15m`), para no regalar recorrido esperando el cierre de 1H.

## ¿Cómo entrar en la trampa? (12 nov 2026)

Juan: "tenemos que mejorar la entrada, con los datos y con la estructura". `estudios/entradas_trampa.py`:
BTC + ETH + SOL, 5.000 velas de 1H (~208 días). Trampa = la vela barre el máximo (o mínimo) de las 24
velas anteriores y cierra de vuelta dentro. Stop 0,1 % más allá del extremo de la mecha; gestión de Juan
(mitad en 1R, stop a la entrada, resto a 2R); 48 velas; comisión 0,09 % descontada.

| Entrada | A favor de la tendencia | En contra |
|---|---|---|
| A) al cierre de la vela trampa | 267 entradas, **−0,14R/op** (−38R) | 305, −0,14R/op |
| B) **orden límite en el nivel barrido** (espera hasta 6 velas) | 115 (43 % se llenan), **+0,08R/op** | 128 (42 %), **+0,11R/op** |
| C) **orden límite a media mecha** | 76 (28 %), **+0,13R/op** | 79 (26 %), +0,09R/op |
| D) esperar que rompa el mínimo de la vela trampa | 166 (62 %), −0,12R/op | 184, −0,06R/op |

Conclusión: **entrar al cierre (lo que hicimos en el K3) pierde; esperar con una orden límite a que el
precio vuelva al nivel barrido (o a media mecha) gana**, con stop más corto (0,24–0,42 % frente a 0,73 %).
Esperar "más confirmación" de estructura (D) entra tarde con stop ancho y pierde. La contrapartida: la
orden límite solo se llena en ~4 de cada 10 trampas (las demás se van sin nosotros, sin pérdida).
La ubicación en el canal no se pudo medir así: casi todos los barridos de máximos de 24 h ya están en la
parte alta del canal (295 de 310). El flujo (mayoría, ballenas) no tiene historia suficiente: se mide en vivo.

## La "M" (doble techo) y la "W" (doble suelo) (12 nov 2026)

Juan marcó el techo del 11 nov (74.750 a las 12:22 y 74.778 a las 16:30) y dijo que esa "M" se repite
antes de los movimientos fuertes. Qué pasó ahí (operaciones públicas de las 30 cuentas, Hyperliquid):

* 11:00: `0xbf73…` **cerró cortos agresivo por $37M**: esa recompra empujó la subida a 74.300.
* 1.er techo (12:15, volumen 1.218 BTC en 15 min): la cohorte casi no empujó; `0x7b7f…` **abrió cortos
  con órdenes en el libro** (pasivo, ~$1M): vendían la subida sin perseguirla.
* 2.º techo (16:30, volumen **458**, menos de la mitad): nadie de la cohorte compró. Subida sin fuerza.
* Cuello en 74.157 (mínimo entre techos, 14:15). Lo rompió a las 17:30 (895 BTC); 18:00 bajó a 73.432 y
  `0xbf73…`/`0x4b62…` recompraron cortos con ganancia ($15,9M); al día siguiente, 72.187.

Medición (`estudios/doble_techo.py`, BTC+ETH+SOL, 1H, ~208 días): dos techos (o suelos) de pivote a ±0,2 %,
con al menos 5 velas entre ellos y un valle ≥ 0,4 %; entrada cuando una vela cierra al otro lado del
cuello; stop 0,1 % más allá del techo más alto; gestión de Juan; comisión descontada.

| M/W | Casos | Sigue ≥ 1,5 % en 24 h | Entrada al cierre | Límite en el cuello |
|---|---|---|---|---|
| **a favor de la tendencia** | 57 | 56 % | **+0,14R/op** | +0,10R/op (40 se llenan) |
| … **2.º techo con MENOS volumen** (como el 11 nov) | 38 | **61 %** | **+0,29R/op** | **+0,24R/op** |
| … 2.º techo con más volumen | 19 | 47 % | −0,14R/op | −0,13R/op |
| en contra de la tendencia | 49 | 31 % | −0,13R/op | −0,14R/op |

La M a favor de la tendencia con el segundo techo **más flojo** es lo mejor que hemos medido hasta ahora
(+0,29R por operación), aunque con solo 38 casos. En contra de la tendencia, no sirve.

## Revisión con los datos del PC hasta el 12 nov 10:55

`data/escucha_pc/2026-11-12/` (flujo, Binance, Nasdaq, cuentas por hora, rendimiento y 300 avisos; sin
huecos desde el 10 nov salvo 6 minutos).

**El techo en M (11 nov), hora a hora:** 11:00 el "resto" compró agresivo +$64M (incluye a `0xbf73…`
recomprando cortos por $37M) y Binance +$47M → 1.er techo a las 12:19 con **$7,1M de cortos liquidados en
Binance** y aviso 👀 de la zona 74.868 con **"TODO COORDINA"** (5 votos: tendencia, público, ballenas y
mayoría bajistas; imán arriba). Entre techos, la proporción largos/cortos de las cuentas bajó de 2,79 a
2,55 y el interés abierto cayó (−2.000 BTC): cierres, no compras nuevas. 2.º techo (16:30): el resto vendió
−$42M y **los creadores multiplicaron su liquidez a ±1 % (×4–5, de ~$2M a $8–13M por lado)**: absorbían.
Los dos avisos de zona del 2.º techo dieron "NO coordina". Ruptura del cuello 17:16–18:00.

**La caída hasta 71.400 (12 nov 06:00–10:00):** Binance agresivo −$103M, −$170M y −$171M por hora;
**largos liquidados en Binance ~$52M** (≥ mínimo); el interés abierto **subió** +3.000 BTC y las cuentas
pasaron a 3,07 largos por corto: se abrían posiciones metiéndose en la caída. El Nasdaq no tuvo que ver:
los tres movimientos fuertes medidos fueron "solo cripto".

**Votos de la confirmación** (22 avisos con votos, dirección 60 min después): tendencia 16/22, mayoría
sobreapalancada 15/21, público (en contra de su empuje) 10/15, ballenas 9/18, imán 2/6; **la suma acertó 15
de 20**. Las ballenas son el voto flojo: `0xecb6…` es creadora de mercado y cambia de lado a menudo.

**Episodios (actualizado):** antes de las **subidas fuertes el público vendía en 6 de 6**; antes de las
caídas ya no hay patrón (compraba en 4 de 8): en esta caída el público vendía y acertó. Antes de las
compresiones que rompieron abajo, los creadores tenían el libro de compras ×2 (6 de 6).

**K3 con la regla nueva:** la confirmación cerró en 73.700, 0,27 % más allá del gatillo → orden límite en
73.900, que se habría llenado a las 5 am (máximo 74.170) → TP1 72.230 = **+1,67R** en vez de +1,23R. Con la
entrada B del estudio (límite en el nivel barrido 74.124 y stop pegado a la mecha, 74.224) habría salido en
stop a las 10:30 (74.478): el stop debe ir fuera del pool, no pegado a la mecha.

**Fallos corregidos en la escucha:** (1) los planes y posiciones solo miraban el último precio de cada
minuto: el TP1 se tocó con una mecha a las 8:10 y el aviso llegó a las 9:11; ahora usan el máximo y mínimo
del minuto. (2) Desde el 12 nov 05:50 la liquidez de los creadores salía en 0 porque el radar no confirmó
ningún creador; ahora, si no hay confirmados, se usan las 6 cuentas que más liquidez pusieron la hora anterior.

## Semáforo y cuenta de papel (13 nov 2026)

Juan: "llevamos una semana con el radar; hay que ver que los datos sirvan para decidir". `copytrading/
semaforo.py` junta en una sola forma de decidir lo que ha mostrado ventaja (M/W con 2.º pico flojo a favor
de la tendencia; trampa de 24 h con orden límite en el nivel; ruptura de compresión a favor), con el filtro
de confirmación (≥ 3 votos netos, tendencia a favor, mayoría no en contra) y la gestión de Juan. La escucha
lo evalúa al cerrar cada hora y lleva una **cuenta de papel** (`data/papel.jsonl`) con cada señal y su R,
también las que no pasan el filtro (para medir si el filtro ayuda). Al móvil solo llegan las "🚦 SEÑAL"
que pasan el filtro y sus novedades (llenada, TP1, stop, TP2). Se silenciaron al móvil los avisos que no
acertaron (💰, 🏦, 🤖) y los que ya cubre el semáforo (🗜, ruptura); siguen guardados. `copytrading papel`
muestra el marcador por setup; la revisión diaria de las 20:00 lo incluye.

Repaso de las últimas dos semanas con velas de 1H de Hyperliquid (sin el filtro de confirmación, que no
tiene historia): BTC — M/W corto sáb 7 nov +1,39R; trampa corto dom 8 09:00 +1,20R; compresión corto dom 8
12:00 +1,36R; trampas en largo del 12 nov (contra la tendencia) −1,29R y −1,58R; 3 órdenes límite sin
llenar. ETH — compresión corto sáb 7 +1,42R; trampas: +0,53R en 3. Con solo la tendencia como filtro: 4
cortos, los 4 ganadores (+5,4R). **Ojo:** las cuatro fueron el sábado o el domingo antes de las 13:00, que
la regla de Juan no opera; con esa regla, el semáforo no habría dado ninguna entrada en estas dos semanas.
La M del 11 nov no la detectó: los dos techos (12:00 y 16:00) estaban a 4 velas y la regla pide ≥ 5.

## Dónde entrar después de la liquidación (13 nov 2026)

Juan: "cuando el precio cae, se frena cuando liquida, empieza a acumular o hacer rango; ahí revisamos
dónde entrar según la estructura". `estudios/pausa_liquidacion.py` (1H, BTC+ETH+SOL, ~208 días; a favor
de la tendencia; espejo para las subidas): impulso ≥ 2 % hasta un mínimo de 48 velas en ≤ 6 velas, luego
≥ 6 velas de pausa sin mínimo nuevo y rebote < 60 % de la caída. Gestión de Juan y comisión.

| Entrada tras la pausa | Caída → corto (45 casos) | Subida → largo (39 casos) |
|---|---|---|
| E1 límite en el techo del rango | +0,05R (5 entradas) | +0,25R (10) |
| E4 trampa en el techo del rango | **−0,36R** (25) | **−0,49R** (18) |
| E2 al cierre que rompe el rango a favor | **−0,43R** (20) | +0,32R (18) |
| E3 límite en el retesteo del rango roto | −0,41R (11) | +0,23R (14) |
| **E5 límite en el 50 % del rebote** (stop sobre el 70 %) | **+0,15R** (24, se llena el 53 %) | **+0,46R** (25, 64 %) |
| E6 contra la tendencia en el borde del rango | +0,04R (30) | +0,34R (23) |

Lectura: después de una caída con liquidación, **vender dentro del rango o en su ruptura pierde**: el
precio, ya limpio de largos, suele rebotar primero. Lo que funciona es **esperar el rebote y vender en el
50 % de la caída** (en las subidas, comprar el retroceso al 50 %), que además suele coincidir con el
siguiente pool de cortos. El K3 entró en 73.700, cerca del 50 % de la caída del 10 nov (74.850 → 72.668).

Primer plan con esta regla, **K5**: caída 73.850 → 71.227 (12 nov); límite de venta en el 50 % = **72.538**,
stop 73.250 (sobre el 70 % = 73.063 y el pool de cortos 73.021), TP1 71.826 (1R), resto hacia 71.114 y el
pool de largos 70.689. La escucha vigila las órdenes límite de `vigilar.json` (✅ llenada, 🔒, 🎯, stop).

## ¿Qué ventaja da cada dato del radar? (13 nov 2026)

Juan: "no es lo que yo diga; es tomar los datos que tenemos y medir qué ventaja nos dan".
`python -I estudios/ventaja_datos.py <carpeta> BTC|ETH`: muestra cada 15 min (8–12 nov, 371 muestras), cada
dato partido en tercios; "ventaja" = subida media posterior cuando el dato está ALTO menos cuando está BAJO.
Resultado a 4 horas (pb = 0,01 %; t aproximado, inflado porque las ventanas de 4 h se solapan):

| Dato | BTC | ETH | Lectura |
|---|---|---|---|
| **Empuje neto del público (60 min)** alto | **−35 pb** (t −3,6) | **−66 pb** (t −4,0) | cuando el público compra fuerte, después baja |
| **Liquidaciones de largos (60 min)** altas | **+26 pb** (t 2,7) | **+55 pb** (t 3,2) | tras liquidar, frena/rebota (no vender ahí) |
| **Interés abierto subiendo (60 min)** | **−21 pb** (t −2,4) | **−41 pb** (t −2,7) | se abren posiciones → combustible para bajar |
| Largos/cortos de los top traders alto | −51 pb (t −5,2) | −143 pb (t −8,6) | fuerte, pero creció toda la semana mientras el precio bajaba: puede ser solo la tendencia |
| Precio subiendo la última hora | −31 pb (t −3,3) | −31 pb (t −1,9) | los rebotes cortos se devolvieron |
| Empuje de las cuentas que ganan | +24 pb (t 2,3) | −34 pb (t −2,6) | contradictorio: sin ventaja clara |
| Libro de los creadores, funding, L/C de cuentas | — | — | sin ventaja consistente en las dos |

Coinciden en BTC y ETH: **el público empujando (en contra), las liquidaciones como freno y el interés
abierto subiendo como combustible**. Es una sola semana y en tendencia bajista: hay que repetirlo cada
semana y en otros regímenes antes de darle peso fijo. Siguiente paso: pesar los votos de la confirmación
con esta ventaja medida (y actualizarla sola cada semana) en vez de que todos voten igual.

**Pesos medidos de los votos (13 nov).** `copytrading/pesos.py` reproduce cada voto sobre los datos de la
escucha (cada 15 min) y mira si acertó la dirección 4 h después; peso = (acierto − 50 %) / 25 %, entre 0 y 2
(≤ 50 % = no vota), con al menos 30 casos (si no, peso 1). La escucha los mide al arrancar y cada noche
(`data/pesos.json`), y la confirmación suma votos × peso ("puntaje"); "TODO COORDINA" y el filtro del
semáforo piden puntaje ≥ 2. Votos nuevos medidos: **interés abierto subiendo** (bajista) y
**liquidaciones de largos** (freno, alcista); se quitó el voto "binance" (interés abierto + L/C). Primera
medición (8–12 nov): interés abierto 79 % (126 casos, peso 1,14), mayoría 69 % (604, 0,75), liquidaciones
64 % (56, 0,57), público 56 % (500, 0,22); tendencia 72 %, ballenas 68 % e imán 25 % con menos de 30 casos
(peso neutro hasta tener más). `copytrading pesos --datos <carpeta>` lo muestra.

**Pesos por régimen (13 nov).** Juan: "en tendencia bajista ya la tenemos medio clara; vendrá tendencia
alcista o rango y también vamos a tener datos para trabajarlo". Cada muestra se etiqueta por el cambio del
precio en las 72 h previas (≤ −2 % bajista, ≥ +2 % alcista, en medio rango) y los pesos se miden por
separado en cada régimen; la confirmación usa los del régimen actual y, para los votos con menos de 30
casos en ese régimen, los de todos los datos. Con la primera semana: en **bajista** la mayoría sobreapalancada
acertó 84 % (89 casos, peso 1,37) y el público 47 % (no vota); en **rango** la mayoría 99 % (71) y el
público 31 % (no vota); **alcista**: todavía sin datos. `copytrading pesos` lo muestra por régimen.

**Horario de operación ajustado (13 nov).** Juan: "el viernes después del mediodía empieza a ser más
lento". BTC 1H, ~208 días, rango medio por vela (y volumen medio por hora) en hora de Colombia:

| Día | 0-6 h | 6-12 h | 12-18 h | 18-24 h |
|---|---|---|---|---|
| Lun–Jue | 0,49–0,54 % | **0,73–0,87 %** | 0,50–0,61 % | 0,51–0,61 % |
| **Viernes** | 0,56 % | **0,88 %** ($201M) | 0,53 % | **0,33 %** ($45M) |
| Sábado | 0,29 % | 0,30 % | 0,30 % | 0,28 % |
| Domingo | 0,31 % | 0,37 % | 0,50 % | **0,67 %** |

La mañana del viernes es tan activa como la del jueves; el viernes por la noche y el sábado, la mitad.
Regla nueva (`trading_allowed`): **viernes se opera hasta las 12:00**; viernes por la tarde y sábado, no;
domingo desde las 13:00. Aplica a las fichas, al semáforo y a los avisos.

## ¿Anticipan las cuentas que seguimos cuando empujan rápido? (13 nov 2026)

Datos por cuenta y hora de la escucha (4–12 nov): horas en que una cuenta empujó fuerte (compras menos
ventas agresivas) y dónde estaba el precio de BTC 1 h y 4 h después.

| Cuenta | Horas con empuje fuerte | Acierta a 1 h | Acierta a 4 h | Movimiento medio a favor (4 h) |
|---|---|---|---|---|
| **`0xfc66…` ≥ $1M** | 16 | 7/14 | **10/12** | **+0,43 %** |
| `0xfc66…` ≥ $0,5M | 25 | 10/23 | 14/21 | +0,25 % |
| `0x4b62…` ≥ $2M | 23 | 9/20 | 6/17 | −0,13 % |
| `0xbf73…` ≥ $2M | 18 | 9/17 | 7/17 | +0,03 % |
| `0xf5d8…`, `0x3bca…`, `0xf71a…`, `0xecb6…` | 8–11 | ~50 % | ~50–78 % | ±0,1 % |

Solo `0xfc66…` anticipa, y solo cuando empuja fuerte (≥ $1M en la hora) y **a 4 horas, no a 1**: casi
siempre pone órdenes en el libro, y cuando de pronto compra o vende a mercado tiene prisa. Por eso el aviso
💰 (todas las ganadoras juntas, 5 min, mirado a 1 h) no servía. Pocos casos (12): se mide en vivo.

Cambios: la escucha elige sola la **cuenta líder** (la que gana con más eficiencia por cada $10.000 movidos
y mueve ≥ $1.000M en 30 días; hoy `0xfc66…`), sigue su empuje agresivo minuto a minuto y avisa **🐋 "la
cuenta líder COMPRA/VENDE agresivo $X M en 1 h"** cuando pasa de $1M; es además un voto ("líder") de la
confirmación, con peso medido por `pesos.py`. `avisos` lo mide ahora también a 4 h.

## La noticia es la chispa; la liquidez, el combustible (13 nov 2026)

Juan: "siempre que hay una noticia cae a un pool sobreapalancado y se liquidan millones; hay que usar las
noticias a favor de la liquidez". ¿A qué hora barre el precio? Lunes a viernes, BTC+ETH 1H ~208 días, % de
horas cuya vela supera el máximo o el mínimo de las 24 h anteriores (hora Colombia):

* **08:00 35,6 % · 09:00 33,2 % · 10:00 33,9 %** (y 29–37 barridos grandes > 1,5 % en cada una);
* 07:00 22,5 %; 03:00 19,1 % (apertura de Europa); 11:00–12:00 ~20 %;
* resto del día 8–15 %, y de 15:00 a 19:00 solo 8–9 %.

La ventana de 8 a 11 (datos de EE. UU. a las 8:30, apertura de Nueva York a las 9:30) concentra los
barridos. La escucha manda de lunes a viernes a las 7:45 **"☕ Mapa de la mañana"**: pools de largos y
cortos más cercanos de BTC y ETH con su tamaño y distancia, qué lado está más cargado y la confirmación
del radar, con el plan: no entrar antes; si barre un pool y vuelve dentro, orden límite en el nivel barrido
a favor de la tendencia (la entrada que el estudio de la trampa midió con ventaja).

**Calendario de noticias (13 nov).** `data/calendario.json` (la escucha lo lee de GitHub cada 15 min y pasa
la hora de Nueva York a la de Colombia con el horario de verano de EE. UU.): próximos eventos grandes —
empleo de noviembre vie 4 dic 8:30; Fed (FOMC) mié 9 dic 14:00 y conferencia 14:30; inflación (IPC) de
noviembre jue 10 dic 8:30; empleo de diciembre vie 8 ene 2027 8:30 — y cada jueves 8:30 las solicitudes de
desempleo. Fuentes: calendarios de la BLS y de la Fed (confirmar en las páginas oficiales). El mapa de la
mañana dice qué noticias hay ese día, y 30 minutos antes de cada noticia grande llega "📅 En 30 min: …" con
el mapa de pools: no entrar antes; esperar el barrido y entrar con orden límite en el nivel barrido.

## Revisión semanal (14 nov 2026) — datos del PC del 4 al 14 nov

Archivos: `data/escucha_pc/2026-11-14/` (cuentas por hora, flujo por minuto, Binance, Nasdaq, 444 avisos).

* **Cuenta líder (El Paciente, 0xfc66)**: horas con empuje ≥ $1M → precio a favor a 4 h en 12 de 15
  (+0,32 % de media); a 1 h y 12 h, moneda al aire. Avisos 🐋 de la semana: 4 de 4 (compró 00:58 y 01:28
  del vie 13 a 68,2k → subió a 70,2k; vendió 08:39 y 09:09 a 70,0k/69,3k → cayó a 66,4k).
* **Resto de la cohorte**: nadie acierta la dirección a 4 h (cazador grande 22/42; las 30 juntas 31/72).
  Se sigue solo al líder.
* **Pesos por régimen (acierto a 4 h)**: mayoría sobreapalancada 71 % en bajista (407 casos) y 91 % en
  rango (124); interés abierto 69 % en total; liquidaciones 59 % en bajista; el empuje del público no vota
  (49–54 %). Tendencia 79 % y ballenas 64 % en bajista, aún con menos de 30 casos.
* **Liquidaciones de largos en Binance (≥ $5M BTC en 1 min) en tendencia bajista**: no son el piso por sí
  solas: en 5 de 8 el precio siguió bajando más de 0,5 % y a 4 h quedó −0,48 % de media. El rebote real
  (+1,3 %) llegó cuando hubo dos barridos seguidos y la cuenta líder compró (vie 13 00:57). Un solo caso:
  a vigilar.
* **Nasdaq**: 11 movimientos fuertes de BTC; con datos de la bolsa, 4 a la vez, 2 solo cripto y 1 en que la
  bolsa se movió primero.
* **Horas**: el mayor movimiento por hora es 9–10 am COT (~1 %/h), luego 8 am (dato 8:30) y 4 pm / 10 pm.
  El viernes 13 la noche también se movió fuerte (68,25k → 66,7k entre 9 y 10 pm). Regla del viernes sin
  cambios hasta tener más viernes.
* **Mapa de liquidez**: los niveles 100× y los bloques del radar se barrieron uno tras otro (68.261 y 67.751
  a las 00:45 del vie 13; 69.812 a las 8:30; bloque 66.578 a las 11 pm → mínimo 66.434).
* **Cuenta de papel del semáforo (12–14 nov)**: 6 señales, todas "trampa" en largo contra la tendencia; ninguna
  pasó el filtro. Sin filtro habrían dado −4,28R (1 ganadora de 5). El filtro funcionó, pero el semáforo no
  dio ninguna señal en corto en una caída del 12 %: los rebotes no llegaron al máximo de 24 h. Candidato a
  medir: barrido de un nivel 100× de cortos + venta agresiva del líder (vie 13: 69.812 barrido 8:30, 🐋 vende
  8:39 a 69.987 → 66.434).
* **Rendimiento del estudio (al 14 nov)**: ganan solo 4 de 30 cuentas: El Cambista +8,5M (creador de mercado),
  El Paciente +3,6M, 0xdf9e +0,3M y 0x7b7f +0,15M. Las otras 26 pierden.
* **Nuevo registro "barrido + líder" (14 nov, pedido por Juan)**: el precio barre un pool 100x (niveles vistos
  en el mapa durante las últimas 6 h, porque el mapa cambia sus 2 niveles de una hora a otra), vuelve dentro
  en menos de 2 h y la cuenta líder empuja ≥ $1M en 60 min hacia el otro lado → entrada a mercado, stop 0,1 %
  más allá de la mecha, gestión del semáforo (mitad a 1R y stop a la entrada, resto a 2R). Solo cuenta de
  papel (`filtro=false`), no suena. Repaso con las horas del líder (4–14 nov, aproximado por hora): 3 casos,
  +0,71R — vie 13 corto 69.548 → TP2 (+1,38R); mar 10 largo +0,40R; jue 5 largo contra la tendencia −1,07R.
  Muy pocos casos: se mide unas semanas antes de decidir.
* **Revisión de cuentas con todo el historial (14 nov, pedido por Juan)**: "si ya tenemos un historial son más
  datos para decidir". El veredicto ahora mira también lo ganado desde que existe la cuenta: con más de $1M y
  ≥ $0,5 por cada $10.000 movidos, una mala racha no la saca ("se queda (mala racha)": El Cambista +$228M,
  0xbf73 +$21,6M, 0x3bca +$7,8M, 0x7717 +$22,8M, 0xa4de +$20M); con más de $1M perdido en su historial, una buena
  racha no la mete en la alerta ("en observación": 0x7b7f −$24,9M, 0xdf9e −$2,6M). 0xf5d8 (+$0,3M en $81.200M,
  probablemente arbitraje con otro exchange) y 0x3999 (−$264M) salen. Resultado al 14 nov: se quedan 12,
  en observación 2, salen 16. La líder debe ganar también en su historial (El Paciente +$46,9M).

## ¿Se acaba la tendencia bajista? (14 nov 2026, `estudios/tendencia_diaria.py`)

Lectura de Juan: "la tendencia bajista está a pocos días de acabar; luego rango de acumulación y después alcista".

* Contexto: máximo histórico 126.297 (6 oct 2025); hoy 65.951 (−48 %). Todo 2026 es un gran rango 57,8k–98k
  con mínimos 60.000 (feb), 58.062 (jun) y 57.768 (jul); los rebotes fallaron en 82,8k, 81,5k y 87,5k.
  Debajo de la EMA200 diaria desde el 5 nov (10 días, −13 %); RSI diario 21; 5 semanas rojas cerradas + la actual −12 %.
* RSI diario ≤ 22 (5 casos desde 2022): en 4 el piso llegó en 0–2 días (bajó 5–7 % más como mucho) y a 90 días
  siempre arriba (+4 % a +42 %). La excepción, jun 2026, empezó en el mismo precio (66.732): bajó 13 % más
  durante 29 días hasta 58k antes de subir +18 %.
* ≥ 5 semanas rojas: feb 2026 (6 semanas) terminó en el piso de 60k (+17 % a 12 semanas); 2022 (9 semanas) siguió −29 %.
* En contra de un piso inmediato: la mayoría sigue en largo (Binance 3,1 L/S, funding +), El Paciente subió su corto
  de BTC de 81 a 138 BTC (entrada media 69.573) con un largo en ETH; el interés abierto baja pero sin capitulación.
* Conclusión: la sobreventa favorece el piso en días o pocas semanas, y debajo está el pool grande de 57,8k–60k
  (triple suelo + EMA mensual ~60,2k). Escenario base: barrido de ese suelo o rebote desde aquí → rango
  60k–76k (EMA200) de acumulación; alcista solo al recuperar la EMA200 diaria. Señales de piso a vigilar:
  funding negativo, L/S < 2, El Paciente cierra su corto o compra (🐋), varios días sin mínimos nuevos.

## Repaso de la semana 8–14 nov con las señales actuales (`estudios/semana_replay.py`)

Semáforo vela a vela (1H, BTC y ETH) con la tendencia y la mayoría de cada hora; gestión mitad a 1R + stop a la
entrada, resto a 2R; si una vela toca stop y objetivo, cuenta el stop.
* Con el filtro completo (tendencia + mayoría + horario): 1 señal (corto trampa BTC mié 11 17:00 a 74.750) que no
  se llenó → 0R. El horario bloqueó 3 cortos a favor de la tendencia del domingo 8 por la mañana (9:00 y 12:00):
  +1,20R, +1,36R y +1,39R (los dos de BTC eran el mismo movimiento).
* Contra la tendencia (largos en trampas): 11 cerradas, 5 ganadoras, −3,10R → el filtro de tendencia evitó pérdidas.
* Barrido + líder (aprox. por hora): corto vie 13 69.548 → +1,38R.

## ¿Qué días hay liquidaciones? (17 nov 2026, BTC 1H Hyperliquid, 23 abr – 17 nov, hora Colombia)

Lectura de Juan: "rango hasta el jueves; las liquidaciones vienen jueves o viernes, o al inicio de semana".

| día | rango diario medio | días con rango > 5 % | horas con rango > 1,5 % | vela 8–9 am |
|---|---|---|---|---|
| lunes | 3,12 % | 3 de 30 | 21 | 0,93 % |
| martes | **2,90 %** | **1 de 29** | 20 | 0,84 % |
| miércoles | 3,59 % | 5 de 29 | 36 | 0,95 % |
| jueves | **3,75 %** | **6 de 30** | 35 | 1,04 % |
| viernes | 3,22 % | 5 de 30 | **38** | **1,21 %** |
| sábado | 1,83 % | 1 de 30 | 14 | 0,29 % |
| domingo | 2,45 % | 1 de 30 | 18 | 0,36 % |

El martes es el día más tranquilo entre semana; miércoles, jueves y viernes concentran los días y horas de
movimiento fuerte (barridos y liquidaciones). Binance, semana 8–14 nov: largos liquidados jueves $106M, viernes
$75M, domingo $92M, martes $45M, lunes $14M, miércoles $9M.

## Canal después de una caída: ¿por dónde rompe? (19 nov 2026, `estudios/canal_tras_caida.py`)

Lectura de Juan: "en las caídas de estos meses el precio hizo canales alcistas y reventaba hacia abajo; ahora veo
un canal bajista". BTC 4H (Hyperliquid, ago 2024 – nov 2026), ventanas de 5 días que empiezan ≥ 8 % bajo el
máximo de los 10 días anteriores; primer cierre fuera de ±2 desviaciones en los 5 días siguientes.

* Canal **alcista** tras caída (bandera bajista): 16 casos, **rompe abajo 12** (75 %) — confirma a Juan; pero 5 días
  después de romper abajo el precio estaba +1,5 % de media (la ruptura suele ser el último barrido).
* Canal **bajista** tras caída: 20 casos, **rompe arriba 12** (60 %), pero 5 días después −2,8 % de media: la
  ruptura al alza suele ser **falsa** (ene 2026 −13,8 %, nov 2025 −8,6 %, mar 2025 −6,1 %). Rompe abajo 8: −3,3 %.
* Uso: en un canal bajista tras una caída no se compra la ruptura al alza; si rompe arriba y vuelve dentro, es el
  corto (como K6). Pocos casos y ventanas parecidas entre sí: es una pista, no una regla.

## El Paciente en pareja BTC/ETH (20 nov 2026, `estudios/paciente_pareja.py`)

Pregunta de Juan: "¿abre long y short, se va a favor de la que gana y cierra la otra con pequeñas pérdidas?".
Posiciones reconstruidas con los pagos de funding (diarias desde oct 2025, por hora las últimas ~2 semanas).
19 episodios con BTC y ETH en lados opuestos (cada pata > $300k, ≥ 1 día): total **+$0,59M** (patas ganadoras
+$3,51M, perdedoras −$2,92M). La pata más grande fue la ganadora en 9 de 19 y la perdedora terminó reducida en
4 de 19: **no hay un patrón constante** de "ir con la ganadora y cortar la perdedora"; la pareja no es donde gana
(su historial: +$46,9M, en muchas monedas). El episodio del 12–19 nov sí fue así: corto BTC hasta $25M (+$1,64M)
contra largo ETH hasta $10M (−$0,20M, reducido). Con datos diarios no se ve lo que hace dentro del día.
* **Aviso de la posición de la líder (20 nov)**: con su posición por hora se vio la jugada: del 15 al 18 nov
  AGREGÓ corto en los rebotes (64,1–65,3k; de 118 a 394 BTC), COBRÓ por tramos en los barridos de abajo
  (63,8k → 61,5k; hasta 90 BTC) y VOLVIÓ a agregar en el rebote de la noche del 19 (61,5–62,3k; a 129 BTC).
  A 4 h sus agregados solos predicen poco (5 de 8 bajaron, −0,1 a −0,9 %): lo útil son los niveles. La escucha
  lee su posición cada 15 min y avisa 🐋 AGREGA / COBRA / CAMBIA si cambia ≥ $1M o ≥ 10 % (con ≥ $500k).
* **¿Opera en los pools? (20 nov)** Horas en que la líder cambió ≥ 10 BTC su corto (11–19 nov) y si el precio tocó
  un pool del mapa (calculado 3 h antes) en las 3 h previas: **COBRA en un pool 10 de 17 (59 %)** frente al 35 % de
  todas las horas → cobra en la liquidez. **AGREGA en un pool solo 3 de 14 (21 %)**: vende en los rebotes antes de
  llegar a los cortos (64,1–64,7k, ~2 % bajo el pool), no en el barrido.

## Calendario de revisiones (acordado con Juan, 20 nov 2026)

Regla: con menos de ~30 casos un porcentaje no es fiable; lo nuevo se mide en papel y se opera con el método de siempre.
* Cada domingo: revisión rápida con los datos del PC (que todo funcione); sin cambiar reglas salvo algo roto.
* Domingo 23 nov: primera revisión de la cuenta de papel del semáforo.
* ~20 dic (4 semanas): avisos 🐋 de posición de la líder y si cobra en los pools.
* ~febrero 2027 (3 meses): qué entrada usar (esperar el barrido o vender por partes como la líder) y qué avisos se quedan.
  Medir por fase (bajista, rango, alcista).

## Subcuentas y candidatas para la revisión del mes (20 nov 2026)

* **Corrección**: muchas cuentas de la cohorte son "madre" con subcuentas (hasta 80). El portafolio de la dirección
  solo cuenta lo suyo; el ranking de Hyperliquid suma el grupo. 0xf5d8: sola −$0,3M en el mes, el grupo **+$44,5M**;
  0x87f9: sola −$7,6M, el grupo **+$45,9M** (historial +$100M); 0x3999: sola −$264M por los traspasos, el grupo +$15,8M.
  El veredicto ahora usa también el grupo ("se queda (gana con sus subcuentas)"): se quedan 18, observación 1, salen 11.
  Para seguir su dirección habría que escuchar también las subcuentas que operan.
* **Candidatas** (`python -m copytrading candidatas` → `data/candidatas.json`): del ranking, historial ≥ $5M con
  ≥ $0,5 por $10.000, mes ≥ +$500k, ≥ $1.000M movidos en el mes, cuenta ≥ $1M; orden por eficiencia del mes. Hoy pasan
  8; dos con cortos enormes en BTC: 0x7fda (−894 BTC, mes +$40M, historial +$178M) y 0xfc27 (−1.016 BTC, mes +$32,6M).
  Entran en observación el 4 dic.

## Viernes 20 nov: cayó directo, sin trampa alcista

Lectura de Juan: "estábamos seguros que iba hacia abajo; no hubo trampa alcista, cayó directo a los 59".
Dirección correcta; la entrada esperada (barrido de los cortos 62.705 y vuelta) no llegó: el rebote de 9:15 se
quedó en 62.077 (1 % antes del pool) y de 10:00 a 11:00 cayó a 58.725, barriendo 60.702 y 59.502. La líder sí vendió
ese rebote (de 92 a 106 BTC corto, entrada media 61.513), como en lo medido (agrega ~1–2 % antes del pool). El
semáforo solo dio trampas en largo (bloqueadas). Las candidatas siguieron cobrando (0x7fda 799 → 700 BTC,
0xfc27 831 → 776). Nuevo registro en la cuenta de papel (no suena): **"líder agrega"** — cuando la líder agrega a
favor de la tendencia, entrada a mercado y stop fuera del pool del otro lado (+0,2 %). Hoy: corto ~61.800, stop
62.830 → 59.000 ≈ +2,7R. Un caso; se mide junto a "barrido + líder" y la entrada de siempre.

## Miedo y codicia para spot (20 nov 2026, `estudios/miedo_codicia.py`)

Idea de Juan: "en miedo extremo comprar, en codicia vender (spot)". Índice de alternative.me con BTC diario
(ago 2020 – nov 2026). Hoy: **12 (miedo extremo)** con BTC 59.000.
* Tras miedo extremo (≤ 20, 26 rachas): a 90 días mediana −9 % (subió 12 de 25); antes de subir bajó otro −18 % de
  mediana (peor −53 %). Tras ≤ 12 (14 rachas): a 30/90 días +5 % / +10 % de mediana, pero en 2022 siguió hasta −55 %.
* En el rango de 2026 sí funcionó: ≤ 12 en feb (62,9k), jun (64,1k) y 25 jun (59,8k) → +29 %, +21 %, +41 % a 90 días;
  en mar (70,5k) −11 %.
* Todo o nada con el índice pierde contra comprar y mantener (×1,3–2,0 frente a ×5,0): vender en codicia (≥ 75) sale
  demasiado pronto en las subidas. Comprar cada semana (DCA) da ×1,54; cargarlo hacia el miedo, ×1,54–1,57 (igual).
* Uso: el miedo extremo marca zona de compra para spot por partes (no todo de una), sobre todo cerca del suelo de un
  rango; no marca el piso exacto. Vender por partes en codicia, no todo.

## Revisión 26 nov (datos del PC hasta el 25 nov)

* La escucha estuvo apagada vie 14 16h–dom 16 17h, sáb 22 11h–dom 23 17h y dom 23 22h–mar 25 18h (PC suspendido).
* **Empuje de la líder ≥ $1M/h**: 13 de 17 a 4 h hasta el 14 nov, **6 de 12 desde el 14** (total 19 de 29, 66 %). Sus
  compras del 19 eran cierres de corto; el 20 vendió agresivo en el piso (56,3–56,7k).
* **Avisos de posición (desde el 20 nov)**: El Paciente AGREGA corto → a 4 h a favor 10 de 23; COBRA → el precio siguió
  bajando en 11 de 17 (no marca el final del tramo). Agregó cortos hasta el piso de 55.170 y luego los cerró en el
  rebote (60,6–61,4k, 22–23 nov). El 25 nov pasó de −243 a +103 BTC y a las 2 h volvió a corto: cambia de lado seguido.
* La líder cambió a 0xecb6 (El Cambista, creador de mercado) el 23 nov: sus cambios de posición son inventario.
  Corregido: la líder ya no puede ser un creador de mercado.
* **Semáforo con filtro**: compresión BTC corto mié 18 8:00 → TP2; trampa ETH corto jue 19 7:00 → TP1 y stop en la
  entrada; trampa ETH corto jue 19 10:00 → TP2; trampas BTC y ETH corto mié 25 20:00 abiertas (BTC 60.557, stop 61.705).
  R exactos en `papel.jsonl` (falta el archivo).
* **Cuenta de papel (12–25 nov, `papel.jsonl`)**: semáforo con filtro 3 cerradas +2,20R (compresión BTC +1,44R; trampa
  ETH −0,35R y +1,11R), 2 abiertas. Trampas contra la tendencia: 16 cerradas, −9,50R (el filtro las bloqueó). "Líder
  agrega": 9 cerradas, 6 ganadoras, +0,93R. "Barrido + líder": 7 cerradas, −2,55R (3 cortos en 10 min en el mismo
  barrido del 21 nov, todos a stop → desde hoy 2 h sin repetir setup/moneda/lado tras un stop). Stops muy cortos
  (0,1 %) hacen que la comisión se coma la operación (trampa ETH: "stop en la entrada" = −0,35R).
* **Pesos del PC (25 nov)**: con más datos bajan casi todos; bajista: mayoría 63 % (0,52), liquidaciones 62 % (0,48),
  tendencia 58 % (0,32), ballenas 48 %, imán 43 %, interés abierto 49 % (0); **líder 35 % (26 casos)**: aún neutro por
  tener menos de 30, pasará a 0 solo.
* **Nasdaq (4–25 nov)**: 39 movimientos fuertes, 24 con datos de la bolsa: a la vez 75 %, solo cripto 17 %, la bolsa
  primero 8 %.
* **Rendimiento (PC, 60 revisiones hasta el 25 nov)**: El Paciente llegó a +$12,1M en el estudio el 21 nov y bajó a
  +$2,7M el 23 (−$9,3M en dos días: agregó cortos en el piso de 55k y el rebote a 61k lo obligó a cerrar); 25 nov
  +$4,8M. Perdió más de la mitad de su pico → salió de la alerta. El Cambista estable (+$9,1M → +$11,7M), único en
  alerta. Las demás sin cambios (0x4e23 −$13,7M, 0x87f9 −$11,5M sola).
* **Pesos recalculados aquí con `hft_flujo.csv` (iguales a los del PC)**. Cambio: con 15–29 casos, un voto que acierta
  la mitad o menos ya no vota (el líder iba 35 % con 26 casos y seguía con peso 1).

## ¿Funciona el mapa de liquidez 100x? (26 nov 2026, `estudios/mapa_liquidez.py`)

Pedido de Juan. Mapa reproducido como lo calcula la escucha, cada 4 h, BTC y ETH 1H (~208 días): 9.568 pools.
* **¿Se tocan?** 31 % en 24 h, frente a **32 %** de cualquier nivel a la misma distancia. Por distancia: 0–1 % 71 % (base
  69 %), 1–2 % 40 % (43 %), 2–3 % 26 % (25 %), 3–5 % 13 % (13 %). **El pool no atrae al precio más que el azar**: que
  "llegue al nivel marcado" pasa igual con cualquier nivel a esa distancia.
* **Imán**: el primer pool tocado es el del lado más cargado en 55 % de los momentos (59 % si un lado tiene 1,5× más):
  ventaja pequeña.
* **Al tocarlo (4 h, ±0,5 %)**: rebota 40 %, sigue 52 %; un nivel cualquiera: rebota 39 %, sigue 49 %. No es nivel de
  giro por sí solo; a favor de la tendencia apenas mejor (rebota 42 %).
* Lectura: el mapa sirve como **referencia** (dónde poner stops fuera, objetivos), no como señal. La ventaja del método
  está en la tendencia, la mayoría apalancada y la gestión. Ojo: es el mapa **estimado** con velas; las liquidaciones
  REALES de ballenas no tienen historial y no se pudieron medir.
* **Franjas moradas ("liquidez largos/cortos", `estudios/mapa_morado.py`)**: 19.124 niveles (BTC y ETH 4H, ~830
  días): tocadas en 3 días 27 % frente a 28 % de un nivel cualquiera; por distancia igual que el azar (0–2 % 69/68,
  2–4 % 42/43, 4–6 % 27/27, 6–9 % 14/15). **Imán: 58 %** (62 % si un lado tiene 1,5× más). Al tocarla: rebota 36 %,
  sigue 52 % (nivel cualquiera 36/48). Misma conclusión que la capa lila: referencia, no señal; el imán aporta algo.
* **Liquidaciones reales de ballenas**: desde el 26 nov la escucha guarda cada hora `data/ballenas_liq.jsonl` (300
  cuentas más grandes, franjas de 0,5 % a ±15 % con ≥ $500k). A medir en un mes.
* **Lecturas con TradeDifferent**: se anotan en `data/lecturas_td.jsonl` (captura antes del movimiento) y se miden con
  `estudios/lecturas_td.py` frente a un nivel cualquiera a la misma distancia.
* **Por apalancamiento (`estudios/mapa_por_apalancamiento.py`, idea de Juan: "los de 100x son los que más se
  liquidan")**: 100x: distancia mediana 1,2 %, tocados en 24 h 49 % (cualquiera a esa distancia 50 %); 50x: 1,9 %, 33 %
  (34 %); 25x: 3,6 %, 14 % (15 %). Juan tiene razón en que los de 100x se tocan mucho más, pero es porque están más
  cerca: a la misma distancia ninguno supera al azar, y al tocarlos rebotan igual que cualquier nivel (36–39 %).
* **Cómo calcula TradingDifferent sus pools** (leído en tradingdifferent.com/es, /es/faq y /es/quant, 26 nov): "son
  algoritmos matemáticos… la información es extraída desde Binance, Bybit y Deribit" (y HyperLiquid en el Quant Pack);
  "calcula, con diferentes probabilidades, dónde van a ser liquidados o ejecutados los Stop Loss de los traders
  sobreapalancados". Cada nivel reparte el volumen en 4 niveles de apalancamiento (L1 conservador … L4 scalpers),
  según el modo (scalping 5m/15m/1h o swing 4h/1D, hasta 100×). Es un modelo **estimado** (los exchanges no publican las
  posiciones), como el nuestro, con más fuentes y stops incluidos. Dicen: "las zonas brillantes actúan como imanes";
  "los Pools por sí mismos no garantizan ganancias"; estrategias "con una efectividad promedio mayor al 70 %" (sin
  datos publicados). Uso que recomiendan: stops fuera de los pools y entradas en torno a las zonas de flujo forzado.
  Su API (Quant Pack, de pago) da historial: hasta 2.000 velas por consulta (~7 días en 5m, 5 años en 1D), lo que
  permitiría medir sus pools con el mismo método que los nuestros.

## La Ruta del Precio (mapa de TradingDifferent), primera medición (26 nov 2026)

Capturas de su perfil en X mandadas por Juan; solo lecturas hechas ANTES del movimiento, BTC y ETH (8–24 nov), 19
zonas, en `data/lecturas_td.jsonl` (fechas estimadas con el "Nd" de X y el reloj del gráfico: ±algunas horas).
* Tocadas en 24 h: **26 %** (5 de 19) frente a 12 % de un nivel cualquiera a la misma distancia (17 % con la
  volatilidad de las últimas 3 semanas, que fue muy alta). En 72 h: 8 de 19.
* Al tocarlas: 6 de 7 **siguieron de largo** (una dudosa): "combustible, no destino", como dicen ellos.
* Aciertos: 74.500 (8 nov), 73.328 (9 nov), ETH 1.698 (19 nov), núcleo 57.288 (19 nov → 20 nov), cortos 64.101
  (22 nov → salto del 23), ETH 1.735, 60.810. Fallos: cortos 77.025/77.043 (9 nov), 65.839/66.697 ("¿65K?", 23 nov),
  65.908, 62.542, ETH 1.825/1.868 en 72 h; 51.292 y 57.067 (swing) fuera del plazo (57.067 llegó a los 5 días).
* Muy pocos casos y elegidos de un perfil que publica sobre todo los aciertos: **pista positiva, no prueba**. Seguir
  anotando cada lectura nueva el mismo día.
* +2 lecturas (ETH 1.533,76 / 1.879,32 del 24 nov; BTC 58.199,9 / 60.672,9 del 25 nov a las 7:26). Las capturas
  eran de las 11:52 **pm** del 25 nov: con eso el reloj UTC de cada gráfico coincide con el "Nd" de X (se corrigieron 3
  fechas). Total: **23 zonas, tocadas en 24 h 30 % frente a 13 %** de un nivel cualquiera a la misma distancia; al
  tocarlas, 8 de 9 siguieron de largo. Excepción: el video "Estado Bitcoin" (gráfico 8:25, publicado 1:14 pm).
* +1 lectura (3 nov 12:22: bloque de largos 72.000–76.270, núcleo 74.768): 76.270 tocado a las 8 h (bajó a 75.690 y
  luego rebotó +6,4 %); 74.768 no. Las demás capturas del 2–5 nov eran de "ayer pasó" (no cuentan) o sin hora.
  Total: **25 zonas, tocadas en 24 h 32 % frente a 13 %**.
* Los niveles de **swing** (mapas 1D/4H de 3x–25x) se miden aparte, con plazo de 30 días: 57.067 (15 nov) llegó a los
  5,4 días; 51.292 (21 nov) y los cortos del mapa diario del 25 nov (liquidez grande desde **80.000**, "lo más gordo"
  desde **88.000**, según Juan y La Ruta) siguen sin tocar. Corto plazo: 23 zonas, tocadas en 24 h 35 % frente a 15 %.

## La Ruta tras la cascada del 3 dic (31 zonas de corto plazo + 6 de swing)

Juan: "revisa los pools que te envié; creo que los cazó". Medido con todo lo que pasó hasta el 3 dic 17:00:
* **Pools de largos (debajo del precio, a favor de la tendencia bajista): 15 de 15 tocados** (mediana 0,9 días),
  incluidos 57.227 (26 nov, tocado el 3 dic), 51.292 (swing, 12 días), ETH 1.534 y 1.508.
* **Pools de cortos (encima, en contra de la tendencia): 6 de 20** (64.101, 60.810, 60.673, 61.653, ETH 1.735, 1.825).
* En 24 h: 39 % frente a 20 % de un nivel cualquiera. Ojo: en una caída cualquier nivel de abajo termina tocándose;
  lo útil es la regla: **en tendencia bajista los pools de largos son objetivo casi seguro; los de cortos solo a
  veces (rebotes)**. Coincide con el filtro de tendencia del método.
* Nueva (3 dic 12:41, 4H): "abajo, el más grande, 44.000–50.500" (swing, pendiente).

## ¿Compran los grandes en el miedo extremo? Absorción en spot (5 dic 2026)

Juan: "estamos en miedo extremo donde nadie compra… ¿pueden estar comprando por otros medios o jugaditas?".
Medido en el spot de Binance (72 h hasta el 5 dic 01:20) y en Coinbase:
* Compra agresiva 50,1 % en 72 h: **+6.000 BTC netos comprados a mercado durante la bajada lenta**; el pánico del
  viernes de 5 a 8 pm vendió −5.400 BTC.
* **Absorción** en la vela de 6 pm del 4 dic: 21.450 BTC de volumen, 55 % ventas a mercado, mínimo 42.000 y cierre en
  45.500: alguien compró con órdenes límite todo lo que el pánico vendió.
* Libro a ±2 %: compras/ventas 1,27–1,34 (más compra esperando); muro de compra más grande 243 BTC en 43.000.
* Prima de Coinbase −0,17 % a −0,25 % durante 3 días. **Corregido el 6 dic**: era casi todo el USDT cotizando a
  0,998–0,999 dólares; corregida por el USDT la prima estaba en 0 (ni compra ni venta especial de EE. UU.).

Desde ahora la escucha lo vigila sola (`copytrading/spot_escucha.py`, `data/spot_minuto.csv`) con los avisos
experimentales **🧲 absorción**, **🧱 distribución** y **🇺🇸 prima de Coinbase positiva** (umbrales en
`windows/LEEME_ESCUCHA.md`). Se medirán como los demás: a 4 y 24 h, cuántas veces el precio fue a favor.

## ¿Se ve en spot cuando los grandes compran el piso? (6 dic 2026, `estudios/piso_ciclo.py`)

Juan: "revisa el piso del ciclo pasado (~16.000): ¿hubo compras fuertes?". Binance spot diario desde 2017 y Coinbase.
* **En el piso de nov 2022 (15.476) no hubo compra fuerte a mercado.** El neto siguió vendedor: −51.000 BTC en los
  30 días antes, −43.000 en los 30 días después y −56.000 entre los días 31 y 90, mientras el precio subía de 16.800
  a 24.300 (+44 %). Lo mismo tras el covid (mar 2020): −175.000 BTC netos vendidos entre los días 31 y 90 y el precio
  +44 %. **Los grandes no compran a mercado: compran con órdenes límite y por OTC, y el precio sube aunque el flujo
  visible sea vendedor.** Ojo: Binance tiene un sesgo vendedor desde 2020 (incluso en la subida de 2020-H2, +217 %,
  el neto fue −323.000 BTC), así que el delta solo sirve comparado con lo normal.
* **La prima de Coinbase hay que corregirla por el USDT.** En nov 2022 la prima "sin corregir" fue −0,1 % a −0,33 %
  durante 3 semanas, pero era el USDT en 0,997–0,999 tras FTX; corregida, estuvo en 0. Igual ahora. La escucha ya
  guarda y avisa con la prima corregida (columna `usdt_usd` en `spot_minuto.csv`).
* Señales probadas en mercado bajista (BTC ≥ 50 % bajo el máximo; base: +28 % a 180 d y aún faltaba −18 %):
  - **Absorción diaria** (volumen ≥ 2×, venta agresiva sobre lo normal, cierre en la mitad alta): 8 casos, **no marca
    el piso**: a 90 d −12 % y todavía faltaba −50 % de caída (mediana). Sale en los rebotes dentro de la bajada
    (p. ej. 21 nov 2026 en 60.216, luego 40.833). Sirve para saber dónde se defiende, no que ya es el fondo.
  - **Divergencia de 14 d** (precio +5 % con venta agresiva sobre lo normal): 10 casos, a 180 d +49 % (7 de 10), pero
    aún faltaba −17 % (mediana) y en 3 casos −50 % o más.
  - **Doble piso con menos volumen** (nuevo mínimo hasta 5 % bajo el anterior, de 5–40 días antes, con ≤ 60 % de su
    volumen): 3 casos — jun 2021 (28.805) y **nov 2022 (15.476: 44 % del volumen del 9 nov)** fueron el piso; jun 2026
    (59.103) dio +41 % a 90 d y luego se rompió (−31 %). Es la mejor, pero son pocos casos.
  - **USDT vuelve a la par** tras ≥ 10 días con descuento: 4 casos, mixto (nov 2022 fue el piso; ago 2026 faltaba −44 %).
* Conclusión para spot: ninguna señal de flujo dice "ya tocó fondo". Lo más parecido es el doble piso con menos volumen
  (vendedores agotados). Para el 6 dic: el mínimo 40.833 fue un día después de 42.000 con el mismo volumen; si en
  5–40 días vuelve a 40.800–38.800 con mucho menos volumen y cierra arriba, se cumple el patrón. Mientras tanto,
  comprar escalonado sigue siendo lo razonable. Falta medir lo de la cadena (salidas de exchanges, mesas OTC, ETF).

## Nuestras lecturas, medidas (desde el 10 dic 2026, `copytrading/lecturas.py`)

Juan: "estamos leyendo el mercado súper bien". Para saberlo con números, cada lectura que hacemos en el chat se anota
ANTES en `data/lecturas_nuestras.jsonl` con: condición para activarse (`si`), lo que debe pasar (`entonces`), lo
que la anula (`anula`) y el plazo. Se mide con velas de 1 h (acertó · falló · no llegó · no se activó) y la escucha
avisa al móvil cuando se resuelve. No se anotan lecturas a posteriori: de los aciertos del 9–10 dic (techo 51.100,
pérdida de 49.100, trampa tras el IPC) solo entra el techo, el único con nivel y plazo dichos antes. Con ~30
lecturas activadas ya se puede decir qué tipo (techos, soportes, rupturas, trampas) acertamos más.

