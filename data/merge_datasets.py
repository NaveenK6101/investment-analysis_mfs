"""Merge the cap-category dataset, sector dataset, sector composites, and
crypto dataset into one combined dataset for the leaderboard page. Union
the dates (reindexing every fund set onto the combined weekly axis) and
union the benchmark lists (nifty50/nifty500 are shared keys, kept once).
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent  # the data/ folder, wherever the repo is checked out

# categories made of real equity/multi-asset mutual funds: a week without their NAVs is not a finished week
EQUITY_MF_CATEGORIES = {
    "Small Cap", "Large Cap", "Flexi Cap", "Multi Cap", "Multi Asset",
    "Banking & Financial Services", "Pharma & Healthcare", "Technology / IT",
    "Consumption / FMCG", "Infrastructure", "PSU", "Energy & Power", "Manufacturing",
}


def main() -> None:
    cap = json.load(open(BASE / "leaderboard_full_dataset.json", encoding="utf-8"))
    sec = json.load(open(BASE / "sector_dataset.json", encoding="utf-8"))
    comp = json.load(open(BASE / "sector_composite_pseudo_funds.json", encoding="utf-8"))
    crypto = json.load(open(BASE / "crypto_dataset.json", encoding="utf-8"))
    metals = json.load(open(BASE / "metals_dataset.json", encoding="utf-8"))
    sif = json.load(open(BASE / "sif_dataset.json", encoding="utf-8"))
    debt = json.load(open(BASE / "debt_dataset.json", encoding="utf-8"))
    assetcls = json.load(open(BASE / "asset_class_dataset.json", encoding="utf-8"))
    globalmkt = json.load(open(BASE / "global_markets_dataset.json", encoding="utf-8"))
    nps = json.load(open(BASE / "nps_dataset.json", encoding="utf-8"))
    etf = json.load(open(BASE / "etf_dataset.json", encoding="utf-8"))

    all_dates = sorted(set(cap["dates"]) | set(sec["dates"]) | set(comp["dates"]) | set(crypto["dates"])
                        | set(metals["dates"]) | set(sif["dates"]) | set(debt["dates"]) | set(assetcls["dates"])
                        | set(globalmkt["dates"]) | set(nps["dates"]) | set(etf["dates"]))
    cap_idx = {d: i for i, d in enumerate(cap["dates"])}
    sec_idx = {d: i for i, d in enumerate(sec["dates"])}
    comp_idx = {d: i for i, d in enumerate(comp["dates"])}
    crypto_idx = {d: i for i, d in enumerate(crypto["dates"])}
    metals_idx = {d: i for i, d in enumerate(metals["dates"])}
    sif_idx = {d: i for i, d in enumerate(sif["dates"])}
    debt_idx = {d: i for i, d in enumerate(debt["dates"])}
    assetcls_idx = {d: i for i, d in enumerate(assetcls["dates"])}
    globalmkt_idx = {d: i for i, d in enumerate(globalmkt["dates"])}
    nps_idx = {d: i for i, d in enumerate(nps["dates"])}
    etf_idx = {d: i for i, d in enumerate(etf["dates"])}

    def reindex(values, idx_map):
        return [values[idx_map[d]] if d in idx_map else None for d in all_dates]

    funds = []
    for f in cap["funds"]:
        funds.append({**f, "values": reindex(f["values"], cap_idx)})
    for f in sec["funds"]:
        funds.append({**f, "values": reindex(f["values"], sec_idx)})
    for f in comp["funds"]:
        funds.append({**f, "values": reindex(f["values"], comp_idx)})
    for f in crypto["funds"]:
        funds.append({**f, "values": reindex(f["values"], crypto_idx)})
    for f in metals["funds"]:
        funds.append({**f, "values": reindex(f["values"], metals_idx)})
    for f in sif["funds"]:
        funds.append({"key": f["key"], "name": f["name"], "category": f["category"],
                       "values": reindex(f["values"], sif_idx)})
    for f in debt["funds"]:
        funds.append({**f, "values": reindex(f["values"], debt_idx)})
    for f in assetcls["funds"]:
        funds.append({**f, "values": reindex(f["values"], assetcls_idx)})
    for f in globalmkt["funds"]:
        funds.append({**f, "values": reindex(f["values"], globalmkt_idx)})
    for f in nps["funds"]:
        funds.append({**f, "values": reindex(f["values"], nps_idx)})
    for f in etf["funds"]:
        funds.append({**f, "values": reindex(f["values"], etf_idx)})

    bench_by_key = {}
    for b in cap["benchmarks"]:
        bench_by_key[b["key"]] = {**b, "values": reindex(b["values"], cap_idx)}
    for b in sec["benchmarks"]:
        if b["key"] in bench_by_key:
            continue  # nifty50 / nifty500 already carried from cap dataset
        bench_by_key[b["key"]] = {**b, "values": reindex(b["values"], sec_idx)}
    ab = assetcls["benchmark"]
    if ab["key"] not in bench_by_key:  # nifty50 already carried from the cap dataset
        bench_by_key[ab["key"]] = {**ab, "values": reindex(ab["values"], assetcls_idx)}

    db = debt["benchmark"]
    bench_by_key[db["key"]] = {**db, "values": reindex(db["values"], debt_idx)}

    gb = globalmkt["benchmark"]
    if gb["key"] not in bench_by_key:  # nifty50 already carried from the cap dataset
        bench_by_key[gb["key"]] = {**gb, "values": reindex(gb["values"], globalmkt_idx)}

    for b in nps["benchmarks"]:  # peer-average composites, one per NPS asset class
        bench_by_key[b["key"]] = {**b, "values": reindex(b["values"], nps_idx)}

    for b in etf.get("benchmarks", []):  # peer-average composites, one per ETF theme
        bench_by_key[b["key"]] = {**b, "values": reindex(b["values"], etf_idx)}

    category_default_benchmark = {
        **cap["category_default_benchmark"],
        **sec["category_default_benchmark"],
        "Sector Composites": "nifty500",
        "Crypto": "nifty500",
        "Metals": "nifty500",
        "SIF": "nifty500",
        "Asset Classes": "nifty50",
        "Debt / Parking": "liquid",
        "Global Markets": "nifty50",
        "ETF - Metals": "nifty500",
        "ETF - World Markets": "nifty50",
        "NPS Equity": "nifty500",
        "NPS Corp Bond": "npspeer_c",
        "NPS Govt Bond": "npspeer_g",
        **etf.get("category_default_benchmark", {}),  # "ETF Theme - <theme>" -> that theme's peer average
    }

    # Crypto/FX trade on weekends, so a Saturday run adds a next-week (Friday-labelled)
    # point that has data for those series only. Drop trailing weeks where fewer than half
    # the series have a value, otherwise every window would be anchored to an empty week.
    all_series = [f["values"] for f in funds] + [b["values"] for b in bench_by_key.values()]
    n = len(all_dates)
    while n > 1 and sum(1 for s in all_series if s[n - 1] is not None) / len(all_series) < 0.5:
        n -= 1
    # The other datasets (ETF themes, crypto, NPS...) now outnumber the equity mutual funds, so the rule above no
    # longer notices a week whose fund NAVs are missing: mfapi.in can run a day behind AMFI, the fund and sector
    # builders then drop that week, and it came back here half empty (runs of 4-5 Dec 2026 failed the gate). Also
    # trim any trailing week for which fewer than half the equity mutual-fund series have a value.
    mf_series = [f["values"] for f in funds if f["category"] in EQUITY_MF_CATEGORIES]
    while n > 1 and mf_series and sum(1 for s in mf_series if s[n - 1] is not None) / len(mf_series) < 0.5:
        n -= 1
    # A weekly point is labelled by its Friday. Run mid-week (say a Wednesday) and this week's
    # partial data would otherwise be published under the coming Friday's label, as if the week
    # were complete. Drop any week whose Friday has not arrived yet (IST), so as_of is always a
    # finished week. (Found by the fresh-machine test run on 2026-10-07: it labelled 2026-10-09.)
    ist_today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date().isoformat()
    while n > 1 and all_dates[n - 1] > ist_today:
        n -= 1
    if n < len(all_dates):
        print(f"Trimming {len(all_dates) - n} incomplete trailing week(s): {all_dates[n:]}")
        all_dates = all_dates[:n]
        for f in funds:
            f["values"] = f["values"][:n]
        for b in bench_by_key.values():
            b["values"] = b["values"][:n]

    as_of = all_dates[-1]

    # Inception date: AMFI doesn't expose it directly, but mfapi.in always returns a fund's
    # FULL NAV history, and nothing upstream of here truncates it - so the first non-null week
    # in a fund's own series already IS its real inception date, for every real, single-scheme
    # fund. It is NOT accurate for: SIF (AMFI gives no NAV history - the first point here is only
    # when we started tracking, not the real 2025 launch - labelled honestly as "Tracked since"
    # rather than "Inception"), or the synthetic multi-instrument composites/indices (Sector
    # Composites, Crypto, Metals, Asset Classes) that have no single launch date at all - skipped.
    REAL_FUND_CATEGORIES = {
        "Small Cap", "Large Cap", "Flexi Cap", "Multi Cap", "Multi Asset",
        "Banking & Financial Services", "Pharma & Healthcare", "Technology / IT",
        "Consumption / FMCG", "Infrastructure", "PSU", "Energy & Power", "Manufacturing",
        "Debt / Parking", "NPS Equity", "NPS Corp Bond", "NPS Govt Bond",
    }
    for f in funds:
        if "inception_label" in f:  # set by the build script from the untrimmed history (NPS)
            continue
        first_idx = next((i for i, v in enumerate(f["values"]) if v is not None), None)
        if first_idx is None:
            continue
        if f["category"] in REAL_FUND_CATEGORIES:
            f["inception_label"] = f"Inception: {all_dates[first_idx]}"
        elif f["category"] == "SIF":
            f["inception_label"] = f"Tracked since {all_dates[first_idx]} (AMFI publishes no NAV history for SIF)"

    out = {
        "as_of": as_of,
        "dates": all_dates,
        "category_default_benchmark": category_default_benchmark,
        "funds": funds,
        "benchmarks": list(bench_by_key.values()),
    }

    out_path = BASE / "leaderboard_combined_dataset.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, separators=(",", ":"))

    size_kb = out_path.stat().st_size / 1024
    counts = {}
    for f in out["funds"]:
        counts[f["category"]] = counts.get(f["category"], 0) + 1
    print(f"Wrote {out_path} ({size_kb:.0f} KB, {len(all_dates)} weeks, {len(funds)} funds, "
          f"{len(out['benchmarks'])} benchmarks)")
    for cat, n in counts.items():
        print(f"  {cat:32s} {n}")


if __name__ == "__main__":
    main()
