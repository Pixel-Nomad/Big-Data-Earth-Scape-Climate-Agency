import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import joblib
import datetime
import plotly.express as px
import plotly.graph_objects as go
from sklearn.ensemble import IsolationForest
from pymongo import MongoClient
import requests
import time
import bcrypt
import re
import hashlib

# -----------------------------
# Custom CSS for Modern UI
# -----------------------------
st.set_page_config(
    page_title="EarthScape Climate Intelligence",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)


# -----------------------------
# Session State Initialization
# -----------------------------
def init_session_state():
    """Initialize all session state variables"""
    if 'logged_in' not in st.session_state:
        st.session_state.logged_in = False
    if 'email' not in st.session_state:
        st.session_state.email = ""
    if 'role' not in st.session_state:
        st.session_state.role = ""
    if 'name' not in st.session_state:
        st.session_state.name = ""
    if 'page' not in st.session_state:
        st.session_state.page = "Dashboard"
    if 'session_token' not in st.session_state:
        st.session_state.session_token = None
    if 'last_activity' not in st.session_state:
        st.session_state.last_activity = datetime.datetime.now()


init_session_state()

# Inject custom CSS
st.markdown("""
<style>
    /* Main theme colors */
    :root {
        --primary: #0f4c75;
        --secondary: #3282b8;
        --accent: #1b262c;
        --success: #00b894;
        --warning: #fdcb6e;
        --danger: #ff7675;
        --light: #f5f5f5;
        --dark: #2d3436;
    }

    /* Main container styling */
    .main {
        background-color: #f8f9fa;
        padding: 20px;
    }

    /* Headers */
    h1, h2, h3 {
        color: var(--primary);
        font-weight: 700;
    }

    /* Cards */
    .metric-card {
        background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
        border-radius: 15px;
        padding: 20px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        border-left: 5px solid var(--secondary);
        margin-bottom: 20px;
    }

    .dashboard-card {
        background: white;
        border-radius: 15px;
        padding: 25px;
        box-shadow: 0 6px 20px rgba(0,0,0,0.08);
        margin-bottom: 30px;
        border: 1px solid #e0e0e0;
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, var(--primary) 0%, var(--accent) 100%);
        color: white;
    }

    section[data-testid="stSidebar"] .stButton > button {
        background: rgba(255,255,255,0.1);
        color: white;
        border: 1px solid rgba(255,255,255,0.2);
        width: 100%;
        margin: 5px 0;
        transition: all 0.3s;
    }

    section[data-testid="stSidebar"] .stButton > button:hover {
        background: rgba(255,255,255,0.2);
        transform: translateY(-2px);
    }

    /* Button styling */
    .stButton > button {
        background: linear-gradient(135deg, var(--primary) 0%, var(--secondary) 100%);
        color: white;
        border: none;
        padding: 12px 24px;
        border-radius: 10px;
        font-weight: 600;
        transition: all 0.3s;
    }

    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 12px rgba(15, 76, 117, 0.2);
    }

    /* Metric cards */
    [data-testid="stMetricValue"] {
        font-size: 2rem !important;
        font-weight: 700 !important;
    }

    [data-testid="stMetricLabel"] {
        font-size: 1rem !important;
        font-weight: 600 !important;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
    }

    .stTabs [data-baseweb="tab"] {
        background-color: white;
        border-radius: 10px 10px 0 0;
        padding: 10px 20px;
        font-weight: 600;
    }

    /* Alert styling */
    .stAlert {
        border-radius: 10px;
        border: none;
    }

    /* Dataframe styling */
    .stDataFrame {
        border-radius: 10px;
        overflow: hidden;
    }

    /* Progress bars */
    .stProgress > div > div > div {
        background: linear-gradient(90deg, var(--primary) 0%, var(--secondary) 100%);
    }

    /* User info panel */
    .user-info {
        background: rgba(255,255,255,0.1);
        padding: 15px;
        border-radius: 10px;
        margin-bottom: 20px;
        border: 1px solid rgba(255,255,255,0.2);
    }
</style>
""", unsafe_allow_html=True)


# -----------------------------
# MongoDB Connection
# -----------------------------

@st.cache_resource
def get_mongo_client():
    """Get MongoDB client with caching"""
    try:
        client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=5000)
        # Test connection
        client.admin.command('ping')
        return client
    except Exception as e:
        st.error(f"❌ MongoDB Connection Failed: {str(e)}")
        return None


client = get_mongo_client()

if client:
    db = client["earthscape_db"]
    feedback_collection = db["feedbacks"]
    users_collection = db["users"]
    predictions_collection = db["predictions"]
    notifications_collection = db["notifications"]
    sessions_collection = db["sessions"]

    # Create indexes if they don't exist
    users_collection.create_index("email", unique=True)
    users_collection.create_index("role")
    users_collection.create_index("status")
    sessions_collection.create_index("session_token", unique=True)
    sessions_collection.create_index("expires_at", expireAfterSeconds=3600)  # Auto-expire after 1 hour
else:
    st.error("Database connection failed. Please check MongoDB is running.")
    st.stop()


# -----------------------------
# Session Management
# -----------------------------
def create_session_token(email):
    """Create a unique session token"""
    timestamp = str(datetime.datetime.now().timestamp())
    raw_token = f"{email}:{timestamp}:{np.random.rand()}"
    return hashlib.sha256(raw_token.encode()).hexdigest()


def create_session(email, role, name):
    """Create a new session in database"""
    # Clear any existing sessions for this user
    sessions_collection.delete_many({"email": email})

    # Create new session
    session_token = create_session_token(email)
    expires_at = datetime.datetime.now() + datetime.timedelta(hours=1)

    session_data = {
        "session_token": session_token,
        "email": email,
        "role": role,
        "name": name,
        "created_at": datetime.datetime.now(),
        "expires_at": expires_at,
        "last_activity": datetime.datetime.now()
    }

    sessions_collection.insert_one(session_data)
    return session_token


def validate_session(session_token):
    """Validate session token from database"""
    if not session_token:
        return False, None, None, None

    session = sessions_collection.find_one({"session_token": session_token})

    if not session:
        return False, None, None, None

    # Check if session expired
    if session["expires_at"] < datetime.datetime.now():
        sessions_collection.delete_one({"session_token": session_token})
        return False, None, None, None

    # Update last activity
    sessions_collection.update_one(
        {"session_token": session_token},
        {"$set": {"last_activity": datetime.datetime.now()}}
    )

    return True, session["email"], session["role"], session["name"]


def destroy_session(session_token):
    """Destroy session from database"""
    if session_token:
        sessions_collection.delete_one({"session_token": session_token})


def check_session_expiry():
    """Check if session is about to expire"""
    if st.session_state.session_token:
        session = sessions_collection.find_one({"session_token": st.session_state.session_token})
        if session:
            time_left = session["expires_at"] - datetime.datetime.now()
            if time_left.total_seconds() < 300:  # 5 minutes left
                st.warning(f"⚠️ Your session will expire in {int(time_left.total_seconds() // 60)} minutes")
                if st.button("🔄 Extend Session"):
                    new_expiry = datetime.datetime.now() + datetime.timedelta(hours=1)
                    sessions_collection.update_one(
                        {"session_token": st.session_state.session_token},
                        {"$set": {"expires_at": new_expiry}}
                    )
                    st.success("Session extended!")
                    st.rerun()


# -----------------------------
# Check for existing session on page load
# -----------------------------
def check_existing_session():
    """Check if valid session exists in URL or session state"""
    # First check session state
    if st.session_state.logged_in and st.session_state.session_token:
        valid, email, role, name = validate_session(st.session_state.session_token)
        if valid:
            return

    # Check URL parameters for session token (for page reloads)
    query_params = st.query_params
    if 'session_token' in query_params:
        session_token = query_params['session_token']
        valid, email, role, name = validate_session(session_token)
        if valid:
            st.session_state.logged_in = True
            st.session_state.email = email
            st.session_state.role = role
            st.session_state.name = name
            st.session_state.session_token = session_token
            # Update URL to remove token (security)
            st.query_params.clear()
            st.rerun()


# Run session check on page load
check_existing_session()


# -----------------------------
# Authentication Functions
# -----------------------------
def hash_password(password):
    """Hash a password for storing."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(stored_password, provided_password):
    """Verify a stored password against one provided by user."""
    return bcrypt.checkpw(provided_password.encode('utf-8'), stored_password.encode('utf-8'))


def is_valid_email(email):
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def is_valid_password(password):
    """Validate password strength."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not any(char.isdigit() for char in password):
        return False, "Password must contain at least one number"
    if not any(char.isupper() for char in password):
        return False, "Password must contain at least one uppercase letter"
    if not any(char.islower() for char in password):
        return False, "Password must contain at least one lowercase letter"
    return True, "Password is valid"


def user_exists(email):
    """Check if user already exists."""
    return users_collection.find_one({"email": email}) is not None


def register_user(name, email, password, role="analyst"):
    """Register a new user."""
    if not is_valid_email(email):
        return False, "Invalid email format"

    valid_pass, msg = is_valid_password(password)
    if not valid_pass:
        return False, msg

    if user_exists(email):
        return False, "Email already registered"

    hashed_pw = hash_password(password)

    user_data = {
        "name": name,
        "email": email,
        "password": hashed_pw,
        "role": role,
        "status": "pending" if role == "analyst" else "active",
        "approved": role == "admin",  # Admins are auto-approved
        "created_at": datetime.datetime.now(),
        "last_login": None
    }

    try:
        users_collection.insert_one(user_data)
        return True, "Registration successful! Your account is pending admin approval."
    except Exception as e:
        return False, f"Registration failed: {str(e)}"


