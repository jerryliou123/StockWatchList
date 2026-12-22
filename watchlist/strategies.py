"""策略規則（定版，勿改參數；改參數須重新回測）。

右下角反轉：台股評分 築底25/量能20/均線20/外資15/KD-RSI10/相對強度10；
美股 築底30/量能25/均線20/KD-RSI10/相對強度15。門檻 70，防追高過濾在評分後。
候選：台股 A級 TW-GAP15（跳空>5%收黑、隔日開盤、再跳空>5%放棄、+15%止盈、
ATR止損5-12%、最長20日，分數僅顯示）；B級觀察（跳空4-5%收黑增量、
低檔放量長紅漲幅>=7%，同出場，歷史勝率約50-55%，不與A級混算）；
美股 A級 US-E06W（60日漲>20%且RSI2<20
且指標分數>=40、+10%/-10%、最長60日，歷史勝率67.6%、樣本外65.3%）；
B級觀察（US-E06分數<40，歷史勝率57.1%、樣本外53.1%；US-A17對照組，
勝率70.0%但小賺出場、期望值僅+0.70%，不與A級混算）。
美股低檔放量長紅尚未回測，不列入，避免套用台股數字。
全部紙上觀察，不是買進推薦。
"""
import math

from .indicators import candidate_pattern_proxies, pattern_flags

NAN = float("nan")


def _between(x, a, b):
    return not math.isnan(x) and a <= x <= b


# ------------------------------------------------------------ 右下角評分
def reversal_score(rows, i, market):
    r = rows[i]
    w, cup, tri = pattern_flags(rows, i)
    r["pat_w"], r["pat_cup"], r["pat_tri"] = w, cup, tri
    pattern_any = w or cup or tri
    kd_recent = r["kd_cross"] or (i > 0 and rows[i - 1]["kd_cross"])
    momentum = (6 if kd_recent and r["k"] < 55 else 3 if r["k"] > r["d"] else 0) + \
        (4 if _between(r["rsi14"], 45, 65) and i > 0 and r["rsi14"] > rows[i - 1]["rsi14"] else 0)
    if market == "TW":
        comp = {
            "築底結構": (10 if r["higher_low"] else 0) + (10 if pattern_any else 0)
                        + (5 if _between(r["dd120"], -0.45, -0.15) or r["dd120"] >= -0.05 else 0),
            "量能": (8 if r["vol_contract"] < 0.8 else 4 if r["vol_contract"] < 1.0 else 0)
                    + (12 if _between(r["vol_ratio"], 1.5, 3.0) else
                       7 if _between(r["vol_ratio"], 1.2, 1.5) else
                       5 if r["vol_ratio"] > 3.0 else 0),
            "均線": (6 if r["close"] > r["ma20"] else 0) + (5 if r["ma5"] > r["ma10"] else 0)
                    + (5 if r["ma20_slope"] >= 0 else 2 if r["ma20_slope"] > -0.01 else 0)
                    + (4 if _between(r["dist_ma20"], 0, 0.05) else
                       2 if _between(r["dist_ma20"], 0.05, 0.08) else 0),
            "外資": (4 if r["foreign_net"] > 0 else 0)
                    + (6 if r["foreign_streak"] >= 3 else 3 if r["foreign_streak"] == 2 else 0)
                    + (5 if r["foreign_5d_ratio"] > 0.05 else 2 if r["foreign_5d"] > 0 else 0),
            "KD/RSI": momentum,
            "相對強度": 10 if r["rs20"] > 0.05 else 5 if r["rs20"] > 0 else 0,
        }
    else:
        comp = {
            "築底結構": (12 if r["higher_low"] else 0) + (12 if pattern_any else 0)
                        + (6 if _between(r["dd120"], -0.45, -0.15) or r["dd120"] >= -0.05 else 0),
            "量能": (10 if r["vol_contract"] < 0.8 else 5 if r["vol_contract"] < 1.0 else 0)
                    + (15 if _between(r["vol_ratio"], 1.5, 3.0) else
                       9 if _between(r["vol_ratio"], 1.2, 1.5) else
                       6 if r["vol_ratio"] > 3.0 else 0),
            "均線": (7 if r["close"] > r["ma20"] else 0) + (6 if r["ma5"] > r["ma10"] else 0)
                    + (4 if r["ma20_slope"] >= 0 else 2 if r["ma20_slope"] > -0.01 else 0)
                    + (3 if _between(r["dist_ma20"], 0, 0.05) else
                       1 if _between(r["dist_ma20"], 0.05, 0.08) else 0),
            "KD/RSI": momentum,
            "相對強度": 15 if r["rs20"] > 0.05 else 8 if r["rs20"] > 0 else 0,
        }
    return sum(comp.values()), comp


