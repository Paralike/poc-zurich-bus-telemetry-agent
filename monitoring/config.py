"""All tunable thresholds live here, so every rule can be reviewed in one place."""
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = DATA / "cache"                       # git-ignored, rebuilt by monitoring.data
MODEL_PATH = ROOT / "models" / "disruption_rf.joblib"
MODEL_CARD = ROOT / "models" / "disruption_rf_metrics.json"
OUTPUT = ROOT / "simulation" / "output"

ROUTES = ("83", "72", "33", "46", "31", "32")
TIMEZONE = "Europe/Zurich"

BIN_S = 10          # one vehicle message every 10 s (aggregated from 1 Hz telemetry)
TICK_S = 30         # the model scores every vehicle every 30 s
HORIZON_S = 600     # the model answers: "abnormally late within the next 10 min?"

# Outcome classes: the worst delay observed within the horizon.
MODERATE_DELAY_S = 180
SEVERE_DELAY_S = 360
SEVERITIES = ("normal", "moderate", "severe")


@dataclass(frozen=True)
class RuleConfig:
    # Delay evidence
    normal_delay_s: int = 90            # below this a vehicle is clearly on time
    abnormal_delay_s: int = MODERATE_DELAY_S
    min_delayed_vehicles: int = 2       # "multiple vehicles" on one route
    # T1 / T2 have to persist, so one noisy score does not wake the agent
    persistence_s: int = 180
    # T3 instability
    max_flips: int = 4
    flip_window_s: int = 900
    # T4 / T5 data availability
    missing_after_s: int = 60           # position or trip data absent for this long
    stale_after_s: int = 120            # age of the newest message
    # T6 physics: a trolleybus cannot exceed this, GPS noise included
    max_speed_ms: float = 25.0
    max_jump_m: float = 400.0
    # T7 route geometry
    max_route_distance_m: float = 150.0
    route_deviation_s: int = 60
    # T8 severity
    severity_gap: int = 2               # normal <-> severe
    # T9 premature resolution
    resolution_grace_s: int = 60
    # T10 detection latency
    max_detection_latency_s: int = 180
    # T11 performance, measured on matured (hindsight) labels only
    perf_window_s: int = 2400
    perf_min_labels: int = 240          # labels of one vehicle are correlated, so ask for many
    perf_min_positives: int = 40
    min_precision: float = 0.60
    min_recall: float = 0.60
    max_false_positive_rate: float = 0.20
    # T12 correlation
    correlated_vehicles: int = 3
    correlation_window_s: int = 300
    # T13 confidence
    high_confidence: float = 0.90
    poor_quality: float = 0.60
    # The same trigger for the same subject is not raised again within this time
    cooldown_s: int = 900
