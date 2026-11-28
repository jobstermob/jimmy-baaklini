"""
INDE 535 — Power Generator Brokerage Game
Prediction Script 


"""

import sys
import pandas as pd
import numpy as np
import pickle
import warnings
warnings.filterwarnings('ignore')


def load_package():
    try:
        with open('game_package.pkl', 'rb') as f:
            pkg = pickle.load(f)
        print(f"Game package loaded.")
        print(f"  Fraud model    : {type(pkg['fraud_model']).__name__}")
        print(f"  WTP model      : {type(pkg['price_model']).__name__}")
        print(f"  Fraud threshold: {pkg['fraud_threshold']:.2f}")
        print(f"  Alpha          : {pkg['alpha']:.2f}")
        return pkg
    except FileNotFoundError:
        print("ERROR: game_package.pkl not found.")
        print("Run the Phase 2 notebook first to generate it.")
        sys.exit(1)


def preprocess(df, pkg):
    """Apply the same preprocessing pipeline as training — fully synced with notebook."""

    # Parse date
    df['rfq_created_at'] = pd.to_datetime(df['rfq_created_at'], infer_datetime_format=True)

    # FIX: Use the exact same year_5th from training data (stored in package)
    year_5th   = pkg.get('year_5th', 1990)  # fallback to 1990 if old package
    year_median = pkg.get('year_median', 2005)
    df['generator_year'] = np.where(df['generator_year'] < 1970, year_5th, df['generator_year'])
    df['generator_year'] = df['generator_year'].fillna(year_median)

    # FIX: Count missing from actual NaN BEFORE filling — same as notebook
    original_cat_cols = ['generator_series', 'request_channel', 'urgency_level', 'duty_cycle',
                         'fuel_type', 'phase_type', 'brand', 'control_system', 'runtime_days']
    df['missing_count'] = df[original_cat_cols].isnull().sum(axis=1)

    # Fill categoricals AFTER counting missing
    for col in ['control_system', 'runtime_days', 'brand', 'generator_series',
                'request_channel', 'urgency_level', 'duty_cycle', 'fuel_type',
                'phase_type', 'service_zone']:
        if col in df.columns:
            df[col] = df[col].fillna('Unknown')

    # Date features
    df['rfq_year']        = df['rfq_created_at'].dt.year
    df['rfq_month']       = df['rfq_created_at'].dt.month
    df['rfq_quarter']     = df['rfq_created_at'].dt.quarter
    df['rfq_dayofweek']   = df['rfq_created_at'].dt.dayofweek
    df['rfq_hour']        = df['rfq_created_at'].dt.hour
    df['is_weekend']      = (df['rfq_dayofweek'] >= 5).astype(int)
    df['is_business_hrs'] = ((df['rfq_hour'] >= 9) & (df['rfq_hour'] <= 17)).astype(int)
    df['is_off_hours']    = ((df['rfq_hour'] < 9) | (df['rfq_hour'] > 17)).astype(int)
    df['is_night']        = ((df['rfq_hour'] >= 22) | (df['rfq_hour'] <= 6)).astype(int)
    df['generator_age']   = (df['rfq_year'] - df['generator_year']).clip(lower=0)

    # Runtime risk
    def runtime_risk(rt):
        if rt == 'Unknown': return 4.0
        if rt == '0 to 19':  return 1.0
        if rt == '20 to 39': return 2.0
        if rt == '40 to 59': return 3.0
        try:
            low = int(rt.split(' ')[0]) if rt != '400+' else 400
        except:
            return 4.0
        if low < 100: return 3.0
        if low < 200: return 4.0
        if low < 300: return 5.0
        if low < 400: return 6.0
        return 7.0

    df['runtime_risk_score'] = df['runtime_days'].apply(runtime_risk)

    # Ordinal encoding
    urgency_map = {'Unknown': 0, 'Low': 1, 'Med': 2, 'High': 3}
    duty_map    = {'Unknown': 0, 'Light': 1, 'Medium': 2, 'Heavy': 3}
    df['urgency_code']    = df['urgency_level'].map(urgency_map).fillna(0)
    df['duty_code']       = df['duty_cycle'].map(duty_map).fillna(0)
    df['urgency_x_duty']  = df['urgency_code'] * df['duty_code']
    df['is_high_urgency'] = (df['urgency_level'] == 'High').astype(int)
    df['age_x_runtime']   = df['generator_age'] * df['runtime_risk_score']
    df['series_unknown']  = (df['generator_series'] == 'Unknown').astype(int)
    df['is_three_phase']  = (df['phase_type'] == 'Three-phase').astype(int)
    df['is_diesel']       = (df['fuel_type'] == 'Diesel').astype(int)

    # High-risk channel — exclude 'Unknown' from high risk
    high_risk = {c for c in pkg['high_risk_channels'] if c != 'Unknown'}
    df['high_risk_channel'] = df['request_channel'].isin(high_risk).astype(int)

    # Brand tier
    tier3 = pkg['tier3_brands']
    tier1 = pkg['tier1_brands']

    def get_tier(b):
        if b == 'Unknown': return 0
        if b in tier3: return 3
        if b in tier1: return 1
        return 2

    df['brand_tier'] = df['brand'].apply(get_tier)

    # Target encoding (from training data mappings stored in package)
    gfm = pkg['global_fraud_mean']
    gpm = pkg['global_price_mean']
    df['zone_fraud_rate']  = df['service_zone'].map(pkg['zone_fraud_tr']).fillna(gfm)
    df['brand_fraud_rate'] = df['brand'].map(pkg['brand_fraud_tr']).fillna(gfm)
    df['brand_wtp_te']     = df['brand'].map(pkg['brand_wtp_tr']).fillna(gpm)
    df['zone_wtp_te']      = df['service_zone'].map(pkg['zone_wtp_tr']).fillna(gpm)

    # Squared and interaction fraud features
    df['zone_fraud_rate_sq']  = df['zone_fraud_rate'] ** 2
    df['brand_fraud_rate_sq'] = df['brand_fraud_rate'] ** 2
    df['zone_x_brand_fraud']  = df['zone_fraud_rate'] * df['brand_fraud_rate']

    # Interaction features
    df['urgency_x_channel'] = df['is_high_urgency'] * df['high_risk_channel']
    df['unknown_x_channel'] = df['series_unknown']  * df['high_risk_channel']
    df['missing_x_channel'] = df['missing_count']   * df['high_risk_channel']
    df['weekend_x_channel'] = df['is_weekend']      * df['high_risk_channel']

    return df


