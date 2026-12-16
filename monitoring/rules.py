"""Layer 2: rule-based monitoring of the model and of the data it is fed.

The monitor never looks inside the model. It compares predictions with operational evidence
(timetable, stop events, GPS, message age) and raises triggers T1-T13.
"""
from collections import Counter, defaultdict, deque
from dataclasses import asdict, dataclass, field

from .config import RuleConfig
from .data import haversine_m
from .model import outcome

RULES = {
    "T1": ("Potential false positive", "Disruption predicted while the vehicle is demonstrably on time"),
    "T2": ("Potential false negative", "Normal service predicted while several vehicles are abnormally late"),
    "T3": ("Prediction instability", "Too many status changes within the time window"),
    "T4": ("Missing data", "Position or trip data missing beyond the accepted duration"),
    "T5": ("Stale data", "Newest vehicle message is older than permitted"),
    "T6": ("Implausible movement", "GPS movement violates physical limits"),
    "T7": ("Route deviation", "Vehicle is off its planned path"),
    "T8": ("Severity mismatch", "Predicted severity contradicts the observed delay"),
    "T9": ("Premature resolution", "Model returned to normal while the abnormal delay persists"),
    "T10": ("Delayed detection", "Model needed longer than permitted to flag an abnormal delay"),
    "T11": ("Performance degradation", "Precision, recall or false-positive rate crossed its limit in hindsight"),
    "T12": ("Correlated anomalies", "Several vehicles became abnormal at the same time"),
    "T13": ("Confidence anomaly", "High confidence despite incomplete input data"),
}


@dataclass
class Prediction:
    t: int
    vehicle: str
    route: str
    p: float
    severity: int               # 0 normal, 1 moderate, 2 severe

    @property
    def disrupted(self):
        return self.severity > 0

    @property
    def confidence(self):
        return max(self.p, 1 - self.p)


@dataclass
class Trigger:
    """Everything the agent needs to start: route, time, prediction, data and the violated rule."""
    id: str
    rule: str
    t: int
    routes: list
    vehicles: list
    prediction: dict
    data: dict
    name: str = field(init=False)
    violated: str = field(init=False)

    def __post_init__(self):
        self.name, self.violated = RULES[self.rule]

    def as_dict(self):
        return asdict(self)


class Hindsight:
    """Scores every prediction once its ten-minute horizon has passed and the outcome is known."""

    def __init__(self, horizon_s, window_s):
        self.horizon, self.window = horizon_s, window_s
        self.pending = defaultdict(deque)           # vehicle -> predictions waiting for their outcome
        self.observed = defaultdict(deque)          # vehicle -> (t, live delay), trusted values only
        self.scored = deque()                       # (t of the prediction, tp/fp/fn/tn, vehicle)
        self.total = dict(tp=0, fp=0, fn=0, tn=0, unknown=0)

    def add(self, prediction, live_delay):
        self.pending[prediction.vehicle].append(prediction)
        if live_delay is not None:
            self.observed[prediction.vehicle].append((prediction.t, live_delay))

    def mature(self, now):
        """Settle all predictions whose horizon ended by `now`; return the newly settled ones."""
        settled = []
        for vehicle, queue in self.pending.items():
            seen = self.observed[vehicle]
            while queue and queue[0].t + self.horizon <= now:
                p = queue.popleft()
                while seen and seen[0][0] <= p.t:
                    seen.popleft()
                delays = [d for t, d in seen if t <= p.t + self.horizon]
                if len(delays) < self.horizon / 30 / 2:         # vehicle left service or feed was down
                    self.total["unknown"] += 1
                    continue
                actual = outcome(delays)
                key = ("t" if p.disrupted == (actual > 0) else "f") + ("p" if p.disrupted else "n")
                self.total[key] += 1
                self.scored.append((p.t, key, vehicle))
                settled.append(dict(t=p.t, vehicle=vehicle, p=p.p, result=key, actual=actual))
        while self.scored and self.scored[0][0] < now - self.horizon - self.window:
            self.scored.popleft()
        return settled

    @staticmethod
    def rates(c):
        div = lambda a, b: a / b if b else None
        return dict(n=sum(c[k] for k in ("tp", "fp", "fn", "tn")), positives=c["tp"] + c["fn"],
                    precision=div(c["tp"], c["tp"] + c["fp"]), recall=div(c["tp"], c["tp"] + c["fn"]),
                    fpr=div(c["fp"], c["fp"] + c["tn"]))

    def rolling(self):
        c = dict.fromkeys(("tp", "fp", "fn", "tn"), 0)
        for _, key, _ in self.scored:
            c[key] += 1
        return self.rates(c)

    def main_offenders(self, limit=4):
        """Vehicles behind a substantial part (>= 15 %) of the recent errors."""
        wrong = Counter(v for _, key, v in self.scored if key in ("fp", "fn"))
        return [v for v, n in wrong.most_common(limit) if n >= 0.15 * wrong.total()]

    def overall(self):
        return self.rates(self.total) | self.total


