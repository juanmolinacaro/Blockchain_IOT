"""¿Se ve en spot cuando los grandes compran el piso? (6 dic 2026)

Pregunta de Juan: "revisa el piso del ciclo pasado (~16.000): ¿hubo compras fuertes? Con eso podemos ver si el precio
toca fondo cuando empiezan a comprar los grandes en spot".

Datos públicos, sin clave:
  * Binance spot BTCUSDT diario desde 2017 (campo 9 = compra agresiva a mercado) — data-api.binance.vision;
  * Coinbase BTC-USD y USDT-USD diarios — api.exchange.coinbase.com.

Mide:
  1) el flujo a mercado (compra agresiva %, delta) antes y después de los pisos de dic 2018, mar 2020, jun 2022 y
     nov 2022;
  2) la prima de Coinbase **corregida por el USDT** (si el USDT vale 0,998, Binance en USDT sale 0,2 % más caro sin que
     nadie compre en EE. UU.);
  3) tres señales de piso en mercado bajista (BTC ≥ 40–50 % bajo el máximo): absorción diaria, divergencia de 14 días y
     doble piso con menos volumen; y el USDT que vuelve a la par.
Uso: python estudios/piso_ciclo.py [carpeta_cache]
"""
from __future__ import annotations

import json
import statistics as st
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BINANCE = "https://data-api.binance.vision/api/v3/klines"
COINBASE = "https://api.exchange.coinbase.com/products/{p}/candles"
PISOS = {"dic 2018": "2018-12-15", "mar 2020 (covid)": "2020-03-13", "jun 2022": "2022-06-18",
         "nov 2022 (FTX)": "2022-11-21"}


def _day(ts_s: float) -> str:
    return datetime.fromtimestamp(ts_s, timezone.utc).date().isoformat()


def download(cache: Path) -> list[dict]:
    import requests

    cache.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    f = cache / "bn_1d.json"
    if not f.exists():
        out, start = [], 1_500_000_000_000
        while True:
            k = s.get(BINANCE, params={"symbol": "BTCUSDT", "interval": "1d", "startTime": start, "limit": 1000},
                      timeout=20).json()
            out += k
            if len(k) < 1000:
                break
            start = k[-1][0] + 1
        f.write_text(json.dumps(out))
    bn = json.loads(f.read_text())

    def coinbase(product: str, since: datetime) -> dict[str, float]:
        g = cache / f"cb_{product}.json"
        if not g.exists():
            out, t, end = [], since, datetime.now(timezone.utc)
            while t < end:
                t2 = min(t + timedelta(days=299), end)
                out += s.get(COINBASE.format(p=product), params={"granularity": 86400, "start": t.isoformat(),
                                                                 "end": t2.isoformat()}, timeout=20).json()
                t = t2
                time.sleep(0.3)
            g.write_text(json.dumps(out))
        return {_day(x[0]): x[4] for x in json.loads(g.read_text())}

    cb = coinbase("BTC-USD", datetime(2017, 8, 1, tzinfo=timezone.utc))
    usdt = coinbase("USDT-USD", datetime(2021, 1, 1, tzinfo=timezone.utc))
    return build_rows(bn, cb, usdt)


def build_rows(bn: list, cb: dict[str, float], usdt: dict[str, float]) -> list[dict]:
    rows, ath = [], 0.0
    for k in bn:
        d = _day(k[0] / 1000)
        v, b, c = float(k[5]), float(k[9]), float(k[4])
        r = {"d": d, "o": float(k[1]), "h": float(k[2]), "l": float(k[3]), "c": c, "v": v,
             "buy": b / v if v else 0.5, "delta": 2 * b - v, "usdt": usdt.get(d)}
        r["prima"] = cb[d] / c - 1 if d in cb else None
        r["prima_aj"] = cb[d] / (c * r["usdt"]) - 1 if d in cb and r["usdt"] else None
        ath = max(ath, r["h"])
        r["dd"] = c / ath - 1
        rows.append(r)
    for i, r in enumerate(rows):
        base = [x["buy"] for x in rows[max(0, i - 180):i]] or [0.5]
        r["nbuy"] = r["buy"] - st.median(base)               # compra agresiva frente a lo normal (Binance tiene sesgo)
        r["vm"] = st.median([x["v"] for x in rows[max(0, i - 30):i]] or [r["v"]])
        r["pos"] = (r["c"] - r["l"]) / (r["h"] - r["l"]) if r["h"] > r["l"] else 0.5
    return rows


def fwd(rows, i, h):
    return rows[i + h]["c"] / rows[i]["c"] - 1 if i + h < len(rows) else None


def lowest_after(rows, i, h=180):
    seg = rows[i + 1:i + h + 1]
    return min(x["l"] for x in seg) / rows[i]["c"] - 1 if seg else None


def flow_around_bottoms(rows) -> None:
    idx = {r["d"]: i for i, r in enumerate(rows)}
    print("1) Flujo a mercado en Binance spot alrededor de los pisos")
    for name, d in PISOS.items():
        i = idx[d]
        print(f"  {name}: mínimo {rows[i]['l']:,.0f} el {d}")
        for a, b, lab in ((-30, -1, "30 d antes"), (0, 0, "día del piso"), (1, 30, "30 d después"),
                          (31, 90, "31–90 d después")):
            seg = rows[i + a:i + b + 1]
            v, dl = sum(x["v"] for x in seg), sum(x["delta"] for x in seg)
            print(f"    {lab:16} compra agresiva {(v + dl) / 2 / v:6.2%}  neto {dl:>+10,.0f} BTC  "
                  f"precio {seg[0]['o']:>8,.0f} → {seg[-1]['c']:>8,.0f}")


