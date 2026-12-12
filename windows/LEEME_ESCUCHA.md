# Escucha 24/7 de la alta frecuencia (Windows)

Programa pequeño que se queda escuchando todas las operaciones de BTC y ETH en Hyperliquid, detecta
lo que hacen los robots (cazadores y creadores de mercado) y te avisa al celular por ntfy. No usa
Claude mientras corre.

> **Desde el 26 nov se puede correr en la nube gratis** (sin tener el portátil encendido): ver `nube/LEEME_NUBE.md`.

## Instalación (una sola vez)

1. **Python**: descárgalo de https://www.python.org/downloads/ e instálalo.
   En la primera pantalla marca la casilla **"Add python.exe to PATH"**.
2. **El programa**: descarga el proyecto en ZIP desde
   https://github.com/juanmolinacaro/Blockchain_IOT/archive/refs/heads/claude/onchain-replication-strategy-8naui6.zip
   y descomprímelo, por ejemplo en `Documentos\Blockchain_IOT`.
3. Entra en la carpeta `windows` y haz **doble clic en `escuchar_hft.bat`**.
   La primera vez tarda un minuto en preparar todo. Si Windows muestra "Windows protegió su PC",
   pulsa "Más información" → "Ejecutar de todas formas".

Verás una ventana negra con la línea `Escuchando BTC, ETH · 25 robots en el radar`. Déjala abierta
(puedes minimizarla). Para parar, ciérrala.

## Cortes de conexión

Un "Conexión perdida … Reconectado" de vez en cuando es normal (internet o el servidor); se reconecta
solo en 10 s. Si pasa muy seguido: usa cable de red si puedes, y en el WiFi desactiva el ahorro de
energía (Administrador de dispositivos → Adaptadores de red → tu WiFi → Propiedades → Administración de
energía → quitar "Permitir que el equipo apague este dispositivo para ahorrar energía").

## Que no se duerma el computador

Configuración → Sistema → Inicio/apagado y batería (o Energía) → **Suspender: Nunca** cuando esté
enchufado. La pantalla sí se puede apagar.

## Que arranque solo al encender el computador (opcional)

1. Pulsa `Windows + R`, escribe `shell:startup` y Enter.
2. Crea ahí un acceso directo a `escuchar_hft.bat` (clic derecho en el .bat → Mostrar más opciones →
   Crear acceso directo, y mueve el acceso directo a esa carpeta).

## Qué avisos llegan

**Desde el 13 nov al móvil solo llega lo que sirve para decidir:** las 🚦 SEÑALES del semáforo (y si se
llenan, TP1, stop o TP2), los planes vigilados (👀 🧹 ✅ ⏳ ❌), las posiciones abiertas (🔒 🎯) y las
💥 liquidaciones de Binance. Lo demás (💰, 🏦, 🤖, 🗜, rupturas) se sigue guardando para estudiarlo, pero ya
no suena. La cuenta de papel de las señales queda en `data/papel.jsonl` (mándala con los demás archivos).
Desde el 14 nov la cuenta de papel también registra, **sin sonar**, el setup **barrido + líder**: el precio barre
un pool 100x, vuelve dentro y la cuenta líder empuja ≥ $1M hacia el otro lado (entrada a mercado, stop 0,1 % más allá
de la mecha). Se mide unas semanas antes de decidir si llega al móvil.

* **💰 Las cuentas que ganan COMPRAN / VENDEN agresivo**: lo que empujan, en 5 minutos, las cuentas
  del estudio que van ganando dinero está muy por encima de lo normal. Dice hacia qué pool de liquidez
  va el precio. Quién gana se revisa solo cada 6 horas. (Si todavía no se sabe quién gana, sale el
  aviso antiguo **🤖 Los cazadores…**.)
  Desde el 10 nov ya no trae ficha (su dirección no acertó más que una moneda al aire): es información.
* **🗜 Precio comprimido (se gesta un movimiento)**: BTC o ETH llevan 60 minutos con un rango menor
  al 0,4 %. Dice qué hacen las cuentas que ganan, cómo está el libro de los creadores y qué pools hay
  arriba y abajo. No es para entrar en la ruptura: es para estar atento a la zona del plan.
* **📉 / 📈 Rompe la compresión a favor de la tendencia**: al cerrar cada hora, si BTC o ETH llevaban
  12 horas apretados y la vela de 1H cierra fuera de esa caja a favor de la tendencia. Trae ficha:
  entrada al cierre, stop al otro lado de la caja, TP1 a 1R (cierra la mitad y stop a la entrada) y TP2
  a 2R. Medido en 208 días de BTC, ETH y SOL: +0,11 a +0,17R por operación a favor de la tendencia.
