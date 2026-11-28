"""
INDE 431 Project — Forecasting Script
======================================

Self-contained Python implementation of the demand forecasting methodology
described in Section 3 of the project report.

This script:
  1. Loads the corrected sales dataset and the product table
  2. Cleans column-name typos and aggregates transactions to monthly totals
  3. Normalizes partial months to a 26-day operating month
  4. Compares four forecasting methods on a rolling-origin holdout:
       (a) Naive Seasonal       (baseline)
       (b) Seasonal Decomposition + Linear Trend
       (c) Holt-Winters with damped additive trend  <-- SELECTED
       (d) Prophet (Meta's library, optional)
  5. Refits the selected model on the full history
  6. Applies a 3% YoY growth uplift
  7. Outputs the 2026 and 2027 monthly category-level forecast

The Holt-Winters damped trend model is implemented from first principles
(no statsmodels dependency required) so the script is portable.

Usage:
  python forecast_models.py

Inputs (must be in working directory):
  - Bakery_Sales_2024_2025_corrected.xlsx
  - Bakery_price_and_Ingredients.csv

Outputs:
  - forecast_2026_2027.csv    (final monthly forecast, damped scenario)
  - forecast_comparison.csv   (MAPE/MAE for the 4 methods)

Author: Jimmy
Course: INDE 431 — Production Planning and Inventory Control
Instructor: Dr. Hisham Abou Ibrahim
American University of Beirut, Spring 2026
"""

import warnings
warnings.filterwarnings("ignore")

from itertools import product
import numpy as np
import pandas as pd


# ===================================================================
# Constants and assumptions (defined in Section 2 of the report)
# ===================================================================
STANDARD_DAYS = 26      # Standard operating month: 26 days/month
GROWTH_RATE   = 0.03    # 3% YoY growth uplift (Assumption 2)
HOLDOUT_FOLDS = [6, 7, 8, 9]   # Rolling-origin: train on first N, predict N+1


# ===================================================================
# 1. Data loading and cleaning
# ===================================================================
def load_and_clean():
    """Load the corrected sales file and product table; clean column names."""
    sales = pd.read_excel("Bakery_Sales_2024_2025_corrected.xlsx")
    prod  = pd.read_csv("Bakery_price_and_Ingredients.csv", encoding="utf-8-sig")

    # Fix typos in column names introduced by the dataset provider
    sales = sales.rename(columns={
        "brownie ":              "brownie",
        "chocolate cake ":       "chocolate cake",
        "cofffee cake ":         "coffee cake",          # cofffee -> coffee
        "chocolate cheesecake ": "chocolate cheesecake",
        "cinnamon roll ":        "cinnamon roll",
        "apple pie ":            "apple pie",
        "chcocolate eclair ":    "chocolate eclair",     # chcocolate -> chocolate
    })
    prod["Name"] = prod["Name"].str.strip().replace({
        "cofffee cake":      "coffee cake",
        "chcocolate éclair": "chocolate eclair",
    })
    # Remove the "delivery fee" service line from the product table
    prod = prod[prod["Name"] != "delivery fee"].reset_index(drop=True)

    # Parse datetime and add helper columns
    sales["datetime"]   = pd.to_datetime(sales["datetime"])
    sales["date"]       = sales["datetime"].dt.date
    sales["year_month"] = sales["datetime"].dt.to_period("M").astype(str)

    # Item columns (everything except metadata)
    item_cols = [c for c in sales.columns
                 if c not in ["datetime", "day of week", "date", "year_month"]]
    sales[item_cols] = sales[item_cols].fillna(0)

    # Drop items with zero sales across the entire history (Assumption 4)
    zero_items = [c for c in item_cols if sales[c].sum() == 0]
    if zero_items:
        print(f"  Excluded zero-sale items: {zero_items}")
    item_cols = [c for c in item_cols if c not in zero_items]
    return sales, prod, item_cols


