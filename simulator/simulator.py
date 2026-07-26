import os
import sys
import time
import random
import uuid
import pandas as pd
from datetime import datetime
from typing import Dict, Any, List

# Ensure parent directory is in python path to support relative imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline.database import upsert_readings, DEFAULT_DB_PATH

class ColdStorageSimulator:
    """
    Simulates a temperature and door sensor for a cold storage chamber.
    Supports multiple operating states and applies a moving average smoothing filter.
    """
    def __init__(self, chamber_id: str = "CH-01", db_path: str = DEFAULT_DB_PATH):
        self.chamber_id = chamber_id
        self.db_path = db_path
        self.mode = "NORMAL"  # Modes: NORMAL, DOOR_OPEN, POWER_FAILURE, RAPID_WARMING, SENSOR_FAILURE
        self.last_temp = 2.5
        self.door_state = "CLOSED"
        self.moving_average_window = 5
        self.raw_temp_history: List[float] = []
        self.is_running = False

    def set_mode(self, mode: str) -> None:
        """Sets the active simulation mode."""
        valid_modes = ["NORMAL", "DOOR_OPEN", "POWER_FAILURE", "RAPID_WARMING", "SENSOR_FAILURE"]
        if mode.upper() in valid_modes:
            self.mode = mode.upper()
            # Reset history on mode change to avoid lag in transitions
            self.raw_temp_history.clear()
            print(f"Simulator mode changed to: {self.mode}")
        else:
            print(f"Invalid mode: {mode}. Choose from {valid_modes}")

    def generate_raw_reading(self) -> Dict[str, Any]:
        """
        Generates raw sensor reading based on the current simulation mode.
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        reading_id = f"sim_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        
        # Determine raw temperature and door state by mode
        if self.mode == "NORMAL":
            self.door_state = "CLOSED"
            # Cycle temperature gently around 2.5°C
            target = 2.5
            noise = random.uniform(-0.3, 0.3)
            # Drift slowly towards target
            raw_temp = self.last_temp + (target - self.last_temp) * 0.2 + noise
            # Keep raw_temp bound in safe operational ranges
            raw_temp = max(1.0, min(raw_temp, 4.0))
            
        elif self.mode == "DOOR_OPEN":
            self.door_state = "OPEN"
            # Temperature rises gradually towards ambient (22°C)
            target = 22.0
            noise = random.uniform(-0.1, 0.2)
            raw_temp = self.last_temp + 0.4 + noise
            raw_temp = min(raw_temp, target)
            
        elif self.mode == "POWER_FAILURE":
            self.door_state = "CLOSED"
            # Rapid rise in temperature towards ambient (25°C) without cooling
            target = 25.0
            noise = random.uniform(-0.1, 0.3)
            raw_temp = self.last_temp + 1.2 + noise
            raw_temp = min(raw_temp, target)
            
        elif self.mode == "RAPID_WARMING":
            self.door_state = "CLOSED"
            # Sharp spikes (e.g. heating element malfunctioning)
            noise = random.uniform(0.5, 1.5)
            raw_temp = self.last_temp + 2.0 + noise
            raw_temp = min(raw_temp, 35.0)
            
        elif self.mode == "SENSOR_FAILURE":
            self.door_state = "CLOSED"
            # Spits out impossible values or missing values (we trigger alternating issues)
            failure_type = random.choice(["IMPOSSIBLE_HIGH", "IMPOSSIBLE_LOW", "MISSING"])
            if failure_type == "IMPOSSIBLE_HIGH":
                raw_temp = 120.0
            elif failure_type == "IMPOSSIBLE_LOW":
                raw_temp = -150.0
            else:
                raw_temp = float('nan')
        else:
            raw_temp = 2.5
            self.door_state = "CLOSED"

        return {
            "reading_id": reading_id,
            "chamber_id": self.chamber_id,
            "raw_temp": raw_temp,
            "door_state": self.door_state,
            "recorded_at": timestamp
        }

    def process_and_save_reading(self) -> Dict[str, Any]:
        """
        Generates, filters, checks alarm rules, and upserts the reading into the database.
        """
        raw_reading = self.generate_raw_reading()
        raw_temp = raw_reading["raw_temp"]
        
        # Apply moving average filter for normal, continuous numeric data
        # Skip smoothing for invalid/nan temperatures to preserve failure signatures
        if pd.isna(raw_temp) or raw_temp > 50.0 or raw_temp < -50.0:
            final_temp = raw_temp
        else:
            self.raw_temp_history.append(raw_temp)
            if len(self.raw_temp_history) > self.moving_average_window:
                self.raw_temp_history.pop(0)
            final_temp = sum(self.raw_temp_history) / len(self.raw_temp_history)
            self.last_temp = final_temp

        # Temperature Rules
        # Safe range: 0°C to 5°C
        # If temp > 5°C, Alarm ON (1), else Alarm OFF (0).
        # Note: If temp is NaN or outside [-20, 20], it is considered invalid
        is_invalid = pd.isna(final_temp) or final_temp < -20.0 or final_temp > 20.0
        
        if is_invalid:
            # For invalid readings, we can default alarm flag to 1 for safety 
            # but dashboard displays "Invalid Reading" warning state separately.
            alarm_flag = 1
        else:
            alarm_flag = 1 if final_temp > 5.0 or final_temp < 0.0 or raw_reading["door_state"] == "OPEN" else 0

        # Construct database record
        db_record = {
            "reading_id": raw_reading["reading_id"],
            "chamber_id": raw_reading["chamber_id"],
            "temperature_c": None if pd.isna(final_temp) else round(final_temp, 2),
            "door_state": raw_reading["door_state"],
            "alarm_flag": alarm_flag,
            "recorded_at": raw_reading["recorded_at"]
        }

        # Save to SQLite database
        df = pd.DataFrame([db_record])
        upsert_readings(df, self.db_path)
        
        return db_record

    def run_simulation(self, interval_seconds: float = 2.0) -> None:
        """
        Blocking loop that prints sensor values to console.
        Useful for running standalone in a command line interface.
        """
        self.is_running = True
        print(f"Starting Cold Storage Simulator for {self.chamber_id}...")
        print(f"Saving to database: {self.db_path}")
        print("Press Ctrl+C to stop.\n")
        print(f"{'Time':<20} | {'Temp (°C)':<10} | {'Door':<6} | {'Alarm':<5} | {'Mode':<15}")
        print("-" * 66)
        
        try:
            while self.is_running:
                record = self.process_and_save_reading()
                temp_str = "NaN" if record["temperature_c"] is None else f"{record['temperature_c']:.2f}"
                alarm_str = "ON" if record["alarm_flag"] == 1 else "OFF"
                print(f"{record['recorded_at']:<20} | {temp_str:<10} | {record['door_state']:<6} | {alarm_str:<5} | {self.mode:<15}")
                time.sleep(interval_seconds)
        except KeyboardInterrupt:
            print("\nSimulator stopped by user.")
        finally:
            self.is_running = False

if __name__ == "__main__":
    # If run directly, run the simulator in normal mode
    sim = ColdStorageSimulator()
    
    # We can cycles modes automatically for demonstration if requested, 
    # but by default we start in NORMAL.
    sim.run_simulation()
