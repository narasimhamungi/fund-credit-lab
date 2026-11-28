"""Build the one-page overview (docs/overview.pdf, docs/overview.png) from the latest run in
outputs/. Rule limits are read from src/fundcreditlab/config.py. Every number is computed here.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pandas as pd
from _page import AQUA, BAD, BLUE, INK2, M, ORANGE, W, YELLOW, Page

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "github.com/narasimhamungi/money-market-fund-credit"
COLORS = {"Government": BLUE, "Prime": ORANGE, "Other Tax Exempt": AQUA, "Single State": YELLOW}
CASE = "S000002969"  # the fund in docs/case-studies/


def limits() -> dict[str, float]:
    text = (ROOT / "src" / "fundcreditlab" / "config.py").read_text()
    return {k: float(v) for k, v in re.findall(r"^\s+(\w+): float = ([\d.]+)", text, re.M)}


def main() -> None:
    run = sorted(d for d in (ROOT / "outputs").iterdir() if d.is_dir())[-1]
    s = pd.read_csv(run / "summary.csv")
    findings = pd.read_csv(run / "findings.csv")
    lim = limits()
    ok = s[(s["net_assets"] > 0) & (s["wal"] > 0)]
    date = pd.Timestamp(s["report_date"].max())
    thin = s["flags"].fillna("").str.findall(r"thin (\w+) headroom")
    flags = Counter(k.upper() for ks in thin for k in set(ks))
    flagged = int((thin.str.len() > 0).sum())
    case = s[s["series_id"] == CASE].iloc[0] if (s["series_id"] == CASE).any() else None
    wla_head = ok["wla_min_pct"] - lim["wla_min_pct"]

    p = Page("Money market fund credit analytics",
             f"Credit-profile analytics for every US money market fund in the SEC's Form N-MFP data set for "
             f"{date:%d %B %Y}: maturity and liquidity headroom against Rule 2a-7, credit concentration, repo "
             "counterparties, rating coverage and a redemption stress, with a short memo per fund. Not a credit rating.")
    y = p.flow(["SEC Form N-MFP\ndata set\n(public ZIP)", "Load and validate;\nproblems carried\ninto the memo",
                "Rule 2a-7 headroom:\nWAM, WAL, daily\nand weekly liquidity", "Concentration,\nrepo, ratings",
                "Redemption\nstress", "Memo per fund;\ncase study"], p.y0)
    y = p.tiles([(f"{len(s)}", f"funds, ${s['net_assets'].sum() / 1e12:,.2f}tn of net assets"),
                 (f"{flagged}", "funds flagged for thin headroom\nto a Rule 2a-7 limit"),
                 (f"{(wla_head < lim['thin_liquidity_pp']).sum()}", f"funds below or within {lim['thin_liquidity_pp']:.0f} pp\nof the "
                  f"{lim['wla_min_pct']:.0f}% weekly minimum"),
                 (f"{len(findings)}", "data-quality findings in the\nfiling, carried into memos")], y + 5)

    # chart 1: WAM vs WAL
    a1 = p.chart(M + 8, y + 13, 78, 44, "Maturity: WAM vs WAL by fund (days)", grid=None)
    for cat, colr in COLORS.items():
        d = ok[ok["category"] == cat]
        a1.scatter(d["wam"], d["wal"], s=9, color=colr, alpha=0.75, label=f"{cat} ({len(d)})", linewidths=0)
    a1.axvline(lim["wam_max_days"], color=BAD, ls="--", lw=0.9)
    a1.axhline(lim["wal_max_days"], color=BAD, ls="--", lw=0.9)
    a1.text(lim["wam_max_days"] - 1, 4, f"WAM limit {lim['wam_max_days']:.0f}", rotation=90, fontsize=5.8, color=INK2,
            ha="right", va="bottom")
    a1.text(lim["wam_max_days"] - 1, lim["wal_max_days"] + 2, f"WAL limit {lim['wal_max_days']:.0f}", fontsize=5.8,
            color=INK2, ha="right")
    a1.set_xlim(0, lim["wam_max_days"] + 5)
    a1.set_ylim(0, lim["wal_max_days"] + 45)
    a1.set_xlabel("weighted average maturity", fontsize=6.2)
    a1.set_ylabel("weighted average life", fontsize=6.2)
    a1.legend(fontsize=5.6, frameon=False, loc="upper left", markerscale=1.5, ncol=2)

    # chart 2: weekly liquidity, lowest day of the month
    a2 = p.chart(118, y + 13, W - M - 118, 44, "Lowest weekly liquid assets in the month (% of assets)")
    bins = list(range(0, 105, 5))
    a2.hist([ok[ok["category"] == c]["wla_min_pct"] for c in COLORS], bins=bins, stacked=True,
            color=list(COLORS.values()), edgecolor="white", linewidth=0.5)
    a2.axvline(lim["wla_min_pct"], color=BAD, ls="--", lw=0.9)
    a2.text(lim["wla_min_pct"] + 1, a2.get_ylim()[1] * 0.92, f"{lim['wla_min_pct']:.0f}% minimum", fontsize=6.0,
            color=INK2)
    a2.set_ylabel("funds (colours as left)", fontsize=6.2)

    # chart 3: flags by type
    y2 = y + 13 + 44 + 15
    a3 = p.chart(M + 34, y2, 52, 34, "Funds with thin headroom, by limit", grid="x")
    items = flags.most_common(6)[::-1]
    a3.barh(range(len(items)), [v for _, v in items], color=BLUE, height=0.55)
    for i, (_, v) in enumerate(items):
        a3.text(v + 0.5, i, str(v), va="center", fontsize=6.2)
    a3.set_yticks(range(len(items)), [{"WAM": "WAM (maturity)", "WAL": "WAL (life)", "DLA": "Daily liquidity", "WLA": "Weekly liquidity"}.get(k, k)
                             for k, _ in items], fontsize=6.2)
    a3.tick_params(axis="y", length=0)
    a3.spines["left"].set_visible(False)

    # case study panel
    if case is not None:
        p.heading(f"Case study: {case['name']}", 118, y2 - 6, size=8)
        rows = [["Net assets", f"${case['net_assets'] / 1e9:,.1f}bn"],
                ["WAM / WAL", f"{case['wam']:.0f} / {case['wal']:.0f} days (limits {lim['wam_max_days']:.0f} / "
                              f"{lim['wal_max_days']:.0f})"],
                ["Lowest daily liquidity", f"{case['dla_min_pct']:.1f}% (minimum {lim['dla_min_pct']:.0f}%)"],
                ["Lowest weekly liquidity", f"{case['wla_min_pct']:.1f}% (minimum {lim['wla_min_pct']:.0f}%)"],
                ["Largest issuer", f"{case['top1_issuer']}, {case['top1_pct']:.1f}%"],
                ["Repo, largest counterparty", f"{case['repo_pct']:.1f}%; {case['top_repo_counterparty']} "
                                               f"{case['top_repo_counterparty_pct']:.1f}%"]]
        p.table(118, y2, [("", 0, "l"), ("", 34, "l")], rows, row_h=5, size=6.3)
    y3 = y2 + 34 + 11

    prime = ok[ok["category"] == "Prime"]
    paras = [
        f"Maturity limits are not where funds run close: the longest WAM is {ok['wam'].max():.0f} days against a "
        f"{lim['wam_max_days']:.0f}-day limit and the longest WAL {ok['wal'].max():.0f} against {lim['wal_max_days']:.0f}.",
        f"Liquidity is. On their lowest day {(wla_head < 0).sum()} funds were below the {lim['wla_min_pct']:.0f}% weekly "
        f"minimum and {(wla_head < lim['thin_liquidity_pp']).sum()} below or within {lim['thin_liquidity_pp']:.0f} points of it, {(prime['wla_min_pct'] - lim['wla_min_pct'] < lim['thin_liquidity_pp']).sum()} "
        f"of them among the {len(prime)} prime funds. Falling below is not a breach, but it stops the fund buying anything "
        "except liquid assets.",
    ]
    if case is not None:
        paras.append(f"{case['name']} is the case study: its lowest weekly liquidity was {case['wla_min_pct']:.1f}% "
                     f"({case['wla_min_pct'] - lim['wla_min_pct']:.1f} points above the minimum) and daily "
                     f"{case['dla_min_pct']:.1f}%. The committee memo and deck are in docs/case-studies/.")
    p.heading("What the data shows", M, y3, size=9.5)
    end = p.bullets(paras, y3 + 6.5, width=130, size=7.3)
    p.footer(f"Data: SEC Form N-MFP data set, report date {date:%Y-%m-%d}; {len(s) - len(ok)} fund(s) with no usable "
             "holdings data left out of the charts. Rule 2a-7 limits are cited in docs/limitations.md; the 'thin headroom' "
             "screens are this project's thresholds, not rules. Not a credit rating. Built by scripts/build_overview.py. "
             + REPO_URL, end)
    p.save(ROOT / "docs")


if __name__ == "__main__":
    main()