# ===================================================================
# 2. Monthly aggregation and normalization
# ===================================================================
def aggregate_monthly(sales, prod, item_cols):
    """
    Aggregate transactions to monthly totals per item, then normalize each
    month to a 26-day operating-month basis.
    """
    # Raw monthly aggregation
    monthly = sales.groupby("year_month")[item_cols].sum()

    # Distinct operating days per month (used for normalization)
    days_obs = sales.groupby("year_month")["date"].nunique()

    # Normalize:  units_normalized = units * (26 / days_observed)
    monthly_norm = monthly.div(days_obs, axis=0) * STANDARD_DAYS

    # May 2025 has only ~2 days observed -> drop (unreliable daily rate)
    monthly_norm = monthly_norm.drop(index="2025-05", errors="ignore")

    # Aggregate to category level (pastry vs drink)
    cat_map = prod.set_index("Name")["Category"].to_dict()
    pastry_items = [c for c in item_cols if cat_map.get(c) == "pastry"]
    drink_items  = [c for c in item_cols if cat_map.get(c) == "drink"]

    series = pd.DataFrame({
        "pastries": monthly_norm[pastry_items].sum(axis=1),
        "drinks":   monthly_norm[drink_items].sum(axis=1),
    })
    return series


# ===================================================================
# 3. Forecasting models
# ===================================================================
def naive_seasonal_forecast(y_history_indexed_by_month, future_months):
    """
    Method (a): predict the historical mean of the same calendar month.
    `y_history_indexed_by_month` is a Series indexed by 1..12.
    `future_months` is a list of integers in 1..12.
    """
    by_month = y_history_indexed_by_month.groupby(
        y_history_indexed_by_month.index.month
    ).mean()
    overall_mean = y_history_indexed_by_month.mean()
    return [by_month.get(m, overall_mean) for m in future_months]


def seasonal_decomp_forecast(y, horizon):
    """
    Method (b): multiplicative seasonal decomposition + linear trend.
    Falls back to mean if seasonal indices are unavailable.
    """
    s = y.copy()
    months = pd.to_datetime(s.index + "-01").month
    baseline = s.mean()
    if baseline == 0:
        return [0.0] * horizon

    # Seasonal index per observed calendar month
    sea_idx_obs = s.groupby(months).mean() / baseline

    # Linearly interpolate any missing months (especially May/June) between
    # the closest observed neighbors
    sea_idx = pd.Series(index=range(1, 13), dtype=float)
    for m in range(1, 13):
        if m in sea_idx_obs.index:
            sea_idx[m] = sea_idx_obs[m]
    if 5 not in sea_idx.dropna().index and 4 in sea_idx_obs and 7 in sea_idx_obs:
        sea_idx[5] = sea_idx_obs[4] + (sea_idx_obs[7] - sea_idx_obs[4]) * (1/3)
        sea_idx[6] = sea_idx_obs[4] + (sea_idx_obs[7] - sea_idx_obs[4]) * (2/3)
    sea_idx = sea_idx.fillna(1.0)
    sea_idx = sea_idx / sea_idx.mean()  # renormalize so mean = 1

    # Linear trend on de-seasonalized series
    deseason = s.values / np.array([sea_idx[m] for m in months])
    x = np.arange(len(deseason))
    slope, intercept = np.polyfit(x, deseason, 1)

    # Extend trend `horizon` steps forward, multiply by seasonal index
    last_x = len(deseason)
    out = []
    last_period = pd.Period(s.index[-1], freq="M")
    for k in range(1, horizon + 1):
        future_month = (last_period + k).month
        trend = intercept + slope * (last_x + k - 1)
        out.append(max(0.0, trend * sea_idx[future_month]))
    return out