def reversal_signal_type(r):
    """回傳 'reversal'/'breakout'/''（不含評分門檻與大盤狀態）。"""
    common = (r["turnover20"] >= 50_000_000 and r["close"] >= 10
              and r["gain"] <= 0.075 and r["gain"] > -0.02
              and not math.isnan(r["ma20"]) and not math.isnan(r["rs20"]))
    if not common:
        return ""
    if (_between(r["dd120"], -0.50, -0.12) and r["close"] > r["ma20"]
            and r["dist_ma20"] <= 0.06 and r["higher_low"]
            and r["low"] > r["prior20_low"] * 0.99 and r["vol_ratio"] >= 1.2):
        return "reversal"
    if (r["close"] > r["prior20_high"] and r["vol_ratio"] >= 1.4
            and r["ma5"] > r["ma10"] and r["close"] > r["ma20"]
            and r["dist_ma20"] <= 0.09 and r["base_range30"] <= 0.35):
        return "breakout"
    return ""


def exclusion_reasons(r, score):
    out = []
    if score < 70:
        out.append(f"評分{score:.0f}未達70")
    if r["gain"] > 0.075:
        out.append(f"單日漲幅{r['gain']*100:.1f}%超過7.5%防追高上限")
    if not _between(r["dd120"], -0.50, -0.12):
        out.append(f"距120日高點{r['dd120']*100:.1f}%，不在築底區間")
    if r["close"] <= r["ma20"]:
        out.append("收盤未站上月線")
    if r["dist_ma20"] > 0.06:
        out.append(f"高於月線{r['dist_ma20']*100:.1f}%過多")
    if not r["higher_low"]:
        out.append("低點未墊高")
    if r["vol_ratio"] < 1.2:
        out.append(f"量比{r['vol_ratio']:.2f}未達1.2放量")
    if r["turnover20"] < 50_000_000:
        out.append("流動性不足")
    return "；".join(out) or "符合條件"


def reversal_reasons(r, market):
    tags = []
    if r.get("pat_w"):
        tags.append("W底代理")
    if r.get("pat_cup"):
        tags.append("杯柄代理")
    if r.get("pat_tri"):
        tags.append("上升三角代理")
    if r["higher_low"]:
        tags.append("低點墊高")
    if r["vol_contract"] < 0.8:
        tags.append("量縮整理")
    if r["vol_ratio"] >= 1.5:
        tags.append(f"放量{r['vol_ratio']:.1f}x")
    if r["ma5"] > r["ma10"] and r["close"] > r["ma20"]:
        tags.append("均線轉強")
    if market == "TW":
        if r["foreign_streak"] >= 3:
            tags.append(f"外資連買{r['foreign_streak']}日")
        elif r["foreign_net"] > 0:
            tags.append("外資買超")
    if r["k"] < 55 and r["k"] > r["d"]:
        tags.append("KD低檔交叉後")
    if r["rs20"] > 0:
        tags.append("相對大盤強")
    return "、".join(tags)


def reference_prices(r):
    entry = r["neckline"]
    sd = min(max(max(1.5 * r["atr14"], entry - r["base_low"]), 0.03 * entry), 0.10 * entry)
    return {"entry": entry, "stop": entry - sd, "t1": entry + sd,
            "t15": entry + 1.5 * sd, "t2": entry + 2 * sd, "risk": sd}


