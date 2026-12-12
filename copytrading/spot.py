"""Registro de las compras de BTC en spot de Juan (acumulación de largo plazo, separada del trading).

Cada compra es una línea de `data/spot_btc.jsonl` (archivo privado: está en .gitignore porque el repositorio es
público). Con el precio actual da: BTC acumulados, dinero puesto, precio medio, valor y ganancia, y el plan de
compras (57.300 / 55.200 / 51.300) y de ventas por partes (76k / 80–88k / 126k / 165k) acordado el 30 nov 2026.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

FILE = Path("data/spot_btc.jsonl")
PLAN_COMPRA = [(45_000, "muro de compra en el libro (6 dic)"), (43_000, "muro de 243 BTC del 4-5 dic"),
               (40_800, "mínimo del 5 dic: doble piso si vuelve con menos volumen"),
               (38_800, "5 % bajo el mínimo: límite del patrón de doble piso")]
# Plan de Juan (12 dic 2026): no vender nada hasta romper el máximo histórico (126.300). Gatillo: cierre SEMANAL sobre
# 126.300. Luego vender por partes (% del BTC que tenga ese día) y guardar un núcleo del 30 % que no se vende en el ciclo.
# Protección: tras la primera venta, un cierre semanal de vuelta bajo 120.000 vende la mitad de lo que quede fuera del núcleo.
GATILLO_VENTA = 126_300
PLAN_VENTA = [(130_000, 0.10, "confirmó la ruptura del máximo (cierre semanal sobre 126.300)"),
              (140_000, 0.15, "primer tramo de descubrimiento de precio"),
              (150_000, 0.15, "número redondo: mucha venta esperando"),
              (165_000, 0.20, "objetivo del ciclo (≈ 1,3× el máximo anterior)"),
              (185_000, 0.10, "estiramiento de euforia")]
NUCLEO = 0.30
REFERENCIAS = [(76_000, "EMA 200 diaria: cambio de tendencia (no se vende)"),
               (80_000, "empieza la liquidez grande de cortos (imán, no se vende)")]


@dataclass
class Compra:
    fecha: str
    btc: float
    precio: float            # USD por BTC
    cop: float | None = None  # pesos pagados (opcional)
    nota: str = ""

    @property
    def usd(self) -> float:
        return self.btc * self.precio


def load(path: Path = FILE) -> list[Compra]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(Compra(**json.loads(line)))
    return out


def add(c: Compra, path: Path = FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")


def resumen(compras: list[Compra], precio: float) -> dict:
    btc = sum(c.btc for c in compras)
    usd = sum(c.usd for c in compras)
    cop = sum(c.cop for c in compras if c.cop) if all(c.cop for c in compras) and compras else None
    medio = usd / btc if btc else 0.0
    valor = btc * precio
    return {"btc": btc, "usd": usd, "cop": cop, "medio": medio, "valor": valor, "ganancia": valor - usd,
            "pct": (valor / usd - 1) if usd else 0.0, "compras": len(compras)}


def dos_anos(fecha: str) -> str:
    """Desde este día la venta es ganancia ocasional (15 % en Colombia, guardado ≥ 2 años); antes, renta ordinaria."""
    y, m, d = (int(x) for x in fecha[:10].split("-"))
    if (m, d) == (2, 29):
        d = 28
    return f"{y + 2:04d}-{m:02d}-{d:02d}"


def report(compras: list[Compra], precio: float) -> list[str]:
    if not compras:
        return ["Todavía no hay compras anotadas."]
    r = resumen(compras, precio)
    lines = [f"BTC en spot: {r['btc']:.6f} BTC en {r['compras']} compras · precio medio {r['medio']:,.0f} USD",
             f"Puesto: {r['usd']:,.0f} USD" + (f" ({r['cop']:,.0f} COP)" if r["cop"] else "")
             + f" · vale hoy {r['valor']:,.0f} USD a {precio:,.0f} · {r['ganancia']:+,.0f} USD ({r['pct']:+.1%})", ""]
    for c in compras:
        lines.append(f"  {c.fecha}  {c.btc:.6f} BTC a {c.precio:,.0f}" + (f" ({c.cop:,.0f} COP)" if c.cop else "")
                     + f" · 2 años: {dos_anos(c.fecha)}" + (f" · {c.nota}" if c.nota else ""))
    hoy_ = hoy()
    listo = sum(c.btc for c in compras if dos_anos(c.fecha) <= hoy_)
    lines += ["", f"Vendible al 15 % (ganancia ocasional) hoy: {listo:.6f} BTC de {r['btc']:.6f}; "
                  f"todo desde el {max(dos_anos(c.fecha) for c in compras)}. Antes de vender, confirmar con el contador."]
    lines += ["", "Plan de compras (reserva por partes):"]
    lines += [f"  {lvl:>7,} ({lvl / precio - 1:+.1%}) · {why}" for lvl, why in PLAN_COMPRA]
    lines += [f"Plan de ventas: nada hasta un cierre semanal sobre {GATILLO_VENTA:,} (máximo histórico). Luego:"]
    lines += [f"  {lvl:>7,} ({lvl / precio - 1:+.0%}) · vender {pct:.0%} = {r['btc'] * pct:.4f} BTC ≈ "
              f"{r['btc'] * pct * lvl:,.0f} USD · {why} · ganancia {lvl / r['medio'] - 1:+.0%}"
              for lvl, pct, why in PLAN_VENTA]
    lines += [f"  Núcleo que no se vende en el ciclo: {NUCLEO:.0%} = {r['btc'] * NUCLEO:.4f} BTC",
              "  Protección: tras la primera venta, cierre semanal bajo 120.000 → vender la mitad de lo que quede fuera"
              " del núcleo.", "Referencias (no se vende): " + " · ".join(f"{lvl:,} {why}" for lvl, why in REFERENCIAS)]
    return lines


def hoy() -> str:
    return datetime.now().strftime("%Y-%m-%d")
