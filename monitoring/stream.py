"""Vehicle messages and the per-vehicle state the model scores.

`mission_messages` turns a recorded mission into the message stream a live feed would deliver.
`VehicleState` consumes one message at a time and only ever knows the past. Training and live
scoring both run through it, so the model cannot see different features offline and online.
"""
import math
from collections import deque
from dataclasses import dataclass, replace

import duckdb

from .config import BIN_S, CACHE, TICK_S

LAYOVER_LIMIT_S = 1500      # longer than this between two trips: the vehicle is out of service


@dataclass(frozen=True)
class Message:
    """One vehicle update. `None` means the feed did not contain the field."""
    t: int                      # seconds since local midnight of the service day
    vehicle: str
    route: str
    trip: str | None
    seq: int                    # last stop passed on this trip (-1: not departed yet)
    speed: float | None         # m/s
    still: float | None         # share of the interval spent stationary
    lat: float | None
    lon: float | None
    door: float | None
    kw: float | None
    pax: float | None = None
    stop: str | None = None     # set when a stop was served in this interval
    stop_t: int | None = None

    def but(self, **changes):
        return replace(self, **changes)


class Timetable:
    """Scheduled departure seconds and stop positions per trip."""

    def __init__(self, trips=None):
        con = duckdb.connect()
        where = ""
        if trips is not None:
            where = "WHERE trip IN (SELECT unnest(?))"
        rows = con.execute(f"""
            SELECT trip, any_value(route), any_value(headsign), any_value(shape),
                   list(sec ORDER BY seq), list(stop ORDER BY seq), list(lat ORDER BY seq), list(lon ORDER BY seq)
            FROM '{(CACHE / 'schedule.parquet').as_posix()}' {where} GROUP BY trip""",
                           [list(trips)] if trips is not None else []).fetchall()
        self.trips = {r[0]: dict(route=r[1], headsign=r[2], shape=r[3], secs=r[4], stops=r[5],
                                 lats=r[6], lons=r[7]) for r in rows}

    def secs(self, trip):
        return self.trips[trip]["secs"]


def mission_messages(bins, stops, vehicle):
    """Yield Messages for one mission. `bins`/`stops` are tuples sorted by time.

    bins:  (t, v, still, lat, lon, door, kw)      stops: (t, route, trip, seq, stop, pax, last_seq)
    with t already relative to local midnight.
    """
    n, route, trip, seq, pax = 0, stops[0][1], None, -1, None
    if stops and stops[0][0] - bins[0][0] < LAYOVER_LIMIT_S:
        trip = stops[0][2]
    switch_at = None
    for t, v, still, lat, lon, door, kw in bins:
        served = None
        while n < len(stops) and stops[n][0] < t + BIN_S:
            served = stops[n]
            n += 1
        if served:
            st, route, trip, seq, _, p, last_seq = served
            pax = p if p is not None and not math.isnan(p) else pax
            nxt = stops[n] if n < len(stops) else None
            switch_at = None
            if nxt is None or nxt[2] != trip:       # last recorded stop of this trip
                switch_at = (st + 60, nxt)
        elif switch_at and t >= switch_at[0]:
            nxt = switch_at[1]
            if nxt and nxt[0] - t < LAYOVER_LIMIT_S:
                route, trip, seq = nxt[1], nxt[2], -1
            else:
                trip = None
            switch_at = None if trip else switch_at
        yield Message(t, vehicle, route, trip, seq, v, still, lat, lon, door, kw, pax,
                      served[4] if served else None, served[0] if served else None)


FEATURES = [
    "live_delay", "last_delay", "overdue", "delay_change_1", "delay_change_3", "delay_change_5",
    "since_stop_s", "speed_1min", "speed_5min", "still_2min", "still_5min", "door_2min",
    "kw_2min", "distance_5min", "passengers", "trip_progress", "stops_left", "hour_sin", "hour_cos",
    "weekday", "temp_c", "rain", "snow", "wind_kmh", "data_quality",
]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else math.nan


class VehicleState:
    """Rolling state of one vehicle, updated message by message."""

    WINDOW = 300 // BIN_S

    def __init__(self, vehicle, timetable):
        self.vehicle, self.timetable = vehicle, timetable
        self.recent = deque(maxlen=self.WINDOW)
        self.delays = deque(maxlen=6)
        self.last = self.trip = self.route = self.last_stop_t = None
        self.seq = -1
        self.first_t = None

    def update(self, m):
        self.recent.append(m)
        if self.first_t is None:
            self.first_t = m.t
        self.last = m
        self.route = m.route
        if m.trip is None:
            if self.trip is not None and m.speed is not None and m.stop is None:
                self.trip = None                     # taken out of service
                self.delays.clear()
            return
        if m.trip != self.trip:
            self.trip, self.seq = m.trip, -1
        if m.stop is not None:
            self.seq, self.last_stop_t = m.seq, m.stop_t
            self.delays.append(m.stop_t - self.timetable.secs(m.trip)[m.seq])

    @property
    def in_service(self):
        return self.trip is not None

    def last_delay(self):
        return self.delays[-1] if self.delays else 0

    def overdue(self, now):
        """Seconds past the scheduled departure at the next stop (0 if not yet due)."""
        secs = self.timetable.secs(self.trip)
        # The final stop has no departure, and an early arrival there is normal.
        if self.seq + 1 >= len(secs) - 1:
            return 0
        return max(0, now - secs[self.seq + 1])

    def live_delay(self, now):
        """Delay known right now: at the last stop, or already accrued on the way to the next."""
        if not self.in_service:
            return math.nan
        # Waiting at the terminus absorbs the previous trip's delay.
        return self.overdue(now) if self.seq < 0 else max(self.last_delay(), self.overdue(now))

    def data_quality(self, now):
        """Share of the expected data of the last five minutes that arrived complete."""
        fresh = [m for m in self.recent if m.t > now - 300]
        if not fresh:
            return 0.0
        complete = sum((m.lat is not None) + (m.speed is not None) + (m.trip is not None) for m in fresh) / 3
        expected = min(self.WINDOW, (now - self.first_t) // BIN_S + 1)      # a new vehicle has no history yet
        return min(1.0, complete / expected)

    def features(self, now, weekday, weather):
        rec = list(self.recent)
        one, two = rec[-6:], rec[-12:]
        d = self.delays
        change = lambda k: d[-1] - d[-1 - k] if len(d) > k else 0
        n_stops = len(self.timetable.secs(self.trip))
        angle = 2 * math.pi * (now % 86400) / 86400
        speeds = [m.speed for m in rec if m.speed is not None]
        temp, rain, snow, wind = weather
        return [
            self.live_delay(now), self.last_delay(), self.overdue(now), change(1), change(3), change(5),
            now - self.last_stop_t if self.last_stop_t is not None else math.nan,
            mean([m.speed for m in one]), mean(speeds), mean([m.still for m in two]),
            mean([m.still for m in rec]), mean([m.door for m in two]), mean([m.kw for m in two]),
            sum(speeds) * BIN_S, rec[-1].pax if rec[-1].pax is not None else math.nan,
            (self.seq + 1) / n_stops, n_stops - self.seq - 1, math.sin(angle), math.cos(angle),
            weekday, temp, rain, snow, wind, self.data_quality(now),
        ]


def is_tick(t):
    return t % TICK_S == 0