def holt_winters_damped(y, horizon, alpha_grid=None, beta_grid=None, phi_grid=None):
    """
    Method (c) — SELECTED MODEL.
    Holt-Winters additive trend with damped trend.
    Fitted by grid search minimizing in-sample SSE.

    Recursive equations:
        L_t = alpha * y_t + (1 - alpha) * (L_{t-1} + phi * T_{t-1})
        T_t = beta  * (L_t - L_{t-1}) + (1 - beta) * phi * T_{t-1}

    h-step-ahead forecast:
        y_{t+h} = L_t + (phi + phi^2 + ... + phi^h) * T_t
    """
    if alpha_grid is None:
        alpha_grid = np.arange(0.05, 1.0, 0.05)
    if beta_grid is None:
        beta_grid = np.arange(0.05, 1.0, 0.05)
    if phi_grid is None:
        phi_grid = [0.85, 0.90, 0.95, 0.98]

    y_arr = np.asarray(y, dtype=float)
    n = len(y_arr)
    if n < 2:
        return [float(y_arr[-1])] * horizon, (np.nan, np.nan, np.nan)

    best = None
    for alpha, beta, phi in product(alpha_grid, beta_grid, phi_grid):
        L = y_arr[0]
        T = y_arr[1] - y_arr[0]
        sse = 0.0
        for t in range(1, n):
            forecast_t = L + phi * T
            sse += (y_arr[t] - forecast_t) ** 2
            L_new = alpha * y_arr[t] + (1 - alpha) * (L + phi * T)
            T = beta * (L_new - L) + (1 - beta) * phi * T
            L = L_new
        if best is None or sse < best[0]:
            best = (sse, alpha, beta, phi, L, T)

    sse, alpha, beta, phi, L, T = best
    fc = []
    for k in range(1, horizon + 1):
        damped_sum = sum(phi ** j for j in range(1, k + 1))
        fc.append(max(0.0, L + damped_sum * T))
    return fc, (alpha, beta, phi)


def try_prophet_forecast(y, horizon):
    """
    Method (d) — Prophet, if installed. Returns None if not available.
    """
    try:
        from prophet import Prophet
        import logging
        logging.getLogger("prophet").setLevel(logging.ERROR)
        logging.getLogger("cmdstanpy").setLevel(logging.ERROR)
    except ImportError:
        return None

    df = pd.DataFrame({
        "ds": pd.to_datetime(y.index + "-01"),
        "y":  y.values,
    })
    m = Prophet(yearly_seasonality=False,
                weekly_seasonality=False,
                daily_seasonality=False,
                changepoint_prior_scale=0.05,
                n_changepoints=5)
    m.add_seasonality(name="monthly", period=30.5, fourier_order=3)
    m.fit(df)
    future = m.make_future_dataframe(periods=horizon, freq="MS")
    fc = m.predict(future)["yhat"].iloc[-horizon:].values
    return [max(0.0, v) for v in fc]


# ===================================================================
# 4. Rolling-origin evaluation
# ===================================================================
def mape(actual, predicted):
    """Mean absolute percentage error; ignores zero actuals."""
    a = np.asarray(actual,    dtype=float)
    p = np.asarray(predicted, dtype=float)
    mask = a > 0
    if mask.sum() == 0:
        return float("nan")
    return float(np.mean(np.abs((a[mask] - p[mask]) / a[mask]) * 100))


def mae(actual, predicted):
    return float(np.mean(np.abs(np.asarray(actual) - np.asarray(predicted))))


