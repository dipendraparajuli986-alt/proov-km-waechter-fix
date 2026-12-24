# Breakdown risk is most strongly associated with kilometres since the last service.
# Daily usage and load factor add useful signal; total odometer and vehicle age barely separate the groups.

import pandas as pd

df = pd.read_csv("fleet_history.csv")

# Compare each numeric feature for cars that broke down and those that did not.
features = [
    "odometer_km",
    "km_since_service",
    "avg_daily_km",
    "load_factor",
    "age_years",
]

broken = df[df["broke_down"] == 1]
not_broken = df[df["broke_down"] == 0]

comparison = []
for column in features:
    broken_mean = broken[column].mean()
    safe_mean = not_broken[column].mean()
    pooled_std = (
        ((len(broken) - 1) * broken[column].std() ** 2
         + (len(not_broken) - 1) * not_broken[column].std() ** 2)
        / (len(df) - 2)
    ) ** 0.5
    effect = (broken_mean - safe_mean) / pooled_std if pooled_std else 0
    comparison.append({
        "factor": column,
        "breakdown_mean": broken_mean,
        "no_breakdown_mean": safe_mean,
        "standardized_difference": effect,
    })

comparison_df = pd.DataFrame(comparison)
print("Average values by breakdown history:")
print(comparison_df.round(3).to_string(index=False))

# Use percentile ranks so the score is easy to compare from 0 to 100.
# These are relative risk indicators for this fleet, not calibrated probabilities.
df["risk_score"] = (
    0.50 * df["km_since_service"].rank(pct=True)
    + 0.30 * df["avg_daily_km"].rank(pct=True)
    + 0.20 * df["load_factor"].rank(pct=True)
) * 100

ranked = df[["car_id", "risk_score", "km_since_service",
             "avg_daily_km", "load_factor", "broke_down"]]
ranked = ranked.sort_values("risk_score", ascending=False)

print("\nCars ranked by breakdown-risk score (highest first):")
print(ranked.round({"risk_score": 1}).to_string(index=False))
