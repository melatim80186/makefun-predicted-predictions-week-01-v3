#!/usr/bin/env python3
"""Selat Probability Desk v3 - live tick bot for predicted-predictions-week-01.

Diagnosis behind v3: the v2 book only reached ~21% gross (10 scaled
names, the rest stuck at probe size), leaving 79% of equity in idle
cash one day before the Dec-31 settlement batch.  Remaining carry on
the old book is only about $521 if everything wins, which caps the
final MPPM near 0.60 in simulation while the paid bar keeps rising
as rival carry books settle.  V3 therefore deploys the idle cash
into near-certain favorites (probe price 0.90-0.996) that resolve on
Dec 31, diversified across independent names with per-name and
cluster caps, then redeploys a smaller wave into January favorites
for mark drift until the Jan-3 deadline.

Mechanics: predicted.gg serves no quotes, so price discovery is a
tiny market probe (qty 5) whose fill price is recorded; scale-in
uses limit orders a few ticks above the probe/mark, rounded to the
instrument price grid.  Every tick reconciles account, positions
and open orders before placing anything, so a rerun never doubles
a leg.  Transport retries happen only before an order is sent; an
ambiguous send is resolved from the order list, never resent blind.
Orders are tagged mf1.<commit8>.<n> with a persisted counter.
"""
import json
import math
import os
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timezone

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("MF_COMMIT8", "00000000")
STATE_PATH = os.environ.get("BOT_STATE", "bot-state-v3.json")
DRY = "--dry-run" in sys.argv or os.environ.get("DRY_RUN") == "1"

# (symbol, cluster, wave) - wave 1 resolves Dec 31, wave 2 is January drift.
UNIVERSE = [
    ("WILL_CHINA_INVADE_TAIWAN_BEFORE_2027_NO.POLYMARKET", "taiwan", 1),
    ("WILL_TRUMP_VETO_THE_CHIP_EXPORT_BILL_NO.POLYMARKET", "veto", 1),
    ("WILL_DELCY_RODRGUEZ_BE_THE_LEADER_OF_VENE_8A3211AA_NO.POLYMARKET", "delcy", 1),
    ("PUTIN_OUT_BEFORE_2027_346_NO.POLYMARKET", "leaders", 1),
    ("TRUMP_OUT_AS_PRESIDENT_BEFORE_2027_NO.POLYMARKET", "leaders", 1),
    ("XI_JINPING_OUT_BEFORE_2027_NO.POLYMARKET", "leaders", 1),
    ("WILL_AVENGERS_DOOMSDAY_BE_THE_TOP_GROSSIN_B4292221_NO.POLYMARKET", "movie", 1),
    ("WILL_SPIDER_MAN_BRAND_NEW_DAY_BE_THE_TOP_6EF5F8A1_NO.POLYMARKET", "movie", 1),
    ("WILL_ANTHROPIC_HAVE_THE_BEST_AI_MODEL_AT_99047CD2_NO.POLYMARKET", "ai", 1),
    ("WILL_XAI_HAVE_THE_BEST_AI_MODEL_AT_THE_EN_832E43E9_NO.POLYMARKET", "ai", 1),
    ("EX_CUBA_LEADER_RAUL_CASTRO_IN_US_CUSTODY_D9AB8E5F_NO.POLYMARKET", "cuba", 1),
    ("MIGUEL_DAZ_CANEL_OUT_AS_PRESIDENT_OF_CUBA_799D0BD8_NO.POLYMARKET", "cuba", 1),
    ("US_X_CUBA_EFFECTIVE_CEASEFIRE_CONTINUES_B87D7423_YES.POLYMARKET", "cuba", 1),
    ("CUBAN_REGIME_FALLS_IN_2026_NO.POLYMARKET", "cuba", 1),
    ("WILL_THE_US_INVADE_CUBA_IN_2026_NO.POLYMARKET", "cuba", 1),
    ("WILL_BITCOIN_DIP_TO_45K_IN_DECEMBER_2026_E2AA5015_NO.POLYMARKET", "btc", 1),
    ("WILL_BITCOIN_DIP_TO_47PT5K_IN_DECEMBER_20_677EBB75_NO.POLYMARKET", "btc", 1),
    ("WILL_BITCOIN_REACH_55K_IN_DECEMBER_2026_NO.POLYMARKET", "btc", 1),
    ("WILL_BITCOIN_DIP_TO_40000_BY_DECEMBER_31_5AFB6E1A_NO.POLYMARKET", "btc", 1),
    ("US_IRAN_FINAL_NUCLEAR_DEAL_BY_DECEMBER_31_2026_191_NO.POLYMARKET", "iran", 1),
    ("WILL_THE_IRANIAN_REGIME_FALL_BY_THE_END_OF_2026_NO.POLYMARKET", "iran", 1),
    ("WILL_THE_US_INVADE_IRAN_BEFORE_2027_NO.POLYMARKET", "iran", 1),
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET", "iran", 1),
    ("US_X_IRAN_EFFECTIVE_CEASEFIRE_CONTINUES_378A9D4E_YES.POLYMARKET", "iran", 1),
    ("WILL_THERE_BE_NO_CHANGE_IN_FED_INTEREST_AD820E18_YES.POLYMARKET", "fed", 1),
    ("WILL_THE_FED_INCREASE_INTEREST_RATES_BY_2_26AC6432_NO.POLYMARKET", "fed", 1),
    ("CUBAN_REGIME_FALLS_BY_JUNE_30_2027_NO.POLYMARKET", "cuba2", 1),
    ("WILL_SATOSHI_MOVE_ANY_BITCOIN_BY_JUNE_30_2027_NO.POLYMARKET", "satoshi", 1),
    ("WILL_CHINA_INVADE_TAIWAN_BY_DECEMBER_31_2027_NO.POLYMARKET", "taiwan2", 1),
    ("US_X_CUBA_EFFECTIVE_CEASEFIRE_CONTINUES_60682D74_YES.POLYMARKET", "cuba2", 1),
    ("WILL_THERE_BE_NO_CHANGE_IN_FED_INTEREST_AD820E18_YES.POLYMARKET", "fed", 2),
    ("WILL_THE_FED_INCREASE_INTEREST_RATES_BY_2_26AC6432_NO.POLYMARKET", "fed", 2),
    ("WILL_THE_FED_DECREASE_INTEREST_RATES_BY_2_23A2493F_NO.POLYMARKET", "fed", 2),
    ("US_X_CUBA_EFFECTIVE_CEASEFIRE_CONTINUES_3B5119F0_YES.POLYMARKET", "cuba2", 2),
    ("US_X_CUBA_EFFECTIVE_CEASEFIRE_CONTINUES_60682D74_YES.POLYMARKET", "cuba2", 2),
    ("CUBAN_REGIME_FALLS_BY_JANUARY_31_2027_NO.POLYMARKET", "cuba2", 2),
    ("CUBAN_REGIME_FALLS_BY_JUNE_30_2027_NO.POLYMARKET", "cuba2", 2),
    ("WILL_SATOSHI_MOVE_ANY_BITCOIN_BY_JUNE_30_2027_NO.POLYMARKET", "satoshi", 2),
    ("WILL_CHINA_INVADE_TAIWAN_BY_DECEMBER_31_2027_NO.POLYMARKET", "taiwan2", 2),
]
CLUSTER_CAP = {"cuba": 0.14, "btc": 0.15, "iran": 0.11, "movie": 0.06,
               "ai": 0.06, "leaders": 0.10, "fed": 0.12, "cuba2": 0.12}
