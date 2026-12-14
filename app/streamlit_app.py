"""
Engine Health Monitor - Streamlit dashboard for the C-MAPSS RUL project.
"""
import json

import joblib
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Engine Health Monitor", layout="wide")

@st.cache_resource
def load_model():
    return joblib.load("artifacts/model.joblib")

@st.cache_data
def load_data():
    df = pd.read_csv("artifacts/test_features.csv")
    with open("artifacts/feature_cols.json") as f:
        cols = json.load(f)
    return df, cols


model = load_model()
df, feature_cols = load_data()

# Predicted RUL for every cycle of every engine
df["pred_RUL"] = model.predict(df[feature_cols])


def status(rul, warn, critical):
    if rul <= critical:
        return "CRITICAL"
    if rul <= warn:
        return "WARNING"
    return "HEALTHY"


# ---------------- Sidebar ----------------
st.sidebar.header("Alert thresholds (cycles)")
warn = st.sidebar.slider("Warning below", 20, 100, 50)
critical = st.sidebar.slider("Critical below", 5, 50, 25)
if critical >= warn:
    st.sidebar.error("Critical threshold must be lower than warning threshold.")

# ---------------- Header ----------------
st.title("Turbofan Engine Health Monitor")
st.caption(
    "Remaining Useful Life (RUL) predicted from sensor data (NASA C-MAPSS FD001). "
    "RUL is capped at 125 cycles, so 'healthy' engines read near 125."
)

# ---------------- Fleet overview ----------------
latest = df.sort_values("cycle").groupby("unit").tail(1).copy()
latest["status"] = latest["pred_RUL"].apply(lambda r: status(r, warn, critical))

c1, c2, c3 = st.columns(3)
c1.metric("Healthy", int((latest["status"] == "HEALTHY").sum()))
c2.metric("Warning", int((latest["status"] == "WARNING").sum()))
c3.metric("Critical", int((latest["status"] == "CRITICAL").sum()))

st.subheader("Fleet overview (latest cycle per engine)")
fleet = latest[["unit", "cycle", "pred_RUL", "status"]].sort_values("pred_RUL")
fleet["pred_RUL"] = fleet["pred_RUL"].round(1)
st.dataframe(fleet, hide_index=True)

# ---------------- Single engine view ----------------
st.subheader("Engine detail")
unit = st.selectbox("Select engine", sorted(df["unit"].unique()))
eng = df[df["unit"] == unit].sort_values("cycle")
now = eng.iloc[-1]
state = status(now["pred_RUL"], warn, critical)

m1, m2, m3 = st.columns(3)
m1.metric("Current cycle", int(now["cycle"]))
m2.metric("Predicted RUL", f"{now['pred_RUL']:.0f} cycles")
m3.metric("Status", state)

if state == "CRITICAL":
    st.error("Recommendation: ground the engine and service it now.")
elif state == "WARNING":
    st.warning("Recommendation: schedule maintenance in the next available window.")
else:
    st.success("Recommendation: no action needed. Continue monitoring.")

st.markdown("**Predicted RUL over the engine's life**")
st.line_chart(eng.set_index("cycle")["pred_RUL"])

default_sensors = [s for s in ["s11", "s4", "s12"] if s in eng.columns]
sensor_options = [c for c in eng.columns if c.startswith("s") and c[1:].isdigit()]
chosen = st.multiselect("Sensors to plot", sensor_options, default=default_sensors)
if chosen:
    # Normalise so sensors with different scales share one chart
    plot_df = eng.set_index("cycle")[chosen]
    plot_df = (plot_df - plot_df.mean()) / (plot_df.std() + 1e-9)
    st.markdown("**Sensor trends (standardised)**")
    st.line_chart(plot_df)

st.caption("Limitations: simulated data, single fault mode (FD001), cap on RUL at 125 cycles.")