def authenticate_user(email, password):
    """Authenticate a user."""
    user = users_collection.find_one({"email": email})

    if not user:
        return False, "User not found", None, None, None

    if user.get("status") != "active":
        return False, "Account is not active. Please wait for admin approval.", None, None, None

    if not verify_password(user["password"], password):
        return False, "Invalid password", None, None, None

    # Update last login
    users_collection.update_one(
        {"email": email},
        {"$set": {"last_login": datetime.datetime.now()}}
    )

    session_token = create_session(email, user["role"], user.get("name", email.split('@')[0]))

    return True, "Login successful", user["role"], user.get("name", email.split('@')[0]), session_token


def get_pending_users():
    """Get all users pending approval."""
    return list(users_collection.find({"status": "pending"}))


def approve_user(email, role="analyst"):
    """Approve a user account."""
    result = users_collection.update_one(
        {"email": email},
        {"$set": {"status": "active", "approved": True, "role": role}}
    )
    return result.modified_count > 0


def reject_user(email):
    """Reject a user account."""
    result = users_collection.update_one(
        {"email": email},
        {"$set": {"status": "rejected"}}
    )
    return result.modified_count > 0


def delete_user(email):
    """Delete a user account."""
    result = users_collection.delete_one({"email": email})
    return result.deleted_count > 0


def get_all_users():
    """Get all users."""
    return list(users_collection.find({}, {"password": 0}))


# -----------------------------
# Role-Based Access Control
# -----------------------------
def check_permission(required_role):
    """Check if current user has required role."""
    if "role" not in st.session_state:
        return False

    user_role = st.session_state.role

    # Debug: Show current role and required role
    if st.session_state.get("debug_mode", False):
        st.write(f"DEBUG: User role: {user_role}, Required: {required_role}")

    # Define role hierarchy with proper permissions
    if user_role == "admin":
        # Admin can access everything
        return True
    elif user_role == "analyst":
        # Analyst can access analyst and viewer pages
        return required_role in ["analyst", "viewer"]
    elif user_role == "viewer":
        # Viewer can only access viewer pages
        return required_role == "viewer"

    return False


def require_role(required_role):
    """Decorator to require specific role."""

    def decorator(func):
        def wrapper(*args, **kwargs):
            if not check_permission(required_role):
                st.error(f"⚠️ Access Denied. {required_role.capitalize()} role required.")
                st.info(f"Your current role: {st.session_state.role.capitalize()}")
                # Show what roles can access this page
                if required_role == "admin":
                    st.warning("Only administrators can access this page.")
                elif required_role == "analyst":
                    st.warning("Analyst or Admin role required for this page.")
                elif required_role == "viewer":
                    st.warning("All users can access this page.")
                st.stop()
            return func(*args, **kwargs)

        return wrapper

    return decorator


# -----------------------------
# Notification Storage
# -----------------------------
def store_notification_to_mongo(data, message):
    notifications_collection.insert_one({
        "datetime": data["datetime"],
        "Location": data["Location"],
        "Temperature_C": data["Temperature_C"],
        "Humidity_%": data["Humidity_%"],
        "CO2_ppm": data["CO2_ppm"],
        "Rainfall_mm": data["Rainfall_mm"],
        "WindSpeed_kmh": data["WindSpeed_kmh"],
        "AlertMessage": message
    })


# -----------------------------
# Realtime Weather Tracker
# -----------------------------

