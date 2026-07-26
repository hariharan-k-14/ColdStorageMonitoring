import os
import sys
import time
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import threading
import uuid
from datetime import datetime

# Add parent directory to path to enable imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline.database import DEFAULT_DB_PATH, upsert_readings
from simulator.simulator import ColdStorageSimulator

# Page Configuration
st.set_page_config(
    page_title="Cold Storage Monitoring System",
    page_icon="❄️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling (Glassmorphism & Professional Blue Palette)
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    
    /* Global Background Adjustments */
    .stApp {
        background-color: #f8fafc;
    }
    
    /* Header Gradient styling */
    .header-container {
        background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
        padding: 30px;
        border-radius: 16px;
        color: white;
        margin-bottom: 25px;
        box-shadow: 0 10px 25px rgba(59, 130, 246, 0.15);
    }
    .header-title {
        font-size: 2.5rem;
        font-weight: 700;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .header-subtitle {
        font-size: 1.1rem;
        opacity: 0.85;
        margin-top: 5px;
        font-weight: 300;
    }
    
    /* Custom metric cards */
    .metric-card {
        background-color: white;
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.02), 0 10px 15px -3px rgba(0, 0, 0, 0.03);
        border: 1px solid #e2e8f0;
        border-left: 6px solid #3b82f6;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
        margin-bottom: 15px;
    }
    .metric-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.05), 0 10px 10px -5px rgba(0, 0, 0, 0.02);
    }
    .metric-card.safe {
        border-left-color: #10b981; /* Green */
    }
    .metric-card.warning {
        border-left-color: #f59e0b; /* Orange */
    }
    .metric-card.alarm {
        border-left-color: #ef4444; /* Red */
    }
    .metric-card.invalid {
        border-left-color: #64748b; /* Slate */
    }
    .metric-title {
        font-size: 0.85rem;
        color: #64748b;
        text-transform: uppercase;
        font-weight: 600;
        letter-spacing: 0.5px;
        margin-bottom: 8px;
    }
    .metric-val {
        font-size: 1.8rem;
        font-weight: 700;
        color: #0f172a;
    }
    .metric-status {
        margin-top: 6px;
        font-size: 0.85rem;
        font-weight: 500;
        display: flex;
        align-items: center;
        gap: 4px;
    }
    
    /* Badges */
    .badge-safe {
        background-color: #d1fae5;
        color: #065f46;
        padding: 4px 8px;
        border-radius: 9999px;
    }
    .badge-alarm {
        background-color: #fee2e2;
        color: #991b1b;
        padding: 4px 8px;
        border-radius: 9999px;
    }
    .badge-warning {
        background-color: #fef3c7;
        color: #92400e;
        padding: 4px 8px;
        border-radius: 9999px;
    }
    
    /* Section containers */
    .section-container {
        background-color: white;
        border-radius: 16px;
        padding: 24px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.02);
        margin-bottom: 25px;
    }
    .section-title {
        font-size: 1.25rem;
        font-weight: 600;
        color: #0f172a;
        margin-bottom: 15px;
        border-bottom: 1px solid #f1f5f9;
        padding-bottom: 8px;
    }
