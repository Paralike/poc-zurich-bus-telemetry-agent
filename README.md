<p align="center">
    <img src="video/tenth_revolution_logo.png" alt="Tenth Revolution" width="320"/>
</p>

# Zurich Trolleybus Telemetry Analysis

<p align="center">
    <img src="presentation/static/images/Zurich_ZTBus.png"/>
</p>

## Overview

This project analyzes telemetry data from the Zurich trolleybus system (ZTBus dataset) to evaluate **punctuality** (latency at stops) and **energy efficiency** (power demand and consumption patterns). The data covers two bus models (B182 and B208) operating on various routes, with telemetry including GPS, odometry, power usage, weather conditions, and passenger counts.

The analysis aims to:
- Identify trends in bus lateness (e.g., by time of day, month, year, or external factors like holidays and weather).
- Examine energy consumption patterns (e.g., impact of weather, route segments, or operational factors).
- Detect disruptions or anomalies in operations (e.g., unusual latency or speed patterns).
- Provide insights for improving public transport efficiency in Zurich.
- Predict delays in real time, and check those predictions while the system runs (see [Real-Time Model and Monitoring Layer](#real-time-model-and-monitoring-layer)).

The dataset spans from 2019 to 2022 and includes ~1.4 million rows across multiple CSV files, processed into a DuckDB database for efficient querying.

## Simulation Video

<p align="center">
    <a href="simulation/monitoring_simulation.mp4">
        <img src="simulation/monitoring_simulation_preview.gif" alt="Preview of the monitoring simulation: buses on a map of Zurich, model predictions, monitoring rules and the investigation agent" width="100%"/>
    </a>
</p>

The preview runs at four times the normal speed. Click it for the [full video](simulation/monitoring_simulation.mp4) (2:13, 1080p). It replays 12 recorded bus missions as one morning, with eight faults injected on purpose.

For the interactive version, clone the repository and open `simulation/index.html` in a browser: you can play, scrub, hover over a bus and click an incident.

## Summary of Thought Process:

1. **Problem Statement:** The goal is to create value for a company providing GPS data for Zurich trolleys.

2. **Customer Understanding:** The first step was to identify customer needs and pain points through market research.

3. **Market Research:** Conducted to pinpoint specific challenges faced by passengers using the public transport system.

4. **Customer Interview:** Based on the research, conducted an in-depth interview with a friend in Zurich who regularly uses the public transport.

5. **Persona Creation:** Developed customer personas using insights from the interview and industry experience.

6. **Additional Data Sources:** Realized the need for more comprehensive data, so incorporated additional data sources like public holidays, school holidays, GTFS data, and weather data.

7. **Data Analysis:** After adding the additional data sources, performed an exploratory data analysis concentrating on the biggest issues: latency and fare prices.

8. **Predictive Model:** Identified patterns in the data to create a predictive model for anomaly detection. The model leverages the fact that buses follow consistent routes, so deviations from the norm can be flagged.

9. **Anomaly Detection:** This system can identify disruptions like traffic congestion or collisions, allowing for proactive responses and improved customer notifications.

10. **Market Opportunity:** Assessed the market potential for this solution and included these insights in a presentation, outlining the value and potential revenue.

## Hardware Requirements and Running Times

### General Hardware Requirements
- **CPU**: Modern multi-core processor (e.g., Intel i5/i7 or AMD equivalent)
- **RAM**: Minimum 32 GB (more is recommended for handling the full dataset)
- **Storage**: At least 30 GB free space (for raw CSVs, database, and outputs)
- **OS**: Windows 10/11, macOS, or Linux
- **Software**: Python 3.13+, Jupyter Notebook/Lab, and dependencies from `requirements.txt`

### Approximate Running Times
Times are estimates on my laptop (e.g., Intel i7, 32 GB RAM, SSD). Actual times vary based on machine specs, dataset size, and whether data is already preprocessed.

- **preprocess.ipynb**: 3-4 hours
  (Loads raw CSVs, cleans data, engineers features, and creates `ztbus.db`. Requires raw data in `data/ZTBus/`, `data/GTFS/` and `data/weather/`.)

- **EDA.ipynb**: 1-2 hours
  (Performs exploratory analysis, generates plots for latency, energy, speed, and passengers. Runs SQL queries on the database.)

- **disruption_detection.ipynb**: 0.5-1.5 hours
  (Fits Isolation Forest model for anomaly detection on latency and speed. Includes visualization of results.)

**Notes**:
- Run notebooks in order: weather_iem_fetcher.py → process_ztbus_csv.py → preprocess.ipynb → EDA.ipynb → disruption_detection.ipynb.
- For faster execution, use a machine with more RAM/CPU cores. The DuckDB database enables efficient querying without reloading data each time.

## Project Structure

```
poc-zurich-bus-telemetry-agent/
├── README.md
├── requirements.txt
├── weather_iem_fetcher.py          # downloads the weather data
├── weather_api_fetcher.py          # original weather scraper, API key no longer works
├── process_ztbus_csv.py
├── preprocess.ipynb
├── EDA.ipynb
├── disruption_detection.ipynb
├── zbus-data-visualization.m       # MATLAB sample script for the dataset
├── best_isolation_forest.pkl
├── Alex_customer_interview.txt
├── market_research.txt
├── questions.md
├── monitoring/                     # real-time model, rules and investigation agent
│   ├── config.py                   # all thresholds
│   ├── data.py                     # raw data -> data/cache
│   ├── stream.py                   # vehicle messages and model features
│   ├── model.py                    # random forest
│   ├── rules.py                    # triggers T1-T13 and hindsight check
│   ├── agent.py                    # 13-step investigation
│   ├── claude_analyst.py           # optional second opinion (--llm)
│   ├── pipeline.py                 # connects the layers
│   ├── replay.py                   # simulated fleet and injected faults
│   └── simulate.py                 # runs the simulation
├── models/                         # trained random forest and its metrics
├── simulation/
│   ├── index.html                  # interactive simulation
│   ├── monitoring_simulation.mp4
│   ├── monitoring_simulation_preview.gif
│   ├── render_video.py
│   └── output/                     # alerts, incidents and summary of the last run
├── tests/
├── video/                          # project video, its sources and the logo
├── presentation/                   # open presentation.html in a browser
├── mlruns/                         # not in git, generated by MLflow
├── data/                           # not in git, see Data Source
│   ├── ZTBus/
│   ├── GTFS/
│   ├── weather/
│   ├── metaData.csv
│   └── cache/                      # generated by monitoring.data
└── ztbus.db                        # not in git, generated by preprocess.ipynb
```

## Data Source

The raw data comes from the **ZTBus** dataset, which captures real-world telemetry from Zurich's electric trolleybuses. Each CSV file represents a single mission (trip) of a bus, with columns for:
- **Temporal**: Timestamps (e.g., `last_time`, `normalized_departure_time`).
- **Location**: GPS coordinates (`stop_lat`, `stop_lon`), stop names (`stop_name`), routes (`bus_route`).
- **Operational**: Speed (`odometry_vehicleSpeed`), power demand (`electric_powerDemand`), traction force, brake usage, door status.
- **Weather**: Temperature (`tempK`, `tempC`), humidity, wind speed, visibility, conditions (e.g., rain, fog).
- **Passenger**: Total passengers (`total_passengers`), changes per stop.
- **Vehicle**: Bus code (`bus_code`, e.g., B182, B208), mission code (`mission_code`).

All raw data belongs in the `data/` folder, which is not in git. The telemetry goes in `data/ZTBus`. Key files:
- Individual mission CSVs (e.g., `B183_2019-04-30_03-18-56_2019-04-30_08-44-20.csv`).
- Processed database: `ztbus.db` (created by `preprocess.ipynb`).

In addition to the ZTBus telemetry, the following supplementary data sources are used:

- **GTFS Dataset**: Stored in the `data/GTFS` folder, one subfolder per year (e.g., `2022_google_transit`), and downloaded manually from [https://data.stadt-zuerich.ch/dataset/vbz_fahrplandaten_gtfs](https://data.stadt-zuerich.ch/dataset/vbz_fahrplandaten_gtfs). Provides schedule and route information for punctuality calculations.

- **School Holiday Dataset**: Manually curated dataset of school holidays in Zurich, used to analyze the impact of school-free periods on bus punctuality and passenger loads.

- **National Holiday Dataset**: Manually curated dataset of Swiss national holidays, integrated to study holiday effects on operational patterns.

- **Weather Data**: Historical observations from Zurich airport, downloaded from the Iowa Environmental Mesonet archive with [`weather_iem_fetcher.py`](weather_iem_fetcher.py) into `data/weather`. It replaces [`weather_api_fetcher.py`](weather_api_fetcher.py), whose API key no longer works, and writes the same file format. The data supplements the telemetry's built-in weather fields.


**Data Quality Notes**:
- Some rows have missing values (e.g., weather data); these are filled with defaults (e.g., 0 or "Missing") during preprocessing.
- Outliers exist (e.g., unusually high speeds or power spikes), likely due to data collection artifacts.
- Buses B182 and B208 differ slightly in behavior (e.g., B208 shows higher passenger loads on certain routes).

## Preprocessing

The preprocessing step (in `preprocess.ipynb`) handles raw CSV files:
1. **Cleaning**: Run the `process_ztbus_csv.py` file so the raw files can be read by DuckDB.
2. **Loading**: Glob all CSVs in the `data/ZTBus` folder and load into pandas DuckDB.
3. **Transforming**:
   - Parse timestamps (ISO format).
   - Handle missing values (e.g., NaN in coordinates or power → 0 or interpolated).
   - Remove duplicates and invalid rows (e.g., negative speeds).
   - Normalize data (e.g., aggregate per stop using mean/min/max/std for metrics like power and speed).
4. **Feature Engineering**:
   - Compute derived metrics: Latency (`latency_seconds` = scheduled - actual time), passenger change (`passenger_change`), vehicle speed averages.
   - Group by stop (`ztbus_stop_grupped`) or mission for analysis.
   - Create segments (e.g., `prev_stop_name → stop_name`) for route-based insights.
5. **Database Creation**: Store cleaned data in `ztbus.db` using DuckDB for fast SQL queries (e.g., `SELECT * FROM ztbus_full` or `ztbus_stop_grupped`).

**Output**:
- `ztbus.db`: SQLite-compatible database with tables like `ztbus_full` (raw-ish data) and `ztbus_stop_grupped` (aggregated per stop).

Run `preprocess.ipynb` first to generate the database.

## Exploratory Data Analysis (EDA)

The EDA (in `EDA.ipynb`) provides visualizations and insights:

### Punctuality Analysis
- **Latency Trends**:
  - Buses run **early on average** (~ -30 to -50 seconds), especially in summer; higher lateness in winter (up to +20 seconds).
  - Peak lateness during morning/afternoon rush hours (hours 7-9, 16-18).
  - Yearly trend: Decreasing punctuality (more lateness) from 2019-2022, possibly due to post-COVID recovery.
  - Holidays: Early on most days (e.g., Christmas Eve); slight lateness on Easter Monday.
  - Weather: Rain, fog, or snow increases lateness; "Fair" weather has high variance due to volume.
  - No strong correlation with temperature, visibility, or humidity alone, but combined conditions (e.g., "Thunderstorm") show outliers.

- **Visuals**:
  - Time series: Daily/weekly/monthly latency (e.g., rolling 7-day average).
  - Boxplots: Latency by hour/month/year.
  - Violin plots: Latency vs. holidays/school holidays/weather conditions.
  - Geospatial: Stops colored by average latency (using Folium; red = high lateness, green = on-time).

### Energy Efficiency Analysis
- **Power Demand Trends**:
  - Higher in winter (heating/AC); peaks ~20-30 kW, lower in summer (~10-15 kW).
  - Decreasing over years (2019: ~18 kW avg; 2022: ~15 kW), suggesting efficiency improvements.
  - Correlates positively with vehicle speed and traction force; weakly with weather (e.g., wind speed).
  - Route segments: Higher power on uphill/steeper angles; averages 10-15 kW per segment.

- **Visuals**:
  - Histograms: Power demand distribution (skewed right, many low-power idling stops).
  - Line plots: Power by hour/month/year.
  - Scatterplots: Power vs. speed/angle/weather.
  - Pairplot: All numeric features (power, angle, weather) for correlations.
  - t-SNE: 2D embedding of high-dimensional data; clusters at edges (e.g., high-speed outliers).

### Speed and Route Analysis
- **Speed Patterns**:
  - Average speed: 5-10 km/h; outliers up to 9 km/h (likely highways).
  - Faster on holidays (e.g., New Year's Day); slower in rain/fog.
  - Segments: Top 10 fastest (e.g., open roads: 7-8 km/h); slowest in city centers (2-3 km/h).

- **Passenger Patterns**:
  - Average ~15-20 passengers per stop; peaks during rush hours/routes.
  - Change: Net gain in city centers, loss outward; higher variance on busy routes (e.g., B182 vs. B208).

### Key Insights
- **Punctuality**: External factors (weather, holidays) explain ~10-15% of variance; internal (e.g., route) more influential. Buses are generally punctual but sensitive to winter conditions.
- **Energy**: Winter increases demand by 20-30%; efficiency improving yearly. Weak weather correlations suggest route/speed optimizations for savings.
- **Disruptions**: No major anomalies; lateness spikes during holidays or bad weather, but most buses arrive early.
- **Recommendations**: 
  - Optimize routes for winter (e.g., speed adjustments).
  - Use predictive models for energy (e.g., based on angle and load).
  - Monitor high-variance segments (e.g., via real-time alerts).

See `EDA.ipynb` for full plots and code.

## Disruption Detection

In `disruption_detection.ipynb`:
- **Approach**: Use Isolation Forest (scikit-learn) on latency and speed to detect anomalies (e.g., >100s late or sudden speed drops).
- **Features**: Latency, speed, power, passenger changes.
- **Results**: ~5% of stops flagged as disruptions (e.g., >100s late or sudden speed drops).
- **Visuals**: Anomaly heatmaps and time series.

Run after preprocessing for outlier detection.

## Real-Time Model and Monitoring Layer

The `monitoring/` package turns the analysis into a running system with two layers and an agent:

```
vehicle messages -> random forest -> monitoring rules + hindsight check -> investigation agent
   every 10 s         every 30 s         triggers T1-T13                      13-step workflow
```

The [simulation video](#simulation-video) shows all of it working together.

### Run it

Needs the raw data in `data/ZTBus`, `data/GTFS` and `data/weather`. It does not need `ztbus.db`.

```
python -m monitoring.data          # raw CSVs + GTFS -> data/cache (about 2 min)
python -m monitoring.model         # train and evaluate -> models/ (about 1 min)
python -m monitoring.simulate      # run everything -> simulation/output/ (about 1 min)
python simulation/render_video.py  # optional: MP4, needs playwright, Edge or Chrome, and ffmpeg
python -m unittest discover tests  # rule tests, need no data
```

### Layer 1: random forest (`monitoring/model.py`)

Every 30 seconds the model gives each bus a probability: will it be at least 3 minutes late at any point in the next 10 minutes? It also says how severe (6 minutes or more counts as severe). The labels are what the same bus really did in those 10 minutes. Training uses 2019 to 2021; these results are for 2022 only (307,936 predictions):

| | Precision | Recall | ROC-AUC |
|---|---|---|---|
| Random forest | 0.87 | 0.74 | 0.957 |
| Baseline: "is it late right now?" | 0.96 | 0.54 | 0.946 |
| Random forest, only buses that are not late yet | 0.65 | 0.44 | 0.910 |

The last row is the honest measure of foresight: more than half of the delays that start from an on-time bus are not predicted. Full figures are in `models/disruption_rf_metrics.json`.

The Isolation Forest in `disruption_detection.ipynb` is unchanged. It has no labels, so its precision and recall cannot be checked, which is why the real-time layer uses a supervised forest.

### Layer 2: rules and hindsight (`monitoring/rules.py`)

- **Rules:** 13 triggers (T1 to T13) compare predictions with the timetable, stop events, GPS and message age. All thresholds are in `monitoring/config.py`.
- **Hindsight:** after 10 minutes the real outcome is known, so every prediction is graded. T11 fires when precision, recall or the false-positive rate over the last 40 minutes crosses its limit.

### Investigation agent (`monitoring/agent.py`)

A trigger starts the 13-step investigation: collect and combine evidence, check news, cross-validate, find the root cause, compare with past incidents, assess impact, explain, recommend, run validation scripts, alert, verify and store. Its strongest check replays the raw messages and recomputes the model input, which separates "the model was wrong" from "the model was fed wrong numbers".

- It runs offline and is deterministic. News comes from a fixed list, which in the simulation holds one synthetic bulletin.
- `--llm` adds web research and a second opinion from Claude. This sends incident evidence to the Claude API. It has been tested against a mock server only, not against the live API.
- Corrective actions need human approval (`agent.approve`). The simulation approves them after 15 minutes.
- Alerts are written to `alerts.jsonl`. Nothing is sent to anyone.

### What the simulation is, and is not

- **Real:** the telemetry, timetable, weather and delays of 12 missions from 2022.
- **Constructed:** the fleet. ZTBus covers only two buses, so missions from different days are replayed as one morning.
- **Synthetic:** eight injected faults. The system is not told about them. A second run without faults shows which triggers come from the real data (9 of 34).
- **Result:** all eight faults were found and explained correctly. Faults and rules were designed together, so this shows that the system works as intended; it is not an independent benchmark.
- **Not included:** a connection to a live GTFS-Realtime feed. `RealtimePipeline.step` accepts messages from any source.

## Installation and Setup

1. **Clone/Setup Repository**:
   ```
   git clone https://github.com/Paralike/poc-zurich-bus-telemetry-agent.git
   cd poc-zurich-bus-telemetry-agent
   ```

2. **Install Dependencies** (Python 3.13+, Windows PowerShell shown):
   ```
   python -m venv .venv
   ./.venv/Scripts/Activate.ps1
   pip install -r requirements.txt
   ```
   Two packages are optional: `playwright` renders the simulation video, and `anthropic` is needed for `--llm`.

3. **Add the Raw Data**:
   - Put the ZTBus CSVs in `data/ZTBus`, the timetables in `data/GTFS`, and a copy of `metaData.csv` in `data/`.
   - Run `python weather_iem_fetcher.py` to download the weather data into `data/weather`.

4. **Run Preprocessing**:
   - Run `python process_ztbus_csv.py` to clean the CSV data.
   - Run `preprocess.ipynb` to load the CSVs and create `ztbus.db`.

5. **Run Analysis**:
   - `EDA.ipynb`: Generate plots and insights.
   - `disruption_detection.ipynb`: Detect anomalies.

6. **Run the Real-Time Simulation**: see [Run it](#run-it). It needs step 3, but not `ztbus.db`.

**Environment**: Jupyter Notebook recommended. Ensure the `data/ZTBus` folder contains the raw CSVs.

## Usage

- **Reproduce EDA**: Run cells in `EDA.ipynb` sequentially.
- **Query Database** (via DuckDB):
  ```
  import duckdb
  con = duckdb.connect("ztbus.db")
  df = con.execute("SELECT * FROM ztbus_full LIMIT 1000").df()
  ```
- **Visualize Segments**: Use Folium maps in `EDA.ipynb` for geospatial views.

- **See the presentation**: For opening the presentation you just have to open `presentation/presentation.html` with any browser of your liking. 

## Files

- **process_ztbus_csv.py**: Preproccessing raw csv data so it can be loaded into DuckDB.
- **preprocess.ipynb**: Data loading, cleaning, database creation.
- **EDA.ipynb**: Visualizations for latency, power, speed, passengers.
- **disruption_detection.ipynb**: Anomaly detection using Isolation Forest.
- **monitoring/**: Real-time random forest, monitoring rules, hindsight check and investigation agent.
- **models/**: Trained random forest and its evaluation.
- **simulation/**: Interactive website, video, preview GIF and the output of the last run.
- **tests/**: Tests of the monitoring rules, hindsight check and message stream.
- **video/**: Project video (`final_video.mp4`), the scripts and clips it is built from, and the Tenth Revolution logo.
- **README.md**: This file.
- **ztbus.db**: Processed database (generated).
- **data/**: Raw ZTBus, GTFS and weather data (download separately).
- **requirements.txt**: Stores the used libraries.
- **weather_iem_fetcher.py**: Downloads the historical weather in Zurich from a public archive.
- **weather_api_fetcher.py**: Original weather scraper. Its API key no longer works.
- **zbus-data-visualization.m**: MATLAB sample script that loads and plots ZTBus data.
- **Alex_customer_interview.txt**: Stores the transcript of the customer interview.
- **market_research.txt**: Stores the results, quotes and sources of the marker research.
- **best_isolation_forest.pkl**: Saved file of the best performing model.
- **mlruns/**: Output of the MLflow training process (generated, not in git).
- **anomalies_detected.csv**: Output of the Isolation Forest algorithm (generated, not in git). 

## Dependencies

- **Core**: pandas, numpy, duckdb (for DB).
- **Visualization**: seaborn, matplotlib, folium (maps).
- **ML**: scikit-learn (random forest, anomaly detection, t-SNE), mlflow (experiment tracking).
- **Optional**: playwright and ffmpeg (video rendering), anthropic (`--llm`).

Install via `requirements.txt`.

## Acknowledgments

- Dataset: ZTBus (Zurich Transport telemetry).
- Tools: Jupyter, DuckDB, scikit-learn.