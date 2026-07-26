# Cold Storage Monitoring System (SIH 2026)

An academic simulation project for the **SIH 2026 Internal Practical Assessment**. This repository houses a complete, production-quality prototype of an IoT-enabled cold storage chamber monitoring system. 

It continuously monitors chamber temperature and door states, filters sensor noise using moving averages, detects anomalies (unsecured door, power failure, sensor malfunctions), triggers alarms, stores cleaned readings using SQLite UPSERT, and provides an interactive Streamlit dashboard.

---

## 📋 Problem Statement & Objectives

Cold chain logistics is critical for preserving temperature-sensitive items such as pharmaceuticals, vaccines, and fresh produce. A small temperature deviation can compromise efficacy or cause spoilage. 

This project demonstrates:
1. **Continuous Telemetry Acquisition**: Real-time chamber readings (temperature, door status, alarm flags).
2. **Robust Cleaning Pipeline**: Processing records in chunks, handling duplicate rows, resolving missing values, and filtering out invalid sensor readings (noise).
3. **Storage Security**: Persisting historical readings using an SQL database with transaction protection (UPSERT) to prevent duplicating records upon pipeline reruns.
4. **Visual Analytics Dashboard**: A glassmorphic real-time dashboard for site engineers with automated warnings, metrics, charts, and simulation injectors.

---

## 🏗️ System Architecture

```mermaid
graph TD
    subgraph "Edge / Simulation Node"
        Wokwi[Wokwi ESP32 Simulation] -->|Serial JSON| IngestPy[Ingestion Pipeline]
        SimPy[Python Simulator] -->|Moving Average| SQLiteDB[(sqlite3 Database)]
    end

    subgraph "Data Pipeline Layer"
        CSV[Raw CSV Dataset] -->|Read Chunksize=10| CleanPy[clean_data.py]
        CleanPy -->|Deduplicate & Impute| IngestPy[ingest.py]
        IngestPy -->|UPSERT| SQLiteDB
    end

    subgraph "Dashboard / Frontend"
        SQLiteDB -->|SQL Queries| Dash[Streamlit Dashboard app.py]
        Dash -->|Visual Widgets| User[User Console]
        Dash -->|Manual Events Trigger| SQLiteDB
    end
```

---

## 📂 Folder Structure

```
ColdStorageMonitoring/
├── data/
│   ├── temperature_readings.csv          # Raw generated sensor values (with anomalies)
│   └── temperature_readings_cleaned.csv  # Cleaned dataset output by the pipeline
├── pipeline/
│   ├── clean_data.py                     # Pandas chunk-based data cleaning library
│   ├── database.py                       # SQLite database schema and connection manager
│   └── ingest.py                         # Pipeline coordinator to ingest CSV into SQLite
├── dashboard/
│   └── app.py                            # Streamlit visual dashboard
├── simulator/
│   ├── simulator.py                      # Multi-state python background thread simulator
│   ├── sketch.ino                        # Arduino source code for Wokwi ESP32 node
│   └── diagram.json                      # Wokwi electronic schematic wiring map
├── database/
│   └── cold_storage.db                   # Generated SQLite database file
├── requirements.txt                      # Project library dependencies
└── README.md                             # Documentation guide
```

---

## 🔧 Installation & Setup

Ensure you have **Python 3.12** installed on your local computer.

1. **Clone or Navigate to the Directory**:
   ```bash
   cd ColdStorageMonitoring
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

---

## 🚀 Run Instructions

Follow these steps in order to run and evaluate the system:

### Step 1: Run the Data Cleaning & Ingestion Pipeline
Initialize the database and ingest the initial raw dataset (complete with synthetic missing values, duplicates, and sensor spikes):
```bash
python pipeline/ingest.py
```
*Expected Output:*
A report detailing the number of rows read, duplicate rows removed, missing values filled, and invalid readings rejected, followed by saving into `database/cold_storage.db`.

### Step 2: Run the Streamlit Dashboard
Launch the web interface:
```bash
streamlit run dashboard/app.py
```
*Expected Output:*
Streamlit will launch a local server and open the browser (usually at `http://localhost:8501`).

### Step 3: Run the Sensor Simulator (Standalone CLI optional)
If you want to run the background sensor generator in your terminal instead of control from the dashboard:
```bash
python simulator/simulator.py
```

---

## 💡 Evaluation & Verification Guide

Once the Streamlit dashboard is open, you can test the system's compliance with evaluation rules:

1. **Autonomic Simulation Loop**:
   - By default, the simulator runs in a background thread and updates the database every 2 seconds. Emojis and card colors reflect the current state immediately.
   - You can stop/start the simulator or change its mode (e.g. `POWER_FAILURE`) in the sidebar.

2. **Interactive Testing Section (Telemetry Injector)**:
   - Click the buttons under the **Interactive Telemetry Injector** panel to trigger specific edge cases:
     - **Normal**: Safe range (0°C to 5°C), door CLOSED. Green indicator.
     - **Door Open**: Simulates opening the door. Triggers Orange warning card and `🔴 ALARM ACTIVE` status.
     - **High Temp**: Temperature rises to 14.5°C. Triggers Red alert card and `🔴 ALARM ACTIVE` status.
     - **Missing**: Injects null reading. Replaced automatically by the pipeline using last valid value.
     - **Duplicate**: Ingests an existing ID; SQLite UPSERT guarantees database does not duplicate the row.
     - **Invalid**: Injects 120°C temperature. Dashboard displays `⚠️ Invalid Reading` status.
     - **Power Fail**: Simulates power cut temperature rise.

---

## 🛠️ Wokwi IoT Hardware Simulation

To simulate the physical IoT device on the cloud using **Wokwi**:
1. Copy the code in `simulator/sketch.ino`.
2. Open a new Wokwi project and select **ESP32**.
3. Replace the `sketch.ino` contents with the copied code.
4. Add the following parts in Wokwi as shown in `simulator/diagram.json`:
   - **DHT22 Sensor**: Pin 15
   - **Green LED**: Pin 2
   - **Red LED**: Pin 4
   - **Active Piezo Buzzer**: Pin 5
   - **Slide Switch (Door Switch)**: Pin 18
5. Click **Start Simulation**. Turn the slide switch to open/close the door, and slide the temperature dial on the DHT22 to trigger hardware alarms.

---

## 🔮 Future Improvements

1. **Cloud Synchronization**: Interface SQLite data streams with AWS IoT Core or Google Firebase for remote cloud logging.
2. **SMS & Email Alerts**: Integrate Twilio or SendGrid APIs to dispatch instant SMS/emails to warehouse administrators during long alarm durations.
3. **Machine Learning Predictive Analytics**: Train regression models to forecast chamber temperature rises based on door open durations and external weather forecasts.