WAVE1 = {"name_cap": 0.032, "gross_cap": 0.82, "lo": 0.90, "hi": 0.996}
WAVE2 = {"name_cap": 0.04, "gross_cap": 0.45, "lo": 0.88, "hi": 0.99}
SETTLEMENT = datetime(2027, 1, 1, tzinfo=timezone.utc)


def http(method, path, body=None, retry=True):
    """curl transport with backoff; retries only on transport failure."""
    attempts = 4 if retry else 1
    for i in range(attempts):
        cmd = ["curl", "-s", "-m", "40", "-X", method,
               "-H", "Authorization: Bearer " + KEY,
               "-H", "User-Agent: Mozilla/5.0",
               "-H", "Content-Type: application/json",
               "-w", "\n%{http_code}", API + path]
        if body is not None:
            cmd += ["-d", json.dumps(body)]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True,
                                 timeout=50).stdout
            text, _, code = out.rpartition("\n")
            data = json.loads(text) if text.strip() else {}
            if code == "429" and i + 1 < attempts:
                time.sleep(2 ** i * 3)
                continue
            return int(code or 0), data
        except Exception:
            if i + 1 >= attempts:
                raise
            time.sleep(2 ** i * 2)
    return 0, {}


def get_items(path):
    code, data = http("GET", path)
    if code != 200:
        raise RuntimeError(f"GET {path} -> {code}")
    return data.get("items", data) if isinstance(data, dict) else data


def load_state():
    try:
        return json.load(open(STATE_PATH))
    except Exception:
        return {"counter": 100, "probes": {}, "exited": []}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(state, fh, indent=1, sort_keys=True)
    os.replace(tmp, STATE_PATH)


def next_tag(state):
    state["counter"] = int(state.get("counter", 100)) + 1
    return f"mf1.{COMMIT8}.{state['counter']}"


def grid_price(price, increment):
    steps = math.ceil((price + 0.004) / increment - 1e-9)
    return round(min(0.997, steps * increment), 4)


def place(state, symbol, side, qty, limit, effect="open"):
    tag = next_tag(state)
    body = {"asset_class": "prediction", "symbol": symbol, "side": side,
            "qty": f"{qty:.2f}", "type": "limit",
            "limit_price": f"{limit:.4f}".rstrip("0").rstrip("."),
            "time_in_force": "gtc", "position_effect": effect,
            "client_order_id": tag}
    if DRY:
        print("DRY", body)
        return {"status": "dry", "client_order_id": tag}
    save_state(state)
    code, data = http("POST", "/v1/orders", body, retry=False)
    if isinstance(data, dict) and isinstance(data.get("order"), dict):
        data = data["order"]
    if code not in (200, 201, 202):
        # Ambiguous or refused: resolve from the order list, never resend.
        try:
            for order in get_items("/v1/orders?limit=20"):
                if order.get("client_order_id") == tag:
                    print("resolved", tag, order.get("status"))
                    return order
        except Exception as exc:
            print("resolve failed", tag, exc)
        print("order refused", symbol, code, str(data)[:200])
        return None
    print("placed", tag, symbol, side, qty, "@", limit,
          data.get("status"), data.get("avg_fill_price"))
    return data