# ------------------------------------------------------------ 候選策略
def candidate_indicators(rows, i, market, index_ret20=None):
    r = rows[i]
    vr = r["vol_ratio"]
    bullish = r["ma5"] > r["ma10"] > r["ma20"] > r["ma60"]
    ma_status = ("多頭排列（5>10>20>60日線）" if bullish else
                 f"未多頭排列（收盤{'站上' if r['close'] > r['ma20'] else '跌破'}月線、"
                 f"{'站上' if r['close'] > r['ma60'] else '跌破'}季線）")
    ind = {
        "volume_expansion": bool(vr >= 1.5),
        "vol_ratio_vs_20d": round(vr, 2) if not math.isnan(vr) else None,
        "volume_contraction_then_burst": bool(r["vol_contract"] < 0.8 and vr >= 1.5),
        "kd_k": round(r["k"], 1), "kd_d": round(r["d"], 1),
        "kd_golden_cross": bool(r["kd_cross"]), "kd_above_d": bool(r["k"] > r["d"]),
        "ma_bullish_alignment": bool(bullish), "ma_status_zh": ma_status,
        "dist_ma20_pct": round(r["dist_ma20"] * 100, 2),
        "rsi2": round(r["rsi2"], 1) if not math.isnan(r["rsi2"]) else None,
        "rsi14": round(r["rsi14"], 1) if not math.isnan(r["rsi14"]) else None,
        "macd_hist": round(r["macd_hist"], 4),
        "macd_bullish": bool(r["macd"] > r["macd_signal"]),
    }
    ind.update(candidate_pattern_proxies(rows, i))
    if market == "TW":
        # 外資連買天數；無資料（全零且未抓到）以 None 表示，不假裝
        ind["foreign_consecutive_buy_days"] = r["foreign_streak"]
        ind["foreign_buying"] = bool(r["foreign_streak"] >= 3)
    else:
        ind["rs20_vs_spx_pct"] = (round((r["ret20"] - index_ret20) * 100, 2)
                                  if index_ret20 is not None and not math.isnan(r["ret20"]) else None)
    tags = []
    if ind["w_bottom_proxy"]:
        tags.append("W底代理")
    if ind["cup_handle_proxy"]:
        tags.append("杯柄代理")
    if ind["ascending_triangle_proxy"]:
        tags.append("上升三角代理")
    if bullish:
        tags.append("多頭排列")
    if ind["volume_contraction_then_burst"]:
        tags.append("量縮後爆量")
    elif ind["volume_expansion"]:
        tags.append("量能放大")
    if ind["kd_golden_cross"]:
        tags.append("KD黃金交叉")
    if market == "TW" and ind["foreign_buying"]:
        tags.append(f"外資連買{ind['foreign_consecutive_buy_days']}日")
    if market == "US" and ind.get("rs20_vs_spx_pct") and ind["rs20_vs_spx_pct"] > 0:
        tags.append("相對大盤強")
    ind["tags_zh"] = tags
    return ind


SCORE_WEIGHTS = {
    "TW": {"外資連買": 20, "量能": 20, "均線趨勢": 20, "KD": 15, "型態代理": 15, "RSI": 10},
    "US": {"量能": 20, "均線趨勢": 20, "KD": 15, "型態代理": 15, "MACD": 15, "相對強度": 15},
}