def realtime_weather_tracker():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown("### 🌤️ Real-Time Weather Intelligence")
    with col2:
        if st.button("🔄 Refresh Data", key="refresh_weather"):
            st.rerun()

    st.markdown("---")

    # Initialize session state for simulation control
    if "simulation_running" not in st.session_state:
        st.session_state.simulation_running = False
    if "simulation_data" not in st.session_state:
        st.session_state.simulation_data = None
    if "simulation_counter" not in st.session_state:
        st.session_state.simulation_counter = 0

    print(st.session_state.simulation_running)

    main_container = st.container()
    alert_container = st.container()
    control_container = st.container()

    def display_weather_data(data, show_deltas=False, prev_data=None):
        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            if show_deltas and prev_data:
                delta_val = data['Temperature_C'] - prev_data['Temperature_C']
                st.metric("🌡️ Temperature", f"{data['Temperature_C']:.1f}°C",
                          delta=f"{delta_val:.1f}°C",
                          delta_color="inverse" if abs(data['Temperature_C'] - 25) > 20 else "normal")
            else:
                st.metric("🌡️ Temperature", f"{data['Temperature_C']:.1f}°C",
                          delta_color="inverse" if abs(data['Temperature_C'] - 25) > 20 else "normal")
            st.markdown('</div>', unsafe_allow_html=True)

        with col2:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            if show_deltas and prev_data:
                delta_val = data['Humidity_%'] - prev_data['Humidity_%']
                st.metric("💧 Humidity", f"{data['Humidity_%']}%",
                          delta=f"{delta_val:.0f}%")
            else:
                st.metric("💧 Humidity", f"{data['Humidity_%']}%")
            st.markdown('</div>', unsafe_allow_html=True)

        with col3:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            if show_deltas and prev_data:
                delta_val = data['CO2_ppm'] - prev_data['CO2_ppm']
                st.metric("🪨 CO₂", f"{data['CO2_ppm']} ppm",
                          delta=f"{delta_val} ppm")
            else:
                st.metric("🪨 CO₂", f"{data['CO2_ppm']} ppm")
            st.markdown('</div>', unsafe_allow_html=True)

        with col4:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            if show_deltas and prev_data:
                delta_val = data['Rainfall_mm'] - prev_data['Rainfall_mm']
                st.metric("🌧️ Rainfall", f"{data['Rainfall_mm']:.1f} mm",
                          delta=f"{delta_val:.1f} mm")
            else:
                st.metric("🌧️ Rainfall", f"{data['Rainfall_mm']:.1f} mm")
            st.markdown('</div>', unsafe_allow_html=True)

        with col5:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            if show_deltas and prev_data:
                delta_val = data['WindSpeed_kmh'] - prev_data['WindSpeed_kmh']
                st.metric("💨 Wind Speed", f"{data['WindSpeed_kmh']:.1f} km/h",
                          delta=f"{delta_val:.1f} km/h")
            else:
                st.metric("💨 Wind Speed", f"{data['WindSpeed_kmh']:.1f} km/h")
            st.markdown('</div>', unsafe_allow_html=True)

        col_a, col_b = st.columns(2)
        with col_a:
            st.info(f"📍 **Location:** {data.get('Location', 'Unknown')}")
        with col_b:
            st.info(f"🕒 **Last Updated:** {data.get('datetime', 'N/A')}")

    def display_alerts(data):
        danger_messages = []

        if data["Temperature_C"] < -10:
            danger_messages.append(("❄️ Extreme Cold Alert!", "error"))
        elif data["Temperature_C"] > 45:
            danger_messages.append(("🔥 Extreme Heat Alert!", "error"))

        if data["WindSpeed_kmh"] > 70:
            danger_messages.append(("🌪️ Storm Alert!", "warning"))

        if data["Rainfall_mm"] > 120:
            danger_messages.append(("🌧️ Heavy Rainfall Alert!", "warning"))

        if data["CO2_ppm"] > 550:
            danger_messages.append(("🪨 High CO₂ Levels Alert!", "info"))

        if danger_messages:
            for msg, msg_type in danger_messages:
                if msg_type == "error":
                    st.error(msg)
                elif msg_type == "warning":
                    st.warning(msg)
                else:
                    st.info(msg)
                store_notification_to_mongo(data, msg)
        else:
            st.success("✅ All systems normal - Optimal weather conditions")

    try:
        response = requests.get("http://localhost:1000/weather", timeout=5)
        if response.status_code == 200:
            data = response.json()
            api_data = {
                "datetime": data.get("datetime", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                "Temperature_C": data.get("Temperature_C", data.get("temperature", 25.0)),
                "Humidity_%": data.get("Humidity_%", data.get("humidity", 50.0)),
                "CO2_ppm": data.get("CO2_ppm", data.get("co2", 410.0)),
                "Rainfall_mm": data.get("Rainfall_mm", data.get("rainfall", 30.0)),
                "WindSpeed_kmh": data.get("WindSpeed_kmh", data.get("windspeed", 20.0)),
                "Location": data.get("Location", data.get("location", "Karachi"))
            }
            st.session_state.simulation_data = api_data
            with main_container:
                with control_container:
                    col_start, col_stop, col_reset = st.columns(3)
                    with col_start:
                        if st.button("▶️ Start Simulation", key="start_sim", width='stretch'):
                            response2 = requests.get("http://localhost:1000/weather", timeout=5)
                            if response2.status_code == 200:
                                data2 = response2.json()
                                st.session_state.simulation_running = True
                                st.session_state.simulation_counter = 0
                                st.session_state.simulation_data = {
                                    "datetime": data2.get("datetime",
                                                          datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                                    "Temperature_C": data2.get("Temperature_C", data2.get("temperature", 25.0)),
                                    "Humidity_%": data2.get("Humidity_%", data2.get("humidity", 50.0)),
                                    "CO2_ppm": data2.get("CO2_ppm", data2.get("co2", 410.0)),
                                    "Rainfall_mm": data2.get("Rainfall_mm", data2.get("rainfall", 30.0)),
                                    "WindSpeed_kmh": data2.get("WindSpeed_kmh", data2.get("windspeed", 20.0)),
                                    "Location": data2.get("Location", data2.get("location", "Karachi"))
                                }
                                st.rerun()
                            else:
                                st.session_state.simulation_data = {
                                    "Temperature_C": 25.0,
                                    "Humidity_%": 50.0,
                                    "CO2_ppm": 410.0,
                                    "Rainfall_mm": 30.0,
                                    "WindSpeed_kmh": 20.0,
                                    "Location": "Karachi",
                                    "datetime": "API Unavailable"
                                }
                                st.session_state.simulation_running = False
                                st.session_state.simulation_counter = 0
                                st.rerun()
                    with col_stop:
                        if st.button("⏹️ Stop Simulation", key="stop_sim", width='stretch'):
                            response2 = requests.get("http://localhost:1000/weather", timeout=5)
                            if response2.status_code == 200:
                                data2 = response2.json()
                                st.session_state.simulation_running = False
                                st.session_state.simulation_counter = 0
                                st.session_state.simulation_data = {
                                    "datetime": data2.get("datetime",
                                                          datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                                    "Temperature_C": data2.get("Temperature_C", data2.get("temperature", 25.0)),
                                    "Humidity_%": data2.get("Humidity_%", data2.get("humidity", 50.0)),
                                    "CO2_ppm": data2.get("CO2_ppm", data2.get("co2", 410.0)),
                                    "Rainfall_mm": data2.get("Rainfall_mm", data2.get("rainfall", 30.0)),
                                    "WindSpeed_kmh": data2.get("WindSpeed_kmh", data2.get("windspeed", 20.0)),
                                    "Location": data2.get("Location", data2.get("location", "Karachi"))
                                }
                                st.rerun()
                            else:
                                st.session_state.simulation_data = {
                                    "Temperature_C": 25.0,
                                    "Humidity_%": 50.0,
                                    "CO2_ppm": 410.0,
                                    "Rainfall_mm": 30.0,
                                    "WindSpeed_kmh": 20.0,
                                    "Location": "Karachi",
                                    "datetime": "API Unavailable"
                                }
                                st.session_state.simulation_running = False
                                st.session_state.simulation_counter = 0
                                st.rerun()
                    with col_reset:
                        if st.button("🔄 Reset", key="reset_sim", width='stretch'):
                            response2 = requests.get("http://localhost:1000/weather", timeout=5)
                            if response2.status_code == 200:
                                data2 = response2.json()
                                st.session_state.simulation_running = False
                                st.session_state.simulation_counter = 0
                                st.session_state.simulation_data = {
                                    "datetime": data2.get("datetime",
                                                          datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                                    "Temperature_C": data2.get("Temperature_C", data2.get("temperature", 25.0)),
                                    "Humidity_%": data2.get("Humidity_%", data2.get("humidity", 50.0)),
                                    "CO2_ppm": data2.get("CO2_ppm", data2.get("co2", 410.0)),
                                    "Rainfall_mm": data2.get("Rainfall_mm", data2.get("rainfall", 30.0)),
                                    "WindSpeed_kmh": data2.get("WindSpeed_kmh", data2.get("windspeed", 20.0)),
                                    "Location": data2.get("Location", data2.get("location", "Karachi"))
                                }
                                st.rerun()
                            else:
                                st.session_state.simulation_data = {
                                    "Temperature_C": 25.0,
                                    "Humidity_%": 50.0,
                                    "CO2_ppm": 410.0,
                                    "Rainfall_mm": 30.0,
                                    "WindSpeed_kmh": 20.0,
                                    "Location": "Karachi",
                                    "datetime": "API Unavailable"
                                }
                                st.session_state.simulation_running = False
                                st.session_state.simulation_counter = 0
                                st.rerun()
                if st.session_state.simulation_running:
                    st.info("🌐 Running in simulation mode. Data is will update every minute.")
                    if st.session_state.simulation_counter < 20:
                        prev_data = st.session_state.simulation_data.copy() if st.session_state.simulation_data else None
                        response2 = requests.get("http://localhost:1000/weather", timeout=5)
                        if response2.status_code == 200:
                            data2 = response2.json()
                            simulated_data = {
                                "datetime": data2.get("datetime",
                                                      datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                                "Temperature_C": data2.get("Temperature_C", data2.get("temperature", 25.0)),
                                "Humidity_%": data2.get("Humidity_%", data2.get("humidity", 50.0)),
                                "CO2_ppm": data2.get("CO2_ppm", data2.get("co2", 410.0)),
                                "Rainfall_mm": data2.get("Rainfall_mm", data2.get("rainfall", 30.0)),
                                "WindSpeed_kmh": data2.get("WindSpeed_kmh", data2.get("windspeed", 20.0)),
                                "Location": data2.get("Location", data2.get("location", "Karachi"))
                            }
                            display_weather_data(simulated_data,
                                                 show_deltas=(prev_data is not None),
                                                 prev_data=prev_data)
                            st.session_state.simulation_data = simulated_data
                            st.session_state.simulation_counter += 1

                            with alert_container:
                                display_alerts(simulated_data)
                            time.sleep(60)
                            st.rerun()
                        else:
                            st.session_state.simulation_data = {
                                "Temperature_C": 25.0,
                                "Humidity_%": 50.0,
                                "CO2_ppm": 410.0,
                                "Rainfall_mm": 30.0,
                                "WindSpeed_kmh": 20.0,
                                "Location": "Karachi",
                                "datetime": "API Unavailable"
                            }
                            st.session_state.simulation_running = False
                            st.session_state.simulation_counter = 0
                            st.rerun()
                    else:
                        st.session_state.simulation_running = False
                        if st.session_state.simulation_data:
                            display_weather_data(st.session_state.simulation_data)
                else:
                    prev_data = st.session_state.simulation_data.copy()
                    if prev_data:
                        display_weather_data(prev_data)
                        with alert_container:
                            display_alerts(prev_data)
                    else:
                        st.error(f"❌ API Error: Status code {response.status_code}")
                        placeholder_data = {
                            "Temperature_C": 25.0,
                            "Humidity_%": 50.0,
                            "CO2_ppm": 410.0,
                            "Rainfall_mm": 30.0,
                            "WindSpeed_kmh": 20.0,
                            "Location": "Karachi",
                            "datetime": "API Unavailable"
                        }
                        display_weather_data(placeholder_data)
                        st.info("Something went wrong try 🔄 Refresh Data Above")
        else:
            st.error(f"❌ API Error: Status code {response.status_code}")
            placeholder_data = {
                "Temperature_C": 25.0,
                "Humidity_%": 50.0,
                "CO2_ppm": 410.0,
                "Rainfall_mm": 30.0,
                "WindSpeed_kmh": 20.0,
                "Location": "Karachi",
                "datetime": "API Unavailable"
            }
            display_weather_data(placeholder_data)
            st.info("Something went wrong try 🔄 Refresh Data Above")
    except requests.exceptions.ConnectionError:
        st.error("🔌 Cannot connect to weather API. The API server might not be running.")
        placeholder_data = {
            "Temperature_C": 25.0,
            "Humidity_%": 50.0,
            "CO2_ppm": 410.0,
            "Rainfall_mm": 30.0,
            "WindSpeed_kmh": 20.0,
            "Location": "Karachi",
            "datetime": "API Unavailable"
        }
        display_weather_data(placeholder_data)
        st.info("""
            **To fix this:**
            1. Make sure weather_api.py is running
            2. Run this command in a new terminal:
                ```
                uvicorn weather_api:app --reload --port 1000
                ```
            3. Or enable Simulation Mode above
        """)
    except Exception as e:
        st.error(f"🔧 API Error: {str(e)}")
        placeholder_data = {
            "Temperature_C": 25.0,
            "Humidity_%": 50.0,
            "CO2_ppm": 410.0,
            "Rainfall_mm": 30.0,
            "WindSpeed_kmh": 20.0,
            "Location": "Karachi",
            "datetime": "Error"
        }
        display_weather_data(placeholder_data)
        st.info("Something went wrong try 🔄 Refresh Data Above")


# -----------------------------
# Prediction Storage
# -----------------------------
def store_prediction_to_mongo(date, temp, hum, co2, rain, wind, prediction, anomaly):
    record = {
        "datetime": date.strftime("%Y-%m-%d %H:%M:%S"),
        "Temperature_C": temp,
        "Humidity_%": hum,
        "CO2_ppm": co2,
        "Rainfall_mm": rain,
        "WindSpeed_kmh": wind,
        "RiskPrediction": int(prediction),
        "AnomalyFlag": int(anomaly)
    }
    predictions_collection.insert_one(record)


# -----------------------------
# Load Model & Dataset
# -----------------------------
@st.cache_resource
def load_model():
    return joblib.load("risk_classifier_model.pkl")


@st.cache_data
def load_data():
    df = pd.read_csv("climate_dataset.csv", encoding='latin1')
    df.dropna(inplace=True)
    df["Date"] = pd.to_datetime(df["Date"])
    df.sort_values("Date", inplace=True)
    df['HighRisk'] = (df['Rainfall_mm'] < 50).astype(int)
    df['RollingAvgTemp'] = df['Temperature_C'].rolling(window=30).mean()
    return df


clf = load_model()
df = load_data()
features = ["Temperature_C", "Humidity_%", "CO2_ppm", "Rainfall_mm", "WindSpeed_kmh"]


# -----------------------------
# Modern Login/Signup Page
# -----------------------------
def auth_page():
    # Check if no users exist (first run)
    if users_collection.count_documents({}) == 0:
        st.warning("⚠️ No users found in database. Please run the initialization script first.")
        st.code("python create_first_admin.py")
        st.stop()

    tab1, tab2 = st.tabs(["🔐 Login", "📝 Sign Up"])

    with tab1:
        st.markdown("""
        <div style='text-align: center; margin-bottom: 30px;'>
            <h2 style='color: #0f4c75; margin-bottom: 10px;'>Welcome Back</h2>
            <p style='color: #666;'>Sign in to access the climate intelligence platform</p>
        </div>
        """, unsafe_allow_html=True)

        with st.container():
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)

            email = st.text_input("📧 Email Address", placeholder="you@example.com", key="login_email")
            password = st.text_input("🔒 Password", type="password", placeholder="Enter your password",
                                     key="login_password")

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("🚀 Login", width='stretch'):
                    if email and password:
                        success, message, role, name, session_token = authenticate_user(email, password)
                        if success:
                            st.session_state.logged_in = True
                            st.session_state.email = email
                            st.session_state.role = role
                            st.session_state.name = name
                            st.session_state.session_token = session_token
                            st.session_state.last_activity = datetime.datetime.now()

                            # Set session token in URL for persistence (will be removed after load)
                            st.query_params["session_token"] = session_token

                            st.success("✅ Login successful! Redirecting...")
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error(f"❌ {message}")
                    else:
                        st.error("Please fill in all fields")

            # st.markdown("---")
            # st.markdown("""
            # <div style='text-align: center; color: #666;'>
            #     <p><strong>Demo Credentials:</strong></p>
            #     <p>Admin: admin@earthscape.ai / admin123</p>
            #     <p>Need help? Contact support@earthscape.ai</p>
            # </div>
            # """, unsafe_allow_html=True)

            st.markdown('</div>', unsafe_allow_html=True)

    with tab2:
        st.markdown("""
        <div style='text-align: center; margin-bottom: 30px;'>
            <h2 style='color: #0f4c75; margin-bottom: 10px;'>Create Account</h2>
            <p style='color: #666;'>Join EarthScape Climate Intelligence Platform</p>
        </div>
        """, unsafe_allow_html=True)

        with st.container():
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)

            name = st.text_input("👤 Full Name", placeholder="John Doe")
            email = st.text_input("📧 Email Address", placeholder="you@example.com", key="signup_email")
            password = st.text_input("🔒 Password", type="password", placeholder="Create a strong password",
                                     key="signup_password")
            confirm_password = st.text_input("🔒 Confirm Password", type="password", placeholder="Confirm your password")

            if password:
                valid, msg = is_valid_password(password)
                if valid:
                    st.success(f"✅ {msg}")
                else:
                    st.error(f"❌ {msg}")

            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("📝 Register as Analyst", width='stretch'):
                    if not all([name, email, password, confirm_password]):
                        st.error("Please fill in all fields")
                    elif password != confirm_password:
                        st.error("Passwords do not match")
                    else:
                        success, message = register_user(name, email, password, role="analyst")
                        if success:
                            st.success(f"✅ {message}")
                            st.info("An admin will review and approve your account shortly.")
                        else:
                            st.error(f"❌ {message}")

            with col_b:
                if st.button("👑 Request Admin Access", width='stretch'):
                    st.info("Admin access requires approval from existing administrators.")
                    st.info("Please contact support@earthscape.ai for admin privileges.")

            st.markdown("---")
            st.markdown("""
            <div style='text-align: center; color: #666;'>
                <p>Analyst accounts require admin approval before access</p>
                <p>Password must be at least 8 characters with uppercase, lowercase, and numbers</p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown('</div>', unsafe_allow_html=True)


# -----------------------------
# Modern Sidebar
# -----------------------------
def modern_sidebar():
    with st.sidebar:
        # Check session expiry
        check_session_expiry()

        # User info panel
        name = st.session_state.name or st.session_state.email.split('@')[0]
        role = st.session_state.role

        # Role badge colors
        role_colors = {
            "admin": "#ff7675",
            "analyst": "#00b894",
            "viewer": "#fdcb6e"
        }

        badge_color = role_colors.get(role, "#3282b8")

        st.markdown(f"""
        <div class="user-info">
            <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 10px;">
                <div style="width: 40px; height: 40px; background: rgba(255,255,255,0.2); border-radius: 50%; display: flex; align-items: center; justify-content: center;">
                    <span style="font-size: 1.2rem;">👤</span>
                </div>
                <div>
                    <h4 style="margin: 0; color: white;">{name}</h4>
                    <p style="margin: 0; font-size: 0.9rem; color: rgba(255,255,255,0.8);">
                        <span style="background: {badge_color}; padding: 2px 10px; border-radius: 15px; font-size: 0.8rem; font-weight: 600;">
                            {role.upper()}
                        </span>
                    </p>
                </div>
            </div>
            <p style="margin: 0; font-size: 0.9rem; color: rgba(255,255,255,0.8);">{st.session_state.email}</p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")

        # Navigation - Role-based
        st.markdown("### 🧭 Navigation")

        # Define navigation items with their required roles
        nav_items = [
            {"icon": "📊", "label": "Dashboard", "page": "Dashboard", "role": "viewer"},
            {"icon": "📈", "label": "Analytics", "page": "Analytics", "role": "viewer"},
        ]

        # Add role-specific navigation items
        if check_permission("analyst"):
            nav_items.extend([
                {"icon": "🎯", "label": "Risk Predictor", "page": "Predictor", "role": "analyst"},
                {"icon": "🌤️", "label": "Live Tracker", "page": "Real-Time Tracker", "role": "analyst"},
                {"icon": "💬", "label": "Submit Feedback", "page": "Submit Feedback", "role": "analyst"},
                {"icon": "💾", "label": "Predictions", "page": "View Predictions", "role": "analyst"},
            ])

        if check_permission("admin"):
            nav_items.extend([
                {"icon": "👑", "label": "User Management", "page": "User Management", "role": "admin"},
                {"icon": "📋", "label": "Feedback Management", "page": "Admin Feedback", "role": "admin"},
                {"icon": "🚨", "label": "Alerts", "page": "View Notifications", "role": "admin"},
            ])

        # Display navigation buttons
        for item in nav_items:
            if st.button(f"{item['icon']} {item['label']}", key=f"nav_{item['page']}", width='stretch'):
                st.session_state.page = item['page']
                st.rerun()

        st.markdown("---")

        # Quick stats (only for analysts and admins)
        if check_permission("analyst"):
            st.markdown("### 📈 Quick Stats")
            pred_count = predictions_collection.count_documents({})
            alert_count = notifications_collection.count_documents({})

            col1, col2 = st.columns(2)
            with col1:
                st.metric("Predictions", pred_count)
            with col2:
                st.metric("Alerts", alert_count)

            st.markdown("---")

        # Logout
        if st.button("🚪 Logout", width='stretch'):
            # Destroy session from database
            if st.session_state.session_token:
                destroy_session(st.session_state.session_token)

            # Clear all session state
            for key in list(st.session_state.keys()):
                del st.session_state[key]

            # Clear URL parameters
            st.query_params.clear()

            st.success("✅ Logged out successfully!")
            time.sleep(1)
            st.rerun()


# -----------------------------
# Admin Dashboard
# -----------------------------
@require_role("admin")
def admin_dashboard():
    st.markdown("### 👑 Admin Dashboard")
    st.markdown("Manage users and system settings")

    tab1, tab2, tab3 = st.tabs(["👥 User Management", "📊 System Stats", "⚙️ Settings"])

    with tab1:
        st.markdown("#### Pending Approvals")
        pending_users = get_pending_users()

        if pending_users:
            for user in pending_users:
                with st.container():
                    col1, col2, col3, col4 = st.columns([3, 2, 2, 2])

                    with col1:
                        st.write(f"**{user.get('name', 'N/A')}**")
                        st.write(f"{user['email']}")
                        st.write(f"Registered: {user.get('created_at', 'N/A')}")

                    with col2:
                        role = st.selectbox(
                            "Assign Role",
                            ["analyst", "viewer"],
                            key=f"role_{user['email']}"
                        )

                    with col3:
                        if st.button("✅ Approve", key=f"approve_{user['email']}"):
                            if approve_user(user['email'], role):
                                st.success(f"Approved {user['email']} as {role}")
                                st.rerun()

                    with col4:
                        if st.button("❌ Reject", key=f"reject_{user['email']}"):
                            if reject_user(user['email']):
                                st.warning(f"Rejected {user['email']}")
                                st.rerun()

                    st.markdown("---")
        else:
            st.success("✅ No pending approvals")

        st.markdown("#### Active Users")
        all_users = get_all_users()

        if all_users:
            user_data = []
            for user in all_users:
                user_data.append({
                    "Name": user.get("name", "N/A"),
                    "Email": user["email"],
                    "Role": user.get("role", "N/A"),
                    "Status": user.get("status", "N/A"),
                    "Last Login": user.get("last_login", "Never"),
                    "Created": user.get("created_at", "N/A")
                })

            user_df = pd.DataFrame(user_data)
            st.dataframe(user_df, width='stretch')

            # User actions
            st.markdown("#### User Actions")
            col1, col2, col3 = st.columns(3)

            with col1:
                email_to_delete = st.text_input("Email to delete", placeholder="user@example.com")

            with col2:
                new_role = st.selectbox("New Role", ["admin", "analyst", "viewer"])

            with col3:
                col_a, col_b = st.columns(2)
                with col_a:
                    if st.button("🗑️ Delete User", width='stretch'):
                        if email_to_delete and email_to_delete != st.session_state.email:
                            if delete_user(email_to_delete):
                                st.success(f"Deleted {email_to_delete}")
                                st.rerun()
                            else:
                                st.error("User not found")
                        else:
                            st.error("Cannot delete your own account")

                with col_b:
                    if st.button("🔄 Update Role", width='stretch'):
                        if email_to_delete:
                            if approve_user(email_to_delete, new_role):
                                st.success(f"Updated {email_to_delete} to {new_role}")
                                st.rerun()
        else:
            st.info("No users found")

    with tab2:
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            user_count = users_collection.count_documents({})
            st.metric("Total Users", user_count)

        with col2:
            active_users = users_collection.count_documents({"status": "active"})
            st.metric("Active Users", active_users)

        with col3:
            pred_count = predictions_collection.count_documents({})
            st.metric("Predictions", pred_count)

        with col4:
            alert_count = notifications_collection.count_documents({})
            st.metric("Alerts", alert_count)

        st.markdown("---")

        # User role distribution
        role_counts = {}
        for user in all_users:
            role = user.get("role", "unknown")
            role_counts[role] = role_counts.get(role, 0) + 1

        if role_counts:
            fig = px.pie(
                values=list(role_counts.values()),
                names=list(role_counts.keys()),
                title="User Role Distribution",
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            st.plotly_chart(fig, width='stretch')

    with tab3:
        st.markdown("#### System Settings")

        with st.form("system_settings"):
            st.checkbox("Enable Email Notifications", value=True)
            st.checkbox("Enable Data Export", value=True)
            st.checkbox("Require Two-Factor Authentication", value=False)

            cache_size = st.slider("Cache Size (MB)", 10, 1000, 100)
            session_timeout = st.slider("Session Timeout (minutes)", 5, 120, 30)

            if st.form_submit_button("💾 Save Settings"):
                st.success("Settings saved successfully!")


# -----------------------------
# Prediction Form (Analyst only)
# -----------------------------
@require_role("analyst")
def prediction_form_main():
    st.markdown("### 🎯 Climate Risk Predictor")
    st.markdown("Adjust parameters to analyze climate risk levels")

    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)

        cols = st.columns(2)
        with cols[0]:
            temp = st.slider("🌡️ Temperature (°C)", -20.0, 60.0, 25.0, help="Average daily temperature")
            hum = st.slider("💧 Humidity (%)", 0.0, 100.0, 50.0, help="Relative humidity percentage")
            co2 = st.slider("🪨 CO₂ (ppm)", 300.0, 600.0, 410.0, help="Carbon dioxide concentration")

        with cols[1]:
            rain = st.slider("🌧️ Rainfall (mm)", 0.0, 200.0, 30.0, help="Daily rainfall measurement")
            wind = st.slider("💨 Wind Speed (km/h)", 0.0, 100.0, 20.0, help="Average wind speed")

        col_a, col_b, col_c = st.columns([1, 2, 1])
        with col_b:
            if st.button("🧠 Analyze Risk", width='stretch', type="primary"):
                with st.spinner("Analyzing climate patterns..."):
                    input_data = np.array([[temp, hum, co2, rain, wind]])
                    prediction = clf.predict(input_data)[0]
                    iso = IsolationForest(contamination=0.05, random_state=42)
                    anomaly = iso.fit_predict(input_data)[0]

                    store_prediction_to_mongo(datetime.datetime.now(), temp, hum, co2, rain, wind, prediction, anomaly)

                    result_col1, result_col2 = st.columns(2)

                    with result_col1:
                        if prediction == 1:
                            st.error("""
                            ### 🚨 High Risk
                            **Conditions Detected:**
                            - Potential drought conditions
                            - Increased fire risk
                            - Agricultural stress
                            """)
                        else:
                            st.success("""
                            ### ✅ Normal Conditions
                            **Status:**
                            - Adequate rainfall
                            - Stable temperature
                            - Optimal for agriculture
                            """)

                    with result_col2:
                        if anomaly == -1:
                            st.warning("""
                            ### ⚠️ Anomaly Detected
                            **Alert:**
                            - Unusual pattern detected
                            - Requires investigation
                            - Possible measurement error
                            """)
                        else:
                            st.info("""
                            ### 🟢 Normal Pattern
                            **Analysis:**
                            - Consistent readings
                            - Expected variations
                            - No anomalies found
                            """)

        st.markdown('</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("### 📋 Recent Predictions")

        recent = list(predictions_collection.find().sort("datetime", -1).limit(5))
        if recent:
            for pred in recent:
                risk_color = "🟢" if pred["RiskPrediction"] == 0 else "🔴"
                anomaly_color = "🟢" if pred["AnomalyFlag"] == 1 else "⚪"
                st.markdown(f"""
                **{pred['datetime'][11:16]}**
                {risk_color} Risk: {"High" if pred['RiskPrediction'] == 1 else "Low"}
                {anomaly_color} Anomaly: {"Yes" if pred['AnomalyFlag'] == -1 else "No"}
                ---
                """)
        else:
            st.info("No predictions yet")

        if st.button("View All Predictions", width='stretch'):
            st.session_state.page = "View Predictions"
            st.rerun()

        st.markdown('</div>', unsafe_allow_html=True)


# -----------------------------
# Dashboard (All roles)
# -----------------------------
# -----------------------------
# Dashboard (All roles)
# -----------------------------
def dashboard_charts():
    # FIX: Remove this misplaced API code from the beginning
    # response = requests.get("http://localhost:1000/weather", timeout=5)
    # ... (all the misplaced API code should be removed)
    st.markdown("### 🌤️ Average Weather Conditions")
    st.markdown("---")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        avg_temp = df["Temperature_C"].mean()
        st.metric("Avg Temperature", f"{avg_temp:.1f}°C")
        st.markdown('</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        high_risk = df["HighRisk"].sum()
        st.metric("High Risk Days", high_risk)
        st.markdown('</div>', unsafe_allow_html=True)

    with col3:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        avg_rain = df["Rainfall_mm"].mean()
        st.metric("Avg Rainfall", f"{avg_rain:.1f} mm")
        st.markdown('</div>', unsafe_allow_html=True)

    with col4:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        total_records = len(df)
        st.metric("Total Records", f"{total_records:,}")
        st.markdown('</div>', unsafe_allow_html=True)

    # ADD: Weather data in its own section
    st.markdown("### 🌤️ Current Weather Conditions")
    st.markdown("---")

    # Create a container for current weather
    weather_container = st.container()
    with weather_container:
        col1, col2, col3, col4, col5 = st.columns(5)

        # Try to get real weather data
        try:
            response = requests.get("http://localhost:1000/weather", timeout=5)

            if response.status_code == 200:
                data = response.json()

                with col1:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    temp = data.get("Temperature_C", data.get("temperature", 25.0))
                    st.metric("🌡️ Current Temp", f"{temp:.1f}°C")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col2:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    humidity = data.get("Humidity_%", data.get("humidity", 50.0))
                    st.metric("💧 Humidity", f"{humidity}%")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col3:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    co2 = data.get("CO2_ppm", data.get("co2", 410.0))
                    st.metric("🪨 CO₂", f"{co2} ppm")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col4:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    rainfall = data.get("Rainfall_mm", data.get("rainfall", 30.0))
                    st.metric("🌧️ Rainfall", f"{rainfall:.1f} mm")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col5:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    wind = data.get("WindSpeed_kmh", data.get("windspeed", 20.0))
                    st.metric("💨 Wind Speed", f"{wind:.1f} km/h")
                    st.markdown('</div>', unsafe_allow_html=True)

                # Show location
                col_a, col_b = st.columns(2)
                with col_a:
                    location = data.get("Location", data.get("location", "Karachi"))
                    st.info(f"📍 **Location:** {location}")
                with col_b:
                    datetime_str = data.get("datetime", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    st.info(f"🕒 **Last Updated:** {datetime_str}")

                st.success(f"✅ Live weather data from API")

            else:
                # Show placeholder data in cards
                with col1:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    st.metric("🌡️ Current Temp", "25.0°C")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col2:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    st.metric("💧 Humidity", "50%")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col3:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    st.metric("🪨 CO₂", "410 ppm")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col4:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    st.metric("🌧️ Rainfall", "30.0 mm")
                    st.markdown('</div>', unsafe_allow_html=True)

                with col5:
                    st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                    st.metric("💨 Wind Speed", "20.0 km/h")
                    st.markdown('</div>', unsafe_allow_html=True)

                st.warning("⚠️ Using simulated data. API not available.")

        except Exception as e:
            # Show placeholder data in cards
            with col1:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("🌡️ Current Temp", "25.0°C")
                st.markdown('</div>', unsafe_allow_html=True)

            with col2:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("💧 Humidity", "50%")
                st.markdown('</div>', unsafe_allow_html=True)

            with col3:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("🪨 CO₂", "410 ppm")
                st.markdown('</div>', unsafe_allow_html=True)

            with col4:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("🌧️ Rainfall", "30.0 mm")
                st.markdown('</div>', unsafe_allow_html=True)

            with col5:
                st.markdown('<div class="metric-card">', unsafe_allow_html=True)
                st.metric("💨 Wind Speed", "20.0 km/h")
                st.markdown('</div>', unsafe_allow_html=True)

            st.error(f"❌ API Error: {str(e)}")

    st.markdown("---")

    # Charts - only show if user has permission
    if check_permission("analyst"):
        col1, col2 = st.columns(2)

        with col1:
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.markdown("### 📈 Temperature Trend")

            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df["Date"], y=df["Temperature_C"],
                                     mode='lines', name='Temperature',
                                     line=dict(color='#3282b8', width=2)))
            fig.add_trace(go.Scatter(x=df["Date"], y=df["RollingAvgTemp"],
                                     mode='lines', name='30-Day Avg',
                                     line=dict(color='#0f4c75', width=3, dash='dash')))

            fig.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                hovermode='x unified',
                height=400,
                margin=dict(l=0, r=0, t=30, b=0)
            )

            st.plotly_chart(fig, width='stretch')
            st.markdown('</div>', unsafe_allow_html=True)

        with col2:
            st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
            st.markdown("### 📊 Risk Distribution")

            risk_counts = df["HighRisk"].value_counts()
            fig = px.pie(values=risk_counts.values,
                         names=['Low Risk', 'High Risk'],
                         color_discrete_sequence=['#00b894', '#ff7675'])

            fig.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                height=400,
                margin=dict(l=0, r=0, t=30, b=0),
                showlegend=True
            )

            st.plotly_chart(fig, width='stretch')
            st.markdown('</div>', unsafe_allow_html=True)

        # Correlation Heatmap
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("### 🔗 Feature Correlations")

        fig_corr, ax_corr = plt.subplots(figsize=(10, 8))
        sns.heatmap(df[features + ["HighRisk"]].corr(),
                    annot=True,
                    cmap="coolwarm",
                    center=0,
                    square=True,
                    linewidths=1,
                    cbar_kws={"shrink": 0.8},
                    ax=ax_corr)

        st.pyplot(fig_corr)
        st.markdown('</div>', unsafe_allow_html=True)

    elif st.session_state.role == "viewer":
        st.info("### 🔒 Limited Access")
        st.markdown("""
        **Viewer Account Features:**
        - View basic dashboard metrics
        - Access limited analytics
        - Monitor climate trends

        **Upgrade to Analyst for:**
        - Advanced analytics
        - Risk prediction tools
        - Real-time weather tracking
        - Feedback submission

        **Contact an administrator** to request Analyst access.
        """)

        # Show simple chart for viewers
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("### 📊 Basic Temperature Overview")

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=df["Date"][-30:],  # Last 30 days only
            y=df["Temperature_C"][-30:],
            mode='lines',
            name='Temperature',
            line=dict(color='#3282b8', width=2)
        ))

        fig.update_layout(
            title='Recent Temperature (30 days)',
            plot_bgcolor='white',
            paper_bgcolor='white',
            height=300,
            margin=dict(l=0, r=0, t=40, b=0),
            showlegend=False
        )

        st.plotly_chart(fig, width='stretch')
        st.markdown('</div>', unsafe_allow_html=True)


# -----------------------------
# Analytics Page (All roles)
# -----------------------------
def analytics_page():
    st.markdown("### 📈 Climate Analytics")

    if not check_permission("viewer"):
        st.error("🔒 Access Denied. You need at least Viewer role.")
        return

    # Different content based on role
    if st.session_state.role == "viewer":
        st.info("🔒 **Viewer Mode - Basic Analytics**")

        tab1, tab2 = st.tabs(["📊 Basic Trends", "📈 Summary Stats"])

        with tab1:
            col1, col2 = st.columns(2)
            with col1:
                # Simple temperature chart
                fig = px.line(df[-90:], x='Date', y='Temperature_C',
                              title='Temperature Trend (Last 90 days)',
                              color_discrete_sequence=['#3282b8'])
                st.plotly_chart(fig, width='stretch')

            with col2:
                # Simple rainfall chart
                fig = px.bar(df[-90:], x='Date', y='Rainfall_mm',
                             title='Rainfall (Last 90 days)',
                             color_discrete_sequence=['#00b894'])
                st.plotly_chart(fig, width='stretch')

        with tab2:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Avg Temp", f"{df['Temperature_C'].mean():.1f}°C")
            with col2:
                st.metric("Avg Rainfall", f"{df['Rainfall_mm'].mean():.1f} mm")
            with col3:
                st.metric("Max Temp", f"{df['Temperature_C'].max():.1f}°C")
            with col4:
                st.metric("Min Temp", f"{df['Temperature_C'].min():.1f}°C")

    else:  # Analyst or Admin
        st.success("✅ **Advanced Analytics Mode**")

        tab1, tab2, tab3 = st.tabs(["📊 Trends", "🔍 Patterns", "📋 Forecast"])

        with tab1:
            col1, col2 = st.columns(2)
            with col1:
                fig = px.line(df, x='Date', y=['Temperature_C', 'Humidity_%'],
                              title='Temperature & Humidity Trends',
                              color_discrete_sequence=['#3282b8', '#00b894'])
                st.plotly_chart(fig, width='stretch')

            with col2:
                fig = px.box(df, y=['Temperature_C', 'Rainfall_mm', 'WindSpeed_kmh'],
                             title='Distribution Analysis',
                             color_discrete_sequence=['#ff7675', '#00b894', '#fdcb6e'])
                st.plotly_chart(fig, width='stretch')

        with tab2:
            st.markdown("#### Seasonal Patterns")

            if 'Month' not in df.columns:
                df['Month'] = df['Date'].dt.month

            monthly_avg = df.groupby('Month')[['Temperature_C', 'Rainfall_mm']].mean().reset_index()

            fig = go.Figure()
            fig.add_trace(go.Bar(
                x=monthly_avg['Month'],
                y=monthly_avg['Rainfall_mm'],
                name='Rainfall (mm)',
                marker_color='#3282b8',
                opacity=0.7
            ))

            fig.add_trace(go.Scatter(
                x=monthly_avg['Month'],
                y=monthly_avg['Temperature_C'],
                name='Temperature (°C)',
                yaxis='y2',
                line=dict(color='#ff7675', width=3),
                mode='lines+markers'
            ))

            fig.update_layout(
                title='Monthly Average Temperature & Rainfall',
                xaxis=dict(title='Month'),
                yaxis=dict(title='Rainfall (mm)', title_font=dict(color='#3282b8')),
                yaxis2=dict(title='Temperature (°C)', title_font=dict(color='#ff7675'),
                            overlaying='y', side='right'),
                plot_bgcolor='white',
                paper_bgcolor='white',
                height=500
            )

            st.plotly_chart(fig, width='stretch')

        with tab3:
            st.markdown("#### Risk Forecast")

            last_date = df['Date'].iloc[-1]
            future_dates = pd.date_range(start=last_date, periods=30, freq='D')

            fig = go.Figure()
            fig.add_trace(go.Scatter(x=df['Date'][-100:], y=df['Temperature_C'][-100:],
                                     name='Historical', line=dict(color='#3282b8')))
            fig.add_trace(go.Scatter(x=future_dates,
                                     y=[df['Temperature_C'].mean()] * 30,
                                     name='Forecast', line=dict(color='#ff7675', dash='dash')))

            fig.update_layout(
                title='30-Day Temperature Forecast',
                plot_bgcolor='white',
                paper_bgcolor='white',
                height=400
            )

            st.plotly_chart(fig, width='stretch')


# -----------------------------
# Feedback Page (Analyst can submit, Viewers see info)
# -----------------------------
def feedback_page():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown("### 💬 Submit Feedback")
    with col2:
        # Show link to admin feedback page if user is admin
        if check_permission("admin"):
            if st.button("👑 Admin View", key="admin_feedback_view"):
                st.session_state.page = "Admin Feedback"
                st.rerun()

    st.markdown("Share your thoughts, report issues, or request features")
    st.markdown("---")

    col1, col2 = st.columns([1, 1])

    with col1:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### 📝 Submit New Feedback")

        email = st.text_input("Your Email", st.session_state.email, key="feedback_email")
        feedback_type = st.selectbox("Type", ["General", "Bug Report", "Feature Request", "Data Issue", "Improvement"])
        priority = st.select_slider("Priority", options=["Low", "Medium", "High", "Critical"], value="Medium")
        feedback = st.text_area("Your Feedback", height=150,
                                placeholder="Please share your thoughts, suggestions, or report any issues...")

        if st.button("📨 Submit Feedback", width='stretch'):
            if feedback.strip():
                feedback_collection.insert_one({
                    "datetime": datetime.datetime.now(),
                    "email": email,
                    "type": feedback_type,
                    "priority": priority,
                    "feedback": feedback,
                    "status": "new",
                    "assigned_to": None,
                    "response": None
                })
                st.success("✅ Thank you! Your feedback has been recorded.")
                st.rerun()
            else:
                st.error("Please enter feedback text")

        st.markdown('</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="dashboard-card">', unsafe_allow_html=True)
        st.markdown("#### 📋 Your Recent Feedback")

        # Show user's own recent feedback
        user_feedbacks = list(feedback_collection.find(
            {"email": st.session_state.email}
        ).sort("datetime", -1).limit(5))

        if user_feedbacks:
            for fb in user_feedbacks:
                # Status badge color
                status_colors = {
                    "new": "🔵",
                    "reviewed": "🟡",
                    "resolved": "🟢",
                    "closed": "⚫"
                }

                st.markdown(f"""
                **{fb.get('type', 'General')}** {status_colors.get(fb.get('status', 'new'), '🔵')}
                *{fb['datetime'].strftime('%Y-%m-%d %H:%M') if isinstance(fb['datetime'], datetime.datetime) else fb['datetime'][:16]}*

                {fb['feedback'][:80]}...
                ---
                """)

            # Show user's feedback stats
            user_feedback_count = feedback_collection.count_documents({"email": st.session_state.email})
            user_resolved = feedback_collection.count_documents({
                "email": st.session_state.email,
                "status": {"$in": ["resolved", "closed"]}
            })

            col_a, col_b = st.columns(2)
            with col_a:
                st.metric("Your Submissions", user_feedback_count)
            with col_b:
                st.metric("Resolved", user_resolved)

        else:
            st.info("You haven't submitted any feedback yet")
            st.metric("Your Submissions", 0)

        st.markdown('</div>', unsafe_allow_html=True)


# -----------------------------
# Admin Feedback Management Page
# -----------------------------
@require_role("admin")
def admin_feedback_page():
    print('yes3 - admin_feedback_page called')

    st.markdown("### 👑 Feedback Management")
    st.markdown("Review and manage all user feedback")

    tab1, tab2, tab3 = st.tabs(["📋 All Feedback", "📊 Statistics", "⚙️ Settings"])

    with tab1:
        # Filters
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            status_filter = st.selectbox("Status", ["All", "new", "reviewed", "resolved", "closed"])
        with col2:
            type_filter = st.selectbox("Type",
                                       ["All", "General", "Bug Report", "Feature Request", "Data Issue", "Improvement"])
        with col3:
            priority_filter = st.selectbox("Priority", ["All", "Low", "Medium", "High", "Critical"])
        with col4:
            sort_by = st.selectbox("Sort By", ["Newest", "Oldest", "Priority"])

        # Build query
        query = {}
        if status_filter != "All":
            query["status"] = status_filter
        if type_filter != "All":
            query["type"] = type_filter
        if priority_filter != "All":
            query["priority"] = priority_filter

        # Get feedback
        feedbacks = list(feedback_collection.find(query))

        # FIXED: Safe sorting that handles mixed data types
        def safe_sort_key(item):
            dt = item.get("datetime")
            # Handle both datetime objects and strings
            if isinstance(dt, datetime.datetime):
                return dt
            elif isinstance(dt, str):
                try:
                    # Try to parse the string
                    return datetime.datetime.strptime(dt, "%Y-%m-%d %H:%M:%S")
                except:
                    try:
                        # Try alternative format
                        return datetime.datetime.strptime(dt, "%Y-%m-%d")
                    except:
                        # Return a very old date if parsing fails
                        return datetime.datetime(1900, 1, 1)
            else:
                # Return a very old date for invalid types
                return datetime.datetime(1900, 1, 1)

        # Apply sorting based on user selection
        if sort_by == "Newest":
            feedbacks.sort(key=safe_sort_key, reverse=True)
        elif sort_by == "Oldest":
            feedbacks.sort(key=safe_sort_key, reverse=False)
        elif sort_by == "Priority":
            priority_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
            feedbacks.sort(key=lambda x: priority_order.get(x.get("priority", "Medium"), 2))

        if feedbacks:
            # Summary stats
            total = len(feedbacks)
            new_count = len([f for f in feedbacks if f.get("status") == "new"])
            critical_count = len([f for f in feedbacks if f.get("priority") == "Critical"])

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Feedback", total)
            with col2:
                st.metric("New Feedback", new_count, delta_color="inverse" if new_count > 0 else "off")
            with col3:
                st.metric("Critical Issues", critical_count, delta_color="inverse" if critical_count > 0 else "off")

            st.markdown("---")

            # Display feedback with actions
            for fb in feedbacks:
                with st.container():
                    # Status badge
                    status = fb.get("status", "new")
                    status_colors = {
                        "new": ("🔵", "#3282b8"),
                        "reviewed": ("🟡", "#fdcb6e"),
                        "resolved": ("🟢", "#00b894"),
                        "closed": ("⚫", "#2d3436")
                    }

                    # Priority badge
                    priority = fb.get("priority", "Medium")
                    priority_colors = {
                        "Low": "🟢",
                        "Medium": "🟡",
                        "High": "🟠",
                        "Critical": "🔴"
                    }

                    col1, col2, col3, col4 = st.columns([4, 1, 1, 1])

                    with col1:
                        # Display feedback info
                        st.markdown(f"""
                        **{fb.get('type', 'General')}** • From: *{fb['email']}*

                        **{fb['feedback'][:100]}**...
                        """)

                        # Show dates - handle both datetime objects and strings
                        dt = fb.get("datetime")
                        if isinstance(dt, datetime.datetime):
                            date_str = dt.strftime("%Y-%m-%d %H:%M")
                        elif isinstance(dt, str):
                            date_str = dt[:16]  # Take first 16 characters
                        else:
                            date_str = "Unknown date"

                        st.caption(f"Submitted: {date_str}")

                    with col2:
                        # Status display and update
                        current_status = fb.get("status", "new")
                        status_options = ["new", "reviewed", "resolved", "closed"]
                        status_index = status_options.index(current_status) if current_status in status_options else 0
                        new_status = st.selectbox(
                            "Status",
                            status_options,
                            index=status_index,
                            key=f"status_{str(fb.get('_id'))}"
                        )

                    with col3:
                        # Assign to
                        admins = list(users_collection.find({"role": "admin"}, {"email": 1, "name": 1}))
                        admin_emails = [admin["email"] for admin in admins]

                        current_assigned = fb.get("assigned_to", "Unassigned")
                        assign_options = ["Unassigned"] + admin_emails

                        # Find current index
                        if current_assigned == "Unassigned" or current_assigned is None:
                            assign_index = 0
                        elif current_assigned in admin_emails:
                            assign_index = admin_emails.index(current_assigned) + 1
                        else:
                            assign_index = 0

                        assigned_to = st.selectbox(
                            "Assign To",
                            assign_options,
                            index=assign_index,
                            key=f"assign_{str(fb.get('_id'))}"
                        )

                    with col4:
                        # Action buttons
                        col_a, col_b = st.columns(2)
                        with col_a:
                            if st.button("💾 Save", key=f"save_{str(fb.get('_id'))}", use_container_width=True):
                                feedback_collection.update_one(
                                    {"_id": fb.get("_id")},
                                    {"$set": {
                                        "status": new_status,
                                        "assigned_to": assigned_to if assigned_to != "Unassigned" else None,
                                        "last_updated": datetime.datetime.now()
                                    }}
                                )
                                st.success("✅ Updated!")
                                time.sleep(1)
                                st.rerun()

                        with col_b:
                            if st.button("🗑️", key=f"delete_{str(fb.get('_id'))}", use_container_width=True):
                                feedback_collection.delete_one({"_id": fb.get("_id")})
                                st.success("✅ Deleted!")
                                time.sleep(1)
                                st.rerun()

                    # Expandable detailed view
                    with st.expander("View Details & Add Response"):
                        st.markdown(f"**Full Feedback:**")
                        st.write(fb.get("feedback", ""))

                        # Add response
                        response = st.text_area("Admin Response",
                                                value=fb.get("response", ""),
                                                height=100,
                                                key=f"response_{str(fb.get('_id'))}")

                        if st.button("💬 Add Response", key=f"add_response_{str(fb.get('_id'))}"):
                            feedback_collection.update_one(
                                {"_id": fb.get("_id")},
                                {"$set": {
                                    "response": response,
                                    "responded_at": datetime.datetime.now(),
                                    "responded_by": st.session_state.email
                                }}
                            )
                            st.success("✅ Response added!")
                            time.sleep(1)
                            st.rerun()

                        # Show existing response
                        if fb.get("response"):
                            st.markdown(f"**Previous Response:**")
                            st.info(fb.get("response"))

                    st.markdown("---")

            # Export option
            if st.button("📥 Export All Feedback as CSV", use_container_width=True):
                # Convert to DataFrame
                export_data = []
                for fb in feedbacks:
                    # Format datetime for export
                    dt = fb.get("datetime")
                    if isinstance(dt, datetime.datetime):
                        submitted_str = dt.strftime("%Y-%m-%d %H:%M:%S")
                    elif isinstance(dt, str):
                        submitted_str = dt
                    else:
                        submitted_str = str(dt)

                    # Format responded_at if exists
                    responded = fb.get("responded_at")
                    if isinstance(responded, datetime.datetime):
                        responded_str = responded.strftime("%Y-%m-%d %H:%M:%S")
                    elif isinstance(responded, str):
                        responded_str = responded
                    else:
                        responded_str = str(responded) if responded else ""

                    export_data.append({
                        "ID": str(fb.get("_id")),
                        "Email": fb.get("email", ""),
                        "Type": fb.get("type", ""),
                        "Priority": fb.get("priority", ""),
                        "Status": fb.get("status", ""),
                        "Feedback": fb.get("feedback", ""),
                        "Response": fb.get("response", ""),
                        "Assigned To": fb.get("assigned_to", ""),
                        "Submitted": submitted_str,
                        "Responded At": responded_str
                    })

                df_export = pd.DataFrame(export_data)
                csv = df_export.to_csv(index=False).encode('utf-8')

                st.download_button(
                    label="⬇️ Download CSV",
                    data=csv,
                    file_name=f"feedback_export_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )

        else:
            st.success("✅ No feedback matching filters")

    with tab2:
        st.markdown("#### 📊 Feedback Statistics")

        # Get overall stats
        total_feedback = feedback_collection.count_documents({})

        # Aggregate data
        feedback_by_status = {"new": 0, "reviewed": 0, "resolved": 0, "closed": 0}
        feedback_by_type = {}
        feedback_by_priority = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}

        # Get all feedback for manual counting
        all_feedback = list(feedback_collection.find({}))

        for fb in all_feedback:
            # Count by status
            status = fb.get("status", "new")
            if status in feedback_by_status:
                feedback_by_status[status] += 1

            # Count by type
            fb_type = fb.get("type", "General")
            feedback_by_type[fb_type] = feedback_by_type.get(fb_type, 0) + 1

            # Count by priority
            priority = fb.get("priority", "Medium")
            if priority in feedback_by_priority:
                feedback_by_priority[priority] += 1

        # Display stats
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Feedback", total_feedback)
        with col2:
            st.metric("New Feedback", feedback_by_status.get("new", 0))
        with col3:
            resolved = feedback_by_status.get("resolved", 0) + feedback_by_status.get("closed", 0)
            st.metric("Resolved", resolved)
        with col4:
            st.metric("Critical Issues", feedback_by_priority.get("Critical", 0))

        st.markdown("---")

        # Charts
        col1, col2 = st.columns(2)

        with col1:
            # Status distribution pie chart
            status_data = {k: v for k, v in feedback_by_status.items() if v > 0}
            if status_data:
                fig = px.pie(
                    values=list(status_data.values()),
                    names=list(status_data.keys()),
                    title="Feedback by Status",
                    color_discrete_sequence=px.colors.qualitative.Set3
                )
                st.plotly_chart(fig, use_container_width=True)

        with col2:
            # Type distribution bar chart
            if feedback_by_type:
                fig = px.bar(
                    x=list(feedback_by_type.keys()),
                    y=list(feedback_by_type.values()),
                    title="Feedback by Type",
                    color=list(feedback_by_type.values()),
                    color_continuous_scale="viridis"
                )
                st.plotly_chart(fig, use_container_width=True)

    with tab3:
        st.markdown("#### ⚙️ Feedback Settings")

        with st.form("feedback_settings"):
            # Notification settings
            st.markdown("##### 🔔 Notification Settings")
            notify_new = st.checkbox("Notify on new feedback", value=True)
            notify_critical = st.checkbox("Notify on critical feedback", value=True)
            notify_email = st.text_input("Notification Email", "admin@earthscape.ai")

            # Auto-assignment
            st.markdown("##### 🤖 Auto-Assignment")
            auto_assign = st.checkbox("Enable auto-assignment", value=False)
            assignment_rules = st.multiselect(
                "Assignment Rules",
                ["Assign by type", "Round-robin", "Load balancing"],
                default=["Assign by type"]
            )

            # Feedback workflow
            st.markdown("##### 🔄 Workflow Settings")
            auto_close_days = st.slider("Auto-close resolved feedback after (days)", 1, 30, 7)
            require_response = st.checkbox("Require response for critical feedback", value=True)

            # Save button
            if st.form_submit_button("💾 Save Settings"):
                st.success("✅ Feedback settings saved!")


# -----------------------------
# Predictions Page (Analyst only) - CHANGED FROM ADMIN TO ANALYST
# -----------------------------
@require_role("analyst")
def view_predictions_page():
    st.markdown("### 📊 Prediction History")
    st.markdown("View and analyze all climate risk predictions")

    col1, col2, col3 = st.columns(3)
    with col1:
        date_filter = st.date_input("Filter by Date")
    with col2:
        risk_filter = st.selectbox("Risk Level", ["All", "High", "Low"])
    with col3:
        anomaly_filter = st.selectbox("Anomaly", ["All", "Yes", "No"])

    predictions = list(predictions_collection.find())

    if predictions:
        pred_df = pd.DataFrame(predictions)
        if "_id" in pred_df.columns:
            pred_df.drop(columns=["_id"], inplace=True)

        if date_filter:
            pred_df = pred_df[pred_df['datetime'].str.contains(str(date_filter))]

        if risk_filter != "All":
            risk_val = 1 if risk_filter == "High" else 0
            pred_df = pred_df[pred_df['RiskPrediction'] == risk_val]

        if anomaly_filter != "All":
            anomaly_val = -1 if anomaly_filter == "Yes" else 1
            pred_df = pred_df[pred_df['AnomalyFlag'] == anomaly_val]

        tab1, tab2 = st.tabs(["📋 Table View", "📈 Analytics"])

        with tab1:
            st.dataframe(pred_df.style.background_gradient(subset=['Temperature_C', 'Rainfall_mm'],
                                                           cmap='coolwarm'),
                         width='stretch')

            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Predictions", len(pred_df))
            with col2:
                high_risk = (pred_df['RiskPrediction'] == 1).sum()
                st.metric("High Risk", high_risk)
            with col3:
                anomalies = (pred_df['AnomalyFlag'] == -1).sum()
                st.metric("Anomalies", anomalies)
            with col4:
                avg_temp = pred_df['Temperature_C'].mean()
                st.metric("Avg Temp", f"{avg_temp:.1f}°C")

        with tab2:
            col1, col2 = st.columns(2)
            with col1:
                fig = px.histogram(pred_df, x='RiskPrediction',
                                   title='Risk Distribution',
                                   color_discrete_sequence=['#ff7675', '#00b894'])
                st.plotly_chart(fig, width='stretch')

            with col2:
                fig = px.scatter(pred_df, x='Temperature_C', y='Rainfall_mm',
                                 color='RiskPrediction',
                                 title='Temperature vs Rainfall',
                                 color_discrete_sequence=['#00b894', '#ff7675'])
                st.plotly_chart(fig, width='stretch')

        csv = pred_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="⬇️ Download as CSV",
            data=csv,
            file_name=f'predictions_{datetime.datetime.now().strftime("%Y%m%d")}.csv',
            mime='text/csv',
            width='stretch'
        )
    else:
        st.info("No predictions stored yet.")