</style>
""", unsafe_allow_html=True)

# Helper function to read SQLite data
def load_data(db_path: str = DEFAULT_DB_PATH) -> pd.DataFrame:
    if not os.path.exists(db_path):
        return pd.DataFrame(columns=["reading_id", "chamber_id", "temperature_c", "door_state", "alarm_flag", "recorded_at"])
    
    conn = sqlite3.connect(db_path)
    # Read sorting by recorded_at ascending for charts
    df = pd.read_sql_query("SELECT * FROM temperature_logs ORDER BY recorded_at ASC", conn)
    conn.close()
    return df

# Initialize Background Simulator Thread if not running
if 'simulator' not in st.session_state:
    sim = ColdStorageSimulator(db_path=DEFAULT_DB_PATH)
    st.session_state.simulator = sim
    
    # Run loop using an instance variable of the simulator to avoid st.session_state thread context issues
    sim.is_running = True
    def bg_thread(sim_obj):
        while sim_obj.is_running:
            try:
                sim_obj.process_and_save_reading()
            except Exception as e:
                pass
            time.sleep(2)
            
    t = threading.Thread(target=bg_thread, args=(sim,), daemon=True)
    t.start()
    st.session_state.simulator_thread = t
    st.session_state.simulator_active = True

# Sidebar Layout
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/snowflake.png", width=64)
    st.title("Chamber Settings")
    
    # 1. Chamber Selection
    chamber = st.selectbox("Current Chamber", ["CH-01", "CH-02 (Offline)", "CH-03 (Offline)"], index=0)
    
    # 2. Dashboard refresh control
    st.subheader("Dashboard Refresh")
    st.caption("Live telemetry updates are written by the background simulator.")
    
    if st.button("🔄 Refresh Data Now"):
        st.rerun()

    st.markdown("---")
    st.subheader("Live Simulator Control")
    
    # Controls status
    sim_status = "🟢 ACTIVE" if st.session_state.get('simulator_active', False) else "🔴 STOPPED"
    st.write(f"Background Simulator: **{sim_status}**")
    
    current_mode = st.session_state.simulator.mode
    selected_mode = st.selectbox(
        "Change Simulator Mode",
        ["NORMAL", "DOOR_OPEN", "POWER_FAILURE", "RAPID_WARMING", "SENSOR_FAILURE"],
        index=["NORMAL", "DOOR_OPEN", "POWER_FAILURE", "RAPID_WARMING", "SENSOR_FAILURE"].index(current_mode)
    )
    
    if selected_mode != current_mode:
        st.session_state.simulator.set_mode(selected_mode)
        st.rerun()
        
    if st.session_state.get('simulator_active', False):
        if st.button("Stop Background Simulator"):
            st.session_state.simulator.is_running = False
            st.session_state.simulator_active = False
            st.rerun()
    else:
        if st.button("Start Background Simulator"):
            sim = st.session_state.simulator
            sim.is_running = True
            def bg_thread_restart(sim_obj):
                while sim_obj.is_running:
                    try:
                        sim_obj.process_and_save_reading()
                    except Exception:
                        pass
                    time.sleep(2)
            t = threading.Thread(target=bg_thread_restart, args=(sim,), daemon=True)
            t.start()
            st.session_state.simulator_active = True
            st.rerun()

# Fetch latest database records
df = load_data(DEFAULT_DB_PATH)

# Main Page Header
st.markdown(f"""
<div class="header-container">
    <h1 class="header-title">❄️ Cold Storage Monitoring System</h1>
    <div class="header-subtitle">SIH 2026 Academic Evaluation Dashboard | Real-Time Telemetry & Anomalies Simulation</div>
