from copytrading.spot import Compra, add, load, report, resumen


def test_average_price_and_gain(tmp_path):
    f = tmp_path / "spot.jsonl"
    add(Compra("2026-11-27", 0.10, 58_000.0, 24_000_000), f)
    add(Compra("2026-11-29", 0.10, 57_600.0, 23_800_000), f)
    cs = load(f)
    r = resumen(cs, 60_000.0)
    assert round(r["medio"]) == 57_800 and round(r["btc"], 2) == 0.2 and round(r["ganancia"]) == 440
    assert r["cop"] == 47_800_000
    txt = "\n".join(report(cs, 60_000.0))
    assert "precio medio 57,800" in txt and "165,000" in txt


def test_dos_anos():
    from copytrading.spot import dos_anos
    assert dos_anos("2026-12-06") == "2028-12-06" and dos_anos("2028-02-29") == "2030-02-28"


def test_plan_venta_suma_con_nucleo():
    from copytrading.spot import NUCLEO, PLAN_VENTA, GATILLO_VENTA
    assert abs(sum(p for _, p, _ in PLAN_VENTA) + NUCLEO - 1) < 1e-9
    assert all(lvl > GATILLO_VENTA for lvl, _, _ in PLAN_VENTA)
