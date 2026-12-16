import os
import requests
import json
from datetime import datetime, timedelta

# API constants
API_KEY = os.environ['WEATHER_API_KEY']
BASE_URL = 'https://api.weather.com/v1/location/LSZH:9:CH/observations/historical.json'
UNITS = 'e'

# Date range
start_date = datetime(2019, 4, 1)
end_date_limit = datetime(2022, 12, 10)
current = start_date

while current <= end_date_limit:
    year = current.year
    month = current.month

    # Start date: first day of the month
    start_str = current.strftime('%Y%m%d')

    # End date: last day of the month, or 20221210 for Dec 2022
    if year == 2022 and month == 12:
        end_str = '20221210'
    else:
        # Calculate last day of the month
        next_month = current.replace(day=28) + timedelta(days=4)
        last_day = next_month - timedelta(days=next_month.day)
        end_str = last_day.strftime('%Y%m%d')

    # Construct API URL
    url = f"{BASE_URL}?apiKey={API_KEY}&units={UNITS}&startDate={start_str}&endDate={end_str}"

    # Make API call
    try:
        response = requests.get(url)
        response.raise_for_status()  # Raise exception for bad status codes
        data = response.json()

        # Save to JSON file
        filename = f"./weather/weather_{year}{month:02d}.json"
        with open(filename, 'w') as f:
            json.dump(data, f, indent=4)

        print(f"Successfully saved data for {year}-{month:02d} to {filename}")

    except requests.exceptions.RequestException as e:
        print(f"Failed to fetch data for {year}-{month:02d}: {e}")

    # Move to next month
    if month == 12:
        current = current.replace(year=year + 1, month=1, day=1)
    else:
        current = current.replace(month=month + 1, day=1)