# train_model.py

# 📦 Step 1: Import Libraries
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import IsolationForest
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

# Step 2: Load and Clean Dataset
df = pd.read_csv("climate_dataset.csv", encoding='latin1')  # <-- Updated line
df.dropna(inplace=True)
df["Date"] = pd.to_datetime(df["Date"])
df.sort_values("Date", inplace=True)


# 📊 Step 3: Feature Engineering
df['HighRisk'] = (df['Rainfall_mm'] < 50).astype(int)
df['RollingAvgTemp'] = df['Temperature_C'].rolling(window=30).mean()

features = ["Temperature_C", "Humidity_%", "CO2_ppm", "Rainfall_mm", "WindSpeed_kmh"]
X = df[features]
y = df["HighRisk"]

# 📈 Step 4: Train/Test Split and Model Training
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

clf = DecisionTreeClassifier(max_depth=4, random_state=42)
clf.fit(X_train, y_train)
y_pred = clf.predict(X_test)

# 📋 Step 5: Evaluation
print("🔍 Accuracy:", accuracy_score(y_test, y_pred))
print("📋 Classification Report:\n", classification_report(y_test, y_pred))

# ⚠️ Step 6: Anomaly Detection using Isolation Forest (unsupervised)
iso_model = IsolationForest(contamination=0.05, random_state=42)
iso_preds = iso_model.fit_predict(X)
df["IsoAnomaly"] = iso_preds

print(f"🚨 Anomalies Detected: {len(df[df['IsoAnomaly'] == -1])}")

# 🔬 Step 7: Save Artifacts
joblib.dump(clf, "risk_classifier_model.pkl")
joblib.dump(features, "model_features.pkl")  # Save feature list
joblib.dump(iso_model, "isolation_forest_model.pkl")  # Optional if you want to reuse anomaly detection

print("✅ All models and features saved successfully.")
