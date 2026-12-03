"""Runs the SQL in sql/analysis_queries.sql against freight.db, prints results and builds a dashboard PNG."""
import re, sqlite3
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

con = sqlite3.connect("freight.db")
sql = open("sql/analysis_queries.sql").read()
q = {m.group(1): m.group(2) for m in re.finditer(r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)", sql, re.S)}
R = {k: pd.read_sql(v, con) for k, v in q.items()}
for k, df in R.items():
    print(f"\n### {k}\n{df.to_string(index=False)}")
    df.to_csv(f"output/{k}.csv", index=False)

NAVY, ORANGE, GREY, RED = "#1f3a5f", "#e08a1e", "#b8bfc9", "#c0392b"
k = R["kpis"].iloc[0]
fig = plt.figure(figsize=(16, 10.5), facecolor="white")
fig.suptitle("Road Freight Delivery Performance - 2025 (synthetic data)", fontsize=18, weight="bold", x=0.05, ha="left", y=0.985)
# KPI strip
for i, (label, val) in enumerate([("Shipments", f"{int(k.total_shipments):,}"), ("On-time delivery", f"{k.on_time_pct}%"),
                                  ("Cancelled", f"{k.cancel_pct}%"), ("Avg delay (hrs)", f"{k.avg_delay_hrs}"),
                                  ("Freight cost", f"R{k.total_cost_rm}m")]):
    ax = fig.add_axes([0.05 + i * 0.19, 0.87, 0.17, 0.08]); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, fc="#f2f4f8", ec="none", transform=ax.transAxes))
    ax.text(0.5, 0.58, val, ha="center", va="center", fontsize=20, weight="bold", color=NAVY)
    ax.text(0.5, 0.15, label, ha="center", va="center", fontsize=10, color="#555")

def panel(pos, title):
    ax = fig.add_axes(pos); ax.set_title(title, loc="left", fontsize=12, weight="bold")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    return ax

m = R["monthly"]; ax = panel([0.06, 0.47, 0.42, 0.33], "On-time % by month")
ax.plot(m.month.str[5:], m.on_time_pct, marker="o", color=NAVY); ax.axhline(k.on_time_pct, ls="--", color=GREY)
ax.set_ylim(60, 95); ax.set_xlabel("Month (2025)")
cr = R["by_carrier"]; ax = panel([0.56, 0.47, 0.40, 0.33], "On-time % by carrier")
ax.barh(cr.carrier_name, cr.on_time_pct, color=[RED if v == cr.on_time_pct.min() else NAVY for v in cr.on_time_pct])
for i, v in enumerate(cr.on_time_pct): ax.text(v + .5, i, f"{v}%", va="center", fontsize=9)
ax.set_xlim(50, 95)
w = R["by_weekday"]; ax = panel([0.06, 0.07, 0.22, 0.31], "On-time % by weekday")
ax.bar(w.weekday, w.on_time_pct, color=[RED if v == w.on_time_pct.min() else NAVY for v in w.on_time_pct]); ax.set_ylim(60, 95)
dr = R["delay_reasons"]; ax = panel([0.45, 0.07, 0.22, 0.31], "Why shipments are delayed")
ax.barh(dr.delay_reason[::-1], dr.delays[::-1], color=ORANGE)
rt = R["by_route"].sort_values("distance_km"); ax = panel([0.77, 0.07, 0.19, 0.31], "On-time % vs distance")
ax.scatter(rt.distance_km, rt.on_time_pct, s=rt.shipments / 5, color=NAVY, alpha=.75)
ax.set_xlabel("Route distance (km)"); ax.set_ylabel("On-time %")
fig.text(0.05, 0.01, "Source: synthetic dataset generated with generate_data.py (6,000 shipments). Not real company data.", fontsize=8, color="#777")
plt.savefig("output/dashboard.png", dpi=150, bbox_inches="tight")