def indicator_score(market, ind):
    vr = ind.get("vol_ratio_vs_20d") or 0
    sub = {
        "量能": 1.0 if ind["volume_contraction_then_burst"] else
                0.7 if ind["volume_expansion"] else 0.35 if vr >= 1.0 else 0.0,
        "均線趨勢": 1.0 if ind["ma_bullish_alignment"] else
                    0.6 if "站上月線、站上季線" in ind["ma_status_zh"] else
                    0.35 if "站上月線" in ind["ma_status_zh"] else 0.0,
        "KD": 1.0 if ind["kd_golden_cross"] else
              0.65 if ind["kd_above_d"] and ind["kd_k"] < 80 else
              0.4 if ind["kd_above_d"] else 0.0,
        "型態代理": 0.4 * ind["w_bottom_proxy"] + 0.35 * ind["cup_handle_proxy"]
                    + 0.25 * ind["ascending_triangle_proxy"],
    }
    if market == "TW":
        s = ind.get("foreign_consecutive_buy_days")
        sub["外資連買"] = 1.0 if s is not None and s >= 5 else \
            0.7 if s is not None and s >= 3 else 0.35 if s is not None and s >= 1 else 0.0
        rsi = ind.get("rsi14")
        sub["RSI"] = 1.0 if rsi is not None and 50 <= rsi <= 70 else \
            0.6 if rsi is not None and 40 <= rsi < 50 else \
            0.3 if rsi is not None and 70 < rsi <= 80 else 0.0
    else:
        sub["MACD"] = 1.0 if ind["macd_bullish"] else 0.0
        rs = ind.get("rs20_vs_spx_pct")
        sub["相對強度"] = 1.0 if rs is not None and rs > 5 else \
            0.65 if rs is not None and rs > 0 else 0.3 if rs is not None and rs > -5 else 0.0
    w = SCORE_WEIGHTS[market]
    detail = {k: round(w[k] * sub[k], 1) for k in w}
    return round(sum(detail.values()), 1), detail


def settle(rows, sig_i, tp_pct, sl_dist, max_hold, market):
    """紙上結算：隔日開盤進場、跳空>5%放棄、同日雙觸止損優先、扣成本。"""
    n = len(rows)
    sig_close = rows[sig_i]["close"]
    if sig_i + 1 >= n:
        return {"status": "pending_entry", "entry_date": "", "entry_price": None,
                "exit_date": "", "exit_price": None, "result": "待進場",
                "net_return_pct": None, "hold_days": None}
    entry = rows[sig_i + 1]["open"]
    if entry / sig_close - 1 > 0.05:
        return {"status": "abandoned_gap_up",
                "entry_date": str(rows[sig_i + 1]["date"]), "entry_price": round(entry, 4),
                "exit_date": "", "exit_price": None, "result": "放棄（隔日跳空高開>5%）",
                "net_return_pct": None, "hold_days": None}
    tp, sl = entry * (1 + tp_pct), entry * (1 - sl_dist)
    pending_sl = False
    last_j = min(sig_i + max_hold, n - 1)
    for j in range(sig_i + 1, last_j + 1):
        r, prev = rows[j], rows[j - 1]
        if pending_sl:
            return _done(rows, sig_i, entry, j, r["open"], "止損（跌停順延）", market)
        if j > sig_i + 1 and r["open"] <= sl:
            return _done(rows, sig_i, entry, j, r["open"], "跳空止損", market)
        if j > sig_i + 1 and r["open"] >= tp:
            return _done(rows, sig_i, entry, j, r["open"], "跳空止盈", market)
        if r["low"] <= sl:
            if market == "TW" and r["high"] == r["low"] and r["close"] / prev["close"] - 1 <= -0.095:
                pending_sl = True
                continue
            return _done(rows, sig_i, entry, j, min(r["open"], sl), "止損", market)
        if r["high"] >= tp:
            return _done(rows, sig_i, entry, j, max(r["open"], tp), "止盈", market)
        if j == sig_i + max_hold:
            return _done(rows, sig_i, entry, j, r["close"], "時間出場", market)
    if pending_sl and last_j + 1 < n:
        return _done(rows, sig_i, entry, last_j + 1, rows[last_j + 1]["open"],
                     "止損（跌停順延）", market)
    return {"status": "open", "entry_date": str(rows[sig_i + 1]["date"]),
            "entry_price": round(entry, 4), "exit_date": "", "exit_price": None,
            "result": "持有中", "net_return_pct": None,
            "hold_days": int(last_j - sig_i)}


