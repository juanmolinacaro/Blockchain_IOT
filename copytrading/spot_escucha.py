"""Spot de Binance y prima de Coinbase, minuto a minuto (corre en la escucha del computador de Juan).

Pedido de Juan (5 dic 2026): "¿estarán comprando por otros medios o con jugaditas?". Los grandes casi nunca
compran a mercado: ponen órdenes límite y dejan que el pánico les venda. Esa huella se ve como **absorción**:
mucha venta agresiva en spot y el precio que no baja. Ejemplo medido: la vela de las 6 pm del 4 dic tuvo 21.450
BTC de volumen con 55 % de ventas a mercado y cerró en 45.500 desde un mínimo de 42.000.

Cada minuto guarda en `data/spot_minuto.csv`, para BTC y ETH:
  * volumen de la vela de 1 m de spot (Binance) y cuánto fue compra o venta agresiva;
  * órdenes de compra y de venta en el libro a ±2 % y el **muro** más grande de cada lado (precio y tamaño);
  * la **prima de Coinbase** (precio en Coinbase USD frente a Binance USDT), **corregida por el precio del USDT**:
    positiva = compra fuerte en EE. UU. Sin corregir engaña: con el USDT en 0,998 la prima sale −0,2 % aunque nadie
    venda (6 dic: la "prima negativa" de 3 días era casi toda el descuento del USDT; ver `estudios/piso_ciclo.py`).

Avisos (experimentales, se guardan para medirlos):
  * 🧲 **absorción**: en 60 min la venta agresiva supera a la compra en ≥ 10 % del volumen, con volumen ≥ 1,5× lo
    normal, y el precio no baja más de 0,2 % → alguien compra con órdenes límite. (🧱 al revés: distribución.)
  * 🇺🇸 **prima de Coinbase positiva**: la media de 60 min pasa de +0,05 % después de un día en negativo.
"""
from __future__ import annotations

import asyncio
import csv
import logging
import statistics
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger("escucha")
COT = timezone(timedelta(hours=-5))
CSV_PATH = Path("data/spot_minuto.csv")
HEADER = ["hora_col", "moneda", "precio", "volumen", "compra_agresiva", "venta_agresiva", "libro_compra_2pct",
          "libro_venta_2pct", "muro_compra_px", "muro_compra", "muro_venta_px", "muro_venta", "prima_coinbase_pct", "usdt_usd"]
SYMBOLS = {"BTC": ("BTCUSDT", "BTC-USD"), "ETH": ("ETHUSDT", "ETH-USD")}
BINANCE = ["https://api.binance.com", "https://data-api.binance.vision"]
COINBASE = "https://api.exchange.coinbase.com/products/{p}/ticker"
USDT_USD = "USDT-USD"
POLL_S = 60
WINDOW = 60                        # minutos para medir la absorción
VOL_MULT = 1.5
DELTA_FRAC = 0.10
FLAT = 0.002
PREMIUM_ON = 0.0005                # +0,05 %
ALERT_COOLDOWN_S = 3 * 3600
WALL_MIN = {"BTC": 100.0, "ETH": 1_000.0}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


# ------------------------------------------------------------------ cálculo (sin red)
def book_summary(bids: list[tuple[float, float]], asks: list[tuple[float, float]], mid: float,
                 pct: float = 0.02, wall_pct: float = 0.05) -> dict:
    b = sum(q for p, q in bids if p >= mid * (1 - pct))
    a = sum(q for p, q in asks if p <= mid * (1 + pct))
    wb = max((x for x in bids if x[0] >= mid * (1 - wall_pct)), key=lambda x: x[1], default=(0.0, 0.0))
    wa = max((x for x in asks if x[0] <= mid * (1 + wall_pct)), key=lambda x: x[1], default=(0.0, 0.0))
    return {"libro_compra": b, "libro_venta": a, "muro_compra": wb, "muro_venta": wa}


def absorption(rows: list[dict], hourly_volumes: list[float]) -> dict | None:
    """rows: los últimos 60 minutos {precio, volumen, compra, venta}. Devuelve el aviso o None."""
    if len(rows) < WINDOW * 0.8 or len(hourly_volumes) < 6:
        return None
    vol = sum(r["volumen"] for r in rows)
    delta = sum(r["compra"] - r["venta"] for r in rows)
    normal = statistics.median(hourly_volumes)
    if not vol or vol < VOL_MULT * normal:
        return None
    move = rows[-1]["precio"] / rows[0]["precio"] - 1
    if delta <= -DELTA_FRAC * vol and move >= -FLAT:
        lado = "compra"            # venden a mercado y el precio no baja: alguien absorbe comprando
    elif delta >= DELTA_FRAC * vol and move <= FLAT:
        lado = "venta"             # compran a mercado y el precio no sube: alguien distribuye vendiendo
    else:
        return None
    return {"lado": lado, "volumen": vol, "delta": delta, "veces_normal": vol / normal, "cambio": move}


