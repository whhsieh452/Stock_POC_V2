#!/usr/bin/env python3
"""
Pure-stdlib daily updater for 台股 ABC+H / SOP 3.0 多股儀表板.
Fetches TWSE STOCK_DAY (OHLCV) and recalculates MA5/10/20, dynamic 5W MA, Z20,
20D max drawdown, 5D return, and 5-rule swing checklist in data.json.
"""
import datetime as dt
import json
import math
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ABCH-Dashboard-Updater/1.0)"}


def fetch_json(url: str, timeout: int = 15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_twse_price(val: str):
    cleaned = val.replace(",", "").strip()
    if cleaned in ("", "--", "X"):
        return None
    return float(cleaned)


def fetch_recent_stock_day(code: str, months_back: int = 2):
    today = dt.date.today()
    rows = []
    for offset in range(months_back - 1, -1, -1):
        y = today.year
        m = today.month - offset
        while m <= 0:
            m += 12
            y -= 1
        date_str = f"{y:04d}{m:02d}01"
        url = f"https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY?date={date_str}&stockNo={code}&response=json"
        try:
            payload = fetch_json(url)
            if payload.get("stat") == "OK":
                for r in payload.get("data", []):
                    # r = [民國年月日, 成交股數, 成交金額, 開盤, 最高, 最低, 收盤, 漲跌, 筆數]
                    d_parts = r[0].split("/")
                    mm_dd = f"{int(d_parts[1]):02d}/{int(d_parts[2]):02d}"
                    iso_d = f"{int(d_parts[0]) + 1911:04d}-{int(d_parts[1]):02d}-{int(d_parts[2]):02d}"
                    c = parse_twse_price(r[6])
                    o = parse_twse_price(r[3]) or c
                    h = parse_twse_price(r[4]) or c
                    l = parse_twse_price(r[5]) or c
                    v_lots = round(int(r[1].replace(",", "")) / 1000)
                    if c is not None:
                        rows.append({"iso": iso_d, "label": mm_dd, "o": o, "h": h, "l": l, "c": c, "v": v_lots})
        except Exception as exc:
            print(f"[WARN] {code} {date_str} fetch failed: {exc}")
    # Deduplicate by iso date
    seen = {}
    for item in rows:
        seen[item["iso"]] = item
    return [seen[k] for k in sorted(seen.keys())]


def update_stock_metrics(stock: dict, rows: list):
    if len(rows) < 6:
        return False
    recent = rows[-20:]
    closes = [r["c"] for r in recent]
    latest = recent[-1]
    prev = recent[-2]

    stock["close"] = latest["c"]
    stock["change"] = round(latest["c"] - prev["c"], 2)
    stock["change_pct"] = round((latest["c"] / prev["c"] - 1) * 100, 2) if prev["c"] else 0.0
    stock["ohlc_today"] = {"o": latest["o"], "h": latest["h"], "l": latest["l"], "c": latest["c"], "v": latest["v"]}
    stock["dates"] = [r["label"] for r in recent]
    stock["closes"] = closes
    stock["volumes"] = [r["v"] for r in recent]

    ma5 = sum(closes[-5:]) / min(5, len(closes))
    ma10 = sum(closes[-10:]) / min(10, len(closes))
    ma20 = sum(closes) / len(closes)
    std20 = math.sqrt(sum((x - ma20) ** 2 for x in closes) / len(closes)) if len(closes) > 1 else 0.0
    z20 = round((latest["c"] - ma20) / std20, 2) if std20 > 0 else 0.0
    ret5 = round((closes[-1] / closes[-6] - 1) * 100, 2) if len(closes) >= 6 and closes[-6] else 0.0

    peak = closes[0]
    mdd = 0.0
    for val in closes:
        if val > peak:
            peak = val
        if peak > 0:
            mdd = max(mdd, (peak - val) / peak * 100)
    mdd = round(mdd, 2)

    stock["ma"]["ma5"] = round(ma5, 2)
    stock["ma"]["ma10"] = round(ma10, 2)
    stock["ma"]["ma20"] = round(ma20, 2)
    stock["z20"] = z20
    stock["ret_5d"] = ret5
    stock["mdd_20d"] = mdd

    # Rebuild automated 3 technical checks in checklist
    for item in stock.get("checklist", []):
        if "Z 分數" in item["name"]:
            item["detail"] = f"近 20 日均價 {ma20:.2f}、母體標準差 {std20:.2f}，Z = {z20:+.2f}"
            item["status"] = "符合" if z20 <= 0.5 else "未通過"
        elif "近 5 日漲幅" in item["name"]:
            item["detail"] = f"近 5 日報酬 {ret5:+.2f}%（上限 15%）"
            item["status"] = "符合" if ret5 <= 15.0 else "未通過"
        elif "最大回撤" in item["name"]:
            item["detail"] = f"近 20 日收盤最大回撤 {mdd:.2f}%（上限 12%）"
            item["status"] = "符合" if mdd < 12.0 else "未通過"

    return latest["iso"]


def main():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    latest_iso = data["meta"].get("data_date", "")
    updated_count = 0

    for code, stock in data.get("stocks", {}).items():
        print(f"Fetching TWSE data for {code} {stock.get('name', '')}...")
        rows = fetch_recent_stock_day(code, months_back=2)
        if rows:
            res_iso = update_stock_metrics(stock, rows)
            if res_iso:
                updated_count += 1
                if res_iso > latest_iso:
                    latest_iso = res_iso
                print(f"  -> updated {code}: close={stock['close']}, mdd={stock['mdd_20d']}%, z20={stock['z20']}")
        else:
            print(f"  -> skipped {code} (no fresh rows)")

    if updated_count > 0:
        now_tw = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds")
        data["meta"]["updated_at"] = now_tw
        data["meta"]["data_date"] = latest_iso
        DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved data.json ({updated_count} stocks updated, data_date={latest_iso}).")
    else:
        print("No stocks updated; keeping existing data.json unchanged.")


if __name__ == "__main__":
    main()