# -----------------------------
# Notifications Page (Admin only)
# -----------------------------
@require_role("admin")
def view_notifications_page():
    st.markdown("### 🚨 Alert History")
    st.markdown("Real-time weather alerts and notifications")

    notifications = list(notifications_collection.find().sort("datetime", -1))

    if notifications:
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Alerts", len(notifications))
        with col2:
            recent_alerts = len([n for n in notifications if
                                 datetime.datetime.now() - datetime.datetime.strptime(n['datetime'],
                                                                                      "%Y-%m-%d %H:%M:%S") < datetime.timedelta(
                                     hours=24)])
            st.metric("Last 24h", recent_alerts)
        with col3:
            unique_types = len(set([n['AlertMessage'].split(':')[0] for n in notifications]))
            st.metric("Alert Types", unique_types)

        st.markdown("---")

        for notif in notifications:
            with st.container():
                col1, col2, col3 = st.columns([3, 1, 1])
                with col1:
                    st.markdown(f"**{notif['AlertMessage']}**")
                    st.markdown(f"📍 {notif['Location']} • 🕒 {notif['datetime']}")
                with col2:
                    st.metric("Temp", f"{notif['Temperature_C']}°C")
                with col3:
                    st.metric("Rain", f"{notif['Rainfall_mm']}mm")

                st.markdown("---")
    else:
        st.info("No alerts recorded yet.")


