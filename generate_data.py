"""Creates a SYNTHETIC road-freight dataset (seeded, reproducible) and loads it into SQLite + CSV.
Patterns are deliberately built in so the analysis has real signals to find."""
import sqlite3
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

carriers = pd.DataFrame({
    "carrier_id": range(1, 7),
    "carrier_name": ["Rapid Haul", "Karoo Freight", "Highveld Logistics", "BlueRoute Transport", "Savanna Carriers", "Ubuntu Freight"],
    "fleet_size": [120, 45, 80, 60, 35, 90],
})
# approximate road distances (km)
route_rows = [("Johannesburg", "Pretoria", 58), ("Johannesburg", "Durban", 560), ("Johannesburg", "Cape Town", 1400),
              ("Johannesburg", "Gqeberha", 1050), ("Johannesburg", "Bloemfontein", 400), ("Johannesburg", "Polokwane", 320),
              ("Johannesburg", "Mbombela", 330), ("Durban", "Cape Town", 1600), ("Pretoria", "Durban", 620),
              ("Johannesburg", "East London", 970)]
routes = pd.DataFrame(route_rows, columns=["origin", "destination", "distance_km"])
routes.insert(0, "route_id", range(1, len(routes) + 1))
customers = pd.DataFrame({
    "customer_id": range(1, 9),
    "customer_name": ["FreshMart Retail", "AgriGrow Co-op", "SteelWorks SA", "QuickBuild Supplies", "MediCare Distribution",
                      "AutoParts Direct", "Beverage Bros", "HomeStyle Furniture"],
    "industry": ["Retail", "Agriculture", "Manufacturing", "Construction", "Healthcare", "Automotive", "FMCG", "Retail"],
})

n = 6000
dates = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 365, n), unit="D")
route_id = rng.choice(routes.route_id, n, p=[.22, .18, .06, .06, .12, .10, .08, .04, .08, .06])
carrier_id = rng.choice(carriers.carrier_id, n, p=[.25, .12, .20, .15, .08, .20])
customer_id = rng.integers(1, 9, n)
cargo = rng.choice(["General", "Perishable", "Bulk", "Hazardous", "Fragile"], n, p=[.40, .20, .22, .08, .10])
weight = np.round(rng.uniform(2, 34, n), 1)

df = pd.DataFrame(dict(ship_date=dates, route_id=route_id, carrier_id=carrier_id, customer_id=customer_id,
                       cargo_type=cargo, weight_tonnes=weight)).merge(routes[["route_id", "distance_km"]], on="route_id")
df["planned_hours"] = np.round(df.distance_km / 70 + 2, 1)  # avg 70 km/h + 2h loading

# --- hidden patterns -> delay probability
p = np.full(len(df), 0.10)
p += np.where(df.carrier_id == 2, 0.14, 0)                      # Karoo Freight is unreliable
p += np.where(df.carrier_id == 5, 0.05, 0)
p += np.where(df.ship_date.dt.dayofweek == 4, 0.07, 0)          # Fridays
p += np.where(df.ship_date.dt.day >= 28, 0.06, 0)               # month-end rush
p += np.where(df.ship_date.dt.month.isin([12, 1]), 0.08, 0)     # festive season
p += np.where(df.ship_date.dt.month.isin([1, 2]) & df.route_id.isin([2, 9]), 0.05, 0)  # Durban summer storms
p += (df.distance_km / 1600) * 0.10                             # longer trips, more risk
p += np.where(df.cargo_type == "Hazardous", 0.04, 0)
delayed = rng.random(len(df)) < np.clip(p, 0, 0.8)
cancelled = rng.random(len(df)) < 0.02

delay_hours = np.where(delayed, np.round(rng.gamma(2.2, 2.0, len(df)) + 0.5, 1), 0)
df["actual_hours"] = np.round(df.planned_hours + delay_hours + rng.normal(0, 0.3, len(df)).clip(-0.5, 0.5), 1)
df["status"] = np.where(cancelled, "Cancelled", np.where(delayed, "Delayed", "Delivered"))
df.loc[cancelled, "actual_hours"] = np.nan

reasons = ["Traffic congestion", "Vehicle breakdown", "Weather", "Loading delay", "Documentation", "Protest / road closure"]
rp = np.array([.30, .22, .15, .15, .10, .08])
df["delay_reason"] = [rng.choice(reasons, p=rp) if s == "Delayed" else None for s in df.status]
# Karoo Freight breakdowns are over-represented
mask = (df.status == "Delayed") & (df.carrier_id == 2) & (rng.random(len(df)) < 0.45)
df.loc[mask, "delay_reason"] = "Vehicle breakdown"

df["cost_rand"] = np.round(df.distance_km * (14 + df.weight_tonnes * 0.9) * rng.normal(1, 0.08, len(df))
                           + np.where(df.status == "Delayed", delay_hours * 350, 0), 2)
df.loc[cancelled, "cost_rand"] = 0
df = df.sort_values("ship_date").reset_index(drop=True)
df.insert(0, "shipment_id", range(1, len(df) + 1))
df["ship_date"] = df.ship_date.dt.strftime("%Y-%m-%d")
df = df[["shipment_id", "ship_date", "route_id", "carrier_id", "customer_id", "cargo_type", "weight_tonnes",
         "planned_hours", "actual_hours", "cost_rand", "status", "delay_reason"]]

con = sqlite3.connect("freight.db")
for name, t in dict(carriers=carriers, routes=routes, customers=customers, shipments=df).items():
    t.to_sql(name, con, if_exists="replace", index=False)
    t.to_csv(f"data/{name}.csv", index=False)
con.execute("CREATE INDEX ix_ship_date ON shipments(ship_date)")
con.execute("CREATE INDEX ix_ship_carrier ON shipments(carrier_id)")
con.commit(); con.close()
print("rows:", {k: len(v) for k, v in dict(carriers=carriers, routes=routes, customers=customers, shipments=df).items()})
