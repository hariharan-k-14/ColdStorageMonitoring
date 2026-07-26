import os
import pandas as pd
import numpy as np
from typing import Dict, Tuple

def clean_data_pipeline(
    input_csv_path: str, 
    output_csv_path: str
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """
    Cleans the raw temperature readings CSV file in chunks of 10.
    Handles duplicate rows, missing temperatures, and invalid temperatures.
    
    Returns:
        A tuple of (cleaned_dataframe, statistics_dict)
    """
    stats = {
        "rows_read": 0,
        "duplicates_removed": 0,
        "missing_values_fixed": 0,
        "invalid_values_found": 0
    }
    
    seen_ids = set()
    cleaned_chunks = []
    
    # Track last valid temperature for forward-filling missing values
    last_valid_temp = 2.0  # Safe default temperature
    
    # Read in chunks of 10
    chunks = pd.read_csv(input_csv_path, chunksize=10)
    
    for chunk in chunks:
        # Create an explicit copy of the chunk to prevent SettingWithCopyWarning
        chunk = chunk.copy()
        stats["rows_read"] += len(chunk)
        
        # 1. Datatype Conversion and stripping whitespaces
        chunk['reading_id'] = chunk['reading_id'].astype(str).str.strip()
        chunk['chamber_id'] = chunk['chamber_id'].astype(str).str.strip()
        # Convert temperature to float, coercion forces invalid things to NaN
        chunk['temperature_c'] = pd.to_numeric(chunk['temperature_c'], errors='coerce')
        chunk['door_state'] = chunk['door_state'].astype(str).str.upper().str.strip()
        chunk['recorded_at'] = chunk['recorded_at'].astype(str).str.strip()
        
        # Process rows in this chunk
        cleaned_rows = []
        for _, row in chunk.iterrows():
            reading_id = row['reading_id']
            
            # 2. Duplicate Detection
            if reading_id in seen_ids:
                stats["duplicates_removed"] += 1
                continue
            seen_ids.add(reading_id)
            
            temp = row['temperature_c']
            
            # 3. Missing Value Handling
            if pd.isna(temp):
                temp = last_valid_temp
                stats["missing_values_fixed"] += 1
            
            # 4. Invalid Temperature Detection (Below -20°C or Above 20°C)
            if temp < -20.0 or temp > 20.0:
                stats["invalid_values_found"] += 1
                # Reject this reading (i.e., do not add to cleaned list)
                continue
            
            # Update last valid temperature
            last_valid_temp = temp
            
            # 5. Temperature & Door Rules for Alarm Flag (Safe: 0°C to 5°C and CLOSED)
            # If temperature > 5.0°C or door is OPEN, Alarm ON (1), else Alarm OFF (0)
            alarm_flag = 1 if temp > 5.0 or row["door_state"] == "OPEN" else 0
            
            # Construct cleaned row
            cleaned_row = {
                "reading_id": reading_id,
                "chamber_id": row["chamber_id"],
                "temperature_c": temp,
                "door_state": row["door_state"],
                "alarm_flag": alarm_flag,
                "recorded_at": row["recorded_at"]
            }
            cleaned_rows.append(cleaned_row)
            
        if cleaned_rows:
            cleaned_chunks.append(pd.DataFrame(cleaned_rows))
            
    # Combine all cleaned chunks
    if cleaned_chunks:
        cleaned_df = pd.concat(cleaned_chunks, ignore_index=True)
    else:
        cleaned_df = pd.DataFrame(columns=[
            "reading_id", "chamber_id", "temperature_c", "door_state", "alarm_flag", "recorded_at"
        ])
        
    # Ensure output directory exists and save cleaned CSV
    output_dir = os.path.dirname(output_csv_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    cleaned_df.to_csv(output_csv_path, index=False)
    
    return cleaned_df, stats

def print_cleaning_report(stats: Dict[str, int]) -> None:
    """
    Displays the cleaning stats report in a human-readable format.
    """
    print("=" * 40)
    print("      DATA CLEANING PIPELINE REPORT")
    print("=" * 40)
    print(f"Rows Read:            {stats['rows_read']}")
    print(f"Duplicates Removed:   {stats['duplicates_removed']}")
    print(f"Missing Values Fixed: {stats['missing_values_fixed']}")
    print(f"Invalid Values Found: {stats['invalid_values_found']}")
    print("=" * 40)

if __name__ == "__main__":
    # Test execution
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    in_csv = os.path.join(base_dir, "data", "temperature_readings.csv")
    out_csv = os.path.join(base_dir, "data", "temperature_readings_cleaned.csv")
    
    if os.path.exists(in_csv):
        cleaned, report = clean_data_pipeline(in_csv, out_csv)
        print_cleaning_report(report)
    else:
        print(f"Input file not found at: {in_csv}")
