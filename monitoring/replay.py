"""Simulation input: recorded missions replayed as one fleet, plus labelled synthetic faults.

ZTBus contains two instrumented buses, so "several vehicles on one route" never happens in the
raw data. The replay overlays missions from different 2022 weekdays at the same time of day:
every vehicle is real telemetry, only the fact that they run on the same morning is constructed.

The faults below are synthetic. The monitoring system is never told about them; the list is used
only afterwards, to check whether it found them.
"""
import math
from dataclasses import dataclass, field

import duckdb
import numpy as np

from .config import BIN_S, CACHE
from .data import haversine_m
from .model import load_mission
from .stream import FEATURES, mission_messages

# All missions are from 2022, i.e. the model has never seen them.
FLEET = {
    "83-1": "B183_2022-03-17_05-09-53_2022-03-17_19-18-40",
    "83-2": "B208_2022-04-07_04-17-03_2022-04-07_18-12-30",
    "83-3": "B183_2022-09-22_03-47-37_2022-09-22_18-43-59",
    "83-4": "B208_2022-11-25_05-22-27_2022-11-25_18-40-39",
    "83-5": "B208_2022-06-28_03-57-48_2022-06-28_17-19-04",
    "83-6": "B208_2022-05-18_03-53-54_2022-05-18_18-39-30",
    "33-1": "B183_2022-10-12_03-20-02_2022-10-12_21-35-58",
    "33-2": "B183_2022-05-30_03-00-54_2022-05-30_17-21-51",
    "33-3": "B183_2022-10-07_02-51-34_2022-10-07_10-56-08",
    "72-1": "B183_2022-08-15_03-26-03_2022-08-15_23-03-22",
    "72-2": "B183_2022-11-15_04-42-29_2022-11-15_22-01-59",
    "72-3": "B208_2022-07-29_02-50-57_2022-07-29_18-56-18",
}
START, END = 7 * 3600, 9 * 3600 + 1800
WARMUP = 20 * 60


def hm(text):
    h, m = text.split(":")
    return int(h) * 3600 + int(m) * 60


@dataclass(frozen=True)
class Fault:
    id: str
    kind: str               # road_block | gps_jump | stale | missing | detour | features_zero | features_bias | features_flicker
    start: int
    end: int
    vehicles: tuple = ()    # empty for a road block: whoever drives into it
    truth: str = ""         # root cause the agent should arrive at
    label: str = ""
    params: dict = field(default_factory=dict)

    def hits(self, vehicle, t):
        return self.start <= t < self.end and (not self.vehicles or vehicle in self.vehicles)


FAULTS = (
    Fault("F1", "gps_jump", hm("07:14"), hm("07:17"), ("83-3",), "gps_fault", "GPS receiver jumps 2 km away"),
    Fault("F2", "road_block", hm("07:28"), hm("07:44"), (), "road_disruption", "Road blocked at Hardplatz",
          dict(lat=47.3822, lon=8.5140, radius=260)),
    Fault("F3", "stale", hm("08:00"), hm("08:07"), ("72-1",), "feed_problem", "Vehicle stops transmitting"),
    Fault("F4", "missing", hm("08:08"), hm("08:15"), ("33-1",), "missing_data", "Messages arrive without position or trip"),
    Fault("F5", "detour", hm("08:17"), hm("08:25"), ("83-4",), "route_diversion", "Vehicle leaves its route"),
    Fault("F6", "features_zero", hm("08:22"), hm("08:56"), tuple(v for v in FLEET if v[:2] in ("33", "83")),
          "model_input_error", "Delay features freeze at zero for routes 33 and 83"),
    Fault("F7", "features_bias", hm("09:00"), hm("09:10"), ("72-3",), "model_input_error",
          "Delay features inflated for one vehicle"),
    Fault("F8", "features_flicker", hm("09:08"), hm("09:22"), ("83-1",), "model_input_error",
          "Delay features corrupted intermittently"),
)

# A traffic bulletin that belongs to the synthetic road block, published with a realistic lag.
BULLETINS = [dict(t=hm("07:37"), end=hm("07:50"), source="Simulated operator bulletin", synthetic=True,
                  routes=["33", "72", "83"], place="Hardplatz", lat=47.3822, lon=8.5140,
                  text="Collision at Hardplatz, road blocked in both directions. Expect delays on 33, 72 and 83.")]


def move(lat, lon, east_m, north_m):
    return lat + north_m / 111320, lon + east_m / (111320 * math.cos(math.radians(lat)))