class VehicleWatch:
    """What the monitor remembers about one vehicle."""

    def __init__(self):
        self.fp_since = self.fn_since = self.missing_since = self.offroute_since = None
        self.late_since = self.detected = self.resolved_at = self.mismatch_since = None
        self.status = None
        self.flips = deque()
        self.fix = None             # last valid (t, lat, lon)
        self.jump = None            # (t, implied speed, metres)
        self.route_distance = None


def since(active, start, now):
    """Start time of an uninterrupted condition, or None when it does not hold."""
    return (start if start is not None else now) if active else None


class Monitor:
    def __init__(self, states, geometry, hindsight, config=RuleConfig()):
        self.states, self.geometry, self.hindsight, self.c = states, geometry, hindsight, config
        self.watch = defaultdict(VehicleWatch)
        self.predictions = {}
        self.fired = {}                     # (rule, subject) -> time of the last trigger
        self.abnormal = deque()             # (t, vehicle, reason) for correlation
        self.count = 0

    # --- input -----------------------------------------------------------------------------
    def on_message(self, m):
        w = self.watch[m.vehicle]
        missing = m.lat is None or m.speed is None
        w.missing_since = since(missing, w.missing_since, m.t)
        if m.lat is None:
            return
        if w.fix:
            dt, metres = m.t - w.fix[0], haversine_m(w.fix[1], w.fix[2], m.lat, m.lon)
            if 0 < dt <= 60 and metres / dt > self.c.max_speed_ms and metres > self.c.max_jump_m:
                w.jump = (m.t, metres / dt, metres)
        w.fix = (m.t, m.lat, m.lon)
        state = self.states[m.vehicle]
        on_trip = m.trip and 0 <= state.seq < len(state.timetable.secs(m.trip)) - 2 and state.trip == m.trip
        w.route_distance = self.geometry.distance(m.trip, m.lat, m.lon) if on_trip else None
        off = w.route_distance is not None and w.route_distance > self.c.max_route_distance_m
        w.offroute_since = since(off, w.offroute_since, m.t)

    def trusted_delay(self, vehicle, now):
        """Operational evidence, or None when the feed cannot support a statement."""
        s = self.states[vehicle]
        if not s.in_service or s.last is None or now - s.last.t > 60 or self.watch[vehicle].missing_since is not None:
            return None
        return s.live_delay(now)

    # --- rules -----------------------------------------------------------------------------
    def check(self, now, predictions):
        """Evaluate all rules for one tick. `predictions`: the vehicles scored at `now`."""
        self.predictions = {p.vehicle: p for p in predictions}
        out = []
        for v, s in self.states.items():
            if s.last is not None and s.in_service:
                self._vehicle_rules(now, v, s, self.predictions.get(v), out)
        self._route_rules(now, out)
        self._performance(now, out)
        self._correlation(now, out)
        return out

    def _fire(self, out, rule, now, vehicles, data, subject=None):
        key = (rule, subject or tuple(sorted(vehicles)))
        if now - self.fired.get(key, -10**9) < self.c.cooldown_s:
            return
        self.fired[key] = now
        self.count += 1
        shown = {v: dict(p=round(self.predictions[v].p, 3), severity=self.predictions[v].severity)
                 for v in vehicles if v in self.predictions}
        out.append(Trigger(f"TR-{self.count:03d}", rule, now, sorted({self.states[v].route for v in vehicles}),
                           sorted(vehicles), shown, data))
        if len(vehicles) == 1:
            self.abnormal.append((now, vehicles[0], rule))

    def _vehicle_rules(self, now, v, s, p, out):
        c, w = self.c, self.watch[v]
        delay, quality = self.trusted_delay(v, now), s.data_quality(now)

        age = now - s.last.t
        if age > c.stale_after_s:
            self._fire(out, "T5", now, [v], dict(message_age_s=age, limit_s=c.stale_after_s))
        if w.missing_since is not None and now - w.missing_since >= c.missing_after_s:
            self._fire(out, "T4", now, [v], dict(missing_for_s=now - w.missing_since, limit_s=c.missing_after_s))
        if w.jump and now - w.jump[0] <= 60:
            self._fire(out, "T6", now, [v], dict(implied_speed_kmh=round(w.jump[1] * 3.6), jump_m=round(w.jump[2]),
                                                 odometer_kmh=round((s.last.speed or 0) * 3.6)))
        if (w.offroute_since is not None and now - w.offroute_since >= c.route_deviation_s
                and not (w.jump and now - w.jump[0] < 600)):
            self._fire(out, "T7", now, [v], dict(distance_m=round(w.route_distance or 0), limit_m=c.max_route_distance_m,
                                                 for_s=now - w.offroute_since))
        if p is None:
            return
        if p.confidence >= c.high_confidence and quality < c.poor_quality:
            self._fire(out, "T13", now, [v], dict(confidence=round(p.confidence, 3), data_quality=round(quality, 2)))

        if w.status is not None and p.disrupted != w.status:
            w.flips.append(now)
            w.resolved_at = now if not p.disrupted else None
        w.status = p.disrupted
        while w.flips and w.flips[0] < now - c.flip_window_s:
            w.flips.popleft()
        if len(w.flips) > c.max_flips:
            self._fire(out, "T3", now, [v], dict(changes=len(w.flips), limit=c.max_flips, window_s=c.flip_window_s))

        late = delay is not None and delay >= c.abnormal_delay_s
        evidence = dict(observed_delay_s=None if delay is None else round(delay), p=round(p.p, 3))
        w.fp_since = since(p.disrupted and delay is not None and delay < c.normal_delay_s, w.fp_since, now)
        if w.fp_since is not None and now - w.fp_since >= c.persistence_s:
            self._fire(out, "T1", now, [v], evidence | dict(for_s=now - w.fp_since))

        gap = delay is not None and abs(p.severity - outcome([delay])) >= c.severity_gap
        w.mismatch_since = since(gap, w.mismatch_since, now)
        if w.mismatch_since is not None and now - w.mismatch_since >= 60:
            self._fire(out, "T8", now, [v], evidence | dict(predicted_severity=p.severity, observed_severity=outcome([delay])))

        if late and w.resolved_at is not None and now - w.resolved_at >= c.resolution_grace_s:
            self._fire(out, "T9", now, [v], evidence | dict(resolved_for_s=now - w.resolved_at))
            w.resolved_at = None

        if late and w.late_since is None:
            self.abnormal.append((now, v, "delay"))
            w.detected = False
        if delay is not None:
            w.late_since = since(late, w.late_since, now)
        if w.late_since is not None and not w.detected:
            if p.disrupted:
                w.detected = True
            elif now - w.late_since > c.max_detection_latency_s:
                self._fire(out, "T10", now, [v], evidence | dict(undetected_for_s=now - w.late_since,
                                                                 limit_s=c.max_detection_latency_s))
        w.fn_since = since(late and not p.disrupted, w.fn_since, now)

    def _route_rules(self, now, out):
        missed = defaultdict(list)
        for v, s in self.states.items():
            start = self.watch[v].fn_since
            if s.in_service and v in self.predictions and start is not None and now - start >= self.c.persistence_s:
                missed[s.route].append(v)
        for route, vehicles in missed.items():
            if len(vehicles) >= self.c.min_delayed_vehicles:
                delays = {v: round(self.states[v].live_delay(now)) for v in vehicles}
                self._fire(out, "T2", now, vehicles, dict(observed_delays_s=delays), subject=route)

    def _performance(self, now, out):
        r, c = self.hindsight.rolling(), self.c
        if r["n"] < c.perf_min_labels or r["positives"] < c.perf_min_positives:
            return
        broken = {k: round(r[k], 3) for k, bad in (
            ("precision", r["precision"] is not None and r["precision"] < c.min_precision),
            ("recall", r["recall"] is not None and r["recall"] < c.min_recall),
            ("fpr", r["fpr"] is not None and r["fpr"] > c.max_false_positive_rate)) if bad}
        if broken:
            self._fire(out, "T11", now, self.hindsight.main_offenders(), dict(violated=broken, labels=r["n"]), subject="model")

    def _correlation(self, now, out):
        while self.abnormal and self.abnormal[0][0] < now - self.c.correlation_window_s:
            self.abnormal.popleft()
        vehicles = {v: why for _, v, why in self.abnormal if self.states[v].in_service}
        if len(vehicles) >= self.c.correlated_vehicles:
            self._fire(out, "T12", now, list(vehicles), dict(reasons=vehicles, window_s=self.c.correlation_window_s),
                       subject="fleet")