def main():
    # Check if user is logged in via session
    if not st.session_state.logged_in:
        auth_page()
    else:
        # Verify session is still valid
        valid, email, role, name = validate_session(st.session_state.session_token)

        if not valid:
            # Session expired or invalid
            st.error("Session expired. Please login again.")
            # Clear session state
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.query_params.clear()
            time.sleep(2)
            st.rerun()
        else:
            # Update session state with latest data
            st.session_state.email = email
            st.session_state.role = role
            st.session_state.name = name
            st.session_state.last_activity = datetime.datetime.now()

            # Display sidebar and page content
            modern_sidebar()

            # Debug: Show current page
            if check_permission("admin"):
                with st.sidebar:
                    if st.checkbox("🔧 Show Debug Info", value=True, key="debug_info"):
                        st.write(f"Current Page: {st.session_state.page}")
                        st.write(f"Session Valid: {valid}")
                        st.write(f"User Role: {st.session_state.role}")

            # Display current page
            try:
                if st.session_state.page == "Dashboard":
                    dashboard_charts()
                elif st.session_state.page == "Predictor":
                    if check_permission("analyst"):
                        prediction_form_main()
                    else:
                        st.error("🔒 Analyst access required.")
                elif st.session_state.page == "Analytics":
                    analytics_page()
                elif st.session_state.page == "Real-Time Tracker":
                    if check_permission("analyst"):
                        realtime_weather_tracker()
                    else:
                        st.error("🔒 Analyst access required.")
                elif st.session_state.page == "User Management":
                    if check_permission("admin"):
                        admin_dashboard()
                    else:
                        st.error("🔒 Admin access required.")
                elif st.session_state.page == "Submit Feedback":
                    if check_permission("analyst"):
                        feedback_page()
                    else:
                        st.error("🔒 Analyst access required.")
                elif st.session_state.page == "Admin Feedback":
                    print('yes1 - Page routing to Admin Feedback')
                    if check_permission("admin"):
                        print('yes2 - User has admin permission')
                        # Try to render the admin feedback page
                        try:
                            print('yes3 - Calling admin_feedback_page()')
                            admin_feedback_page()
                            print('yes4 - admin_feedback_page() completed successfully')
                        except Exception as e:
                            st.error(f"Error in admin_feedback_page: {str(e)}")
                            import traceback
                            st.code(traceback.format_exc())
                    else:
                        st.error("🔒 Admin access required.")
                elif st.session_state.page == "View Predictions":
                    if check_permission("analyst"):
                        view_predictions_page()
                    else:
                        st.error("🔒 Analyst access required.")
                elif st.session_state.page == "View Notifications":
                    if check_permission("admin"):
                        view_notifications_page()
                    else:
                        st.error("🔒 Admin access required.")
                else:
                    # If page not recognized, default to Dashboard
                    st.warning(f"Page '{st.session_state.page}' not found. Redirecting to Dashboard.")
                    st.session_state.page = "Dashboard"
                    st.rerun()

            except Exception as e:
                st.error(f"Error loading page: {str(e)}")
                import traceback
                st.code(traceback.format_exc())
                st.info("Redirecting to Dashboard...")
                st.session_state.page = "Dashboard"
                st.rerun()


# -----------------------------
# Run the app
# -----------------------------
if __name__ == "__main__":
    main()
