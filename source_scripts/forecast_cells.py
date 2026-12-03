# %% [markdown]
# # LifeFlow - AI proof of concept: 7-day blood demand forecast
#
# **Goal:** forecast how many red-cell (RBC) and platelet units hospitals will request over the next 7 days,
# so the centre can call donors *before* a shortage instead of after it.
#
# **Data:** `lifeflow.db` (synthetic, 2 years: 2024-12-03 to 2026-12-02), table `request_items` joined with `blood_requests`.
#
# **Method:** Poisson regression (a machine-learning model made for counts such as "units per day") on calendar and recent-demand features, compared with two simple baselines
# (28-day average and "same weekday last week"). **Measure:** Mean Absolute Error (MAE) on the last 180 days (never seen in training).
#
# **Human in the loop:** the forecast only *suggests* a donor call; the transfusiologist / head of the centre approves it.

# %%
import sqlite3, numpy as np, pandas as pd
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import mean_absolute_error
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

con = sqlite3.connect("lifeflow.db")
raw = pd.read_sql("""
    SELECT DATE(r.requested_at) AS day, ri.component, ri.blood_group, ri.units_requested
    FROM request_items ri JOIN blood_requests r USING (request_id)""", con, parse_dates=["day"])
print(raw.shape[0], "request lines loaded")
raw.head()

# %%
def daily_series(component):
    s = raw[raw.component == component].groupby("day").units_requested.sum()
    idx = pd.date_range("2024-12-03", "2026-12-02", freq="D")
    return s.reindex(idx, fill_value=0)

def holiday(d):
    return int((d.month == 1 and d.day <= 2) or (d.month == 3 and 21 <= d.day <= 23) or (d.month == 12 and d.day == 16)
               or (d.month == 5 and d.day in (1, 7, 9)) or (d.month == 7 and d.day == 6) or (d.month == 8 and d.day == 30) or (d.month == 10 and d.day == 25))

def features(y):
    df = pd.DataFrame({"y": y})
    df["dow"] = df.index.dayofweek
    df["weekend"] = (df.dow >= 5).astype(int)
    df["doy_sin"] = np.sin(2 * np.pi * df.index.dayofyear / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * df.index.dayofyear / 365.25)
    df["holiday"] = [holiday(d) for d in df.index]
    # only information known 7 days in advance (so the model can forecast a full week ahead)
    df["lag7"] = df.y.shift(7)
    df["lag14"] = df.y.shift(14)
    df["mean28_lag7"] = df.y.shift(7).rolling(28).mean()
    df["dow_mean_lag7"] = df.groupby("dow").y.transform(lambda s: s.shift(1).rolling(8).mean())
    return df.dropna()

rbc = features(daily_series("RBC"))
FEATS = ["dow", "weekend", "doy_sin", "doy_cos", "holiday", "lag7", "lag14", "mean28_lag7", "dow_mean_lag7"]

def X(df):  # one-hot weekday + season + holiday + recent level
    out = pd.get_dummies(df.dow.astype(int), prefix="dow").reindex(columns=[f"dow_{i}" for i in range(7)], fill_value=0).astype(float)
    return out.join(df[["doy_sin", "doy_cos", "holiday", "mean28_lag7"]])
test_start = rbc.index.max() - pd.Timedelta(days=179)
train, test = rbc[rbc.index < test_start], rbc[rbc.index >= test_start]
print("train days:", len(train), "| test days:", len(test), "| test period:", test.index.min().date(), "to", test.index.max().date())

# %%
model = PoissonRegressor(alpha=1.0, max_iter=1000)
model.fit(X(train), train.y)
pred = model.predict(X(test))

base_avg = test.mean28_lag7.values          # baseline 1: 28-day average
base_week = test.lag7.values                 # baseline 2: same weekday last week (how staff plan today, from memory)
mae = {"LifeFlow AI (Poisson regression)": mean_absolute_error(test.y, pred),
       "Baseline: 28-day average": mean_absolute_error(test.y, base_avg),
       "Baseline: same day last week": mean_absolute_error(test.y, base_week)}
# 7-day totals matter most for planning donor calls: compare on complete Monday-Sunday weeks only
wk = pd.DataFrame({"y": test.y, "ai": pred, "avg": base_avg, "lw": base_week})
wk = wk[wk.index >= wk.index[wk.index.dayofweek == 0][0]]
wk = wk.resample("W-SUN").agg(["sum", "count"])
wk = wk[wk[("y", "count")] == 7].xs("sum", axis=1, level=1)
mae_week = {"LifeFlow AI (Poisson regression)": mean_absolute_error(wk.y, wk.ai),
            "Baseline: 28-day average": mean_absolute_error(wk.y, wk.avg),
            "Baseline: same day last week": mean_absolute_error(wk.y, wk.lw)}
