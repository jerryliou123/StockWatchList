"""技術指標（純標準庫）。定義與原策略程式一致，勿事後改參數。"""
import math

NAN = float("nan")


def sma(vals, n):
    out = [NAN] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(vals, span):
    a = 2 / (span + 1)
    out, cur = [], None
    for v in vals:
        cur = v if cur is None else a * v + (1 - a) * cur
        out.append(cur)
    return out


def rolling(vals, n, fn):
    return [fn(vals[max(0, i - n + 1):i + 1]) if i >= n - 1 else NAN
            for i in range(len(vals))]


def rsi(close, n):
    """Wilder RSI（ewm alpha=1/n，與原程式一致）。"""
    out = [NAN] * len(close)
    up = dn = None
    for i in range(1, len(close)):
        delta = close[i] - close[i - 1]
        u, d = max(delta, 0.0), max(-delta, 0.0)
        if up is None:
            up, dn = u, d
        else:
            up = up + (u - up) / n
            dn = dn + (d - dn) / n
        if i >= n:
            out[i] = 100.0 if dn == 0 else 100 - 100 / (1 + up / dn)
    return out


def kd(high, low, close):
    """KD(9,3,3) 台灣慣用遞迴（原右下角程式算法）。"""
    k = [50.0] * len(close)
    d = [50.0] * len(close)
    for i in range(1, len(close)):
        lo = min(low[max(0, i - 8):i + 1])
        hi = max(high[max(0, i - 8):i + 1])
        rsv = 50.0 if hi == lo else (close[i] - lo) / (hi - lo) * 100
        k[i] = k[i - 1] * 2 / 3 + rsv / 3
        d[i] = d[i - 1] * 2 / 3 + k[i] / 3
    return k, d


def atr(high, low, close, n=14):
    out = [NAN] * len(close)
    cur = None
    for i in range(len(close)):
        if i == 0:
            tr = high[i] - low[i]
        else:
            tr = max(high[i] - low[i], abs(high[i] - close[i - 1]),
                     abs(low[i] - close[i - 1]))
        cur = tr if cur is None else cur + (tr - cur) / n
        out[i] = cur
    return out


def enrich(rows, index_close_by_date=None, foreign_by_date=None):
    """在日線 list 上就地加上指標欄位。"""
    c = [r["close"] for r in rows]
    h = [r["high"] for r in rows]
    l = [r["low"] for r in rows]
    o = [r["open"] for r in rows]
    v = [float(r["volume"]) for r in rows]
    n = len(rows)
    ma = {k: sma(c, k) for k in (5, 10, 20, 50, 60, 200)}
    ema9 = ema(c, 9)
    rsi2, rsi14 = rsi(c, 2), rsi(c, 14)
    kk, dd = kd(h, l, c)
    atr14 = atr(h, l, c)
    macd_line = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    macd_sig = ema(macd_line, 9)
    vol_ma20_prior = [NAN] * n
    for i in range(n):
        if i >= 20:
            vol_ma20_prior[i] = sum(v[i - 20:i]) / 20
    streak = 0
    for i, r in enumerate(rows):
        r["ma5"], r["ma10"], r["ma20"] = ma[5][i], ma[10][i], ma[20][i]
        r["ma50"], r["ma60"], r["ma200"] = ma[50][i], ma[60][i], ma[200][i]
        r["ema9"] = ema9[i]
        r["rsi2"], r["rsi14"] = rsi2[i], rsi14[i]
        r["k"], r["d"] = kk[i], dd[i]
        r["kd_cross"] = i > 0 and kk[i] > dd[i] and kk[i - 1] <= dd[i - 1]
        r["atr14"] = atr14[i]
        r["macd"], r["macd_signal"] = macd_line[i], macd_sig[i]
        r["macd_hist"] = macd_line[i] - macd_sig[i]
        r["gain"] = c[i] / c[i - 1] - 1 if i else NAN
        r["gap"] = o[i] / c[i - 1] - 1 if i else NAN
        r["ret20"] = c[i] / c[i - 20] - 1 if i >= 20 else NAN
        r["ret60"] = c[i] / c[i - 60] - 1 if i >= 60 else NAN
        r["dist_ma20"] = c[i] / ma[20][i] - 1 if not math.isnan(ma[20][i]) else NAN
        r["ma20_slope"] = (ma[20][i] / ma[20][i - 5] - 1
                           if i >= 5 and not math.isnan(ma[20][i - 5]) else NAN)
        r["vol_ratio"] = v[i] / vol_ma20_prior[i] if vol_ma20_prior[i] else NAN
        r["vol_contract"] = (sum(v[i - 5:i]) / 5) / (sum(v[i - 20:i - 5]) / 15) \
            if i >= 20 and sum(v[i - 20:i - 5]) else NAN
        r["turnover20"] = sum(c[j] * v[j] for j in range(i - 19, i + 1)) / 20 if i >= 19 else NAN
        r["dollar_vol20_prior"] = sum(c[j] * v[j] for j in range(i - 20, i)) / 20 if i >= 20 else NAN
        r["dd120"] = c[i] / max(h[max(0, i - 119):i + 1]) - 1 if i >= 119 else NAN
        r["prior20_high"] = max(h[i - 20:i]) if i >= 20 else NAN
        r["prior20_low"] = min(l[i - 20:i]) if i >= 20 else NAN
        r["higher_low"] = (min(l[i - 15:i]) >= min(l[i - 30:i - 15]) * 0.99) if i >= 30 else False
        r["base_low"] = min(l[i - 30:i]) if i >= 30 else NAN
        r["neckline"] = max(h[i - 30:i]) if i >= 30 else NAN
        r["base_range30"] = (r["neckline"] / r["base_low"] - 1) if i >= 30 and r["base_low"] else NAN
        # 外資
        net = (foreign_by_date or {}).get(r["date"], 0) if foreign_by_date is not None else 0
        r["foreign_net"] = net
        streak = streak + 1 if net > 0 else 0
        r["foreign_streak"] = streak
        if foreign_by_date is not None and i >= 4:
            f5 = sum((foreign_by_date.get(rows[j]["date"], 0)) for j in range(i - 4, i + 1))
            v5 = sum(v[i - 4:i + 1])
            r["foreign_5d"], r["foreign_5d_ratio"] = f5, (f5 / v5 if v5 else NAN)
        else:
            r["foreign_5d"] = r["foreign_5d_ratio"] = NAN
        # 相對強度 vs 指數 20 日
        r["rs20"] = NAN
        if index_close_by_date and i >= 20:
            d0, d1 = rows[i - 20]["date"], r["date"]
            if d0 in index_close_by_date and d1 in index_close_by_date:
                r["rs20"] = r["ret20"] - (index_close_by_date[d1] / index_close_by_date[d0] - 1)
    return rows


