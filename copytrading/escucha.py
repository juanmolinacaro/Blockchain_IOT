"""Escucha 24/7 de la alta frecuencia en Hyperliquid (programa independiente, sin Claude).

Pensado para dejarlo corriendo en el computador de Juan (Windows): `escuchar_hft.bat`.

Qué hace:
1. Carga el radar de robots (`data/alta_frecuencia.json`, se renueva solo cada 6 h).
2. Se conecta al canal en vivo de Hyperliquid y recibe cada operación de BTC y ETH. Cada operación
   trae las dos direcciones, así que se sabe si el agresor (taker) fue un robot cazador, un creador
   de mercado u otra cuenta.
3. Cada minuto guarda el flujo agresivo por tipo en `data/hft_flujo.csv`.
4. Cada minuto mira cuánta liquidez tienen puesta los creadores de mercado cerca del precio
   (sus órdenes abiertas a ±1 %) y la guarda en el mismo CSV.
5. Avisa al móvil (ntfy) cuando:
   * **las cuentas que ganan** empujan fuerte en una dirección (flujo neto de 5 min muy por encima de lo
     normal). Desde el 7 nov: los "cazadores" del radar resultaron perdedores (una cuenta agresiva no es
     una cuenta lista), así que la alerta sigue a las cuentas de la cohorte que GANAN desde que entraron
     al estudio (`rendimiento.py`, se renueva cada 6 h). Si aún no se sabe quién gana, usa los cazadores,
   * los creadores de mercado retiran gran parte de su liquidez de un lado del precio,
   * y dice si el precio va hacia un pool de liquidez de corto plazo (25-100x).
6. Guarda cada aviso en `data/hft_eventos.jsonl` para medir después si anticipan los barridos.

Es experimental: los umbrales son de partida y se ajustarán con los datos que se vayan guardando.
"""
from __future__ import annotations

import asyncio
import csv
import json
import logging
import os
import statistics
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger("escucha")
WS_URL = "wss://api.hyperliquid.xyz/ws"
COINS = ("BTC", "ETH")
RADAR = Path("data/alta_frecuencia.json")
FLOW_CSV = Path("data/hft_flujo.csv")
EVENTS = Path("data/hft_eventos.jsonl")
COT = timezone(timedelta(hours=-5))
CONFIRMED = ("cazador", "creador de mercado")     # tipos confirmados por todas las señales del radar
COHORT = Path("data/hft_cohorte.json")            # las 30 cuentas que se estudian durante el mes
COHORT_SIZE = 30

# umbrales de partida
Z_PUSH = 3.0                 # flujo neto de 5 min de los cazadores: desviaciones sobre lo normal
MIN_PUSH_USD = 300_000       # ...y al menos este tamaño
PULL_RATIO = 0.4             # los creadores dejan < 40 % de su liquidez media de un lado
MIN_BOOK_USD = 200_000       # (solo si normalmente tenían al menos esto)
COOLDOWN_S = 30 * 60         # no repetir el mismo tipo de aviso antes de 30 min
BEAT_MIN = 15                # línea "✓ Funcionando" en la ventana cada 15 min
PHONE_BEAT_H = 6             # mensaje silencioso al móvil cada 6 h para saber que sigue viva
REVIEW_HOUR = 20             # revisión diaria de los avisos (hora Colombia): ajustar cada día, no al mes
MORNING_MAP = (7, 45)        # mapa de la mañana, antes de los datos de EE. UU. (8:30) y la apertura (9:30)


class State:
    def __init__(self, kinds: dict[str, str]):
        self.kinds = kinds                                       # dirección -> tipo
        self.winners: set[str] = set()                          # cuentas de la cohorte que ganan en el estudio
        self.minute: dict[str, dict[str, float]] = {}           # moneda -> acumulado del minuto
        self.price: dict[str, float] = {}
        self.net_hist: dict[str, deque] = {c: deque(maxlen=180) for c in COINS}      # flujo neto/min (3 h)
        self.book_hist: dict[str, deque] = {c: deque(maxlen=30) for c in COINS}     # (bid, ask) por minuto
        self.last_alert: dict[str, float] = {}
        self.zones: dict[str, tuple[list, list]] = {}
        self.trend: dict[str, str] = {}                         # moneda -> ALCISTA | BAJISTA (EMA 50 diaria)
        self.px_hist: dict[str, deque] = {c: deque(maxlen=60) for c in COINS}       # cierre por minuto (1 h)
        self.win_hist: dict[str, deque] = {c: deque(maxlen=60) for c in COINS}      # empuje neto de las ganadoras/min
        self.crowd_hist: dict[str, deque] = {c: deque(maxlen=60) for c in COINS}    # empuje neto del resto (público)/min
        self.leader_hist: dict[str, deque] = {c: deque(maxlen=60) for c in COINS}   # empuje neto de la cuenta líder/min
        self.leader: str = ""
        self.sweeps: dict[str, dict] = {}
        self.leader_pos: dict[str, dict[str, float]] = {}        # líder -> moneda -> posición de referencia                         # pools 100x barridos (semaforo.record_sweep)
        self.whale_pos: dict[str, deque] = {}                    # (hora, posición neta USD de las que ganan)
        self.watch: list[dict] = []                              # planes vigilados (vigilar.json)
        self.extremes: dict[str, list[float]] = {}              # [máximo, mínimo] del minuto: mechas (12 nov: el TP1
                                                                 # se tocó con una mecha a las 8:10 y el aviso llegó a las 9:11)
        self.channel: dict[str, tuple[float, float]] = {}       # canal de regresión de 1H (suelo, techo) ahora
        self.regime: dict[str, str] = {}                         # bajista / alcista / rango (72 h, pesos.regime)
        self.watch_state: dict[str, dict] = {}
        self.trades_seen = 0
        self.trades_at_last_beat = 0
        self.alerts_since_beat = 0
        self.pending: list[list] = []                           # filas aún sin escribir (archivo bloqueado)
        self.hourly: dict[str, list] = {}       # cuenta -> [operaciones, USD, taker compra, taker venta, maker USD]
        self.hour_pending: list[list] = []
        self.warned_locked = False

    def add_trade(self, t: dict) -> None:
        coin = t["coin"]
        usd = float(t["sz"]) * float(t["px"])
        self.price[coin] = float(t["px"])
        ext = self.extremes.setdefault(coin, [float(t["px"]), float(t["px"])])     # máximo y mínimo desde el último chequeo
        ext[0], ext[1] = max(ext[0], float(t["px"])), min(ext[1], float(t["px"]))
        buyer, seller = t.get("users", ["", ""])
        taker = (buyer if t["side"] == "B" else seller).lower()
        for who in {buyer.lower(), seller.lower()}:            # actividad de cada cuenta de la cohorte
            if who in self.kinds:
                h = self.hourly.setdefault(who, [0, 0.0, 0.0, 0.0, 0.0])
                h[0] += 1
                h[1] += usd
                if who == taker:                               # empujó el precio
                    h[2 if t["side"] == "B" else 3] += usd
                else:                                          # puso la liquidez
                    h[4] += usd
        kind = self.kinds.get(taker, "otros")
        if kind not in CONFIRMED:                              # el flujo por minuto agrupa solo los confirmados
            kind = "otros"
        m = self.minute.setdefault(coin, {})
        side = "compra" if t["side"] == "B" else "venta"
        key = f"{kind}|{side}"
        m[key] = m.get(key, 0.0) + usd
        if taker in self.winners:                              # aparte: lo que empujan las cuentas que ganan
            m[f"ganadoras|{side}"] = m.get(f"ganadoras|{side}", 0.0) + usd
        if taker and taker == getattr(self, "leader", ""):     # la cuenta líder (la más eficiente que gana)
            m[f"lider|{side}"] = m.get(f"lider|{side}", 0.0) + usd
        self.trades_seen += 1

    @property
    def signal_group(self) -> str:
        """De quién es el flujo que vigila la alerta de empuje."""
        return "ganadoras" if self.winners else "cazador"

    @property
    def signal_name(self) -> str:
        return "las cuentas que ganan" if self.winners else "los cazadores"