def premium_turns_positive(premiums: list[float]) -> bool:
    """La media de la última hora pasa de +0,05 % después de un día con media negativa."""
    if len(premiums) < 24 * 60 * 0.5:
        return False
    last = premiums[-60:]
    before = premiums[:-60]
    return statistics.fmean(last) > PREMIUM_ON and statistics.fmean(before) < 0


# ------------------------------------------------------------------ red
def _get(session, path: str, params: dict) -> object:
    last: Exception | None = None
    for base in BINANCE:
        try:
            r = session.get(base + path, params=params, headers=UA, timeout=10)
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            last = exc
    raise last or RuntimeError("sin respuesta")


def coinbase_price(session, product: str) -> float:
    r = session.get(COINBASE.format(p=product), headers=UA, timeout=10)
    r.raise_for_status()
    return float(r.json()["price"])


def adjusted_premium(cb_usd: float, binance_usdt: float, usdt_usd: float | None) -> float:
    """Prima de Coinbase en dólares de verdad: Binance cotiza en USDT, que puede valer 0,998 o 1,001 dólares."""
    return cb_usd / (binance_usdt * (usdt_usd or 1.0)) - 1


def poll_coin(session, coin: str, after_ms: int, usdt_usd: float | None = None
              ) -> tuple[list[dict], dict, float | None]:
    sym, cb = SYMBOLS[coin]
    now_ms = int(time.time() * 1000)
    kl = _get(session, "/api/v3/klines", {"symbol": sym, "interval": "1m", "limit": 5})
    rows = []
    for k in kl:
        t = int(k[0])
        if t <= after_ms or t + 60_000 > now_ms:         # ya guardada o aún abierta
            continue
        vol, buy = float(k[5]), float(k[9])
        rows.append({"t": t, "precio": float(k[4]), "volumen": vol, "compra": buy, "venta": vol - buy})
    depth = _get(session, "/api/v3/depth", {"symbol": sym, "limit": 500})
    bids = [(float(p), float(q)) for p, q in depth.get("bids", [])]
    asks = [(float(p), float(q)) for p, q in depth.get("asks", [])]
    mid = (bids[0][0] + asks[0][0]) / 2 if bids and asks else 0.0
    book = book_summary(bids, asks, mid) if mid else {}
    prem = None
    try:
        if mid:
            prem = adjusted_premium(coinbase_price(session, cb), mid, usdt_usd)
    except Exception:
        pass
    return rows, book, prem