def main():
    if not KEY:
        print("CT_API_KEY missing")
        return 1
    state = load_state()
    now = datetime.now(timezone.utc)
    wave = 1 if now < SETTLEMENT else 2
    cfg = WAVE1 if wave == 1 else WAVE2
    print("tick", now.isoformat(), "wave", wave, "dry" if DRY else "live")

    code, account = http("GET", "/v1/account")
    if code != 200:
        print("account fetch failed", code)
        return 1
    equity = float(account["equity"])
    cash = float(account["cash"])
    positions = {p["symbol"]: p for p in get_items("/v1/positions")}
    open_orders = [o for o in get_items("/v1/orders?limit=50")
                   if o.get("status") in ("open", "pending", "new",
                                          "accepted", "partially_filled")]
    busy = {o["symbol"] for o in open_orders}
    gross = sum(float(p["market_value"]) for p in positions.values())
    print(f"equity {equity:.0f} cash {cash:.0f} gross {gross:.0f} "
          f"({gross / equity:.1%}) positions {len(positions)}")

    # Thesis-break exit: a favorite that collapsed gets sold, not averaged.
    for symbol, pos in list(positions.items()):
        mark = float(pos["mark_price"])
        qty = float(pos["qty"])
        if mark <= 0.65 and qty > 100 and symbol not in busy:
            print("thesis break", symbol, mark)
            place(state, symbol, "sell", qty, max(0.01, mark - 0.02),
                  effect="close")
            state.setdefault("exited", []).append(symbol)

    instruments = {}
    cursor = None
    for _ in range(6):
        path = ("/v1/instruments?asset_class=prediction"
                "&resolution_status=open&limit=100")
        if cursor:
            path += "&cursor=" + urllib.parse.quote(cursor)
        code, data = http("GET", path)
        if code != 200:
            break
        for item in data.get("items", []):
            instruments[item["symbol"]] = item
        cursor = data.get("next_cursor")
        if not data.get("has_more"):
            break

    cluster_mv = {}
    for symbol, cluster, w in UNIVERSE:
        if symbol in positions:
            cluster_mv[cluster] = (cluster_mv.get(cluster, 0.0)
                                   + float(positions[symbol]["market_value"]))

    for symbol, cluster, w in UNIVERSE:
        if w != wave or symbol in busy:
            continue
        inst = instruments.get(symbol)
        if inst is None or inst.get("close_only"):
            continue
        if gross >= cfg["gross_cap"] * equity:
            print("gross cap reached")
            break
        pos = positions.get(symbol)
        current = float(pos["market_value"]) if pos else 0.0
        target = cfg["name_cap"] * equity
        cap = CLUSTER_CAP.get(cluster, cfg["name_cap"] * 2) * equity
        room = min(target - current, cap - cluster_mv.get(cluster, 0.0),
                   cfg["gross_cap"] * equity - gross, cash - 500)
        if room < 400:
            continue
        if pos and float(pos["qty"]) >= 5:
            price = float(pos["mark_price"])
        elif symbol in state.get("probes", {}):
            price = float(state["probes"][symbol])
        else:
            # Probe: minimum-size market order reveals the fill price.
            tag = next_tag(state)
            body = {"asset_class": "prediction", "symbol": symbol,
                    "side": "buy", "qty": "5", "type": "market",
                    "time_in_force": "gtc", "position_effect": "open",
                    "client_order_id": tag}
            if DRY:
                print("DRY probe", symbol)
                continue
            save_state(state)
            code, data = http("POST", "/v1/orders", body, retry=False)
            if isinstance(data, dict) and isinstance(data.get("order"), dict):
                data = data["order"]
            fill = data.get("avg_fill_price") if isinstance(data, dict) else None
            if code not in (200, 201, 202) or not fill:
                print("probe failed", symbol, code, str(data)[:160])
                continue
            price = float(fill)
            state.setdefault("probes", {})[symbol] = price
            save_state(state)
            print("probe", symbol, price)
        if not (cfg["lo"] <= price <= cfg["hi"]):
            print("skip band", symbol, price)
            continue
        increment = float(inst.get("price_increment") or 0.001)
        limit = grid_price(price, increment)
        notional = min(room, 0.20 * equity)
        qty = math.floor(notional / limit * 100) / 100
        if qty < 5:
            continue
        result = place(state, symbol, "buy", qty, limit)
        if result:
            gross += qty * limit
            cash -= qty * limit
            cluster_mv[cluster] = cluster_mv.get(cluster, 0.0) + qty * limit
            time.sleep(1)
    save_state(state)
    print("done gross~", round(gross), "counter", state["counter"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