* **👀 / 🧹 / ✅ / ❌ Planes vigilados (K3, K2…)**: la escucha lee de GitHub, cada 15 minutos, los
  planes de `data/vigilar.json` (se añaden sin reiniciar). Avisa cuando el precio **llega a la zona**,
  cuando **barre el pool**, cuando el plan se **activa** (cierre de 1H al otro lado del gatillo) o se
  **anula** (supera el stop). Cada aviso trae la confirmación (tendencia, la mayoría, las ballenas,
  Binance, imán) y dice "✅ TODO COORDINA" o "⚠ NO todo coordina (falta: …)".
  Desde el 11 nov: si la vela confirma lejos del nivel planeado, llega **⏳ "confirmado, pero lejos de la
  entrada: orden límite en …"** (no entrar a mercado); dice si el precio está en la parte alta o baja del
  canal de 1H; y las operaciones abiertas avisan **🔒 cuándo subir el stop a la entrada**, **🎯 TP1** y stop.
* **🧲 Venden a mercado pero alguien absorbe / 🧱 compran a mercado pero alguien distribuye** (desde el 5 dic,
  experimental): en el **spot** de Binance, en la última hora el volumen es ≥ 1,5× lo normal, la venta agresiva
  supera a la compra en ≥ 10 % del volumen y el precio no baja más de 0,2 % → alguien grande compra con órdenes
  límite (no a mercado). Dice el muro de compra más grande del libro (≥ 100 BTC / 1.000 ETH, a menos de 5 %).
  🧱 es lo contrario: compran a mercado y el precio no sube. Máximo uno cada 3 horas por moneda.
* **🇺🇸 La prima de Coinbase pasó a positiva** (desde el 5 dic, experimental): después de un día en negativo, en
  Coinbase (EE. UU.: fondos, ETF) se paga más que en Binance durante una hora. Señal de piso a confirmar.
* **🎯 / ❌ / ⌛ / ➖ Lectura acertó / falló / no llegó / no se activó** (desde el 10 dic): cada hora la escucha mide
  las lecturas que hacemos en el chat (`data/lecturas_nuestras.jsonl`, con su condición, objetivo, anulación y plazo)
  y avisa cuando una se resuelve. Resumen: `python -m copytrading lecturas`.
* **🐋 La cuenta líder COMPRA / VENDE agresivo**: la cuenta que gana con más eficiencia (hoy 0xfc66)
  empujó más de $1M en una hora. Medido: la dirección se cumplió a 4 horas en 10 de 12 casos (no en la
  hora siguiente). No es entrada por sí sola: mira la zona y el semáforo.
* **🐋 El Paciente AGREGA corto / COBRA / CAMBIA de lado** (desde el 20 nov): cada 15 min se lee la posición de la
  cuenta líder en BTC y ETH; avisa si cambia más de $1M (o más del 10 %). Dónde **agrega** = dónde vende el rebote
  (nuestra zona de corto si barre y vuelve); dónde **cobra** = final del tramo (asegurar). Trae los pools más cercanos y
  la confirmación, y se guarda para medirlo.
* **☕ Mapa de la mañana** (lunes a viernes 7:45) y **📅 En 30 min: …** antes de cada noticia grande de
  EE. UU. (empleo, inflación, la Fed): pools a cada lado, qué lado está más cargado, la confirmación y
  las noticias del día. Plan: no entrar antes de la noticia; esperar el barrido.
* **💥 Binance liquidó largos / cortos $X M en 1 minuto**: barrido confirmado en Binance
  (≥ $5M en BTC o ≥ $2M en ETH en un minuto).
* **🏦 Los creadores de mercado retiran compras / ventas**: quitan gran parte de sus órdenes de un
  lado del precio; el camino queda libre hacia ese lado.

Como mucho un aviso de cada tipo cada 30 minutos. Aunque no haya avisos, la ventana escribe cada
15 minutos una línea **"✓ Funcionando"** con cuántas operaciones vio y lo que hacen los robots, y
cada 6 horas llega al móvil un mensaje silencioso **"💚 Escucha activa"**. Es experimental: los umbrales se ajustarán con los
datos que se guarden.

## Dónde se guardan los datos

En la carpeta `data`:

* `hft_flujo.csv`: cada minuto, el flujo agresivo de cazadores, creadores y resto, la liquidez
  de los creadores a ±1 % del precio y (desde el 7 nov) lo que empujan **las cuentas que ganan**. Al
  cambiar el formato, el archivo anterior se guarda como `hft_flujo_hasta_<fecha>.csv`.
