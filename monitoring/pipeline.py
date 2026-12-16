"""Connects both layers: messages -> random forest -> monitor + hindsight -> agent."""
import time
from collections import defaultdict

from .config import HORIZON_S, RuleConfig
from .model import weather_at
from .rules import Hindsight, Monitor, Prediction
from .stream import VehicleState, is_tick


class RealtimePipeline:
    """Feed it all messages of a 10 s step with `step`. Nothing in here knows about the simulation.

    `feature_hook(row, vehicle, t, repaired_at)` sits between feature state and model. It exists so that
    faults in the model input can be simulated without touching the raw data the monitor relies on.
    """

    def __init__(self, vehicles, timetable, geometry, model, midnights, weekday, weather,
                 config=RuleConfig(), feature_hook=None):
        self.timetable, self.geometry, self.model = timetable, geometry, model
        self.midnights, self.weekday, self.weather = midnights, weekday, weather
        self.states = {v: VehicleState(v, timetable) for v in vehicles}
        self.hindsight = Hindsight(HORIZON_S, config.perf_window_s)
        self.monitor = Monitor(self.states, geometry, self.hindsight, config)
        self.agent = None
        self.feature_hook = feature_hook
        self.log = defaultdict(list)            # raw messages, as received
        self.scored = defaultdict(list)         # (t, model input, probability)
        self.settled, self.latency_ms = [], []
        self.repaired = {}                      # vehicle -> time its feature state was last rebuilt

    def step(self, now, messages):
        """-> None between ticks, else dict(predictions, triggers, settled)."""
        for m in messages:
            self.log[m.vehicle].append(m)
            self.states[m.vehicle].update(m)
            self.monitor.on_message(m)
        if not is_tick(now):
            return None
        started = time.perf_counter()
        active = [v for v, s in self.states.items() if s.in_service and s.delays]
        rows = [self.states[v].features(now, *self.context(v, now)) for v in active]
        if self.feature_hook:
            rows = [self.feature_hook(r, v, now, self.repaired.get(v)) for r, v in zip(rows, active)]
        scores = self.model.score(rows) if rows else []
        predictions = [Prediction(now, v, self.states[v].route, p, s) for v, (p, s) in zip(active, scores)]
        self.latency_ms.append((time.perf_counter() - started) * 1000)
        for row, p in zip(rows, predictions):
            self.scored[p.vehicle].append((now, row, p.p))
            self.hindsight.add(p, self.monitor.trusted_delay(p.vehicle, now))
        settled = self.hindsight.mature(now)
        self.settled += settled
        triggers = self.monitor.check(now, predictions)
        if self.agent:
            for t in triggers:
                self.agent.handle(t)
            self.agent.follow_up(now)
        return dict(predictions=predictions, triggers=triggers, settled=settled)

    def apply_action(self, name, vehicles, now):
        if name != "rebuild_features":
            raise ValueError(f"unknown action {name}")
        for v in vehicles:
            state = VehicleState(v, self.timetable)
            for m in self.log[v]:
                state.update(m)
            self.states[v] = state              # the monitor shares this dict
            self.repaired[v] = now

    # --- context for features and for the agent --------------------------------------------------
    def context(self, vehicle, t):
        return self.weekday[vehicle], weather_at(self.weather, self.midnights[vehicle] + t)

    def weather_phrase(self, vehicle, t):
        w = self.weather.get((self.midnights[vehicle] + t) // 3600)
        return w[4] if w else None

    def headsign(self, vehicle):
        trip = self.states[vehicle].trip
        return self.timetable.trips[trip]["headsign"] if trip else None

    def next_stops(self, vehicle, n=3):
        s = self.states[vehicle]
        return self.timetable.trips[s.trip]["stops"][s.seq + 1:s.seq + 1 + n] if s.trip else []