def _done(rows, sig_i, entry, j, exit_price, reason, market):
    if market == "TW":
        fee, tax, slip = 0.001425 * 0.6, 0.003, 0.001
        net = exit_price * (1 - slip) * (1 - fee - tax) / (entry * (1 + slip) * (1 + fee)) - 1
    else:
        net = exit_price * (1 - 0.0007278) / (entry * (1 + 0.0007)) - 1
    return {"status": "closed", "entry_date": str(rows[sig_i + 1]["date"]),
            "entry_price": round(entry, 4), "exit_date": str(rows[j]["date"]),
            "exit_price": round(exit_price, 4), "result": reason,
            "net_return_pct": round(net * 100, 3), "hold_days": int(j - sig_i)}


def scan_candidates(rows, market, lookback_days=200):
    """掃描近 lookback 交易日候選訊號（含冷卻去重），回傳訊號 dict list。"""
    out = []
    start = max(0, len(rows) - lookback_days)
    for i in range(start, len(rows)):
        r = rows[i]
        if market == "TW":
            base_tw = r["close"] >= 10 and r["turnover20"] >= 5e7
            if base_tw and r["close"] <= r["open"] and r["gap"] > 0.04:
                sl = min(max(2.5 * r["atr14"] / r["close"], 0.05), 0.12)
                if r["gap"] > 0.05:
                    out.append({"strategy": "TW-GAP15", "grade": "A",
                                "source_zh": "A級｜跳空>5%收黑",
                                "hist_win": "歷史勝率62.8%（樣本外64.6%）",
                                "_i": i, "tp_pct": 0.15,
                                "sl_dist": sl, "max_hold": 20,
                                "reason": f"開盤跳空上漲 {r['gap']*100:.1f}% 但收盤低於開盤（收黑），強勢跳空後回落，隔日觀察是否續強"})
                else:
                    out.append({"strategy": "TW-GAP45", "grade": "B",
                                "source_zh": "B級｜跳空4-5%收黑",
                                "hist_win": "歷史勝率54.5%",
                                "_i": i, "tp_pct": 0.15,
                                "sl_dist": sl, "max_hold": 20,
                                "reason": f"開盤跳空上漲 {r['gap']*100:.1f}%（4-5%增量）但收盤低於開盤（收黑），品質低於A級，僅觀察"})
            # B級：低檔放量長紅（漲幅>=7%版，定義同 signal_pool 回測）
            if base_tw and i >= 1:
                prev = rows[i - 1]
                body = (r["close"] - r["open"]) / prev["close"]
                if (_between(prev["dd120"], -0.50, -0.05)
                        and not math.isnan(prev["dist_ma20"])
                        and prev["dist_ma20"] <= 0.06
                        and r["vol_ratio"] >= 2.0 and r["gain"] >= 0.07
                        and r["close"] > r["open"] and body >= 0.03):
                    sl = min(max(2.5 * r["atr14"] / r["close"], 0.05), 0.12)
                    out.append({"strategy": "TW-LOWRED7", "grade": "B",
                                "source_zh": "B級｜低檔放量長紅7%",
                                "hist_win": "歷史勝率50.6%",
                                "_i": i, "tp_pct": 0.15,
                                "sl_dist": sl, "max_hold": 20,
                                "reason": f"低檔放量長紅：當日漲 {r['gain']*100:.1f}%、量比 {r['vol_ratio']:.1f}x、前日距120日高點 {prev['dd120']*100:.1f}%，起漲第一根觀察，隔日跳空>5%放棄"})
        else:
            base = r["close"] >= 10 and r["dollar_vol20_prior"] >= 50e6 and i >= 59
            if not base:
                continue
            if r["ret60"] > 0.20 and r["rsi2"] < 20:
                out.append({"strategy": "US-E06", "_i": i, "tp_pct": 0.10,
                            "sl_dist": 0.10, "max_hold": 60,
                            "reason": f"60日漲 {r['ret60']*100:.0f}% 的強勢股短線急跌，RSI2 跌到 {r['rsi2']:.0f}（超賣），觀察強勢回檔反彈"})
            if r["rsi14"] < 30 and r["close"] > r["ma200"]:
                rr = min(max(2.5 * r["atr14"] / r["close"], 0.02), 0.08)
                out.append({"strategy": "US-A17", "_i": i, "tp_pct": 0.5 * rr,
                            "sl_dist": rr, "max_hold": 10,
                            "reason": f"長期趨勢在200日線之上，但 RSI14 跌到 {r['rsi14']:.0f}（超賣），觀察急跌反彈（小賺出場對照組）"})
    # 冷卻去重（同策略同股）
    deduped, last = [], {}
    for s in sorted(out, key=lambda x: (x["strategy"], x["_i"])):
        if s["_i"] <= last.get(s["strategy"], -10 ** 9):
            continue
        deduped.append(s)
        if market == "TW":
            st = settle(rows, s["_i"], s["tp_pct"], s["sl_dist"], s["max_hold"], "TW")
            if st["status"] == "closed":
                exit_i = next(j for j, r in enumerate(rows)
                              if str(r["date"]) == st["exit_date"])
                last[s["strategy"]] = exit_i
            elif st["status"] == "abandoned_gap_up":
                last[s["strategy"]] = s["_i"]
            else:
                last[s["strategy"]] = s["_i"] + s["max_hold"]
        else:
            last[s["strategy"]] = s["_i"] + s["max_hold"]
    return deduped