def signals(rows) -> None:
    n = len(rows)

    def report(name, cond, gap=10, show=False):
        picks, last = [], -99
        for i in range(200, n):
            if cond(i):
                if i - last >= gap:
                    picks.append(i)
                last = i

        def agg(h):
            v = [fwd(rows, i, h) for i in picks if fwd(rows, i, h) is not None]
            return f"{st.median(v):+.0%} ({sum(x > 0 for x in v)}/{len(v)})" if v else "-"
        lw = [lowest_after(rows, i) for i in picks if i + 180 < n]
        worst = f"{st.median(lw):+.0%}" if lw else "-"
        print(f"  {name}: n={len(picks)} | 30 d {agg(30)} | 90 d {agg(90)} | 180 d {agg(180)} | "
              f"caída que faltaba (mediana) {worst}")
        if show:
            for i in picks:
                la = lowest_after(rows, i)
                print(f"     {rows[i]['d']} {rows[i]['c']:>8,.0f}  faltaba {'-' if la is None else f'{la:+.0%}'}")

    bear = lambda i: rows[i]["dd"] <= -0.5                                   # noqa: E731
    div14 = lambda i: sum(x["nbuy"] for x in rows[i - 13:i + 1]) / 14         # noqa: E731
    print("\n3) Señales en mercado bajista (BTC ≥ 50 % bajo el máximo)")
    report("Base: cualquier día", bear, gap=1)
    report("A absorción diaria (vol ≥ 2×, venta agresiva sobre lo normal, cierra en la mitad alta)",
           lambda i: bear(i) and rows[i]["v"] >= 2 * rows[i]["vm"] and rows[i]["nbuy"] <= -0.003
           and rows[i]["pos"] >= 0.5, show=True)
    report("B divergencia 14 d (precio +5 % con venta agresiva sobre lo normal)",
           lambda i: bear(i) and rows[i]["c"] / rows[i - 14]["c"] - 1 >= 0.05 and div14(i) <= -0.002)

    print("\n   C doble piso con menos volumen (nuevo mínimo de 90 d hasta 5 % bajo el anterior de 5–40 d antes, "
          "con ≤ 60 % de su volumen)")
    last = -99
    for i in range(120, n):
        m = min(x["l"] for x in rows[i - 90:i])
        if rows[i]["l"] >= m or rows[i]["dd"] > -0.4:
            continue
        seg = range(i - 40, i - 4)
        j = min(seg, key=lambda k: rows[k]["l"])
        if rows[j]["l"] > m * 1.0001 or rows[i]["l"] < rows[j]["l"] * 0.95:
            continue
        if rows[i]["v"] <= 0.6 * rows[j]["v"] and rows[i]["c"] > rows[i]["l"] * 1.01 and i - last >= 15:
            last = i
            f = lambda h: "-" if fwd(rows, i, h) is None else f"{fwd(rows, i, h):+.0%}"   # noqa: E731
            lo = min(x["l"] for x in rows[i + 1:i + 181]) / rows[i]["l"] - 1 if i + 1 < n else 0
            print(f"     {rows[i]['d']} mínimo {rows[i]['l']:,.0f} (antes {rows[j]['l']:,.0f} el {rows[j]['d']}, "
                  f"volumen {rows[i]['v'] / rows[j]['v']:.0%}) | 30 d {f(30)} 90 d {f(90)} 180 d {f(180)} | "
                  f"mínimo después {lo:+.0%}")

    print("\n   D el USDT vuelve a la par (≥ 0,9997) tras ≥ 10 días bajo 0,999")
    below = 0
    for i, r in enumerate(rows):
        if not r["usdt"]:
            continue
        if r["usdt"] < 0.999:
            below += 1
        elif r["usdt"] >= 0.9997:
            if below >= 10:
                f = lambda h: "-" if fwd(rows, i, h) is None else f"{fwd(rows, i, h):+.0%}"   # noqa: E731
                la = lowest_after(rows, i)
                print(f"     {r['d']} BTC {r['c']:,.0f} tras {below} días | 30 d {f(30)} 90 d {f(90)} 180 d {f(180)}"
                      f" | caída que faltaba {'-' if la is None else f'{la:+.0%}'}")
            below = 0


def premium(rows) -> None:
    print("\n2) Prima de Coinbase: sin corregir y corregida por el USDT")
    for a, b in (("2022-11-07", "2022-12-01"), ("2026-11-28", "2026-12-31")):
        for r in rows:
            if a <= r["d"] <= b and r["prima"] is not None:
                aj = "-" if r["prima_aj"] is None else f"{r['prima_aj']:+.2%}"
                print(f"   {r['d']} BTC {r['c']:>8,.0f}  prima {r['prima']:+.2%}  USDT {r['usdt']}  corregida {aj}")
        print()


def main() -> None:
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/cache_piso")
    rows = download(cache)
    flow_around_bottoms(rows)
    premium(rows)
    signals(rows)


if __name__ == "__main__":
    main()
