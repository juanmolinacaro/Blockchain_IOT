from datetime import datetime, timezone

from copytrading import lecturas as lx
from copytrading.models import Candle

T0 = int(datetime(2026, 12, 10, 0, tzinfo=timezone.utc).timestamp() * 1000)   # 9 dic 19:00 en Colombia


def velas(closes, highs=None, lows=None):
    out = []
    for i, c in enumerate(closes):
        h = highs[i] if highs else c + 50
        lo = lows[i] if lows else c - 50
        out.append(Candle(T0 + i * lx.H, c, h, lo, c, 1.0))
    return out


def test_techo_aguanta_y_se_anula():
    lec = {"fecha": "2026-12-09 19:00", "anula": {"cierre_1h_sobre": 51660}, "plazo_h": 3}
    cs = velas([50000, 51000, 51500, 51800])
    assert lx.evaluar(lec, cs, T0 + 10 * lx.H)["estado"] == "acertó"          # 3 h sin cerrar arriba
    lec["plazo_h"] = 5
    r = lx.evaluar(lec, cs, T0 + 10 * lx.H)
    assert r["estado"] == "falló" and r["horas"] == 4


def test_escenario_con_activacion():
    lec = {"fecha": "2026-12-09 19:00", "si": {"cierre_1h_bajo": 49100}, "entonces": {"toca_abajo": 47500},
           "anula": {"cierre_1h_sobre": 51000}, "plazo_h": 10}
    cs = velas([50000, 49000, 48200, 47800], lows=[49900, 48900, 48000, 47400])
    r = lx.evaluar(lec, cs, T0 + 20 * lx.H)
    assert r["estado"] == "acertó" and r["horas"] == 2
    assert lx.evaluar(lec, cs[:2], T0 + 2 * lx.H)["estado"] == "pendiente"
    nunca = {**lec, "si": {"cierre_1h_bajo": 40000}}
    assert lx.evaluar(nunca, cs, T0 + 20 * lx.H)["estado"] == "no se activó"
    lejos = {**lec, "entonces": {"toca_abajo": 40000}}
    assert lx.evaluar(lejos, cs, T0 + 20 * lx.H)["estado"] == "no llegó"


def test_cierre_4h_solo_en_horas_de_cierre():
    lec = {"fecha": "2026-12-09 19:00", "si": {"cierre_4h_bajo": 46000}, "plazo_h": 10}
    cs = velas([45000, 47000, 47000, 45500])      # 00 h UTC cierra bajo, pero el cierre de 4 h es la vela de 03 h
    r = lx.evaluar({**lec, "entonces": {"toca_abajo": 45000}}, cs, T0 + 4 * lx.H)
    assert r["estado"] == "pendiente"             # activada a las 04 h UTC, plazo sigue


def test_report_y_aviso():
    lec = {"fecha": "2026-12-09 19:00", "tipo": "techo", "texto": "x", "anula": {"cierre_1h_sobre": 1e9},
           "plazo_h": 1}
    res = lx.evaluar_todas([lec], {"BTC": velas([50000, 50000])}, T0 + 5 * lx.H)
    assert "acertó 1" in lx.report(res)[0]
    assert lx.aviso(lec, res[0][1])[0].startswith("🎯")