def pattern_flags(rows, i):
    """右下角評分用型態代理（strategy.py 定義，僅算第 i 日）。"""
    h = [r["high"] for r in rows]
    l = [r["low"] for r in rows]
    c = [r["close"] for r in rows]
    w = cup = tri = False
    if i >= 80:
        seg1, seg2 = l[i - 30:i - 14], l[i - 14:i]
        t1, t2 = min(seg1), min(seg2)
        a1 = i - 30 + seg1.index(t1)
        a2 = i - 14 + seg2.index(t2)
        neck = max(h[a1:a2 + 1]) if a2 > a1 else NAN
        w = bool(t2 >= t1 * 0.98 and neck >= t1 * 1.04 and c[i] >= neck * 0.98)
        rim = max(h[i - 70:i - 40])
        cup_low = min(l[i - 40:i - 10])
        handle_low, handle_high = min(l[i - 10:i]), max(h[i - 10:i])
        cup = bool(rim / cup_low >= 1.15 and c[i] >= rim * 0.90
                   and (handle_high - handle_low) / handle_high <= 0.10
                   and c[i] >= handle_high * 0.99)
        top3 = sorted(h[i - 30:i])[-3:]
        resist = sum(top3) / 3
        tri = bool(top3[-1] / top3[0] - 1 <= 0.03
                   and min(l[i - 15:i]) >= min(l[i - 30:i - 15]) * 1.02
                   and c[i] >= resist * 0.97)
    return w, cup, tri


def candidate_pattern_proxies(rows, i):
    """候選標籤用型態代理（generate_signals.py 定義）。"""
    h = [r["high"] for r in rows]
    l = [r["low"] for r in rows]
    c = [r["close"] for r in rows]
    out = {"w_bottom_proxy": False, "cup_handle_proxy": False,
           "ascending_triangle_proxy": False}
    if i >= 59:
        seg_l, seg_h = l[i - 59:i + 1], h[i - 59:i + 1]
        lo1 = seg_l[:30].index(min(seg_l[:30]))
        lo2 = 30 + seg_l[30:].index(min(seg_l[30:]))
        neck = max(seg_h[lo1:lo2 + 1]) if lo2 > lo1 else NAN
        out["w_bottom_proxy"] = bool(
            abs(seg_l[lo2] / seg_l[lo1] - 1) < 0.03
            and neck / seg_l[lo1] - 1 > 0.05 and c[i] >= neck * 0.98)
    if i >= 119:
        seg_h, seg_l = h[i - 119:i + 1], l[i - 119:i + 1]
        peak = max(seg_h)
        trough = min(seg_l[seg_h.index(peak):])
        out["cup_handle_proxy"] = bool(
            0.10 <= 1 - trough / peak <= 0.35 and c[i] >= peak * 0.90
            and max(h[i - 9:i + 1]) / min(l[i - 9:i + 1]) - 1 < 0.08)
    if i >= 19:
        h1, h2 = max(h[i - 19:i - 9]), max(h[i - 9:i + 1])
        l1, l2 = min(l[i - 19:i - 9]), min(l[i - 9:i + 1])
        out["ascending_triangle_proxy"] = bool(abs(h2 / h1 - 1) < 0.02 and l2 > l1)
    return out
