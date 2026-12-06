from copytrading import spot_escucha as se


def _rows(n, price0, price1, buy_frac, vol=100.0):
    out = []
    for i in range(n):
        px = price0 + (price1 - price0) * i / (n - 1)
        out.append({"t": i, "precio": px, "volumen": vol, "compra": vol * buy_frac, "venta": vol * (1 - buy_frac)})
    return out


def test_absorption_detects_hidden_buying():
    normal = [3000.0] * 12                       # horas normales: 3.000
    rows = _rows(60, 45_000, 45_300, 0.40)       # 6.000 en la hora (2×), 60 % ventas, el precio sube
    ab = se.absorption(rows, normal)
    assert ab and ab["lado"] == "compra" and ab["veces_normal"] == 2.0 and round(ab["delta"]) == -1200


def test_absorption_needs_volume_and_flat_price():
    normal = [3000.0] * 12
    assert se.absorption(_rows(60, 45_000, 44_000, 0.40), normal) is None      # el precio sí cae: no es absorción
    assert se.absorption(_rows(60, 45_000, 45_100, 0.40, vol=40.0), normal) is None   # poco volumen
    ab = se.absorption(_rows(60, 45_000, 44_990, 0.62), normal)                 # compran y no sube: distribución
    assert ab and ab["lado"] == "venta"


def test_book_summary_and_wall():
    bids = [(44_900, 5.0), (43_000, 243.0), (40_000, 900.0)]
    asks = [(45_100, 3.0), (46_000, 66.0)]
    b = se.book_summary(bids, asks, 45_000)
    assert b["muro_compra"] == (43_000, 243.0) and b["muro_venta"] == (46_000, 66.0)
    assert b["libro_compra"] == 5.0 and b["libro_venta"] == 3.0                  # ±2 %


def test_premium_turns_positive():
    day = [-0.002] * (24 * 60 - 60) + [0.001] * 60
    assert se.premium_turns_positive(day)
    assert not se.premium_turns_positive([0.001] * (24 * 60))                     # ya era positiva