def settle_reversal(rows, sig_i, market):
    """右下角紙上結算（同回測基準）：隔日開盤進場、跳空>5%放棄、
    止損距離 clip(max(1.5ATR, 進場-築底低點),3%,10%)、目標2R、
    第5日收盤未高於進場則隔日開盤時間出場、最長20日、同日雙觸止損優先、扣成本。"""
    n = len(rows)
    sig_close = rows[sig_i]["close"]
    if sig_i + 1 >= n:
        return {"status": "pending_entry", "entry_date": "", "entry_price": None,
                "exit_date": "", "exit_price": None, "result": "待進場",
                "net_return_pct": None, "hold_days": None,
                "stop": None, "target": None}
    entry_i = sig_i + 1
    entry = rows[entry_i]["open"]
    if entry > sig_close * 1.05:
        return {"status": "abandoned_gap_up",
                "entry_date": str(rows[entry_i]["date"]),
                "entry_price": round(entry, 4), "exit_date": "",
                "exit_price": None, "result": "放棄（隔日跳空高開>5%）",
                "net_return_pct": None, "hold_days": None,
                "stop": None, "target": None}
    sd = min(max(max(1.5 * rows[sig_i]["atr14"], entry - rows[sig_i]["base_low"]),
                 0.03 * entry), 0.10 * entry)
    stop, target = entry - sd, entry + 2 * sd
    last_i = min(entry_i + 19, n - 1)
    exit_price = exit_i = exit_reason = None
    for j in range(entry_i, last_i + 1):
        r = rows[j]
        hold = j - entry_i + 1
        if r["open"] <= stop:
            exit_price, exit_i, exit_reason = r["open"], j, "跳空止損"; break
        if r["low"] <= stop:
            exit_price, exit_i, exit_reason = stop, j, "止損"; break
        if r["high"] >= target:
            exit_price, exit_i, exit_reason = target, j, "止盈（2R）"; break
        if hold == 5 and r["close"] <= entry:
            if j + 1 < n and j + 1 <= entry_i + 19:
                exit_price = rows[j + 1]["open"]; exit_i = j + 1
                exit_reason = "時間出場（5日未轉強）"; break
            if j == n - 1:
                break  # 待隔日開盤時間出場，仍持有中
        if j == entry_i + 19:
            exit_price, exit_i, exit_reason = r["close"], j, "時間出場（滿20日）"; break
    if exit_price is None:
        return {"status": "open", "entry_date": str(rows[entry_i]["date"]),
                "entry_price": round(entry, 4), "exit_date": "",
                "exit_price": None, "result": "持有中",
                "net_return_pct": None, "hold_days": int(last_i - entry_i + 1),
                "stop": round(stop, 4), "target": round(target, 4)}
    if market == "TW":
        fee, tax, slip = 0.001425 * 0.6, 0.003, 0.001
        net = exit_price * (1 - slip) * (1 - fee - tax) / (entry * (1 + slip) * (1 + fee)) - 1
    else:
        net = (exit_price * (1 - 0.0005) * (1 - 0.0002 - 0.0000278)
               / (entry * (1 + 0.0005) * (1 + 0.0002)) - 1)
    return {"status": "closed", "entry_date": str(rows[entry_i]["date"]),
            "entry_price": round(entry, 4),
            "exit_date": str(rows[exit_i]["date"]),
            "exit_price": round(exit_price, 4), "result": exit_reason,
            "net_return_pct": round(net * 100, 3),
            "hold_days": int(exit_i - entry_i + 1),
            "stop": round(stop, 4), "target": round(target, 4)}


