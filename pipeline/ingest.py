import os
import sys

# Ensure parent directory is in python path to support relative imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline.clean_data import clean_data_pipeline, print_cleaning_report
from pipeline.database import init_db, upsert_readings, DEFAULT_DB_PATH

def run_ingestion() -> None:
    """
    Coordinates data cleaning and ingestion into SQLite.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    input_csv = os.path.join(base_dir, "data", "temperature_readings.csv")
    output_csv = os.path.join(base_dir, "data", "temperature_readings_cleaned.csv")
    db_path = DEFAULT_DB_PATH
    
    print("Starting Cold Storage Ingestion Pipeline...")
    
    # 1. Initialize SQLite database and tables
    init_db(db_path)
    print(f"Database initialized at: {db_path}")
    
    # 2. Run the cleaning pipeline
    if not os.path.exists(input_csv):
        print(f"Error: Raw dataset not found at {input_csv}. Cannot proceed.")
        return
        
    cleaned_df, stats = clean_data_pipeline(input_csv, output_csv)
    print_cleaning_report(stats)
    print(f"Cleaned CSV saved to: {output_csv}")
    
    # 3. Load cleaned data into the database using UPSERT
    rows_upserted = upsert_readings(cleaned_df, db_path)
    print(f"Successfully upserted {rows_upserted} records into SQLite.")
    print("Ingestion pipeline completed successfully.")

if __name__ == "__main__":
    run_ingestion()
