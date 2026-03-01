import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pandas as pd
import joblib
import xgboost  # Necessary for loading XGBoost model
import lightgbm # Necessary for loading LightGBM model

app = FastAPI(title="Cardio Risk Prediction API")

# Setup model paths
# Assuming backend is executed either from its own directory or the root
curr_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(curr_dir, "../models/best_model.pkl")
scaler_path = os.path.join(curr_dir, "../models/scaler.pkl")
thresh_path = os.path.join(curr_dir, "../models/threshold.pkl")
metrics_path = os.path.join(curr_dir, "../models/model_metrics.pkl")

# Load models at startup
try:
    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
except Exception as e:
    print(f"Error loading model or scaler (Are they in the right directory?): {e}")
    model = None
    scaler = None

try:
    threshold = joblib.load(thresh_path)
except FileNotFoundError:
    threshold = 0.7

try:
    metrics = joblib.load(metrics_path)
except FileNotFoundError:
    metrics = None

class PatientData(BaseModel):
    gender: int
    height: float
    weight: float
    ap_hi: float
    ap_lo: float
    cholesterol: int
    gluc: int
    smoke: int
    alco: int
    active: int
    age_years: float
    bmi: float

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Cardio Risk Prediction API endpoint"}

@app.post("/predict")
def predict(data: PatientData):
    if model is None or scaler is None:
        raise HTTPException(status_code=500, detail="Models are not loaded.")

    try:
        row = data.model_dump() # equivalent to data.dict()
        df = pd.DataFrame([row])

        # Feature Engineering (must match training logic)
        df['pulse_pressure'] = df['ap_hi'] - df['ap_lo']
        df['map'] = df['ap_lo'] + (df['pulse_pressure'] / 3)

        # Scale numerical columns
        num_cols = ["height", "weight", "ap_hi", "ap_lo", "bmi", "age_years", "pulse_pressure", "map"]
        df[num_cols] = scaler.transform(df[num_cols])

        # Predict
        proba = model.predict_proba(df)[0, 1]
        proba_percent = float(proba * 100)
        pred = int(proba >= threshold)

        return {
            "proba_percent": proba_percent,
            "pred": pred
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/metrics")
def get_metrics():
    if metrics:
        return metrics
    raise HTTPException(status_code=404, detail="Metrics not found")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
