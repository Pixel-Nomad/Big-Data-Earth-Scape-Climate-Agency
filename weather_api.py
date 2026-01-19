from fastapi import FastAPI
from datetime import datetime
import requests
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from time import time

# Load environment variables
load_dotenv()

OPENWEATHER_KEY = os.getenv("OPENWEATHER_API_KEY")
WEATHERBIT_KEY = os.getenv("WEATHERBIT_API_KEY")

if not OPENWEATHER_KEY and not WEATHERBIT_KEY:
    raise RuntimeError("At least one API key is required in .env (OpenWeatherMap or Weatherbit)")

app = FastAPI(title="EarthScape Resilient Weather API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Location
CITY = "Karachi"
LAT = 24.831887
LON = 67.039921

# Cache
CACHE = {}
CACHE_TTL = 60  # seconds

@app.get("/")
def root():
    return {"status": "running", "provider": "OpenWeatherMap + Weatherbit (resilient)"}

@app.get("/weather")
def get_weather():
    now = time()

    # Serve cached response if valid
    if "weather" in CACHE and now - CACHE["weather"]["time"] < CACHE_TTL:
        return CACHE["weather"]["data"]

    temps, humidities, rains, winds = [], [], [], []
    sources_used = []

    # OpenWeatherMap
    if OPENWEATHER_KEY:
        try:
            owm_url = f"https://api.openweathermap.org/data/2.5/weather?lat={LAT}&lon={LON}&appid={OPENWEATHER_KEY}&units=metric"
            owm_res = requests.get(owm_url, timeout=5).json()
            if owm_res.get("cod") == 200:
                temps.append(owm_res["main"]["temp"])
                humidities.append(owm_res["main"]["humidity"])
                rains.append(owm_res.get("rain", {}).get("1h", 0.0))
                winds.append(owm_res["wind"]["speed"]*3.6)
                sources_used.append("OpenWeatherMap")
        except requests.RequestException:
            pass  # Fail silently, use other API

    # Weatherbit
    if WEATHERBIT_KEY:
        try:
            wb_url = f"https://api.weatherbit.io/v2.0/current?lat={LAT}&lon={LON}&key={WEATHERBIT_KEY}&units=M"
            wb_res = requests.get(wb_url, timeout=5).json()
            if wb_res.get("data"):
                wb_data = wb_res["data"][0]
                temps.append(wb_data["temp"])
                humidities.append(wb_data["rh"])
                rains.append(wb_data.get("precip", 0.0))
                winds.append(wb_data["wind_spd"]*3.6)
                sources_used.append("Weatherbit")
        except requests.RequestException:
            pass  # Fail silently

    if not temps:
        return {"error": "No weather data available from any API"}

    # Average if multiple sources
    avg_temp = round(sum(temps)/len(temps), 1)
    avg_humidity = round(sum(humidities)/len(humidities), 1)
    avg_rain = round(sum(rains)/len(rains), 2)
    avg_wind = round(sum(winds)/len(winds), 1)

    data = {
        "datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Temperature_C": avg_temp,
        "Humidity_%": avg_humidity,
        "Rainfall_mm": avg_rain,
        "WindSpeed_kmh": avg_wind,
        "Location": CITY,
        "sources_used": sources_used
    }

    # Cache the response
    CACHE["weather"] = {"time": now, "data": data}

    return data

@app.get("/health")
def health():
    return {"status": "healthy", "cache_ttl_seconds": CACHE_TTL}