</div>
""", unsafe_allow_html=True)

# Check if there is data
if df.empty:
    st.warning("No sensor telemetry logs found in the database. Please make sure the ingestion pipeline or simulator has run.")
else:
    # Get latest reading
    latest = df.iloc[-1]
    
    latest_temp = latest["temperature_c"]
    latest_door = latest["door_state"]
    latest_alarm = latest["alarm_flag"]
    latest_time = latest["recorded_at"]
    
    # Classify State for UI
    is_temp_null = pd.isna(latest_temp)
    is_temp_invalid = not is_temp_null and (latest_temp < -20.0 or latest_temp > 20.0)
    
    # Color cards dynamically
    if is_temp_null or is_temp_invalid:
        temp_class = "invalid"
        alarm_class = "invalid"
        alarm_text = "⚠️ Invalid Reading"
        temp_display = "N/A"
    else:
        # Temperature is valid
        # Safe range: 0°C to 5°C
        is_safe = 0.0 <= latest_temp <= 5.0
        
        if latest_door == "OPEN":
            temp_class = "warning"
            alarm_class = "alarm"
            alarm_text = "🚨 ALARM ACTIVE"
        elif not is_safe:
            temp_class = "alarm"
            alarm_class = "alarm"
            alarm_text = "🚨 ALARM ACTIVE"
        else:
            temp_class = "safe"
            alarm_class = "safe"
            alarm_text = "🟢 SAFE"
            
        temp_display = f"{latest_temp:.1f} °C"
        
    door_class = "safe" if latest_door == "CLOSED" else "warning"

    # Row 1: KPI Cards
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="metric-card {temp_class}">
            <div class="metric-title">Current Temperature</div>
            <div class="metric-val">{temp_display}</div>
            <div class="metric-status">
                {"🔴 Hot" if not is_temp_null and latest_temp > 5.0 else "🟢 Safe" if not is_temp_null and 0.0 <= latest_temp <= 5.0 else "🔵 Cold" if not is_temp_null else "⚠️ Sensor Failure"}
            </div>
        </div>
        """, unsafe_allow_html=True)
        
    with col2:
        st.markdown(f"""
        <div class="metric-card {door_class}">
            <div class="metric-title">Door Status</div>
            <div class="metric-val">{latest_door}</div>
            <div class="metric-status">
                { "⚠️ Left Open" if latest_door == "OPEN" else "🟢 Secured" }
            </div>
        </div>
        """, unsafe_allow_html=True)
        
    with col3:
        st.markdown(f"""
        <div class="metric-card {alarm_class}">
            <div class="metric-title">Chamber Alarm</div>
            <div class="metric-val">{alarm_text}</div>
            <div class="metric-status">
                { "⚠️ Review Required" if latest_alarm == 1 else "🟢 Normal Operations" }
            </div>
        </div>
        """, unsafe_allow_html=True)
        
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-title">Last Telemetry Ingest</div>
            <div class="metric-val" style="font-size: 1.3rem; padding-top: 8px; padding-bottom: 8px;">{latest_time.split(" ")[1]}</div>
            <div class="metric-status">
                📅 {latest_time.split(" ")[0]}
            </div>
        </div>
        """, unsafe_allow_html=True)

    # Row 2: Charts and Stats
    chart_col, stats_col = st.columns([3, 1])
    
    with chart_col:
        st.markdown('<div class="section-container">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📈 Chamber Temperature History</div>', unsafe_allow_html=True)
        
        # Plot temperature trend (last 30 readings for clarity)
        plot_df = df.tail(30).copy()
        
        fig = go.Figure()
        
        # Add temperature trace (ignoring NaNs for lines, plotting them as markers)
        fig.add_trace(go.Scatter(
            x=plot_df["recorded_at"],
            y=plot_df["temperature_c"],
            mode="lines+markers",
            name="Temperature (°C)",
            line=dict(color="#2563eb", width=3),
            marker=dict(size=6, color="#1e3a8a"),
            connectgaps=False
        ))
        
        # Safe range boundaries
        fig.add_hrect(y0=0.0, y1=5.0, fillcolor="rgba(16, 185, 129, 0.1)", line_width=0, name="Safe Range (0-5°C)")
        fig.add_hline(y=5.0, line_dash="dash", line_color="#ef4444", annotation_text="Max Safe (5°C)", annotation_position="top left")
        fig.add_hline(y=0.0, line_dash="dash", line_color="#3b82f6", annotation_text="Min Safe (0°C)", annotation_position="bottom left")
        
        fig.update_layout(
            xaxis_title="Timestamp",
            yaxis_title="Temperature (°C)",
            margin=dict(l=40, r=40, t=10, b=40),
            height=320,
            hovermode="x unified",
            plot_bgcolor="white",
            paper_bgcolor="white",
            yaxis=dict(gridcolor="#f1f5f9"),
            xaxis=dict(gridcolor="#f1f5f9", tickangle=-20)
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Alarm Timeline Chart
        st.markdown('<div class="section-title">📊 Alarm Timeline Activity</div>', unsafe_allow_html=True)
        alarm_df = df.tail(30).copy()
        alarm_fig = px.bar(
            alarm_df,
            x="recorded_at",
            y="alarm_flag",
            labels={"alarm_flag": "Alarm Status", "recorded_at": "Timestamp"},
            color="alarm_flag",
            color_continuous_scale=[[0, "#10b981"], [1, "#ef4444"]],
            height=150
        )
        alarm_fig.update_layout(
            margin=dict(l=40, r=40, t=10, b=20),
            coloraxis_showscale=False,
            plot_bgcolor="white",
            paper_bgcolor="white",
            yaxis=dict(tickvals=[0, 1], ticktext=["Safe", "Alarm"], gridcolor="#f1f5f9"),
            xaxis=dict(gridcolor="#f1f5f9", tickangle=-20)
        )
        st.plotly_chart(alarm_fig, use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

    with stats_col:
        st.markdown('<div class="section-container" style="height: 100%;">', unsafe_allow_html=True)
        st.markdown('<div class="section-title">📋 Summary Statistics</div>', unsafe_allow_html=True)
        
        # Perform stats on complete database
        valid_temps = df["temperature_c"].dropna()
        
        if not valid_temps.empty:
            avg_temp = valid_temps.mean()
            max_temp = valid_temps.max()
            min_temp = valid_temps.min()
        else:
            avg_temp = max_temp = min_temp = 0
            
        total_readings = len(df)
        total_alarms = int(df["alarm_flag"].sum())
        
        st.metric("Average Temperature", f"{avg_temp:.2f} °C")
        st.metric("Maximum Temperature", f"{max_temp:.2f} °C")
        st.metric("Minimum Temperature", f"{min_temp:.2f} °C")
        st.metric("Total Readings Ingested", f"{total_readings}")
        st.metric("Alarm Conditions Captured", f"{total_alarms}", delta_color="inverse")
        st.markdown('</div>', unsafe_allow_html=True)

    # Row 3: Interactive Testing Panel
    st.markdown('<div class="section-container">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">🛠️ Interactive Telemetry Injector & Test Suite</div>', unsafe_allow_html=True)
    st.write("Click a simulation button below to write custom test logs directly into the SQLite database. This lets you inspect database response and dashboard alerts instantly.")
    
    test_cols = st.columns(7)
    
    # Helper to inject reading
    def inject_test_case(case_name: str):
        # Set simulator mode so future background logs follow it
        sim_modes = {
            "NORMAL": "NORMAL",
            "DOOR_OPEN": "DOOR_OPEN",
            "HIGH_TEMP": "RAPID_WARMING",
            "MISSING": "SENSOR_FAILURE",
            "DUPLICATE": "NORMAL",
            "INVALID": "SENSOR_FAILURE",
            "POWER_FAIL": "POWER_FAILURE"
        }
        
        if case_name in sim_modes:
            st.session_state.simulator.set_mode(sim_modes[case_name])
            
        # Ingest immediate custom record
        t_now = datetime.now()
        timestamp = t_now.strftime("%Y-%m-%d %H:%M:%S")
        reading_id = f"test_{int(time.time())}_{uuid.uuid4().hex[:4]}"
        
        if case_name == "NORMAL":
            temp = 2.4
            door = "CLOSED"
            alarm = 0
        elif case_name == "DOOR_OPEN":
            temp = 5.2
            door = "OPEN"
            alarm = 1
        elif case_name == "HIGH_TEMP":
            temp = 14.5
            door = "CLOSED"
            alarm = 1
        elif case_name == "MISSING":
            temp = None
            door = "CLOSED"
            alarm = 1
        elif case_name == "DUPLICATE":
            # Grab a random existing row and insert it again with same primary key
            if not df.empty:
                # Insert duplicate ID with current timestamp
                dup_row = df.iloc[-1].copy()
                dup_row["recorded_at"] = timestamp
                upsert_readings(pd.DataFrame([dup_row]), DEFAULT_DB_PATH)
                st.success(f"Injected exact duplicate of Reading ID: {dup_row['reading_id']}")
                time.sleep(1)
                st.rerun()
                return
            else:
                temp = 2.4
                door = "CLOSED"
                alarm = 0
        elif case_name == "INVALID":
            temp = 120.0
            door = "CLOSED"
            alarm = 1
        elif case_name == "POWER_FAIL":
            temp = 18.2
            door = "CLOSED"
            alarm = 1
            
        test_record = {
            "reading_id": reading_id,
            "chamber_id": "CH-01",
            "temperature_c": temp,
            "door_state": door,
            "alarm_flag": alarm,
            "recorded_at": timestamp
        }
        upsert_readings(pd.DataFrame([test_record]), DEFAULT_DB_PATH)
        st.success(f"Successfully injected: {case_name}")
        time.sleep(1)
        st.rerun()

    with test_cols[0]:
        if st.button("🟢 Normal", help="Inject stable normal reading", use_container_width=True):
            inject_test_case("NORMAL")
            
    with test_cols[1]:
        if st.button("🚪 Door Open", help="Inject door opened alarm reading", use_container_width=True):
            inject_test_case("DOOR_OPEN")
            
    with test_cols[2]:
        if st.button("🔴 High Temp", help="Inject high temperature alarm reading", use_container_width=True):
            inject_test_case("HIGH_TEMP")
            
    with test_cols[3]:
        if st.button("❓ Missing", help="Inject missing temperature record", use_container_width=True):
            inject_test_case("MISSING")
            
    with test_cols[4]:
        if st.button("👥 Duplicate", help="Inject duplicate row ID", use_container_width=True):
            inject_test_case("DUPLICATE")
            
    with test_cols[5]:
        if st.button("❌ Invalid", help="Inject invalid out-of-range temperature", use_container_width=True):
            inject_test_case("INVALID")
            
    with test_cols[6]:
        if st.button("⚡ Power Fail", help="Inject rapid temperature rise reading", use_container_width=True):
            inject_test_case("POWER_FAIL")
            
    st.markdown('</div>', unsafe_allow_html=True)

    # Row 4: Data logs table
    st.markdown('<div class="section-container">', unsafe_allow_html=True)
    st.markdown('<div class="section-title">📂 Historical Telemetry Logs (Latest 10 Readings)</div>', unsafe_allow_html=True)
    
    # Sort descending for table
    table_df = df.iloc[::-1].head(10).copy()
    
    # Formatted output
    table_df["temperature_c"] = table_df["temperature_c"].apply(lambda x: "Missing" if pd.isna(x) else f"{x:.2f} °C")
    table_df["alarm_flag"] = table_df["alarm_flag"].apply(lambda x: "🔴 ALARM" if x == 1 else "🟢 SAFE")
    
    st.dataframe(
        table_df, 
        column_config={
            "reading_id": "Reading ID",
            "chamber_id": "Chamber ID",
            "temperature_c": "Temperature",
            "door_state": "Door State",
            "alarm_flag": "Alarm Status",
            "recorded_at": "Timestamp"
        },
        use_container_width=True,
        hide_index=True
    )
    st.markdown('</div>', unsafe_allow_html=True)