def degrade_feed(m, faults):
    """Apply data faults to one outgoing message; None means it never arrives."""
    for f in faults:
        if not f.hits(m.vehicle, m.t):
            continue
        if f.kind == "stale":
            return None
        if f.kind == "missing":
            m = m.but(lat=None, lon=None, trip=None, speed=None, still=None, door=None, kw=None, stop=None, stop_t=None)
        elif f.kind == "gps_jump" and m.lat is not None:
            lat, lon = move(m.lat, m.lon, 1500, 1400)
            m = m.but(lat=lat, lon=lon)
        elif f.kind == "detour" and m.lat is not None:
            shift = 550 * math.sin(math.pi * (m.t - f.start) / (f.end - f.start))
            lat, lon = move(m.lat, m.lon, shift * 0.6, -shift * 0.8)
            m = m.but(lat=lat, lon=lon)
    return m


def corrupt_features(row, vehicle, t, repaired_at, faults):
    """Apply model-input faults: the raw feed stays correct, the model sees something else.

    Rebuilding the feature state cures the fault that was active then, not later ones.
    """
    for f in faults:
        if not f.kind.startswith("features") or not f.hits(vehicle, t):
            continue
        if repaired_at is not None and repaired_at >= f.start:
            continue
        row = list(row)
        for name in ("live_delay", "last_delay", "overdue"):
            i = FEATURES.index(name)
            if f.kind == "features_zero":
                row[i] = 0
            elif f.kind == "features_bias" or (t - f.start) // 60 % 2 == 0:
                row[i] = max(row[i], 0) + 420
    return row


def vehicle_stream(vehicle, bins, stops, faults):
    """Messages of one vehicle. A road block holds the bus and shifts everything after it."""
    blocks = [f for f in faults if f.kind == "road_block"]
    shift, held = 0, set()
    for m in mission_messages(bins, stops, vehicle):
        # Lost time is recovered only by shortening the layover before the next departure.
        if shift and m.seq < 0 and m.stop is None and (m.still or 0) > 0.9:
            shift -= BIN_S
            continue
        t = m.t + shift
        for f in blocks:
            if f.id in held or not f.start <= t < f.end or m.lat is None or m.trip is None:
                continue
            if haversine_m(m.lat, m.lon, f.params["lat"], f.params["lon"]) < f.params["radius"]:
                held.add(f.id)
                while t < f.end + 20 * (sum(map(ord, vehicle)) % 4):    # released one after another
                    yield m.but(t=t, speed=0.0, still=1.0, door=0.0, stop=None, stop_t=None)
                    t += BIN_S
                    shift += BIN_S
        yield m.but(t=t, stop_t=None if m.stop_t is None else m.stop_t + shift)


def build_streams(fleet=FLEET, faults=FAULTS, start=START - WARMUP, end=END):
    """-> {t: [Message, ...]} in arrival order, and {vehicle: midnight unix time}."""
    con, by_time, midnights = duckdb.connect(), {}, {}
    for vehicle, mission in fleet.items():
        data = load_mission(con, mission)
        if data is None:
            raise RuntimeError(f"{mission} is not in data/cache; run: python -m monitoring.data")
        midnights[vehicle], bins, stops = data
        for m in vehicle_stream(vehicle, bins, stops, faults):
            if start <= m.t <= end:
                m = degrade_feed(m, faults)
                if m is not None:
                    by_time.setdefault(m.t, []).append(m)
    return by_time, midnights


class RouteGeometry:
    """Distance of a GPS position from the planned path of its trip."""

    def __init__(self, timetable, trips):
        self.by_trip = {t: timetable.trips[t]["shape"] for t in trips}
        rows = duckdb.connect().execute(f"""
            SELECT shape, list(lat ORDER BY n), list(lon ORDER BY n) FROM '{(CACHE / 'shapes.parquet').as_posix()}'
            WHERE shape IN (SELECT unnest(?)) GROUP BY shape""", [sorted(set(self.by_trip.values()))]).fetchall()
        self.k = 111320 * math.cos(math.radians(47.38))
        self.shapes = {s: np.column_stack([np.array(lon) * self.k, np.array(lat) * 111320]) for s, lat, lon in rows}
        self.latlon = {s: list(zip(lat, lon)) for s, lat, lon in rows}

    def distance(self, trip, lat, lon):
        line = self.shapes.get(self.by_trip.get(trip))
        if line is None or len(line) < 2:
            return None
        p, a, d = np.array([lon * self.k, lat * 111320]), line[:-1], np.diff(line, axis=0)
        u = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        return float(np.sqrt((((a + u[:, None] * d) - p) ** 2).sum(1).min()))