def scan_reversal_paper(rows, market, market_ok_by_date, lookback_days=140):
    """掃描右下角合格訊號（評分>=70且型態成立）供近30日紙上紀錄。

    大盤強（market_ok）才紙上進場結算；大盤偏弱只記擱置未進場、不計損益。
    同股同型態20交易日冷卻（同回測）；擱置／放棄重複訊號亦20日去重，
    但擱置不阻擋之後大盤轉強的正式進場。回傳含 _i 的 dict list。"""
    out = []
    last_taken, last_shelved, last_abandoned = {}, {}, {}
    start = max(60, len(rows) - lookback_days)
    for i in range(start, len(rows)):
        r = rows[i]
        sig_type = reversal_signal_type(r)
        if not sig_type:
            continue
        score, _comp = reversal_score(rows, i, market)
        if score < 70:
            continue
        if i - last_taken.get(sig_type, -10 ** 9) <= 20:
            continue
        ref = reference_prices(r)
        base_row = {"_i": i, "signal_type": sig_type, "score": score,
                    "close": round(r["close"], 4),
                    "entry_ref": round(ref["entry"], 4),
                    "reasons": reversal_reasons(r, market)}
        if not market_ok_by_date.get(r["date"], False):
            if i - last_shelved.get(sig_type, -10 ** 9) <= 20:
                continue
            last_shelved[sig_type] = i
            out.append({**base_row, "status": "shelved",
                        "entry_date": "", "entry_price": None,
                        "exit_date": "", "exit_price": None,
                        "result": "擱置未進場（大盤偏弱）",
                        "net_return_pct": None, "hold_days": None,
                        "stop": round(ref["stop"], 4),
                        "target": round(ref["t2"], 4)})
            continue
        st = settle_reversal(rows, i, market)
        if st["status"] == "abandoned_gap_up":
            if i - last_abandoned.get(sig_type, -10 ** 9) <= 20:
                continue
            last_abandoned[sig_type] = i
            st = {**st, "stop": round(ref["stop"], 4),
                  "target": round(ref["t2"], 4)}
        else:
            last_taken[sig_type] = i
        out.append({**base_row, **st})
    return out


def trend_score(r):
    """美股16檔趨勢分（原頁面權重：均線排列/斜率30、價格相對均線20、RSI/MACD20、量能10、相對強度20）。"""
    align = sum([r["ma5"] > r["ma10"], r["ma10"] > r["ma20"],
                 r["ma20"] > r["ma50"], r["ma50"] > r["ma200"]]) / 4
    slope = 1.0 if r["ma20_slope"] > 0.01 else 0.6 if r["ma20_slope"] > 0 else 0.2
    above = sum([r["close"] > r["ma20"], r["close"] > r["ma50"],
                 r["close"] > r["ma200"]]) / 3
    rsi_part = 1.0 if _between(r["rsi14"], 50, 70) else 0.6 if _between(r["rsi14"], 40, 80) else 0.2
    macd_part = 1.0 if r["macd"] > r["macd_signal"] else 0.2
    vol_part = 1.0 if _between(r["vol_ratio"], 1.0, 2.5) else 0.5
    rs_part = 1.0 if r["rs20"] > 0.03 else 0.7 if r["rs20"] > 0 else 0.3
    return round(30 * (0.6 * align + 0.4 * slope) + 20 * above
                 + 20 * (0.5 * rsi_part + 0.5 * macd_part)
                 + 10 * vol_part + 20 * rs_part, 1)