def load_radar(path: Path = RADAR) -> dict[str, str]:
    """Todas las cuentas del radar con su tipo (también las 'sin confirmar': se estudian un mes)."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {c["address"].lower(): c["kind"] for c in data.get("cuentas", [])}


def load_cohort() -> list[str]:
    if not COHORT.exists():
        return []
    return [a.lower() for a in json.loads(COHORT.read_text(encoding="utf-8")).get("cuentas", [])]


def refresh_radar() -> dict[str, str]:
    """Vuelve a perfilar las cuentas de la cohorte (fija durante el mes). Si no hay cohorte, la crea
    con las 30 primeras del ranking. Las cuentas solo se cambian en la revisión mensual."""
    from .hft import as_dict, scan
    from .sources.hyperliquid import HyperliquidSource
    cohort = load_cohort()
    profiles = scan(HyperliquidSource(), top=COHORT_SIZE, addresses=cohort or None)
    if not cohort:
        COHORT.parent.mkdir(parents=True, exist_ok=True)
        COHORT.write_text(json.dumps({"desde": datetime.now(COT).strftime("%Y-%m-%d"),
                                      "nota": "Cuentas en estudio durante un mes; se revisan y descartan cada mes.",
                                      "cuentas": [p.address for p in profiles]}, indent=1), encoding="utf-8")
    RADAR.parent.mkdir(parents=True, exist_ok=True)
    RADAR.write_text(json.dumps({"actualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
                                 "cuentas": [as_dict(p) for p in profiles]}, indent=1), encoding="utf-8")
    return {p.address.lower(): p.kind for p in profiles}


def mm_liquidity(source, makers: list[str], coin: str, price: float, band: float = 0.01) -> tuple[float, float] | None:
    """USD en órdenes de compra / venta de los creadores de mercado a ±band del precio.
    Devuelve None si alguna consulta falla (p. ej. límite de la API en plena caída): un fallo NO es
    'liquidez cero' (el 5 nov dio avisos falsos de retiro por eso)."""
    bid = ask = 0.0
    for a in makers:
        try:
            orders = source._info({"type": "openOrders", "user": a}) or []
        except Exception:
            return None
        for o in orders:
            if o.get("coin") != coin:
                continue
            px, sz = float(o["limitPx"]), float(o["sz"])
            if abs(px / price - 1) > band:
                continue
            if o["side"] == "B":
                bid += px * sz
            else:
                ask += px * sz
    return bid, ask


def nearest_zone(state: State, coin: str, up: bool) -> str:
    z = state.zones.get(coin)
    px = state.price.get(coin)
    if not z or not px:
        return ""
    longs, shorts = z
    cand = [s for s in shorts if s.center > px] if up else [l for l in longs if l.center < px]
    if not cand:
        return ""
    zz = min(cand, key=lambda q: abs(q.center - px))
    kind = "cortos" if up else "largos"
    return f" → va hacia el pool de {kind} 25-100x en {zz.center:,.0f} ({abs(zz.center / px - 1):.1%})"


# 13 nov: al móvil solo lo que lleva a decidir (semáforo, planes, posiciones, liquidaciones de Binance).
# El resto se sigue guardando en hft_eventos.jsonl para estudiarlo, pero sin distraer: su dirección no
# acertó más que una moneda al aire (💰 43 %, 🏦 un lado 42 %, 🤖 33–50 %) o ya lo cubre el semáforo.
SILENT = ("retiro-", "empuje-", "compresion-", "ruptura-")


def alert(state: State, key: str, title: str, body: str, data: dict) -> None:
    now = time.time()
    if now - state.last_alert.get(key, 0) < COOLDOWN_S:
        return
    state.last_alert[key] = now
    state.alerts_since_beat += 1
    EVENTS.parent.mkdir(parents=True, exist_ok=True)
    try:
        with EVENTS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": int(now * 1000), "tipo": key, "titulo": title, **data}, ensure_ascii=False) + "\n")
    except PermissionError:
        log.warning("No pude guardar el aviso en %s (archivo abierto)", EVENTS)
    log.warning("%s | %s", title, body)
    topic = os.environ.get("NTFY_TOPIC")
    if topic and not key.startswith(SILENT):
        try:
            from .notify import send_ntfy
            send_ntfy(title, body, "VIGILAR", topic)
        except Exception as exc:
            log.error("ntfy: %s", exc)


HEADER = ["hora_col", "moneda", "precio", "cazador_compra", "cazador_venta", "creador_compra",
          "creador_venta", "otros_compra", "otros_venta", "liq_creadores_compra_1pct", "liq_creadores_venta_1pct",
          "ganadoras_compra", "ganadoras_venta"]


def close_minute(state: State, source, makers: list[str], snap: dict | None = None) -> None:
    """Cierra un minuto. `snap` es el acumulado del minuto, ya separado en el hilo principal para que la
    escucha siga recibiendo mientras esto (que consulta la API) corre en segundo plano."""
    ts = (datetime.now(COT) - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M")   # minuto que se cierra
    if snap is None:
        snap, state.minute = state.minute, {}
    for coin in COINS:
        m = snap.get(coin, {})
        px = state.price.get(coin, 0.0)
        if px:
            state.px_hist[coin].append(px)
        g = lambda k: round(m.get(k, 0.0))
        state.win_hist[coin].append(m.get("ganadoras|compra", 0.0) - m.get("ganadoras|venta", 0.0))
        state.crowd_hist[coin].append(m.get("otros|compra", 0.0) - m.get("otros|venta", 0.0))
        state.leader_hist[coin].append(m.get("lider|compra", 0.0) - m.get("lider|venta", 0.0))
        check_leader(state, coin)
        check_sweep_leader(state, coin)
        grp = state.signal_group
        state.net_hist[coin].append(m.get(f"{grp}|compra", 0.0) - m.get(f"{grp}|venta", 0.0))
        bid = ask = ""
        if px and makers:
            got = mm_liquidity(source, makers, coin, px)
            if got is not None:
                bid, ask = got
                state.book_hist[coin].append(got)
        state.pending.append([ts, coin, px, g("cazador|compra"), g("cazador|venta"), g("creador de mercado|compra"),
                              g("creador de mercado|venta"), g("otros|compra"), g("otros|venta"),
                              round(bid) if bid != "" else "", round(ask) if ask != "" else "",
                              g("ganadoras|compra"), g("ganadoras|venta")])
        check_signals(state, coin)
        check_squeeze(state, coin)
        check_plans(state, coin)
        update_paper(state, coin)
        state.extremes.pop(coin, None)
    flush_rows(state)


HOURLY_CSV = Path("data/hft_cuentas_hora.csv")


def heartbeat(state: State, minutes: int) -> str:
    """Línea de estado para la ventana (y, de vez en cuando, para el móvil) aunque no haya avisos."""
    parts = []
    for coin in COINS:
        hist = list(state.net_hist[coin])[-minutes:]
        net = sum(hist)
        px = state.price.get(coin, 0.0)
        side = "compran" if net > 0 else "venden"
        book = state.book_hist[coin][-1] if state.book_hist[coin] else (0.0, 0.0)
        who = "ganadoras" if state.winners else "cazadores"
        parts.append(f"{coin} {px:,.0f} · {who} {side} neto ${abs(net) / 1e6:.1f}M · creadores "
                     f"${book[0] / 1e6:.1f}M compra / ${book[1] / 1e6:.1f}M venta a ±1 %")
    seen = state.trades_seen - state.trades_at_last_beat
    state.trades_at_last_beat = state.trades_seen
    alerts = state.alerts_since_beat
    state.alerts_since_beat = 0
    line = (f"✓ Funcionando: {seen:,} operaciones en {minutes} min, "
            f"{'sin avisos' if not alerts else f'{alerts} aviso(s)'} | " + " | ".join(parts))
    if getattr(state, "binance", None) is not None:
        line += "\n   " + state.binance.summary(minutes)
    return line


def update_paper(state: State, coin: str) -> None:
    """Cuenta de papel del semáforo: llena órdenes límite, TP1/stop a la entrada, TP2, stop y 48 h."""
    from . import semaforo
    items = getattr(state, "paper", None)
    px = state.price.get(coin)
    if not items or not px:
        return
    hi, lo = state.extremes.get(coin, [px, px])
    changed = False
    for p in items:
        if p.coin != coin or p.status not in ("pendiente", "abierta"):
            continue
        what = semaforo.update(p, hi, lo, int(time.time() * 1000))
        if what:
            changed = True
            if p.filtro:
                alert(state, f"senal-{p.id}-{what[:12]}", f"🚦 {p.setup} {coin} {'CORTO' if p.side == 'short' else 'LARGO'}: {what}",
                      f"Entrada {p.entry:,.0f} · stop {p.stop:,.0f} · ahora {px:,.0f}" + (f" · resultado {p.r:+.2f}R" if p.status == "cerrada" else ""),
                      {"moneda": coin, "precio": px, "setup": p.setup, "id": p.id, "r": p.r})
    if changed:
        try:
            semaforo.save(items)
        except OSError:
            pass


WHALE_LIQ = Path("data/ballenas_liq.jsonl")
WHALE_TOP = 300


def whale_liq_snapshot(points: list, prices: dict[str, float], range_pct: float = 0.15,
                       band_pct: float = 0.005, min_usd: float = 500_000) -> dict:
    """Liquidaciones REALES de las ballenas agrupadas en franjas de 0,5 % a ±15 % del precio: {moneda: [[desde,
    hasta, largos USD, cortos USD, posiciones], ...]} (solo franjas con ≥ $500k)."""
    from .liquidity import build_heatmap
    out = {}
    for coin, px in prices.items():
        if not px:
            continue
        hm = build_heatmap(points, coin, px, range_pct=range_pct, band_pct=band_pct)
        out[coin] = [[round(b.low), round(b.high), round(b.long_usd), round(b.short_usd), b.n]
                     for b in hm.bands if b.total >= min_usd]
    return out


def log_whale_liquidations(state: State, source) -> None:
    """Cada hora: guarda las liquidaciones reales de las 300 cuentas más grandes cerca del precio (26 nov, pedido de
    Juan: el mapa estimado no atrae al precio más que el azar; estas sí son posiciones de verdad y no tienen
    historial, así que se empiezan a guardar para medirlas en un mes)."""
    from .liquidity import collect_liquidations, wallets_to_scan
    try:
        pts = collect_liquidations(source, wallets_to_scan(source, WHALE_TOP))
        snap = whale_liq_snapshot(pts, {c: state.price.get(c, 0.0) for c in COINS})
        WHALE_LIQ.parent.mkdir(parents=True, exist_ok=True)
        with WHALE_LIQ.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": int(time.time() * 1000), "hora_col": datetime.now(COT).strftime("%Y-%m-%d %H:%M"),
                                 "precio": {c: state.price.get(c) for c in COINS}, "franjas": snap}) + "\n")
    except Exception as exc:
        log.error("liquidaciones de ballenas: %s", exc)


def check_lecturas(state: State, source) -> None:
    """Cada hora: mide nuestras lecturas (data/lecturas_nuestras.jsonl, leído de GitHub) y avisa cuando una se
    resuelve. Solo avisa lo resuelto en las últimas 2 h, así un reinicio no repite avisos viejos."""
    from . import lecturas as lx
    from .github_privado import read_file
    try:
        text = read_file("data/lecturas_nuestras.jsonl").decode("utf-8")
    except Exception:
        text = None
    lecs = lx.load(text=text)
    if not lecs:
        return
    now = int(time.time() * 1000)
    desde = min(lx.fecha_ms(x["fecha"]) for x in lecs)
    velas = {}
    for coin in {x.get("moneda", "BTC") for x in lecs}:
        try:
            velas[coin] = source.candles(coin, "1h", desde - 3_600_000, now)
        except Exception as exc:
            log.error("lecturas %s: %s", coin, exc)
    for lec, r in lx.evaluar_todas(lecs, velas, now):
        if r["estado"] in lx.RESUELTAS and now - r["hora_ms"] <= 2 * 3_600_000:
            title, body = lx.aviso(lec, r)
            alert(state, f"lectura-{lec.get('id', lec['fecha'])}", title, body, {"lectura": lec, **r})


def check_semaforo(state: State, source) -> None:
    """Al cerrar cada hora: busca los setups del semáforo en BTC y ETH, aplica el filtro de confirmación y
    los registra en la cuenta de papel. Solo los que pasan el filtro llegan al móvil."""
    from . import semaforo
    from .method.monitor import trading_allowed
    now = int(time.time() * 1000)
    if getattr(state, "paper", None) is None:
        state.paper = semaforo.load()
    for coin in COINS:
        try:
            cs = [c for c in source.candles(coin, "1h", now - 400 * 3_600_000, now) if c.t + 3_600_000 <= now]
        except Exception as exc:
            log.error("semáforo %s: %s", coin, exc)
            continue
        for sig in semaforo.detect_all(cs, state.trend.get(coin, "")):
            conf = confirmation(state, coin)
            ok = semaforo.passes_filter(conf, sig.side) and trading_allowed(now)
            p = semaforo.open_signal(state.paper, sig, coin, now, ok, conf["votos"])
            if not p:
                continue
            short = sig.side == "short"
            t1, t2 = p.level(1), p.level(2)
            alert(state, f"senal-{p.id}", f"🚦 SEÑAL {sig.setup} {coin}: {'CORTO' if short else 'LARGO'}"
                  + ("" if ok else " (no pasa el filtro: solo registro)"),
                  f"{sig.note}\n📋 {'Orden límite' if sig.limit else 'Entrada'} {p.entry:,.0f} · stop {p.stop:,.0f} · "
                  f"TP1 {t1:,.0f} (1R, mitad y stop a la entrada) · TP2 {t2:,.0f} (2R)\n{conf['texto']}",
                  {"moneda": coin, "precio": cs[-1].c, "setup": sig.setup, "filtro": ok, "votos": conf["votos"],
                   "ficha": {"lado": sig.side, "entrada": p.entry, "stop": p.stop, "tp1": t1, "r": 1.0}}
                  ) if ok else log.warning("semáforo (sin filtro) %s %s %s %.0f", sig.setup, coin, sig.side, p.entry)
    try:
        semaforo.save(state.paper)
    except OSError:
        pass


def top_liquidity(snap: dict, n: int = 6) -> list[str]:
    """Cuentas que más liquidez pusieron (órdenes en el libro) en la última hora: respaldo cuando el radar no
    confirma ningún creador de mercado (desde el 12 nov 05:50 la liquidez salía en 0 por eso)."""
    return [a for a, v in sorted(snap.items(), key=lambda kv: -kv[1][4]) if v[4] > 0][:n]


def close_hour(state: State, snap: dict | None = None) -> None:
    """Guarda, por cuenta de la cohorte y hora: operaciones, volumen, cuánto empujó comprando/vendiendo
    (taker) y cuánta liquidez puso (maker). Con un mes de esto se ve quién es más activo y quién mueve el precio."""
    hour = (datetime.now(COT) - timedelta(hours=1)).strftime("%Y-%m-%d %H:00")
    if snap is None:
        snap, state.hourly = state.hourly, {}
    state.top_makers = top_liquidity(snap)
    for addr, kind in state.kinds.items():
        n, usd, tb, ts, mk = snap.get(addr, [0, 0.0, 0.0, 0.0, 0.0])
        state.hour_pending.append([hour, addr, kind, n, round(usd), round(tb), round(ts), round(mk),
                                   state.price.get("BTC", 0.0), state.price.get("ETH", 0.0)])
    try:
        new_file = not HOURLY_CSV.exists()
        HOURLY_CSV.parent.mkdir(parents=True, exist_ok=True)
        with HOURLY_CSV.open("a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new_file:
                w.writerow(["hora_col", "cuenta", "tipo", "operaciones_btc_eth", "usd", "empuja_compra_usd",
                            "empuja_venta_usd", "liquidez_puesta_usd", "precio_btc", "precio_eth"])
            w.writerows(state.hour_pending)
        state.hour_pending = []
    except PermissionError:
        log.warning("El archivo %s está abierto; guardo la hora en memoria.", HOURLY_CSV)


def rotate_old_flow(path: Path | None = None) -> Path | None:
    """Si el CSV del flujo tiene la cabecera de una versión anterior (menos columnas), lo renombra para
    no mezclar formatos y empieza uno nuevo. Devuelve el nombre del archivo guardado."""
    path = path or FLOW_CSV
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        first = fh.readline().strip()
    if first == ",".join(HEADER):
        return None
    old = path.with_name(f"{path.stem}_hasta_{datetime.now(COT):%Y-%m-%d_%H%M}{path.suffix}")
    path.rename(old)
    log.warning("Formato nuevo del flujo (con las cuentas que ganan): el anterior queda en %s", old.name)
    return old


def refresh_winners(state: State) -> None:
    """Cuentas de la cohorte que ganan desde que entraron al estudio (regla de Juan: una buena ballena es
    la que gana). Si falla, conserva las anteriores."""
    from .rendimiento import cohort, last_winners, save, scan, select_winners
    from .sources.hyperliquid import HyperliquidSource
    addresses, desde = cohort(COHORT)
    if not addresses:
        return
    rows = scan(HyperliquidSource(), addresses, desde)
    if not rows:
        return
    previous = state.winners or last_winners()            # al reiniciar, las de la última revisión guardada
    state.winners = select_winners(rows, previous)
    # líder = la que gana con más eficiencia (por cada $10.000 movidos) y mueve de verdad (≥ $1.000M en 30 días).
    # 13 nov: las horas en que 0xfc66 empujó ≥ $1M acertaron la dirección a 4 h en 10 de 12 (+0,43 % de media);
    # el resto de cuentas seguidas, ~50 %.
    # 14 nov: además tiene que ganar en todo su historial (una buena racha de una cuenta perdedora no la hace líder).
    # 26 nov: sin creadores de mercado: el 23 nov la líder pasó a 0xecb6 (El Cambista) y sus "agrega/cobra" son
    # inventario, no dirección; la líder cambiaba cada 6 h entre las dos y los avisos se mezclaban.
    cands = [r for r in rows if r.estudio > 0 and r.historico > 0 and r.volumen_mes >= 1e9 and r.por_10k is not None
             and state.kinds.get(r.cuenta, "") != "creador de mercado"]
    if cands:
        state.leader = max(cands, key=lambda r: r.por_10k).cuenta
    try:
        save(rows, winners=state.winners)
    except OSError:
        pass
    log.warning("Cuentas que ganan en el estudio: %d de %d (la alerta de empuje las sigue a ellas)",
                len(state.winners), len(rows))


def flush_rows(state: State) -> None:
    """Escribe las filas pendientes. Si el archivo está abierto en Excel (Windows lo bloquea), las guarda
    en memoria y lo vuelve a intentar el minuto siguiente: no se pierde nada ni se corta la escucha."""
    if not state.pending:
        return
    try:
        rotate_old_flow()
        new_file = not FLOW_CSV.exists()
        FLOW_CSV.parent.mkdir(parents=True, exist_ok=True)
        with FLOW_CSV.open("a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new_file:
                w.writerow(HEADER)
            w.writerows(state.pending)
        state.pending = []
        state.warned_locked = False
    except PermissionError:
        if not state.warned_locked:
            log.warning("El archivo %s está abierto (¿en Excel?). Sigo escuchando y guardo los datos en "
                        "memoria; se escribirán cuando lo cierres.", FLOW_CSV)
            state.warned_locked = True


def check_signals(state: State, coin: str) -> None:
    hist = list(state.net_hist[coin])
    px = state.price.get(coin, 0.0)
    if len(hist) >= 60:
        five = sum(hist[-5:])
        base = [sum(hist[i:i + 5]) for i in range(0, len(hist) - 5)]
        sd = statistics.pstdev(base) or 1.0
        z = (five - statistics.fmean(base)) / sd
        if abs(z) >= Z_PUSH and abs(five) >= MIN_PUSH_USD:
            up = five > 0
            side = "COMPRAN" if up else "VENDEN"
            icon = "💰" if state.winners else "🤖"
            # Sin ficha desde el 10 nov (decisión de Juan): la dirección del aviso 💰 acertó 43 % a 60 min
            # (21 casos). Queda como información; las fichas van en las rupturas de compresión.
            card_text, card = "", None
            fresh = time.time() - state.last_alert.get(f"empuje-{coin}-{side}", 0) >= COOLDOWN_S
            action = winners_action(state, coin, up) if state.winners and fresh else None
            if action:
                card_text = f"\n{action['texto']}" + card_text
            alert(state, f"empuje-{coin}-{side}", f"{icon} {coin}: {state.signal_name} {side} agresivo",
                  f"Flujo neto 5 min ${five / 1e6:+.1f}M ({z:+.1f}σ) a {px:,.0f}{nearest_zone(state, coin, up)}"
                  f"{card_text}",
                  {"moneda": coin, "precio": px, "flujo_5m": five, "z": z, "grupo": state.signal_group,
                   **({"ficha": card} if card else {}),
                   **({"abren_usd": action["abren"], "cierran_usd": action["cierran"]} if action else {})})
    book = list(state.book_hist[coin])
    if len(book) >= 15:
        avg_bid = statistics.fmean(b for b, _ in book[:-1])
        avg_ask = statistics.fmean(a for _, a in book[:-1])
        bid, ask = book[-1]
        for side_name, now_v, avg_v, up in (("compras", bid, avg_bid, False), ("ventas", ask, avg_ask, True)):
            if avg_v >= MIN_BOOK_USD and now_v < PULL_RATIO * avg_v:
                alert(state, f"retiro-{coin}-{side_name}", f"🏦 {coin}: los creadores de mercado retiran {side_name}",
                      f"Liquidez a ±1 %: ${now_v / 1e6:.2f}M frente a ${avg_v / 1e6:.2f}M de media, a {px:,.0f}"
                      f"{nearest_zone(state, coin, up)} (camino libre {'arriba' if up else 'abajo'})",
                      {"moneda": coin, "precio": px, "ahora": now_v, "media": avg_v, "lado": side_name})


def winners_action(state: State, coin: str, up: bool, minutes: int = 6) -> dict | None:
    """¿Las cuentas que ganan ABREN posición en esa dirección o solo CIERRAN la contraria? No es lo mismo:
    el 9 nov a las 12:08 el aviso "venden $22,5M" fue una sola cuenta cerrando largos (salir no es apostar
    a la baja). Consulta sus operaciones agresivas de los últimos minutos."""
    source = getattr(state, "source", None)
    if source is None:
        return None
    since = int(time.time() * 1000) - minutes * 60_000
    side = "B" if up else "A"
    opening = "Open Long" if up else "Open Short"
    closing = "Close Short" if up else "Close Long"
    abren = cierran = 0.0
    cuentas = 0
    for a in state.winners:
        try:
            fills = source._info({"type": "userFillsByTime", "user": a, "startTime": since, "aggregateByTime": True}) or []
        except Exception:
            continue
        mine = [f for f in fills if f.get("coin") == coin and f.get("crossed") and f.get("side") == side]
        if mine:
            cuentas += 1
        for f in mine:
            usd = float(f["px"]) * float(f["sz"])
            if f.get("dir") == opening:
                abren += usd
            elif f.get("dir") == closing:
                cierran += usd
    if not abren and not cierran:
        return None
    verbo, contra = ("abren largos", "cierran cortos") if up else ("abren cortos", "cierran largos")
    if abren >= cierran:
        texto = f"🔎 {cuentas} cuenta(s): {verbo} ${abren / 1e6:.1f}M (apuestan a {'subir' if up else 'bajar'})"
        if cierran:
            texto += f" y {contra} ${cierran / 1e6:.1f}M"
    else:
        texto = (f"🔎 {cuentas} cuenta(s): sobre todo {contra} ${cierran / 1e6:.1f}M (salen de su posición, no "
                 f"apuestan a {'subir' if up else 'bajar'}: señal más débil)")
        if abren:
            texto += f"; {verbo} ${abren / 1e6:.1f}M"
    return {"texto": texto, "abren": round(abren), "cierran": round(cierran)}


CARD_MIN_R = 1.5          # la ficha solo propone la operación si el objetivo paga al menos 1,5 veces el riesgo
CARD_STOP_PAD = 0.0015    # stop un 0,15 % más allá del extremo de los últimos 30 minutos
CARD_LOOKBACK = 30
CARD_TP_FRONT = 0.004     # TP1 un 0,4 % antes del centro del pool: los barridos se quedan cortos del núcleo
                          # (vie 6 nov: mínimo 74.842 con núcleo 74.711; dom 8 nov: 73.457 con pool ~73.2xx)


def trade_card(state: State, coin: str, up: bool, now_ms: int | None = None) -> tuple[str, dict | None]:
    """Operación ya armada para el aviso de las cuentas que ganan (la ventaja es de ~2 minutos: no hay
    tiempo de calcular). Reglas de Juan: solo a favor de la tendencia, no viernes/sábado, stop fuera del
    pool (más allá del extremo reciente), objetivo en el siguiente pool de liquidez que pague ≥ 1,5R,
    asegurar en TP1 y dejar correr. Devuelve (texto para el aviso, datos para medirla después)."""
    from .method.monitor import trading_allowed
    px = state.price.get(coin, 0.0)
    trend = state.trend.get(coin, "")
    side = "LARGO" if up else "CORTO"
    if not px:
        return "", None
    if not trading_allowed(now_ms if now_ms is not None else int(time.time() * 1000)):
        return "\n📋 Ahora no se opera (viernes desde las 12 pm, sábado y domingo hasta la 1 pm).", None
    if trend and trend != ("ALCISTA" if up else "BAJISTA"):
        return (f"\n⚠ Contra la tendencia ({trend.lower()}): no abrir {side.lower()}. Si tienes una posición a "
                f"favor de la tendencia, asegura ganancias."), None
    hist = list(state.px_hist[coin])[-CARD_LOOKBACK:] or [px]
    stop = min(hist) * (1 - CARD_STOP_PAD) if up else max(hist) * (1 + CARD_STOP_PAD)
    risk = abs(px - stop)
    z = state.zones.get(coin)
    pools = sorted((s.center for s in z[1] if s.center > px), key=lambda c: c - px) if z and up else \
        sorted((l.center for l in z[0] if l.center < px), key=lambda c: px - c) if z else []
    pools = [c * (1 - CARD_TP_FRONT) if up else c * (1 + CARD_TP_FRONT) for c in pools]
    target = next((c for c in pools if risk and abs(c - px) / risk >= CARD_MIN_R), None)
    if not risk or target is None:
        best = f" (el pool más cercano paga {abs(pools[0] - px) / risk:.1f}R)" if pools and risk else ""
        return f"\n📋 Sin operación: ningún pool paga ≥ {CARD_MIN_R}R con el stop en {stop:,.0f}{best}.", None
    r = abs(target - px) / risk
    card = {"lado": "long" if up else "short", "entrada": round(px, 2), "stop": round(stop, 2),
            "tp1": round(target, 2), "r": round(r, 2)}
    return (f"\n📋 FICHA {side} {coin}: entrada ~{px:,.0f} · stop {stop:,.0f} · TP1 {target:,.0f} ({r:.1f}R) · "
            f"en TP1 asegura y deja correr con stop en la entrada."), card


SQUEEZE_RANGE = 0.004       # 60 min con rango < 0,4 %: el precio se comprime (se gesta un movimiento)
SQUEEZE_COOLDOWN_S = 3 * 3600


WATCH_LOCAL = Path("data/vigilar.json")


def load_watch() -> list[dict]:
    """Planes a vigilar: primero de GitHub (así se añaden sin reiniciar), si no, el archivo local."""
    from .github_privado import read_file
    try:
        data = json.loads(read_file("data/vigilar.json").decode("utf-8"))
    except Exception:
        try:
            data = json.loads(WATCH_LOCAL.read_text(encoding="utf-8"))
        except Exception:
            return []
    now = datetime.now(COT).strftime("%Y-%m-%d %H:%M")
    return [p for p in data.get("planes", []) if p.get("caduca", "9999") > now]


def coordinates(conf: dict, short: bool) -> tuple[bool, str]:
    """¿Todo coordina con la operación? Confirmación a favor con al menos 3 votos netos y que la mayoría
    (empuje del público o sobreapalancamiento) esté del lado contrario, que es el combustible."""
    sign = -1 if short else 1
    net = conf.get("puntaje", conf["total"]) * sign          # votos pesados por su acierto medido
    crowd = conf["votos"].get("público", 0) * sign > 0 or conf["votos"].get("mayoría", 0) * sign > 0
    whales = conf["votos"].get("ballenas", 0) * sign > 0
    ok = net >= 2.0 and crowd
    falta = [x for x, cond in (("puntaje ≥ 2", net >= 2.0), ("la mayoría del lado contrario", crowd),
                               ("ballenas a favor", whales)) if not cond]
    return ok, ("✅ TODO COORDINA" if ok else "⚠ NO todo coordina (falta: " + ", ".join(falta) + ")")


MAX_BEYOND_TRIGGER = 0.0015  # regla del 11 nov: cierre > 0,15 % más allá del gatillo → orden límite en el gatillo


def channel_location(state: State, coin: str, px: float) -> tuple[float | None, str]:
    """Dónde está el precio dentro del canal de 1H (0 = suelo, 1 = techo). Regla del 11 nov: el corto se
    toma en la parte alta de la estructura y el largo en la baja, nunca al revés (lección del K3)."""
    ch = state.channel.get(coin)
    if not ch or ch[1] <= ch[0]:
        return None, ""
    pos = (px - ch[0]) / (ch[1] - ch[0])
    zona = "parte ALTA" if pos >= 0.6 else "parte BAJA" if pos <= 0.4 else "mitad"
    return pos, f"Ubicación: {zona} del canal de 1H ({pos * 100:.0f} %; suelo {ch[0]:,.0f}, techo {ch[1]:,.0f})"


def check_plans(state: State, coin: str, hour_close: bool = False, closed: tuple = ()) -> None:
    """Vigila los planes de `vigilar.json`: avisa al llegar a la zona, al barrer el pool y, al cerrar la vela
    del plan (`intervalo`: 15m o 1h), si se activa (cierre al otro lado del gatillo tras el barrido) o se anula
    (supera el stop). Reglas del 11 nov: si el cierre queda más de 0,15 % más allá del gatillo, no se
    entra a mercado: orden límite en el gatillo; y se dice si la entrada está en la parte alta o baja del
    canal. Cada aviso trae la confirmación del radar y si todo coordina."""
    px = state.price.get(coin)
    if not px:
        return
    hi_px, lo_px = state.extremes.get(coin, [px, px])
    closed = set(closed) | ({"1h", "15m"} if hour_close else set())
    for p in getattr(state, "watch", []):
        if p.get("moneda") != coin:
            continue
        name, short = p["plan"], p.get("lado") == "short"
        if p.get("posicion"):                       # operación ya abierta: proteger y seguir
            check_position(state, coin, p, px, short, hi_px, lo_px)
            continue
        if p.get("limite"):                         # orden límite (p. ej. vender el rebote al 50 %)
            stl = state.watch_state.setdefault(name + "-limite", {"llena": False, "fin": False})
            if stl["fin"]:
                continue
            if not stl["llena"]:
                if (hi_px >= p["limite"]) if short else (lo_px <= p["limite"]):
                    stl["llena"] = True
                    conf = confirmation(state, coin)
                    ok, verdict = coordinates(conf, short)
                    alert(state, f"plan-{name}-llena", f"✅ {name} {coin}: se llenó la orden límite en {p['limite']:,.0f}",
                          f"{'CORTO' if short else 'LARGO'} {p['limite']:,.0f} · stop {p['stop']:,.0f} · TP1 {p['tp1']:,.0f}\n"
                          f"{conf['texto']}\n{verdict}",
                          {"moneda": coin, "precio": px, "plan": name, "coordina": ok, "votos": conf["votos"],
                           "ficha": {"lado": p.get("lado"), "entrada": p["limite"], "stop": p["stop"], "tp1": p["tp1"], "r": 1.0}})
                elif (lo_px <= p["tp1"]) if short else (hi_px >= p["tp1"]):
                    stl["fin"] = True
                    alert(state, f"plan-{name}-sinllenar", f"⌛ {name} {coin}: se fue sin volver a la orden límite",
                          "No se entra: no se persigue.", {"moneda": coin, "precio": px, "plan": name})
                continue
            risk = abs(p["stop"] - p["limite"])
            pos = {"plan": name, "entrada": p["limite"], "stop": p["stop"], "tp1": p["tp1"],
                   "asegurar": p["limite"] - 0.5 * risk if short else p["limite"] + 0.5 * risk}
            check_position(state, coin, pos, px, short, hi_px, lo_px)
            continue
        st = state.watch_state.setdefault(name, {"barrido": False, "fin": False, "extremo": 0.0, "limite": False})
        if st["fin"]:
            continue
        lo, hi = p["zona"]
        iv = p.get("intervalo", "1h")
        beyond_stop = hi_px >= p["stop"] if short else lo_px <= p["stop"]
        conf = confirmation(state, coin)
        ok, verdict = coordinates(conf, short)
        pos, loc = channel_location(state, coin, px)
        bad_loc = pos is not None and ((short and pos < 0.4) or (not short and pos > 0.6))
        if bad_loc:
            ok = False
            verdict = verdict.replace("✅ TODO COORDINA", "⚠ NO todo coordina (falta: ubicación)")
            if "falta:" in verdict and "ubicación" not in verdict:
                verdict = verdict.replace(")", ", ubicación)")
        info = f"\n{conf['texto']}" + (f"\n{loc}" if loc else "") + f"\n{verdict}"
        if beyond_stop and not p.get("solo_vigilar"):
            st["fin"] = True
            alert(state, f"plan-{name}-anulado", f"❌ {name} {coin}: anulado, el precio superó el stop {p['stop']:,.0f}",
                  f"Precio {px:,.0f}. No entrar.", {"moneda": coin, "precio": px, "plan": name})
            continue
        if lo <= px <= hi and not st["limite"]:
            alert(state, f"plan-{name}-zona", f"👀 {name} {coin}: el precio está en la zona {lo:,.0f}–{hi:,.0f}",
                  f"Precio {px:,.0f}. Esperar el barrido de {p['barrido']:,.0f} y el cierre de {iv} "
                  f"{'bajo' if short else 'sobre'} {p['gatillo']:,.0f}.{info}",
                  {"moneda": coin, "precio": px, "plan": name, "coordina": ok, "votos": conf["votos"]})
        swept = hi_px >= p["barrido"] if short else lo_px <= p["barrido"]
        if swept and not st["barrido"]:
            st["barrido"] = True
            alert(state, f"plan-{name}-barrido", f"🧹 {name} {coin}: barrió {p['barrido']:,.0f}",
                  f"Precio {px:,.0f}. Ahora falta el cierre de {iv} {'bajo' if short else 'sobre'} {p['gatillo']:,.0f}.{info}",
                  {"moneda": coin, "precio": px, "plan": name, "coordina": ok, "votos": conf["votos"]})
        if st["barrido"]:
            st["extremo"] = max(st["extremo"], hi_px) if short else (min(st["extremo"], lo_px) if st["extremo"] else lo_px)
        if p.get("solo_vigilar"):                 # zona de seguimiento: solo avisa, no activa operación
            continue

        def activate(entry: float, how: str) -> None:
            st["fin"] = True
            risk = abs(p["stop"] - entry)
            r = abs(entry - p["tp1"]) / risk if risk else 0
            alert(state, f"plan-{name}-activado", f"{'✅' if ok else '⚠'} {name} {coin} ACTIVADO: {how}",
                  f"📋 {'CORTO' if short else 'LARGO'} ~{entry:,.0f} · stop {p['stop']:,.0f} · TP1 {p['tp1']:,.0f} ({r:.1f}R) · "
                  f"en TP1 asegura la mitad y stop a la entrada.{info}",
                  {"moneda": coin, "precio": px, "plan": name, "coordina": ok, "votos": conf["votos"],
                   "ficha": {"lado": p.get("lado"), "entrada": entry, "stop": p["stop"], "tp1": p["tp1"], "r": round(r, 2)}})

        if st["limite"]:                          # orden límite esperando que vuelva al gatillo
            if (hi_px >= p["gatillo"]) if short else (lo_px <= p["gatillo"]):
                activate(p["gatillo"], f"se llenó la orden límite en {p['gatillo']:,.0f}")
            elif (lo_px <= p["tp1"]) if short else (hi_px >= p["tp1"]):
                st["fin"] = True
                alert(state, f"plan-{name}-sinllenar", f"⌛ {name} {coin}: se fue al TP1 sin volver a la entrada",
                      "No se entró: no se persigue.", {"moneda": coin, "precio": px, "plan": name})
            continue
        if iv in closed and st["barrido"] and (px < p["gatillo"] if short else px > p["gatillo"]):
            far = abs(px - p["gatillo"]) / p["gatillo"] > MAX_BEYOND_TRIGGER
            if far:
                st["limite"] = True
                alert(state, f"plan-{name}-limite", f"⏳ {name} {coin}: confirmado, pero lejos de la entrada",
                      f"Cierre de {iv} en {px:,.0f}, a {abs(px - p['gatillo']) / p['gatillo'] * 100:.2f} % del gatillo "
                      f"(barrido hasta {st['extremo']:,.0f}). No entrar a mercado: orden límite de {'venta' if short else 'compra'} en "
                      f"{p['gatillo']:,.0f}.{info}",
                      {"moneda": coin, "precio": px, "plan": name, "coordina": ok, "votos": conf["votos"]})
            else:
                activate(px, f"cierre de {iv} en {px:,.0f}")


def check_position(state: State, coin: str, p: dict, px: float, short: bool,
                   hi_px: float | None = None, lo_px: float | None = None) -> None:
    """Seguimiento de una operación abierta (regla de Juan: primero asegurar en el precio de entrada):
    🔒 al llegar a `asegurar` → subir el stop a la entrada; 🎯 TP1 → cerrar la mitad; ❌ stop."""
    name = p["plan"]
    st = state.watch_state.setdefault(name, {"asegurado": False, "tp1": False, "fin": False})
    if st["fin"]:
        return
    hi_px = px if hi_px is None else hi_px
    lo_px = px if lo_px is None else lo_px
    better = (lambda lvl: lo_px <= lvl) if short else (lambda lvl: hi_px >= lvl)     # mechas incluidas
    worse = (lambda lvl: hi_px >= lvl) if short else (lambda lvl: lo_px <= lvl)
    stop = p["entrada"] if st["asegurado"] else p["stop"]
    conf = confirmation(state, coin)
    info = f"\n{conf['texto']}"
    if worse(stop):
        st["fin"] = True
        alert(state, f"pos-{name}-stop", f"{'⚪' if st['asegurado'] else '❌'} {name} {coin}: tocó el stop {stop:,.0f}",
              f"Precio {px:,.0f}. {'Sale en cero (ya estaba asegurada).' if st['asegurado'] else 'Pérdida de 1R.'}",
              {"moneda": coin, "precio": px, "plan": name})
        return
    if not st["asegurado"] and p.get("asegurar") and better(p["asegurar"]):
        st["asegurado"] = True
        alert(state, f"pos-{name}-asegurar", f"🔒 {name} {coin}: mueve el stop a la entrada {p['entrada']:,.0f}",
              f"Precio {px:,.0f}: la operación ya no puede perder. TP1 en {p['tp1']:,.0f}.{info}",
              {"moneda": coin, "precio": px, "plan": name, "votos": conf["votos"]})
    if not st["tp1"] and better(p["tp1"]):
        st["tp1"] = True
        st["asegurado"] = True
        alert(state, f"pos-{name}-tp1", f"🎯 {name} {coin}: TP1 {p['tp1']:,.0f}",
              f"Precio {px:,.0f}: cierra la mitad y deja el stop en la entrada {p['entrada']:,.0f}. El resto corre.{info}",
              {"moneda": coin, "precio": px, "plan": name, "votos": conf["votos"]})


CROWD_MIN = 2_000_000
LEADER_MIN = 1_000_000     # la líder empujando ≥ $1M en 60 min (10 de 12 a 4 h, 4–12 nov)
CROWDED_LONG = 2.0       # cuentas de Binance: ≥ 2 largos por corto y funding positivo = la mayoría cargada de largos
CROWDED_SHORT = 0.8


def confirmation(state: State, coin: str) -> dict:
    """Junta lo que el radar mide y ha mostrado ventaja (idea de Juan, 10 nov): tendencia, lo que hace la
    mayoría (el público empuja en contra del movimiento que viene: 12 de 14 casos), las ballenas que ganan
    (su posición y si aumentan), Binance (interés abierto y largos/cortos de las cuentas) y el imán de
    liquidez. Cada pieza vota −1 (bajista), +1 (alcista) o 0. Devuelve votos, total y texto."""
    votos: dict[str, int] = {}
    det: list[str] = []
    tr = state.trend.get(coin, "")
    if tr:
        votos["tendencia"] = -1 if tr == "BAJISTA" else 1
        det.append(f"tendencia {tr.lower()}")
    crowd = sum(list(state.crowd_hist.get(coin, []))[-30:])
    if abs(crowd) >= CROWD_MIN:
        votos["público"] = -1 if crowd > 0 else 1
        det.append(f"el público {'compra' if crowd > 0 else 'vende'} ${abs(crowd) / 1e6:.1f}M (combustible "
                   f"{'abajo' if crowd > 0 else 'arriba'})")
    lead = sum(list(state.leader_hist.get(coin, []))[-60:])
    if abs(lead) >= LEADER_MIN:
        votos["líder"] = 1 if lead > 0 else -1
        det.append(f"la cuenta líder {'compra' if lead > 0 else 'vende'} agresivo ${abs(lead) / 1e6:.1f}M en 1 h")
    wp = list(state.whale_pos.get(coin, []))
    if wp:
        now_v = wp[-1][1]
        old_v = wp[0][1]
        if abs(now_v) >= 1_000_000:
            votos["ballenas"] = -1 if now_v < 0 else 1
            change = abs(now_v) - abs(old_v)
            trend_txt = "aumentan" if change > 0.05 * abs(old_v or 1) else "reducen" if change < -0.05 * abs(old_v or 1) else "mantienen"
            det.append(f"las que ganan en {'corto' if now_v < 0 else 'largo'} ${abs(now_v) / 1e6:.1f}M ({trend_txt})")
    rows = (getattr(getattr(state, "binance", None), "recent", {}) or {}).get(coin, [])[-60:]
    if len(rows) >= 30 and rows[0][6] and rows[-1][6]:
        oi = rows[-1][6] / rows[0][6] - 1
        if oi > 0.003:                           # 13 nov: se abren posiciones → combustible para bajar (79 % a 4 h)
            votos["interés abierto"] = -1
            det.append(f"interés abierto Binance {oi * 100:+.1f} % en 1 h (combustible)")
    if rows:
        from .pesos import LIQ_MIN
        liq = sum(r[8] or 0 for r in rows)
        if liq >= LIQ_MIN.get(coin, 5_000_000):  # 13 nov: tras liquidar largos el precio frena o rebota
            votos["liquidaciones"] = 1
            det.append(f"Binance liquidó largos ${liq / 1e6:.1f}M en 1 h (freno: no vender aquí)")
    if rows:
        lc = next((r[11] for r in reversed(rows) if r[11] != ""), None)
        fund = rows[-1][7]
        if lc is not None and lc >= CROWDED_LONG and fund > 0:
            votos["mayoría"] = -1
            det.append(f"la mayoría sobreapalancada en largos ({lc:.2f} largos por corto, funding +)")
        elif lc is not None and lc <= CROWDED_SHORT and fund < 0:
            votos["mayoría"] = 1
            det.append(f"la mayoría sobreapalancada en cortos ({lc:.2f} largos por corto, funding −)")
    z = state.zones.get(coin)
    px = state.price.get(coin)
    if z and px:
        below = sum(l.usd for l in z[0] if px * 0.97 <= l.center < px)
        above = sum(s.usd for s in z[1] if px < s.center <= px * 1.03)
        if below > 1.5 * above or above > 1.5 * below:
            votos["imán"] = -1 if below > above else 1
            det.append(f"imán de liquidez {'abajo' if below > above else 'arriba'}")
    total = sum(votos.values())
    n = len(votos)
    # 13 nov: cada voto pesa según su acierto medido con los datos (data/pesos.json, se recalcula cada noche)
    from .pesos import for_regime
    allp = getattr(state, "pesos", None) or {}
    reg = state.regime.get(coin, "") if hasattr(state, "regime") else ""
    pesos = for_regime(allp, reg, getattr(state, "pesos_full", None)) if "todos" in allp else allp
    puntaje = round(sum(v * pesos.get(k, 1.0) for k, v in votos.items()), 2)
    if puntaje < 0:
        txt = f"🎯 Confirmación BAJISTA {sum(v < 0 for v in votos.values())}/{n} · puntaje {puntaje:+.1f}"
    elif puntaje > 0:
        txt = f"🎯 Confirmación ALCISTA {sum(v > 0 for v in votos.values())}/{n} · puntaje {puntaje:+.1f}"
    else:
        txt = f"🎯 Sin confirmación (0 de {n})"
    return {"votos": votos, "total": total, "puntaje": puntaje, "n": n,
            "texto": txt + (": " + "; ".join(det) if det else "")}


def check_leader(state: State, coin: str) -> None:
    """🐋 Aviso cuando la cuenta líder empuja fuerte (≥ $1M agresivo en 60 min): es una cuenta que casi
    siempre pone órdenes en el libro; si de pronto compra o vende a mercado, tiene prisa. Medido: 10 de 12
    horas así acertaron la dirección a 4 h (no a 1 h: 7 de 14). Se guarda con la confirmación para medirlo."""
    lead = sum(list(state.leader_hist.get(coin, []))[-60:])
    if abs(lead) < LEADER_MIN or not state.leader:
        return
    up = lead > 0
    px = state.price.get(coin, 0.0)
    conf = confirmation(state, coin)
    alert(state, f"lider-{coin}-{'compra' if up else 'vende'}",
          f"🐋 {coin}: la cuenta líder {'COMPRA' if up else 'VENDE'} agresivo ${abs(lead) / 1e6:.1f}M en 1 h",
          f"A {px:,.0f}. Cuando esta cuenta empuja así, la dirección se ha cumplido a 4 h en 10 de 12 casos "
          f"(no en la hora siguiente). No es entrada por sí sola: mira la zona y el semáforo.\n{conf['texto']}",
          {"moneda": coin, "precio": px, "lider": state.leader, "empuje_60m": round(lead), "votos": conf["votos"]})


def check_sweep_leader(state: State, coin: str) -> None:
    """Registro (no suena): barrido de un pool 100x + la cuenta líder empujando hacia el otro lado. Va a la
    cuenta de papel con filtro=False para medirlo antes de mandarlo al móvil (Juan, 14 nov)."""
    from . import semaforo
    px = state.price.get(coin)
    if not px:
        return
    now = int(time.time() * 1000)
    hi, lo = state.extremes.get(coin, [px, px])
    sweeps = state.sweeps.setdefault(coin, {})
    semaforo.record_sweep(sweeps, state.zones.get(coin), hi, lo, now)
    if not state.leader:
        return
    lead = sum(list(state.leader_hist.get(coin, []))[-60:])
    sig = semaforo.detect_sweep_leader(sweeps, lead, px, now, LEADER_MIN)
    if not sig:
        return
    if getattr(state, "paper", None) is None:
        state.paper = semaforo.load()
    conf = confirmation(state, coin)
    trend = state.trend.get(coin, "")
    sig.note += f" · tendencia {trend.lower() or '?'}"
    p = semaforo.open_signal(state.paper, sig, coin, now, False, conf["votos"])
    if p:
        log.warning("registro %s %s %s %.0f stop %.0f", sig.setup, coin, sig.side, p.entry, p.stop)
        try:
            semaforo.save(state.paper)
        except OSError:
            pass


def morning_map(state: State) -> str:
    """☕ Mapa de la mañana (13 nov, idea de Juan: "la noticia es la chispa; hay que usarla a favor de la
    liquidez"). De lunes a viernes, BTC+ETH 1H ~208 días: entre las 8 y las 11 (Colombia) el precio barre el
    máximo o el mínimo de 24 h en el 33–36 % de las horas (frente a 8–15 % el resto del día) y concentra la
    mayoría de los barridos grandes (> 1,5 %). Antes de esa ventana: dónde está la liquidez a cada lado,
    hacia qué lado está cargada la mayoría y la confirmación del radar."""
    lines = []
    for coin in COINS:
        px = state.price.get(coin)
        z = state.zones.get(coin)
        if not px or not z:
            continue
        below = sorted((l for l in z[0] if l.center < px), key=lambda l: px - l.center)
        above = sorted((s_ for s_ in z[1] if s_.center > px), key=lambda s_: s_.center - px)
        b = below[0] if below else None
        a = above[0] if above else None
        side = ""
        if a and b:
            side = ("abajo (largos)" if b.usd > 1.3 * a.usd else "arriba (cortos)" if a.usd > 1.3 * b.usd else "parejo")
        conf = confirmation(state, coin)
        lines.append(f"{coin} {px:,.0f} · abajo: largos {b.center:,.0f} (${b.usd / 1e6:,.0f}M, {(1 - b.center / px) * 100:.1f} %)"
                     if b else f"{coin} {px:,.0f} · abajo: sin pool cercano")
        lines[-1] += (f" · arriba: cortos {a.center:,.0f} (${a.usd / 1e6:,.0f}M, {(a.center / px - 1) * 100:.1f} %)"
                      if a else " · arriba: sin pool cercano")
        if side:
            lines.append(f"   Más cargado: {side}. {conf['texto']}")
    try:
        from . import calendario
        lines.append(calendario.describe(calendario.events_for(getattr(state, "calendar", {}) or {},
                                                               datetime.now(COT).date())))
    except Exception:
        pass
    lines.append("Ventana de barridos: 8:00–11:00 (datos de EE. UU. 8:30, apertura 9:30). Plan: no entrar antes; "
                 "si barre un pool y vuelve dentro, orden límite en el nivel barrido a favor de la tendencia.")
    return "\n".join(lines)


def check_squeeze(state: State, coin: str) -> None:
    """Aviso 🗜 cuando el precio lleva 60 minutos apretado (como el triángulo del 9 nov), con lo que hacen
    las cuentas mientras tanto: así se ve quién se posiciona antes de la ruptura. `copytrading episodios`
    mide después hacia dónde rompió cada compresión y qué se repite antes de cada lado."""
    hist = list(state.px_hist[coin])
    if len(hist) < 60:
        return
    rng = max(hist) / min(hist) - 1
    if rng >= SQUEEZE_RANGE or time.time() - state.last_alert.get(f"compresion-{coin}", 0) < SQUEEZE_COOLDOWN_S:
        return
    px = hist[-1]
    win = list(state.win_hist.get(coin, []))[-30:] if hasattr(state, "win_hist") else []
    wnet = sum(win)
    book = list(state.book_hist[coin])
    lib = ""
    if len(book) >= 10:
        now_b, now_a = book[-1]
        avg_b = statistics.fmean(b for b, _ in book[:-1]) or 1
        avg_a = statistics.fmean(a for _, a in book[:-1]) or 1
        lib = f" · libro de los creadores: compras ×{now_b / avg_b:.1f}, ventas ×{now_a / avg_a:.1f} de lo normal"
    crowd = sum(list(state.crowd_hist.get(coin, []))[-30:])
    oi_txt = ""
    rows = (getattr(getattr(state, "binance", None), "recent", {}) or {}).get(coin, [])[-30:]
    if len(rows) >= 2 and rows[0][6] and rows[-1][6]:
        oi_txt = f" · interés abierto Binance {(rows[-1][6] / rows[0][6] - 1) * 100:+.2f} % en 30 min"
    hint = ""
    if abs(crowd) >= 2_000_000:          # biblioteca de episodios (10 nov): el público suele estar del lado equivocado
        hint = (f"\n👥 El público {'COMPRA' if crowd > 0 else 'VENDE'} agresivo ${abs(crowd) / 1e6:.1f}M en 30 min{oi_txt}: "
                f"antes de las caídas fuertes solía comprar y antes de las subidas, vender → ojo ruptura "
                f"{'ABAJO' if crowd > 0 else 'ARRIBA'}")
    elif oi_txt:
        hint = f"\n👥 Público equilibrado{oi_txt}"
    conf = confirmation(state, coin)
    up, down = nearest_zone(state, coin, True), nearest_zone(state, coin, False)
    who = (f"las que ganan {'compran' if wnet > 0 else 'venden'} neto ${abs(wnet) / 1e6:.1f}M en 30 min"
           if state.winners and wnet else "las que ganan quietas")
    alert(state, f"compresion-{coin}", f"🗜 {coin}: precio comprimido (se gesta un movimiento)",
          f"Rango 60 min {rng * 100:.2f} % en {px:,.0f} · {who}{lib}{hint}\n{conf['texto']}\nArriba{up or ': sin pool cercano'}\n"
          f"Abajo{down or ': sin pool cercano'}\nNo entrar en la ruptura: esperar la zona del plan.",
          {"moneda": coin, "precio": px, "rango": rng, "ganadoras_30m": wnet, "publico_30m": round(crowd),
           "confirmacion": conf["total"], "votos": conf["votos"]})


BOX_BARS = 12            # caja = últimas 12 velas de 1H
BOX_PCT = 0.2            # "comprimida" = su rango está entre el 20 % más estrecho del historial


def compression_break(candles_1h: list, trend: str, n: int = BOX_BARS, pct: float = BOX_PCT) -> dict | None:
    """¿La última vela de 1H CERRADA rompe una caja comprimida a favor de la tendencia? (idea de Juan, 10 nov:
    "hay estructuras que se repiten; se veía claro el short"). Estudio BTC/ETH/SOL 1H, ~208 días: rupturas a
    favor de la tendencia 156 casos, +0,11R (TP 1R, 54 % aciertos) a +0,17R (TP 1,5R) por operación antes de
    comisiones; en contra ~0R. Devuelve la ficha (entrada al cierre, stop al otro lado de la caja)."""
    if len(candles_1h) < n + 200 or trend not in ("ALCISTA", "BAJISTA"):
        return None
    ranges = []
    for i in range(n, len(candles_1h)):
        w = candles_1h[i - n:i]
        ranges.append(max(k.h for k in w) / min(k.l for k in w) - 1)
    thr = sorted(ranges)[int(len(ranges) * pct)]
    box = candles_1h[-n - 1:-1]
    last = candles_1h[-1]
    hi, lo = max(k.h for k in box), min(k.l for k in box)
    if hi / lo - 1 > thr:
        return None
    if trend == "BAJISTA" and last.c < lo:
        stop = hi * 1.001
        return {"lado": "short", "entrada": last.c, "stop": round(stop, 2), "caja": (lo, hi),
                "tp1": round(last.c - (stop - last.c), 2), "tp2": round(last.c - 2 * (stop - last.c), 2)}
    if trend == "ALCISTA" and last.c > hi:
        stop = lo * 0.999
        return {"lado": "long", "entrada": last.c, "stop": round(stop, 2), "caja": (lo, hi),
                "tp1": round(last.c + (last.c - stop), 2), "tp2": round(last.c + 2 * (last.c - stop), 2)}
    return None


def check_breakouts(state: State, source) -> None:
    """Al cerrar cada hora: aviso 📉/📈 si BTC o ETH rompen una compresión de 1H a favor de la tendencia."""
    from .method.monitor import trading_allowed
    now = int(time.time() * 1000)
    if not trading_allowed(now):
        return
    for coin in COINS:
        try:
            cs = [c for c in source.candles(coin, "1h", now - 2500 * 3_600_000, now) if c.t + 3_600_000 <= now]
        except Exception as exc:
            log.error("ruptura %s: %s", coin, exc)
            continue
        card = compression_break(cs, state.trend.get(coin, ""))
        if not card:
            continue
        short = card["lado"] == "short"
        lo, hi = card["caja"]
        conf = confirmation(state, coin)
        agree = (conf["total"] < 0) if short else (conf["total"] > 0)
        alert(state, f"ruptura-{coin}-{card['lado']}",
              f"{'📉' if short else '📈'} {coin}: rompe la compresión {'hacia abajo' if short else 'hacia arriba'} "
              f"a favor de la tendencia",
              f"Caja de 12 h {lo:,.0f}–{hi:,.0f}; cierre 1H en {card['entrada']:,.0f}\n"
              f"📋 FICHA {'CORTO' if short else 'LARGO'} {coin}: entrada ~{card['entrada']:,.0f} · stop {card['stop']:,.0f} · "
              f"TP1 {card['tp1']:,.0f} (1R, cierra la mitad y stop a la entrada) · TP2 {card['tp2']:,.0f} (2R)"
              f"{nearest_zone(state, coin, not short)}\n{conf['texto']}\n"
              f"{'✅ Los datos confirman la ruptura' if agree else '⚠ Los datos NO la confirman: más riesgo de falsa ruptura'}",
              {"moneda": coin, "precio": card["entrada"], "confirmada": agree, "confirmacion": conf["total"],
               "votos": conf["votos"],
               "ficha": {k: card[k] for k in ("lado", "entrada", "stop", "tp1")} | {"r": 1.0}})


def refresh_zones(state: State, source) -> None:
    from .method.shortliq import short_term_zones
    now = int(time.time() * 1000)
    for coin in COINS:
        try:
            cs = [c for c in source.candles(coin, "1h", now - 8 * 86_400_000, now) if c.t + 3_600_000 <= now]
            state.zones[coin] = short_term_zones(cs)
            state.channel[coin] = regression_channel(cs)
            if len(cs) > 72:
                from .pesos import regime
                state.regime[coin] = regime(cs[-1].c / cs[-73].c - 1)
            from .method.monitor import trend_state
            c4 = source.candles(coin, "4h", now - 830 * 86_400_000, now)
            state.trend[coin] = trend_state(c4)[0]
        except Exception as exc:
            log.error("zonas %s: %s", coin, exc)
    refresh_whales(state, source)
    check_leader_position(state, source)
    state.watch = load_watch()
    try:
        from . import calendario
        state.calendar = calendario.load()
    except Exception:
        pass


def regression_channel(candles_1h: list, n: int = 48, k_sd: float = 2.0) -> tuple[float, float]:
    """Suelo y techo actuales del canal de regresión de las últimas `n` velas de 1H (±k desviaciones)."""
    ys = [c.c for c in candles_1h[-n:]]
    if len(ys) < 10:
        return (0.0, 0.0)
    xs = list(range(len(ys)))
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx
    sd = statistics.pstdev([y - (a + b * x) for x, y in zip(xs, ys)])
    mid = a + b * len(ys)
    return (mid - k_sd * sd, mid + k_sd * sd)


def refresh_whales(state: State, source) -> None:
    """Posición neta (USD; corto en negativo) de las cuentas que ganan en BTC y ETH, cada 15 min, con
    historia de 6 h para saber si aumentan o reducen."""
    if not state.winners:
        return
    tot = {c: 0.0 for c in COINS}
    for a in state.winners:
        try:
            st = source._info({"type": "clearinghouseState", "user": a}) or {}
        except Exception:
            return                                   # mejor sin dato que con dato a medias
        for ap in st.get("assetPositions", []):
            p = ap.get("position", {})
            if p.get("coin") in tot:
                tot[p["coin"]] += float(p.get("szi") or 0) * float(p.get("entryPx") or 0)
    now = time.time()
    for c in COINS:
        h = state.whale_pos.setdefault(c, deque(maxlen=25))       # 25 × 15 min ≈ 6 h
        h.append((now, tot[c]))


LEADER_POS_MIN_USD = 1_000_000     # cambio de posición de la líder que avisa: ≥ $1M…
LEADER_POS_MIN_FRAC = 0.10         # …o ≥ 10 % de su posición (con al menos $500k)
LEADER_NAMES = {"0xfc667adba8d4837586078f4fdcdc29804337ca06": "El Paciente"}


def leader_change(prev: float, now: float, px: float) -> tuple[str, float] | None:
    """¿Cambió la posición de la líder lo suficiente? (prev y now en monedas; corto en negativo).
    Devuelve (qué hizo, cambio en USD). 20 nov, con su posición por hora: AGREGA corto en los rebotes
    (64,1–65,3k del 15 al 18 nov), COBRA en los barridos de abajo (63,8k → 61,5k) y vuelve a agregar en el
    siguiente rebote (61,5–62,3k el 19 nov por la noche)."""
    d_usd = (now - prev) * px
    big = abs(d_usd) >= LEADER_POS_MIN_USD or (abs(d_usd) >= 500_000 and prev and abs(now - prev) / abs(prev) >= LEADER_POS_MIN_FRAC)
    if not big:
        return None
    if prev * now < 0 or (prev == 0) != (now == 0):
        side = "largo" if now > 0 else "corto" if now < 0 else "nada"
        return (f"CAMBIA a {side}" if now else "CIERRA TODO"), d_usd
    side = "corto" if (now or prev) < 0 else "largo"
    return (f"AGREGA {side}" if abs(now) > abs(prev) else f"COBRA (cierra parte del {side})"), d_usd


def check_leader_position(state: State, source) -> None:
    """🐋 Cada 15 min: si la líder agrega o cierra parte de su posición en BTC o ETH. Dónde vende o compra =
    nuestra zona; dónde cobra = final del tramo (asegurar). Se guarda para medirlo."""
    if not state.leader:
        return
    try:
        st = source._info({"type": "clearinghouseState", "user": state.leader}) or {}
    except Exception:
        return
    pos = {c: 0.0 for c in COINS}
    entry = {}
    for ap in st.get("assetPositions", []):
        p = ap.get("position", {})
        if p.get("coin") in pos:
            pos[p["coin"]] = float(p.get("szi") or 0)
            entry[p["coin"]] = float(p.get("entryPx") or 0)
    ref = state.leader_pos.setdefault(state.leader, {})
    name = LEADER_NAMES.get(state.leader, state.leader[:6])
    for coin in COINS:
        px = state.price.get(coin)
        if not px:
            continue
        if coin not in ref:                         # primera lectura: solo referencia
            ref[coin] = pos[coin]
            continue
        ch = leader_change(ref[coin], pos[coin], px)
        if not ch:
            continue
        what, d_usd = ch
        prev = ref[coin]
        ref[coin] = pos[coin]
        z = state.zones.get(coin)
        pools = ""
        if z:
            below = [l.center for l in z[0] if l.center < px]
            above = [x.center for x in z[1] if x.center > px]
            pools = (f"\nPools: abajo {max(below):,.0f}" if below else "\nPools: abajo —") + \
                    (f" · arriba {min(above):,.0f}" if above else " · arriba —")
        conf = confirmation(state, coin)
        hint = ("Vende el rebote: zona de corto si barre arriba y vuelve." if what.startswith("AGREGA corto") else
                "Cobra en la liquidez: posible final del tramo, asegurar." if what.startswith("COBRA") else
                "Compra: zona de largo solo si la tendencia acompaña." if what.startswith("AGREGA largo") else
                "Cambio de lado: atención, puede venir giro.")
        alert(state, f"lider-pos-{coin}-{what.split()[0]}",
              f"🐋 {coin}: {name} {what} (${abs(d_usd) / 1e6:.1f}M)",
              f"Posición {prev:+,.1f} → {pos[coin]:+,.1f} {coin} (entrada media {entry.get(coin, 0):,.0f}) a {px:,.0f}. "
              f"{hint}{pools}\n{conf['texto']}",
              {"moneda": coin, "precio": px, "lider": state.leader, "antes": prev, "ahora": pos[coin],
               "cambio_usd": round(d_usd), "accion": what, "votos": conf["votos"]})
        record_leader_add(state, coin, what, px)


def record_leader_add(state: State, coin: str, what: str, px: float) -> None:
    """Registro (no suena): vender el rebote cuando la líder AGREGA a favor de la tendencia, con el stop fuera del
    pool del otro lado (regla de Juan). 20 nov: el precio no llegó al pool de 62.705 (máx 62.077 a las 9:15), la
    líder agregó corto en ese rebote (de 92 a 106 BTC, entrada media 61.513) y BTC cayó a 58.725 en 2 horas."""
    from . import semaforo
    trend = state.trend.get(coin, "")
    short = what.startswith("AGREGA corto")
    if not (short and trend == "BAJISTA") and not (what.startswith("AGREGA largo") and trend == "ALCISTA"):
        return
    z = state.zones.get(coin)
    if not z:
        return
    if short:
        above = [x.center for x in z[1] if x.center > px]
        if not above:
            return
        stop, pool = min(above) * 1.002, min(above)
    else:
        below = [x.center for x in z[0] if x.center < px]
        if not below:
            return
        stop, pool = max(below) * 0.998, max(below)
    if getattr(state, "paper", None) is None:
        state.paper = semaforo.load()
    sig = semaforo.Signal("líder agrega", "", "short" if short else "long", px, stop,
                          note=f"la líder {what} a {px:,.0f}; stop fuera del pool {pool:,.0f}")
    conf = confirmation(state, coin)
    if semaforo.open_signal(state.paper, sig, coin, int(time.time() * 1000), False, conf["votos"]):
        try:
            semaforo.save(state.paper)
        except OSError:
            pass


async def run(minutes: float | None = None) -> None:
    import websockets
    from .sources.hyperliquid import HyperliquidSource

    source = HyperliquidSource()
    kinds = load_radar()
    stale = (not COHORT.exists() or not RADAR.exists() or time.time() - RADAR.stat().st_mtime > 6 * 3600
             or len(kinds) < len(load_cohort()))
    if not kinds or stale:
        log.warning("Actualizando el estudio de las cuentas desde el ranking (tarda unos minutos)...")
        try:
            kinds = await asyncio.to_thread(refresh_radar)
        except Exception as exc:
            log.error("No pude actualizar el radar (%s); uso la lista guardada", exc)
    state = State(kinds)
    state.source = source
    from . import semaforo as _sem
    state.paper = _sem.load()
    from . import pesos as _pesos
    state.pesos = _pesos.load()
    if not state.pesos:                          # primera vez: medirlos ya con lo que haya guardado
        try:
            w = await asyncio.to_thread(_pesos.compute, sorted(Path("data").glob("hft_flujo*.csv")),
                                        [Path("data/binance_minuto.csv")], EVENTS, ("BTC", "ETH"), True)
            if w:
                _pesos.save(w)
                state.pesos, state.pesos_full = _pesos.load(), w
                log.warning("Pesos de los votos medidos: %s", ", ".join(f"{k} {v['peso']:.2f}" for k, v in w["todos"].items()))
        except Exception as exc:
            log.error("pesos: %s", exc)
    makers = [a for a, k in kinds.items() if k == "creador de mercado"][:12]
    await asyncio.to_thread(refresh_zones, state, source)
    try:
        await asyncio.to_thread(refresh_winners, state)
    except Exception as exc:
        log.error("No pude revisar quién gana (%s); la alerta sigue a los cazadores", exc)
    log.warning("Escuchando %s · estudiando %d cuentas (%d cazadores y %d creadores de mercado confirmados)",
                ", ".join(COINS), len(kinds), sum(k == "cazador" for k in kinds.values()), len(makers))
    started = time.time()
    # Binance en paralelo (liquidaciones, interés abierto, volumen agresivo, largos/cortos)
    from . import binance_escucha
    bstate = binance_escucha.BinanceState()
    state.binance = bstate
    stop = lambda: minutes is not None and time.time() - started >= minutes * 60
    binance_task = asyncio.create_task(
        binance_escucha.run(lambda k, t, b, d: alert(state, k, t, b, d), stop, bstate))
    # Nasdaq (futuro NQ) para medir si las caídas de BTC vienen de la bolsa: `copytrading causa`
    from . import nasdaq_escucha
    nasdaq_task = asyncio.create_task(nasdaq_escucha.run(stop))
    # Spot de Binance y prima de Coinbase: absorción (compras escondidas con órdenes límite) — 5 dic
    from . import spot_escucha
    spot_task = asyncio.create_task(spot_escucha.run(stop, lambda k, t, b, d: alert(state, k, t, b, d)))
    last_minute = int(time.time() // 60)
    last_radar = last_zones = time.time()
    reconnecting = False
    last_hour = int(time.time() // 3600)
    last_beat = time.time()
    last_phone_beat = time.time()
    background: set = set()

    def spawn(coro) -> None:
        """Tareas lentas (API, archivos) en segundo plano: la conexión nunca deja de leer, así el
        servidor no la da por muerta (antes: 'keepalive ping timeout')."""
        task = asyncio.create_task(coro)
        background.add(task)
        task.add_done_callback(background.discard)

    async def radar_job() -> None:
        nonlocal makers
        try:
            state.kinds = await asyncio.to_thread(refresh_radar)
            makers = [a for a, k in state.kinds.items() if k == "creador de mercado"][:12]
        except Exception as exc:
            log.error("radar: %s", exc)
        try:
            await asyncio.to_thread(refresh_winners, state)
        except Exception as exc:
            log.error("rendimiento: %s", exc)

    review = {"day": "", "winners": set(state.winners)}

    async def review_job() -> None:
        from .avisos import daily_review
        try:
            text = await asyncio.to_thread(daily_review, source, EVENTS, set(state.winners), review["winners"])
        except Exception as exc:
            log.error("revisión diaria: %s", exc)
            return
        review["winners"] = set(state.winners)
        try:
            from collections import Counter
            from .episodios import build, default_files
            eps = await asyncio.to_thread(lambda: build(*default_files()))
            cnt = Counter(e.tipo for e in eps)
            if cnt:
                text += "\nEpisodios guardados: " + " · ".join(f"{k} {v}" for k, v in sorted(cnt.items()))
        except Exception as exc:
            log.error("episodios: %s", exc)
        try:
            from . import pesos as _pw
            flows = sorted(Path("data").glob("hft_flujo*.csv"))
            w = await asyncio.to_thread(_pw.compute, flows, [Path("data/binance_minuto.csv")], EVENTS, ("BTC", "ETH"), True)
            if w:
                _pw.save(w)
                state.pesos, state.pesos_full = _pw.load(), w
                for reg, ws in w.items():
                    text += f"\nPesos {reg} (acierto a 4 h): " + " · ".join(
                        f"{k} {v['peso']:.2f} ({v['n']})" for k, v in sorted(ws.items(), key=lambda kv: -kv[1]["peso"]))
        except Exception as exc:
            log.error("pesos: %s", exc)
        try:
            from .semaforo import scoreboard
            text += "\nCuenta de papel del semáforo:\n" + "\n".join(scoreboard(getattr(state, "paper", []) or []))
        except Exception as exc:
            log.error("papel: %s", exc)
        log.warning("📊 Revisión del día\n%s", text)
        try:
            with Path("data/revision_diaria.txt").open("a", encoding="utf-8") as fh:
                fh.write(f"== {datetime.now(COT):%Y-%m-%d %H:%M}\n{text}\n\n")
        except OSError:
            pass
        if os.environ.get("NTFY_TOPIC"):
            try:
                from .notify import send_ntfy
                await asyncio.to_thread(send_ntfy, "📊 Revisión del día", text, "ESTADO", os.environ["NTFY_TOPIC"])
            except Exception as exc:
                log.error("ntfy: %s", exc)

    async def phone_beat() -> None:
        try:
            from .notify import send_ntfy
            await asyncio.to_thread(send_ntfy, "💚 Escucha activa", heartbeat(state, 60), "ESTADO",
                                    os.environ["NTFY_TOPIC"])
        except Exception as exc:
            log.error("ntfy: %s", exc)

    while minutes is None or time.time() - started < minutes * 60:
        try:
            async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=60, max_size=None,
                                          max_queue=4096) as ws:
                for coin in COINS:
                    await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": "trades", "coin": coin}}))
                if reconnecting:
                    log.warning("Reconectado: escuchando de nuevo %s", ", ".join(COINS))
                    reconnecting = False
                while minutes is None or time.time() - started < minutes * 60:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=5)
                        msg = json.loads(raw)
                        if msg.get("channel") == "trades":
                            for t in msg.get("data", []):
                                state.add_trade(t)
                    except asyncio.TimeoutError:
                        pass
                    if int(time.time() // 60) != last_minute:
                        last_minute = int(time.time() // 60)
                        snap, state.minute = state.minute, {}
                        spawn(asyncio.to_thread(close_minute, state, source,
                                                list(makers) or list(getattr(state, "top_makers", [])), snap))
                        if time.time() - last_beat >= BEAT_MIN * 60:      # señal de vida en la ventana
                            last_beat = time.time()
                            log.warning(heartbeat(state, BEAT_MIN))
                        if time.time() - last_phone_beat >= PHONE_BEAT_H * 3600 and os.environ.get("NTFY_TOPIC"):
                            last_phone_beat = time.time()
                            spawn(phone_beat())
                        now_cot = datetime.now(COT)
                        try:                                 # 📅 aviso 30 min antes de cada noticia grande
                            from . import calendario
                            for ev in calendario.events_for(getattr(state, "calendar", {}) or {}, now_cot.date()):
                                mins = (ev["cot"] - now_cot).total_seconds() / 60
                                if ev.get("impacto") == "alto" and 29 <= mins < 30:
                                    alert(state, f"noticia-{ev['cot']:%Y%m%d%H%M}",
                                          f"📅 En 30 min ({ev['cot']:%H:%M}): {ev['nombre']}",
                                          "Noticia grande: el precio suele ir a barrer el pool más cercano. No entrar antes; "
                                          "esperar el barrido y entrar con orden límite en el nivel barrido a favor de la "
                                          "tendencia.\n" + morning_map(state),
                                          {"moneda": "BTC", "precio": state.price.get("BTC", 0.0), "evento": ev["nombre"]})
                        except Exception as exc:
                            log.error("calendario: %s", exc)
                        if ((now_cot.hour, now_cot.minute) == MORNING_MAP and now_cot.weekday() < 5
                                and review.get("map") != now_cot.strftime("%Y-%m-%d")):
                            review["map"] = now_cot.strftime("%Y-%m-%d")
                            try:
                                alert(state, f"mapa-{review['map']}", "☕ Mapa de la mañana", morning_map(state),
                                      {"moneda": "BTC", "precio": state.price.get("BTC", 0.0)})
                            except Exception as exc:
                                log.error("mapa de la mañana: %s", exc)
                        if now_cot.minute % 15 == 0 and int(time.time() // 3600) == last_hour:
                            for coin in COINS:
                                check_plans(state, coin, closed=("15m",))
                        if now_cot.hour == REVIEW_HOUR and review["day"] != now_cot.strftime("%Y-%m-%d"):
                            review["day"] = now_cot.strftime("%Y-%m-%d")
                            spawn(review_job())
                        if int(time.time() // 3600) != last_hour:
                            last_hour = int(time.time() // 3600)
                            hsnap, state.hourly = state.hourly, {}
                            spawn(asyncio.to_thread(close_hour, state, hsnap))
                            spawn(asyncio.to_thread(check_breakouts, state, source))
                            spawn(asyncio.to_thread(check_semaforo, state, source))
                            spawn(asyncio.to_thread(check_lecturas, state, source))
                            spawn(asyncio.to_thread(log_whale_liquidations, state, source))
                            for coin in COINS:
                                check_plans(state, coin, hour_close=True)
                    if time.time() - last_zones > 15 * 60:
                        last_zones = time.time()
                        spawn(asyncio.to_thread(refresh_zones, state, source))
                    if time.time() - last_radar > 6 * 3600:
                        last_radar = time.time()
                        spawn(radar_job())
        except Exception as exc:
            log.error("Conexión perdida (%s: %s); reconectando en 10 s", type(exc).__name__, exc)
            reconnecting = True
            await asyncio.sleep(10)
    binance_task.cancel()
    nasdaq_task.cancel()
    spot_task.cancel()


def _keep_awake() -> None:
    """En Windows, impide que el equipo se suspenda solo mientras la escucha corre (el 5 nov se durmió de
    23:42 a 09:51 y se perdió la ruptura de las 7 am). No evita la suspensión al cerrar la tapa."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    except Exception:
        pass


def _disable_quick_edit() -> None:
    """En Windows, un clic dentro de la ventana activa el modo 'Seleccionar' y CONGELA el programa hasta
    pulsar una tecla (las conexiones se caen por falta de respuesta). Se desactiva ese modo."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.GetStdHandle(-10)                    # entrada estándar de la consola
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(handle, ctypes.byref(mode)):
            k32.SetConsoleMode(handle, (mode.value & ~0x0040) | 0x0080)   # sin QuickEdit, con flags extendidos
    except Exception:
        pass


def main(argv: list[str] | None = None) -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Escucha 24/7 de la alta frecuencia en Hyperliquid")
    ap.add_argument("--minutos", type=float, help="parar tras N minutos (por defecto, nunca)")
    ap.add_argument("--ntfy-topic", help="tema de ntfy para los avisos (o variable NTFY_TOPIC)")
    args = ap.parse_args(argv)
    from .notify import load_local_topic
    local = load_local_topic()
    if local:                                   # el archivo privado manda sobre el tema viejo del .bat
        os.environ["NTFY_TOPIC"] = local
    if args.ntfy_topic:
        os.environ["NTFY_TOPIC"] = args.ntfy_topic
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    _disable_quick_edit()
    _keep_awake()
    try:
        asyncio.run(run(args.minutos))
    except KeyboardInterrupt:
        print("Escucha detenida.")


if __name__ == "__main__":
    main()
