# Turbofan Engine Remaining Useful Life (RUL) Prediction

Predicting how many cycles a jet engine has left before failure, so maintenance can be scheduled before a breakdown instead of after one.

**Live demo:** https://engine-rul-predictor-4u4cdghqlczsrgrzwbafwt.streamlit.app/

![Dashboard - fleet overview](images/dashboard_fleet.png)

## Problem

Unplanned engine failures are costly and unsafe, while servicing engines too early wastes money and useful life. Given sensor readings from an engine, can we estimate its Remaining Useful Life (RUL) accurately enough to decide when to service it?

## Data

NASA C-MAPSS turbofan degradation dataset, subset **FD001** (one operating condition, one fault mode):

- 100 training engines run to failure, 21 sensors each
- 100 test engines stopped before failure, with true RUL provided
- Raw data is not included in this repo. Download it from the NASA Prognostics Data Repository and place `train_FD001.txt`, `test_FD001.txt` and `RUL_FD001.txt` in `data/raw/`.

Reference: A. Saxena, K. Goebel, D. Simon, N. Eklund, *Damage Propagation Modeling for Aircraft Engine Run-to-Failure Simulation*, PHM 2008.

## Approach

1. **EDA** (`notebooks/01_eda.ipynb`): checked data quality, removed constant sensors (15 useful sensors remain), studied degradation trends and correlations with RUL.
2. **Target:** RUL capped at 125 cycles, since early-life engines show no visible degradation.
3. **Features:** rolling mean, rolling standard deviation (windows of 5, 10 and 20 cycles) and cycle-to-cycle difference for each sensor, computed per engine.
4. **Validation:** split by engine (80 train / 20 validation) to avoid data leakage between cycles of the same engine.
5. **Models:** Dummy (predicts the mean), Ridge (linear baseline), Random Forest, XGBoost.
6. **Evaluation:** RMSE and the official asymmetric NASA score on the last recorded cycle of each of the 100 test engines. The NASA score punishes overestimating remaining life more than underestimating it.
7. **Interpretation:** SHAP feature importance.
8. **Business layer:** simulated maintenance cost under stated assumptions.
9. **Dashboard:** Streamlit app with fleet overview and per-engine health status.

## Results

Test set, last cycle of each of the 100 test engines (lower is better):

| Model | Test RMSE (cycles) | NASA score |
|---|---|---|
| Dummy (mean) | 41.98 | 33,781 |
| Ridge (baseline) | 20.56 | 1,415 |
| Random Forest | 19.54 | 1,666 |
| **XGBoost (final model)** | **17.74** | **1,112** |

The final model has about 14% lower RMSE and about 21% lower NASA score than the Ridge baseline. The final XGBoost model also reports MAE 12.86 cycles.

Note: the Dummy, Ridge and Random Forest rows were trained on 80 engines, while the final XGBoost model was retrained on all 100 training engines after the feature settings were chosen.

### Feature window experiment (XGBoost)

| Rolling windows | Val RMSE | Test RMSE | NASA score |
|---|---|---|---|
| 10 | 16.33 | 18.21 | 985 |
| 5, 10 | 15.98 | 18.40 | 919 |
| 5, 10, 20 (chosen) | 14.57 | 17.87 | 1,123 |

The configuration was chosen by validation RMSE. Test RMSE improved only slightly and the NASA score got worse, so the gain from extra windows is modest and the differences are within the noise of a 20-engine validation set.

![Predicted vs actual RUL](images/predicted_vs_actual.png)

Points above the dashed line are cases where the model was too optimistic, which is the risky direction.

## What drives the predictions

![SHAP summary](images/shap_summary.png)

- The most important sensors are s4, s11, s9 and s15, consistent with the correlation analysis.
- All of the top features are rolling statistics, not raw readings, which supports smoothing noisy sensor data.
- s9 and s14 matter more than their linear correlation with RUL suggested, which points to non-linear behavior late in life.
- s6 takes only two distinct values, so its rolling standard deviation probably reflects a measurement quirk. This feature should be treated with caution.

## Business impact (illustrative)

Assumptions: a planned service costs 1 unit, an unplanned failure costs 10 units, and the next inspection is 30 cycles away. Policy: service an engine when its predicted RUL is at or below a threshold.

| Strategy | Total cost (100 test engines) |
|---|---|
| No maintenance (run to failure) | 250 |
| Service every engine now | 100 |
| Predictive policy, threshold 55-85 cycles | 39-47 |

- The predictive policy cost about 80% less than no maintenance and about 55-60% less than servicing everything across a wide range of thresholds.
- Low thresholds miss failures and high thresholds cause unnecessary services, so the threshold is a business decision, not only a model setting.

![Cost vs threshold](images/cost_vs_threshold.png)

## Dashboard

![Dashboard - engine detail - 1](images/dashboard_engine_1.png)

![Dashboard - engine detail - 2](images/dashboard_engine_2.png)

The Streamlit app shows each engine's predicted RUL, a Healthy / Warning / Critical status with adjustable thresholds, and sensor trends.

## Run it yourself

```bash
git clone https://github.com/shreya7630/engine-rul-prediction.git
cd engine-rul-prediction
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

On Mac or Linux, activate the environment with `source venv/bin/activate` instead.

To re-run the analysis, download the data into `data/raw/` and run the notebooks in `notebooks/` in order (the notebooks also use `jupyter`, `matplotlib` and `shap`).

## Project structure

```
engine-rul-prediction/
├── app/
│   └── streamlit_app.py            # Streamlit dashboard
├── artifacts/                      # files the dashboard loads
│   ├── model.joblib                # trained XGBoost model
│   ├── feature_cols.json           # feature names, in training order
│   └── test_features.csv           # test-engine features
├── data/
│   └── raw/                        # NASA FD001 files (download separately, not in repo)
├── images/                         # charts used in this README
│   ├── correlation_heatmap.png
│   ├── cost_vs_threshold.png
│   ├── dashboard_engine.png
│   ├── dashboard_fleet.png
│   ├── engine_lifetimes.png
│   ├── predicted_vs_actual.png
│   ├── rolling_mean_example.png
│   ├── sensor_degradation.png
│   ├── sensor_importance.png
│   └── shap_summary.png
├── notebooks/
│   ├── 01_eda.ipynb                # exploratory data analysis
│   └── 02_modeling.ipynb           # features, models, SHAP, business impact
├── results/                        # result tables
│   ├── business_impact.csv
│   ├── feature_experiments.csv
│   ├── test_results.csv
│   └── validation_results.csv
├── .gitignore
├── README.md
└── requirements.txt                # dependencies
```

## Limitations

- C-MAPSS is simulated data, so real engines will be noisier and less predictable.
- Only FD001 (one operating condition, one fault mode) was used.
- The RUL cap of 125 cycles means the model cannot distinguish very healthy engines from each other.
- Validation used a single 20-engine split, so small differences between configurations are not reliable.
- Business costs, the 30-cycle horizon and the threshold are assumptions, and the threshold was chosen on the same engines it was evaluated on, so the savings are probably optimistic.
- Predictions are made from a single snapshot per test engine, not a continuously running system.

## Next steps

- Extend to FD002-FD004 (multiple operating conditions and fault modes).
- Compare against sequence models (LSTM or 1D CNN).
- Use engine-level cross-validation instead of a single split.
- Train with a loss that penalizes late (over-optimistic) predictions more heavily.