def rolling_origin_evaluation(series, label):
    """
    Walk-forward CV: for each N in HOLDOUT_FOLDS, fit on first N months,
    predict month N+1; collect 4 errors per model.
    """
    print(f"\n  Rolling-origin evaluation for {label}:")
    actuals, preds = [], {"Naive": [], "Decomp": [], "HW": [], "Prophet": []}

    for n in HOLDOUT_FOLDS:
        train = series.iloc[:n]
        actual = series.iloc[n]
        actuals.append(actual)

        # Naive seasonal: predict using historical mean of same calendar month
        train_dt = train.copy()
        train_dt.index = pd.to_datetime(train_dt.index + "-01")
        target_month = pd.Period(series.index[n], freq="M").month
        preds["Naive"].append(naive_seasonal_forecast(train_dt, [target_month])[0])

        # Decomposition
        preds["Decomp"].append(seasonal_decomp_forecast(train, 1)[0])

        # Holt-Winters damped
        hw_fc, _ = holt_winters_damped(train.values, 1)
        preds["HW"].append(hw_fc[0])

        # Prophet
        prop_fc = try_prophet_forecast(train, 1)
        preds["Prophet"].append(prop_fc[0] if prop_fc else float("nan"))

    rows = []
    for model, label2 in [("Naive", "Naive Seasonal"),
                           ("Decomp", "Seasonal Decomp"),
                           ("HW", "Holt-Winters"),
                           ("Prophet", "Prophet")]:
        if all(np.isnan(preds[model])):
            continue
        m = mape(actuals, preds[model])
        e = mae(actuals,  preds[model])
        rows.append({"category": label, "model": label2,
                     "MAPE_pct": round(m, 2), "MAE": round(e, 2)})
        print(f"    {label2:20} MAPE={m:6.2f}%  MAE={e:7.2f}")
    return pd.DataFrame(rows)


# ===================================================================
# 5. Final forecast generation
# ===================================================================
def make_forecast(series, label):
    """
    Refit Holt-Winters damped on the full series and forecast 24 months
    (Jan 2026 - Dec 2027). Apply 3% YoY growth uplift.
    """
    fc, params = holt_winters_damped(series.values, 24)
    print(f"  {label}: alpha={params[0]:.2f}, beta={params[1]:.2f}, phi={params[2]:.2f}")

    # Apply growth uplift: t=1 in 2026, t=2 in 2027
    growth = np.array([(1 + GROWTH_RATE)] * 12 + [(1 + GROWTH_RATE) ** 2] * 12)
    fc_grown = np.array(fc) * growth

    months = pd.date_range("2026-01-01", "2027-12-01", freq="MS").strftime("%Y-%m")
    return pd.Series(fc_grown.round(0).astype(int), index=months, name=label)


# ===================================================================
# 6. Main pipeline
# ===================================================================
def main():
    print("=" * 70)
    print("INDE 431 — Demand Forecasting Pipeline")
    print("=" * 70)

    # --- Data preparation ---
    print("\n[1/4] Loading and cleaning data...")
    sales, prod, item_cols = load_and_clean()
    series = aggregate_monthly(sales, prod, item_cols)
    print(f"  Series length after normalization: {len(series)} months "
          f"({series.index[0]} to {series.index[-1]})")
    print(series.round(0).astype(int))

    # --- Model comparison ---
    print("\n[2/4] Comparing four forecasting methods...")
    eval_p = rolling_origin_evaluation(series["pastries"], "pastries")
    eval_d = rolling_origin_evaluation(series["drinks"],   "drinks")
    eval_all = pd.concat([eval_p, eval_d], ignore_index=True)
    eval_all.to_csv("forecast_comparison.csv", index=False)
    print("  -> forecast_comparison.csv")

    # --- Final forecast ---
    print("\n[3/4] Fitting Holt-Winters damped on full history "
          "and forecasting 2026-2027...")
    fc_pastries = make_forecast(series["pastries"], "pastries")
    fc_drinks   = make_forecast(series["drinks"],   "drinks")
    final = pd.DataFrame({"pastries": fc_pastries, "drinks": fc_drinks})
    final.index.name = "year_month"
    final.to_csv("forecast_2026_2027.csv")
    print("  -> forecast_2026_2027.csv")

    # --- Summary ---
    print("\n[4/4] Annual totals:")
    p26, d26 = final.iloc[:12].sum()
    p27, d27 = final.iloc[12:].sum()
    print(f"  2026: pastries = {p26:>6,.0f}    drinks = {d26:>5,.0f}")
    print(f"  2027: pastries = {p27:>6,.0f}    drinks = {d27:>5,.0f}")
    print("\n" + "=" * 70)
    print("Forecast complete. See forecast_2026_2027.csv and "
          "forecast_comparison.csv.")
    print("=" * 70)


if __name__ == "__main__":
    main()