* `revision_diaria.txt` y `avisos_medidos.jsonl`: cada día a las 8 pm la escucha mide sola cuánto
  acertó cada tipo de aviso (precio 60 min después) y cuántas R dieron las fichas, y lo manda al móvil
  como **📊 Revisión del día**.
* `hft_rendimiento.jsonl`: cada 6 horas, cuánto gana o pierde cada cuenta del estudio.
* `hft_eventos.jsonl`: cada aviso enviado.
* `hft_cuentas_hora.csv`: cada hora, para cada una de las 30 cuentas en estudio: operaciones, volumen,
  cuánto empujó el precio comprando o vendiendo, cuánta liquidez puso, y el precio de BTC y ETH.
* `binance_minuto.csv`: cada minuto, de Binance Futuros (BTC y ETH): volumen, compra y venta agresiva,
  interés abierto, funding, liquidaciones de largos y de cortos, y proporción largos/cortos de los top
  traders y de todas las cuentas.
* `nasdaq_minuto.csv`: cada minuto, el futuro del Nasdaq 100 (de Yahoo Finanzas, cada 5 minutos con
  algo de retraso). Sirve para medir si las caídas de BTC vienen de la bolsa o si la noticia es la
  disculpa. Al arrancar debe salir **"Nasdaq datos ✓"**.
* `spot_minuto.csv` (desde el 5 dic): cada minuto, del **spot** de Binance (BTC y ETH): volumen, compra y venta
  agresiva, órdenes en el libro a ±2 %, el muro de compra y de venta más grande (precio y tamaño) y la prima de
  Coinbase en % (corregida por el precio del USDT, columna `usdt_usd`; si tenías el archivo con las columnas viejas se
  guarda como `spot_minuto_v1.csv`). Al arrancar debe salir **"Spot Binance y Coinbase ✓"**.
* `ballenas_liq.jsonl` (desde el 26 nov): cada hora, dónde se liquidan de verdad las posiciones de las 300 cuentas
  más grandes cerca del precio, para medir si el precio va a buscarlas.
* `hft_cohorte.json`: las 30 cuentas que se estudian este mes (se revisan y descartan cada mes).

Para mirar el CSV sin bloquearlo, **cópialo** (Ctrl+C, Ctrl+V) y abre la copia en Excel. Si abres el
original, el programa sigue escuchando y guarda los datos en memoria hasta que cierres Excel.

Cada cierto tiempo pásame esos dos archivos (o súbelos al chat) para medir si los avisos se
adelantan a los barridos.

## Actualizar

Es automático: cada vez que abres `escuchar_hft.bat`, busca la última versión en GitHub y reemplaza
solo el código. Tu carpeta `data` (lo guardado) no se toca. Si no hay internet, arranca con la
versión que ya tienes.

## Seguridad (7 dic 2026): primero la seguridad

El repositorio es **público**. En él nunca van: el tema de ntfy, tokens, claves, las compras de spot
(`data/spot_btc.jsonl`), capturas del celular ni datos personales.
* El tema de ntfy se guarda en el archivo privado `%USERPROFILE%\.escucha_ntfy.txt` (fuera de la carpeta del
  programa). Para crear uno nuevo: doble clic en **`windows\cambiar_tema_ntfy.bat`**, suscríbete en la app al tema que
  muestra y borra el viejo (`juan-ruta-…`, que estuvo en el repositorio y ya no es privado). Luego reinicia la escucha.
* En el servidor el tema va en `/etc/escucha/escucha.env` (el instalador lo pide la primera vez) y el token de GitHub en
  `/etc/escucha/github_token`; la subida de datos nunca copia esos archivos ni las compras de spot.
* **Repositorio privado** (gratis en GitHub). Orden, para que la escucha no deje de actualizarse:
  1. Abre la escucha una vez con el repositorio todavía público (se actualiza sola) y ciérrala.
  2. En GitHub crea un token *fine-grained* de **solo lectura** (Contents: Read-only) solo para este repositorio.
  3. Doble clic en **`windows\poner_token_github.bat`** y pega el token (no se ve al pegarlo). Se guarda en
     `%USERPROFILE%\.escucha_github.txt`. El token nunca va en el chat ni en el repositorio.
  4. Pon el repositorio en privado (Settings → General → Danger Zone → Change visibility → Private).
  En el servidor, `sudo bash /opt/escucha/nube/poner_token.sh` guarda su token (ese sí con permiso de escritura,
  para subir los datos) y la escucha lo usa también para actualizarse.

