"""The small real-time model: a random forest over the streaming features.

    python -m monitoring.model

Question it answers for every vehicle, every 30 s: will this bus be abnormally late (>= 3 min)
at any point in the next 10 minutes, and if so moderately or severely (>= 6 min)?

The labels are not synthetic: they are what the same bus actually did in those ten minutes.
Training uses 2019-2021 and the reported test figures come from 2022 only.
"""
import json
import math
from concurrent.futures import ProcessPoolExecutor

import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_curve, roc_auc_score

from .config import (BIN_S, CACHE, HORIZON_S, MODEL_CARD, MODEL_PATH, MODERATE_DELAY_S, SEVERE_DELAY_S,
                     SEVERITIES, TICK_S, TIMEZONE)
from .stream import FEATURES, Timetable, VehicleState, is_tick, mission_messages

TRAIN_END, VALID_END = "2021-07-01", "2022-01-01"


def load_weather():
    path = CACHE / "weather.parquet"
    if not path.exists():
        return {}
    return {r[0]: r[1:] for r in duckdb.sql(
        f"SELECT hour, temp_c, rain, snow, wind_kmh, phrase FROM '{path.as_posix()}'").fetchall()}


def weather_at(weather, unix):
    return weather.get(unix // 3600, (math.nan,) * 4)[:4]


def load_mission(con, mission):
    """(service-day midnight, bins, stops) with times relative to local midnight."""
    stops = con.execute(f"""
        SELECT t - midnight, route, trip, seq, stop, pax, 0, midnight FROM '{(CACHE / 'stops.parquet').as_posix()}'
        WHERE mission = ? ORDER BY t""", [mission]).fetchall()
    if not stops:
        return None
    midnight = stops[0][7]
    bins = con.execute(f"""
        SELECT t - {midnight}, v, still, lat, lon, door, kw FROM '{(CACHE / 'bins.parquet').as_posix()}'
        WHERE mission = ? ORDER BY t""", [mission]).fetchall()
    # Local midnight is not always a multiple of 10 s in unix time after a clock change; align anyway.
    bins = [(b[0] // BIN_S * BIN_S, *b[1:]) for b in bins]
    return midnight, bins, [s[:7] for s in stops]


def outcome(delays):
    """Severity class of the worst delay in the horizon."""
    worst = max(delays)
    return 2 if worst >= SEVERE_DELAY_S else 1 if worst >= MODERATE_DELAY_S else 0


def build_rows(missions):
    con, timetable, weather = duckdb.connect(), Timetable(), load_weather()
    out = []
    for mission, weekday in missions:
        data = load_mission(con, mission)
        if not data:
            continue
        midnight, bins, stops = data
        state, ticks = VehicleState(mission, timetable), []
        for m in mission_messages(bins, stops, mission):
            state.update(m)
            if is_tick(m.t) and state.in_service and state.delays:
                ticks.append((m.t, state.live_delay(m.t),
                              state.features(m.t, weekday, weather_at(weather, midnight + m.t))))
        times, live = np.array([x[0] for x in ticks]), [x[1] for x in ticks]
        for i in range(0, len(ticks), 2):                       # one training row per minute
            j = np.searchsorted(times, times[i] + HORIZON_S, side="right")
            if j - i - 1 < HORIZON_S / TICK_S / 2:              # left service: outcome unknown
                continue
            out.append((midnight + ticks[i][0], outcome(live[i + 1:j]), *ticks[i][2]))
    return np.array(out, dtype=np.float64)


def dataset():
    path = CACHE / "training_rows.npy"
    if path.exists():
        return np.load(path)
    missions = duckdb.sql(f"""
        SELECT mission, isodow(any_value(to_timestamp(midnight + 43200))) - 1
        FROM '{(CACHE / 'stops.parquet').as_posix()}' GROUP BY mission ORDER BY mission""").fetchall()
    chunks = [missions[i::40] for i in range(40)]
    with ProcessPoolExecutor(8) as pool:
        rows = np.concatenate([r for r in pool.map(build_rows, chunks) if len(r)])
    rows = rows[np.argsort(rows[:, 0], kind="stable")]
    np.save(path, rows)
    return rows


class DisruptionModel:
    """Forest + decision thresholds. `score` is what runs in real time."""

    def __init__(self, forest, threshold, severe_share):
        self.forest, self.threshold, self.severe_share = forest, threshold, severe_share

    def score(self, rows):
        """-> list of (probability of disruption, severity class)."""
        p = self.forest.predict_proba(np.asarray(rows, dtype=np.float32))
        return [self.decide(1 - a[0], a[2]) for a in p]

    def decide(self, p, p_severe):
        if p < self.threshold:
            return float(p), 0
        return float(p), 2 if p_severe / p >= self.severe_share else 1

    def save(self):
        MODEL_PATH.parent.mkdir(exist_ok=True)
        joblib.dump(dict(forest=self.forest, threshold=self.threshold, severe_share=self.severe_share,
                         features=FEATURES), MODEL_PATH, compress=3)

    @classmethod
    def load(cls):
        d = joblib.load(MODEL_PATH)
        if d["features"] != FEATURES:
            raise RuntimeError("Saved model was trained on other features; run: python -m monitoring.model")
        d["forest"].n_jobs = 1          # a handful of rows per tick: threads would only add latency
        return cls(d["forest"], d["threshold"], d["severe_share"])


def evaluate(y, p, flagged, probabilistic=True):
    tp, fp = int((flagged & y).sum()), int((flagged & ~y).sum())
    fn, tn = int((~flagged & y).sum()), int((~flagged & ~y).sum())
    return dict(rows=len(y), positives=int(y.sum()), prevalence=round(float(y.mean()), 4),
                roc_auc=round(float(roc_auc_score(y, p)), 4), pr_auc=round(float(average_precision_score(y, p)), 4),
                brier=round(float(brier_score_loss(y, p)), 4) if probabilistic else None,
                precision=round(tp / max(1, tp + fp), 4), recall=round(tp / max(1, tp + fn), 4),
                false_positive_rate=round(fp / max(1, fp + tn), 4))


def best_f1_threshold(y, p):
    precision, recall, thr = precision_recall_curve(y, p)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-9)
    return float(thr[min(int(np.argmax(f1)), len(thr) - 1)])


def main():
    rows = dataset()
    stamp = lambda d: pd.Timestamp(d, tz=TIMEZONE).timestamp()
    t, y3, X = rows[:, 0], rows[:, 1].astype(int), rows[:, 2:].astype(np.float32)
    y = y3 > 0
    train, test = t < stamp(TRAIN_END), t >= stamp(VALID_END)
    valid = ~train & ~test
    print(f"rows: train {train.sum():,}  valid {valid.sum():,}  test {test.sum():,}", flush=True)

    forest = RandomForestClassifier(n_estimators=120, max_depth=11, min_samples_leaf=40, max_features=0.4,
                                    max_samples=0.5, n_jobs=-1, random_state=42).fit(X[train], y3[train])
    pv = forest.predict_proba(X[valid])
    p = 1 - pv[:, 0]
    threshold = best_f1_threshold(y[valid], p)
    hit = (p >= threshold) & y[valid]
    severe_share = best_f1_threshold(y3[valid][hit] == 2, (pv[:, 2] / np.maximum(p, 1e-9))[hit])
    model = DisruptionModel(forest, threshold, severe_share)
    model.save()

    pt = forest.predict_proba(X[test])
    p, yt, live = 1 - pt[:, 0], y[test], X[test][:, FEATURES.index("live_delay")]
    flagged = p >= threshold
    onset = live < MODERATE_DELAY_S         # not late yet: the part that needs foresight
    severity = np.where(flagged, np.where(pt[:, 2] / np.maximum(p, 1e-9) >= severe_share, 2, 1), 0)
    bins = np.clip((p * 10).astype(int), 0, 9)
    importance = sorted(zip(FEATURES, forest.feature_importances_.round(4).tolist()), key=lambda x: -x[1])
    card = dict(
        question=f"live delay >= {MODERATE_DELAY_S}s at any time in the next {HORIZON_S // 60} min",
        train=f"2019-04 .. {TRAIN_END}", validation=f"{TRAIN_END} .. {VALID_END}", test=f"{VALID_END} .. 2022-12",
        threshold=round(threshold, 4), severe_share=round(severe_share, 4),
        model_size_kb=MODEL_PATH.stat().st_size // 1024,
        test_all=evaluate(yt, p, flagged),
        test_baseline_current_delay=evaluate(yt, live, live >= MODERATE_DELAY_S, False),
        test_onset_only=evaluate(yt[onset], p[onset], flagged[onset]),
        test_onset_baseline_current_delay=evaluate(yt[onset], live[onset], live[onset] >= MODERATE_DELAY_S, False),
        severity_confusion={a: {b: int(((y3[test] == i) & (severity == j)).sum()) for j, b in enumerate(SEVERITIES)}
                            for i, a in enumerate(SEVERITIES)},
        calibration=[dict(predicted=round(float(p[bins == b].mean()), 3), observed=round(float(yt[bins == b].mean()), 3),
                          rows=int((bins == b).sum())) for b in range(10) if (bins == b).any()],
        importance=importance)
    MODEL_CARD.write_text(json.dumps(card, indent=1), encoding="utf-8")
    print(json.dumps(card, indent=1))


if __name__ == "__main__":
    main()