def write_rows(rows: list[list], pending: list[list]) -> list[list]:
    pending = pending + rows
    if not pending:
        return []
    try:
        CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
        if CSV_PATH.exists():
            with CSV_PATH.open(encoding="utf-8") as fh:
                if fh.readline().strip() != ",".join(HEADER):        # columnas viejas: se guarda aparte
                    CSV_PATH.replace(CSV_PATH.with_name(CSV_PATH.stem + "_v1.csv"))
        new = not CSV_PATH.exists()
        with CSV_PATH.open("a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(HEADER)
            w.writerows(pending)
        return []
    except PermissionError:
        log.warning("El archivo %s está abierto; guardo los datos de spot en memoria.", CSV_PATH)
        return pending


# ------------------------------------------------------------------ bucle
async def run(should_stop, alert) -> None:
    import requests

    session = requests.Session()
    hist = {c: deque(maxlen=WINDOW) for c in SYMBOLS}
    minute_vols = {c: deque(maxlen=24 * 60) for c in SYMBOLS}
    premiums = {c: deque(maxlen=24 * 60) for c in SYMBOLS}
    after = {c: 0 for c in SYMBOLS}
    last_alert: dict[str, float] = {}
    pending: list[list] = []
    first, last_error = True, 0.0
    while not should_stop():
        try:
            out = []
            try:
                usdt = await asyncio.to_thread(coinbase_price, session, USDT_USD)
            except Exception:
                usdt = None
            for coin in SYMBOLS:
                rows, book, prem = await asyncio.to_thread(poll_coin, session, coin, after[coin], usdt)
                if prem is not None:
                    premiums[coin].append(prem)
                for r in rows:
                    after[coin] = r["t"]
                    hist[coin].append(r)
                    minute_vols[coin].append(r["volumen"])
                    wb, wa = book.get("muro_compra", (0, 0)), book.get("muro_venta", (0, 0))
                    out.append([datetime.fromtimestamp(r["t"] / 1000, COT).strftime("%Y-%m-%d %H:%M"), coin,
                                r["precio"], round(r["volumen"], 4), round(r["compra"], 4), round(r["venta"], 4),
                                round(book.get("libro_compra", 0), 2), round(book.get("libro_venta", 0), 2),
                                wb[0], round(wb[1], 3), wa[0], round(wa[1], 3),
                                "" if prem is None else round(prem * 100, 4), "" if usdt is None else usdt])
                check(coin, hist[coin], minute_vols[coin], premiums[coin], book, alert, last_alert)
            pending = await asyncio.to_thread(write_rows, out, pending)
            if first:
                first = False
                log.warning("Spot Binance y Coinbase ✓")
            if last_error:
                log.warning("Spot disponible de nuevo ✓")
                last_error = 0.0
        except Exception as exc:
            if time.time() - last_error >= 1800:
                last_error = time.time()
                log.error("Spot no disponible (%s: %s); reintento cada minuto", type(exc).__name__, exc)
        for _ in range(POLL_S):
            if should_stop():
                return
            await asyncio.sleep(1)


def check(coin, hist, minute_vols, premiums, book, alert, last_alert) -> None:
    vols = list(minute_vols)
    hourly = [sum(vols[i:i + 60]) for i in range(0, len(vols) - 59, 60)]
    ab = absorption(list(hist), hourly)
    now = time.time()
    if ab:
        key = f"absorcion-{coin}-{ab['lado']}"
        if now - last_alert.get(key, 0) >= ALERT_COOLDOWN_S:
            last_alert[key] = now
            unit = coin
            px = hist[-1]["precio"]
            wb, wa = book.get("muro_compra", (0, 0)), book.get("muro_venta", (0, 0))
            muro = ""
            if ab["lado"] == "compra" and wb[1] >= WALL_MIN[coin]:
                muro = f" Muro de compra: {wb[1]:,.0f} {unit} en {wb[0]:,.0f}."
            if ab["lado"] == "venta" and wa[1] >= WALL_MIN[coin]:
                muro = f" Muro de venta: {wa[1]:,.0f} {unit} en {wa[0]:,.0f}."
            if ab["lado"] == "compra":
                title = f"🧲 {coin}: venden a mercado pero alguien absorbe"
                body = (f"En 1 h: {ab['volumen']:,.0f} {unit} ({ab['veces_normal']:.1f}× lo normal), ventas agresivas "
                        f"{-ab['delta']:,.0f} {unit} más que compras, y el precio {ab['cambio']:+.2%}.{muro} "
                        f"Huella de compra con órdenes límite (experimental).")
            else:
                title = f"🧱 {coin}: compran a mercado pero alguien distribuye"
                body = (f"En 1 h: {ab['volumen']:,.0f} {unit} ({ab['veces_normal']:.1f}× lo normal), compras agresivas "
                        f"{ab['delta']:,.0f} {unit} más que ventas, y el precio {ab['cambio']:+.2%}.{muro} "
                        f"Huella de venta con órdenes límite (experimental).")
            alert(key, title, body, {"moneda": coin, "precio": px, **{k: round(v, 4) for k, v in ab.items() if k != 'lado'},
                                     "lado": ab["lado"], "muro_compra": list(wb), "muro_venta": list(wa)})
    if premium_turns_positive(list(premiums)):
        key = f"prima-coinbase-{coin}"
        if now - last_alert.get(key, 0) >= 24 * 3600:
            last_alert[key] = now
            p = statistics.fmean(list(premiums)[-60:])
            alert(key, f"🇺🇸 {coin}: la prima de Coinbase pasó a positiva ({p:+.2%})",
                  "Después de un día en negativo, en Coinbase (EE. UU.) se paga más que en Binance: entra compra fuerte "
                  "de EE. UU. (fondos, ETF). Señal de piso a confirmar con el resto (experimental).",
                  {"moneda": coin, "prima_60m": round(p, 6)})
