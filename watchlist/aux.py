"""個股詳情輔助畫線（Terry 式）：支撐/壓力/供給區/趨勢線/Fib/EMA9。

固定規則自動計算，僅輔助判讀位置，未回測驗證，不作進場依據。
顏色避開 K 線紅綠：支撐藍、壓力橘、供給區紫、趨勢線青、Fib 灰藍、EMA9 黑白。
"""


def _swing_points(vals, kind, window=3):
    pts = []
    for i in range(window, len(vals) - window):
        seg = vals[i - window:i + window + 1]
        if kind == "low" and vals[i] == min(seg):
            pts.append((i, vals[i]))
        if kind == "high" and vals[i] == max(seg):
            pts.append((i, vals[i]))
    # 合併相鄰同價
    out = []
    for p in pts:
        if out and p[0] - out[-1][0] <= window and abs(p[1] / out[-1][1] - 1) < 0.005:
            continue
        out.append(p)
    return out


def aux_levels(rows):
    """回傳畫線資料（index 以 rows 全長為準，chart 只取尾段時自行偏移）。"""
    n = len(rows)
    h = [r["high"] for r in rows]
    l = [r["low"] for r in rows]
    c = [r["close"] for r in rows]
    last = c[-1]
    out = {"support": None, "resistance": None, "supply": None,
           "trend_up": None, "trend_down": None, "fib": None, "structure": ""}

    # 支撐：近60日低點群聚（碰2次以上優先），取現價下方最近者
    lows60 = _swing_points(l[-60:], "low")
    lows60 = [(i + n - 60, p) for i, p in lows60 if p < last]
    if lows60:
        best = None
        for i, p in lows60:
            touches = sum(1 for _, q in lows60 if abs(q / p - 1) < 0.015)
            cand = (touches, p)
            if best is None or cand[0] > best[0] or (cand[0] == best[0] and p > best[1]):
                best = cand
        out["support"] = {"price": round(best[1], 4), "touches": best[0],
                          "dist_pct": round((best[1] / last - 1) * 100, 2)}
    # 壓力：現價上方最近波段高點（近120日）
    highs120 = [(i + n - 120, p) for i, p in _swing_points(h[-120:], "high")]
    above = [p for _, p in highs120 if p > last]
    if above:
        res = min(above)
        out["resistance"] = {"price": round(res, 4),
                             "dist_pct": round((res / last - 1) * 100, 2)}
        # 供給區：壓力附近高點聚集帶；無聚集則壓力下方2%區間
        cluster = [p for _, p in highs120 if res * 0.98 <= p <= res * 1.03]
        lo = min(cluster) if len(cluster) >= 2 else res * 0.98
        hi = max(cluster) if len(cluster) >= 2 else res
        if lo < last:  # 區間下緣已在現價下方，不硬畫
            lo = last
        out["supply"] = {"low": round(lo, 4), "high": round(hi, 4),
                         "dist_pct": round((lo / last - 1) * 100, 2)}
    # 趨勢線：最近兩個更高低點（上升）/更低高點（下降），近90日
    lows90 = [(i + n - 90, p) for i, p in _swing_points(l[-90:], "low")]
    highs90 = [(i + n - 90, p) for i, p in _swing_points(h[-90:], "high")]
    if len(lows90) >= 2:
        (i1, p1), (i2, p2) = lows90[-2], lows90[-1]
        if p2 > p1 and i2 - i1 >= 10 and (p2 / p1 - 1) / (i2 - i1) < 0.01:
            out["trend_up"] = {"x1": i1, "y1": round(p1, 4), "x2": i2, "y2": round(p2, 4)}
    if len(highs90) >= 2:
        (i1, p1), (i2, p2) = highs90[-2], highs90[-1]
        if p2 < p1 and i2 - i1 >= 10 and (1 - p2 / p1) / (i2 - i1) < 0.01:
            out["trend_down"] = {"x1": i1, "y1": round(p1, 4), "x2": i2, "y2": round(p2, 4)}
    # Fib：近120日最大波段（高低點先後決定方向）
    seg_h, seg_l = h[-120:], l[-120:]
    hi_i, lo_i = seg_h.index(max(seg_h)), seg_l.index(min(seg_l))
    hi_p, lo_p = max(seg_h), min(seg_l)
    if hi_p > lo_p:
        levels = {}
        for pct in (23.6, 38.2, 50.0, 61.8):
            if hi_i < lo_i:  # 先高後低：反彈阻力
                levels[str(pct)] = round(lo_p + (hi_p - lo_p) * pct / 100, 4)
            else:            # 先低後高：回檔支撐
                levels[str(pct)] = round(hi_p - (hi_p - lo_p) * pct / 100, 4)
        out["fib"] = {"high": round(hi_p, 4), "low": round(lo_p, 4),
                      "direction": "下跌後反彈阻力" if hi_i < lo_i else "上漲後回檔支撐",
                      "levels": levels}
    # 結構判讀
    if out["trend_up"] and out["trend_down"]:
        out["structure"] = "收斂整理（上升與下降趨勢線同時存在，等突破方向）"
    elif out["trend_up"]:
        out["structure"] = "低點墊高，短線結構偏強"
    elif out["trend_down"]:
        out["structure"] = "高點下移，下降結構未結束"
    else:
        out["structure"] = "結構未明"
    return out