def encode_and_align(df, feature_list):
    """One-hot encode and align to training feature set."""
    OHE_COLS = ['control_system', 'fuel_type', 'phase_type', 'generator_series', 'request_channel']
    existing = [c for c in OHE_COLS if c in df.columns]
    df_enc   = pd.get_dummies(df, columns=existing, drop_first=False, dtype=int)
    for col in feature_list:
        if col not in df_enc.columns:
            df_enc[col] = 0
    return df_enc[feature_list].fillna(0)


def main():
    if len(sys.argv) < 2:
        print("Usage: python predict_best.py <game_dataset_file>")
        print("Example: python predict_best.py game_round1.xlsx")
        sys.exit(1)

    dataset_path = sys.argv[1]
    print(f"\nLoading game dataset: {dataset_path}")

    # Load dataset
    try:
        df_raw = (pd.read_excel(dataset_path, engine='openpyxl')
                  if dataset_path.endswith('.xlsx')
                  else pd.read_csv(dataset_path))
        print(f"Loaded: {df_raw.shape[0]:,} RFQs")
    except Exception as e:
        print(f"ERROR loading dataset: {e}")
        sys.exit(1)

    # Load game package
    pkg = load_package()

    # Preprocess
    print("\nPreprocessing...")
    df = preprocess(df_raw.copy(), pkg)

    # Encode features
    X_fraud = encode_and_align(df, pkg['fraud_feature_cols'])
    X_wtp   = encode_and_align(df, pkg['wtp_feature_cols'])

    # Scale if needed
    X_fraud_in = pkg['fraud_scaler'].transform(X_fraud) if pkg['fraud_needs_scale'] else X_fraud.values
    X_wtp_in   = pkg['price_scaler'].transform(X_wtp)   if pkg['price_needs_scale'] else X_wtp.values

    # Predictions
    fraud_probs = pkg['fraud_model'].predict_proba(X_fraud_in)[:, 1]
    participate = fraud_probs <= pkg['fraud_threshold']
    pred_wtp    = np.expm1(np.maximum(pkg['price_model'].predict(X_wtp_in), 0))
    bid_prices  = np.maximum(pred_wtp * pkg['alpha'], pred_wtp * 0.25)

    # Build submission
    results = pd.DataFrame({
        'rfq_id':      df_raw['rfq_id'].values,
        'participate':  np.where(participate, 'Yes', 'No'),
        'bid_price':    np.where(participate, bid_prices.round(2), 0.0)
    })

    # Save
    results.to_csv('submission.csv', index=False)

    # Summary
    print("\n" + "=" * 50)
    print("  SUBMISSION SUMMARY")
    print("=" * 50)
    print(f"  Total RFQs          : {len(results):,}")
    print(f"  Participating (Yes) : {participate.sum():,} ({participate.mean():.1%})")
    print(f"  Skipping (No)       : {(~participate).sum():,} ({(~participate).mean():.1%})")
    if participate.sum() > 0:
        print(f"  Avg bid price       : {bid_prices[participate].mean():.2f} USD")
        print(f"  Min bid price       : {bid_prices[participate].min():.2f} USD")
        print(f"  Max bid price       : {bid_prices[participate].max():.2f} USD")
    print(f"  Fraud threshold     : {pkg['fraud_threshold']:.2f}")
    print(f"  Alpha               : {pkg['alpha']:.2f}")
    print("=" * 50)
    print(f"\nSubmission saved to: submission.csv")
    print("Upload this file to Moodle now.")
    print("\nFirst 5 rows:")
    print(results.head().to_string(index=False))


if __name__ == '__main__':
    main()
