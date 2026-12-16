import os
import pandas as pd

# Directory containing the CSV files
ztbus_dir = './data/ZTBus'

# Check if the directory exists
if not os.path.exists(ztbus_dir):
    print(f"Directory {ztbus_dir} does not exist. Please ensure the ZTBus folder is present.")
    exit(1)

# Get all CSV files in the directory
csv_files = [f for f in os.listdir(ztbus_dir) if f.endswith('.csv')]

if not csv_files:
    print(f"No CSV files found in {ztbus_dir}.")
    exit(1)

# Process each CSV file
for csv_file in csv_files:
    file_path = os.path.join(ztbus_dir, csv_file)

    # Read the CSV file
    df = pd.read_csv(file_path)

    # Extract bus code from filename (first 4 characters)
    bus_code = csv_file[:4]

    # Add bus_code column
    df['bus_code'] = bus_code

    df['mission_code'] = csv_file.split('.')[0]

    # Replace 1s with 'true' and 0s with 'false' in specific status columns
    status_columns = ['status_doorIsOpen', 'status_gridIsAvailable', 'status_haltBrakeIsActive', 'status_parkBrakeIsActive']
    for col in status_columns:
        if col in df.columns:
            df[col] = df[col].replace({1: 'true', 0: 'false'})

    # Replace 'NaN' strings with 'N/A'
    # This handles string representations of NaN
    df = df.replace('NaN', '')
    df = df.replace('-', '')

    # Also handle actual NaN values if they exist (though unlikely in string form)
    df = df.fillna('')

    # Write back to the CSV file
    df.to_csv(file_path, index=False)

    print(f"Processed {csv_file}")

print("All CSV files have been processed.")

print('Processing metaData.csv')

metadata_path = './data/metaData.csv'
if os.path.exists(metadata_path):
    df_metadata = pd.read_csv(metadata_path)

    # Replace "-" with empty string
    df_metadata = df_metadata.replace('-', '')
     # Write back to the CSV file
    df_metadata.to_csv(metadata_path, index=False)

    print(f"Processed {metadata_path}")