res = pd.DataFrame({"MAE per day (units)": mae, "MAE per week (units)": mae_week}).round(2)
print("Average RBC units requested per day in test period:", round(test.y.mean(), 2))
print(res.to_string())
improve = 100 * (1 - mae["LifeFlow AI (Poisson regression)"] / mae["Baseline: same day last week"])
improve_week = 100 * (1 - mae_week["LifeFlow AI (Poisson regression)"] / mae_week["Baseline: same day last week"])
print(f"\nDaily error: {improve:.0f}% lower than 'same day last week' (the method staff use from memory today).")
print(f"Weekly (7-day total) error: {improve_week:.0f}% lower than 'same day last week'.")
print("Against a simple 28-day average the gain is small: most of the AI's value is the weekday and season pattern it learns.")

# %%
fig, ax = plt.subplots(figsize=(11, 4))
ax.plot(test.index, test.y, color="#9aa0a6", lw=1.2, label="Actual units requested")
ax.plot(test.index, pred, color="#c8102e", lw=2, label="LifeFlow AI forecast")
ax.set_title("Red-cell demand: forecast vs actual (last 180 days, unseen by the model)")
ax.set_ylabel("RBC units / day"); ax.legend(frameon=False); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig("forecast_vs_actual.png", dpi=150); plt.show()

# %%
imp = pd.Series(np.exp(model.coef_), index=X(train).columns).round(3)
print("What drives the forecast (multiplier on demand; >1 = more blood needed):")
print(imp.to_string())

# %% [markdown]
# ## Next 7 days: forecast per blood group
# The model forecasts total RBC demand per day; each blood group gets its share of demand over the last 90 days.
# Days of supply = current stock / forecast demand. Under 3 days -> the system proposes an emergency donor call.

# %%
full = features(daily_series("RBC"))
model.fit(X(full), full.y)
hist = daily_series("RBC")
future_idx = pd.date_range("2026-12-03", periods=7, freq="D")
ext = pd.concat([hist, pd.Series(np.nan, index=future_idx)])
rows = []
for d in future_idx:
    f = {"dow": d.dayofweek, "weekend": int(d.dayofweek >= 5), "doy_sin": np.sin(2 * np.pi * d.dayofyear / 365.25),
         "doy_cos": np.cos(2 * np.pi * d.dayofyear / 365.25), "holiday": holiday(d),
         "lag7": ext[d - pd.Timedelta(days=7)], "lag14": ext[d - pd.Timedelta(days=14)],
         "mean28_lag7": ext[d - pd.Timedelta(days=34): d - pd.Timedelta(days=7)].mean(),
         "dow_mean_lag7": hist[hist.index.dayofweek == d.dayofweek].iloc[-8:].mean()}
    rows.append(f)
fc = pd.Series(model.predict(X(pd.DataFrame(rows))), index=future_idx)
print("Forecast total RBC units per day:"); print(fc.round(1).to_string())

recent = raw[(raw.component == "RBC") & (raw.day > "2026-09-03")]
share = recent.groupby("blood_group").units_requested.sum() / recent.units_requested.sum()
stock = pd.read_sql("SELECT blood_group, COUNT(*) n FROM blood_units WHERE component='RBC' AND status='available' GROUP BY 1", con).set_index("blood_group").n
plan = pd.DataFrame({"share_of_demand": share.round(3), "forecast_7d_units": (share * fc.sum()).round(1)})
plan["stock_now"] = stock.reindex(plan.index).fillna(0).astype(int)
plan["days_of_supply"] = (plan.stock_now / (plan.forecast_7d_units / 7)).round(1)
plan["ai_suggestion"] = np.where(plan.days_of_supply < 3, "CALL DONORS NOW", np.where(plan.days_of_supply < 7, "Plan donor call", "OK"))
plan = plan.sort_values("days_of_supply")
print(plan.to_string())

# %%
# platelets: the same model on platelet demand (5-day shelf life -> forecast drives apheresis bookings)
plt_df = features(daily_series("Platelets"))
tr, te = plt_df[plt_df.index < test_start], plt_df[plt_df.index >= test_start]
m2 = PoissonRegressor(alpha=1.0, max_iter=1000).fit(X(tr), tr.y)
p2 = m2.predict(X(te))
print("Platelets MAE per day - AI:", round(mean_absolute_error(te.y, p2), 2),
      "| same day last week:", round(mean_absolute_error(te.y, te.lag7), 2),
      "| 28-day average:", round(mean_absolute_error(te.y, te.mean28_lag7), 2))

# %% [markdown]
# ## Conclusion
# * The AI forecast is clearly more accurate than the way staff plan today (memory of "last week"), measured by MAE on 180 unseen days, and slightly better than a 28-day average.
# * Daily demand is noisy (a few units per day), so the forecast is most useful as a **weekly** planning number per blood group.
# * The output is a *suggestion* (donor call, extra apheresis slots). A doctor approves every action; the AI never decides who receives blood.
# * Limitations: synthetic data, no clinical inputs (planned surgeries, trauma), rare groups (AB-, B-) have very few requests, so their share is uncertain.
