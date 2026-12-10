"""Nuestras lecturas del mercado, medidas (pedido de Juan, 10 dic 2026: "estamos leyendo el mercado súper bien").

Tres aciertos son pocos: para saber cuánto valen las lecturas hay que anotarlas ANTES y medirlas igual que los pools
de La Ruta. Cada lectura es una línea de `data/lecturas_nuestras.jsonl` (solo mercado: nada personal):

  {"id": "2026-12-10-a", "fecha": "2026-12-10 14:42", "moneda": "BTC", "tipo": "soporte",
   "texto": "si pierde 46.000 con cierre de 4 h, sigue la bajada a 45.000",
   "si": {"cierre_4h_bajo": 46000}, "entonces": {"toca_abajo": 45000},
   "anula": {"cierre_4h_sobre": 48100}, "plazo_h": 120}

  * `si` (opcional): lo que tiene que pasar para que la lectura se active. Sin `si`, vale desde `fecha`.
  * `entonces`: lo que decimos que pasará después. Si no hay `entonces`, la lectura dice que algo AGUANTA
    (un techo o un soporte) y acierta si `anula` no pasa en el plazo.
  * `anula`: lo que la invalida (el "stop" de la lectura).
  * `plazo_h`: horas desde que se activa (o desde `fecha`).
Condiciones (velas de 1 h de Hyperliquid): `toca_arriba` (máximo ≥), `toca_abajo` (mínimo ≤), `cierre_1h_sobre`,
`cierre_1h_bajo`, `cierre_4h_sobre`, `cierre_4h_bajo` (cierre de las velas de 4 h, horas UTC 0, 4, 8…).
Si `entonces` y `anula` pasan en la misma vela, cuenta como fallo (no se sabe cuál fue primero).

Resultados: acertó · falló (pasó `anula`) · no llegó (venció el plazo sin `entonces`) · no se activó · pendiente.
Uso: python -m copytrading lecturas   (la escucha avisa al móvil cuando una lectura se resuelve)
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

COT = timezone(timedelta(hours=-5))
FILE = Path("data/lecturas_nuestras.jsonl")
H = 3_600_000
RESUELTAS = ("acertó", "falló", "no llegó", "no se activó")


def load(path: Path = FILE, text: str | None = None) -> list[dict]:
    if text is None:
        if not path.exists():
            return []
        text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def fecha_ms(fecha: str) -> int:
    return int(datetime.strptime(fecha[:16], "%Y-%m-%d %H:%M").replace(tzinfo=COT).timestamp() * 1000)


def cumple(cond: dict | None, c) -> bool:
    """¿La vela de 1 h `c` cumple la condición? (todas las claves a la vez)."""
    if not cond:
        return False
    cierre_4h = datetime.fromtimestamp(c.t / 1000, timezone.utc).hour % 4 == 3
    tests = {"toca_arriba": lambda p: c.h >= p, "toca_abajo": lambda p: c.l <= p,
             "cierre_1h_sobre": lambda p: c.c > p, "cierre_1h_bajo": lambda p: c.c < p,
             "cierre_4h_sobre": lambda p: cierre_4h and c.c > p, "cierre_4h_bajo": lambda p: cierre_4h and c.c < p}
    return all(tests[k](float(v)) for k, v in cond.items())


def evaluar(lec: dict, candles: list, now_ms: int) -> dict:
    """Estado de una lectura con las velas de 1 h (ordenadas). Devuelve {estado, hora_ms, horas, detalle}."""
    start = fecha_ms(lec["fecha"])
    cs = [c for c in candles if c.t >= start - start % H + (H if start % H else 0) and c.t + H <= now_ms]
    plazo = int(lec.get("plazo_h", 72)) * H
    activa = None if lec.get("si") else start
    if activa is None:
        for c in cs:
            if c.t > start + plazo:
                break
            if cumple(lec["si"], c):
                activa = c.t + H
                break
        if activa is None:
            vence = start + plazo
            return {"estado": "no se activó" if now_ms >= vence else "pendiente", "hora_ms": vence, "horas": None,
                    "detalle": "la condición para activarse no pasó"}
    fin = activa + plazo
    for c in cs:
        if c.t < activa:
            continue
        if c.t >= fin:
            break
        malo, bueno = cumple(lec.get("anula"), c), cumple(lec.get("entonces"), c)
        horas = round((c.t + H - activa) / H)
        if malo:
            return {"estado": "falló", "hora_ms": c.t + H, "horas": horas,
                    "detalle": f"se anuló a las {horas} h (vela {c.l:,.0f}–{c.h:,.0f}, cierre {c.c:,.0f})"}
        if bueno:
            return {"estado": "acertó", "hora_ms": c.t + H, "horas": horas,
                    "detalle": f"se cumplió a las {horas} h (vela {c.l:,.0f}–{c.h:,.0f}, cierre {c.c:,.0f})"}
    if now_ms < fin:
        return {"estado": "pendiente", "hora_ms": fin, "horas": None, "detalle": "activa, dentro del plazo"}
    if not lec.get("entonces"):
        return {"estado": "acertó", "hora_ms": fin, "horas": None, "detalle": "aguantó todo el plazo"}
    return {"estado": "no llegó", "hora_ms": fin, "horas": None, "detalle": "venció el plazo sin cumplirse"}


def evaluar_todas(lecturas: list[dict], velas: dict[str, list], now_ms: int) -> list[tuple[dict, dict]]:
    return [(lec, evaluar(lec, velas.get(lec.get("moneda", "BTC"), []), now_ms)) for lec in lecturas]


def report(res: list[tuple[dict, dict]]) -> list[str]:
    if not res:
        return ["Todavía no hay lecturas anotadas."]
    cnt = Counter(r["estado"] for _, r in res)
    medidas = cnt["acertó"] + cnt["falló"] + cnt["no llegó"]
    lines = [f"Lecturas: {len(res)} · acertó {cnt['acertó']} · falló {cnt['falló']} · no llegó {cnt['no llegó']} · "
             f"no se activó {cnt['no se activó']} · pendientes {cnt['pendiente']}"]
    if medidas:
        lines.append(f"Acierto: {cnt['acertó'] / medidas:.0%} de {medidas} lecturas que se activaron "
                     f"({'pocas todavía: hacen falta ~30' if medidas < 30 else 'ya es una muestra útil'})")
    por_tipo: dict[str, Counter] = {}
    for lec, r in res:
        por_tipo.setdefault(lec.get("tipo", "?"), Counter())[r["estado"]] += 1
    for tipo, c in sorted(por_tipo.items()):
        m = c["acertó"] + c["falló"] + c["no llegó"]
        lines.append(f"  {tipo:10} {c['acertó']}/{m} aciertos" + (f" ({c['acertó'] / m:.0%})" if m else ""))
    lines.append("")
    for lec, r in res:
        lines.append(f"  {lec['fecha']} {lec.get('moneda', 'BTC')} [{lec.get('tipo', '?')}] {r['estado'].upper()} · "
                     f"{lec.get('texto', '')} · {r['detalle']}")
    return lines


def aviso(lec: dict, r: dict) -> tuple[str, str]:
    icon = {"acertó": "🎯", "falló": "❌", "no llegó": "⌛", "no se activó": "➖"}[r["estado"]]
    title = f"{icon} Lectura {r['estado']}: {lec.get('moneda', 'BTC')} ({lec.get('tipo', '')})"
    return title, f"{lec.get('texto', '')} — {r['detalle']}. (Anotada el {lec['fecha']}.)"
