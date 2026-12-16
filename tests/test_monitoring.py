"""Rule, hindsight and streaming tests on small synthetic inputs. They need neither data nor a model.

    python -m unittest discover tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from monitoring.config import RuleConfig
from monitoring.data import match_run
from monitoring.rules import RULES, Hindsight, Monitor, Prediction
from monitoring.stream import Message, VehicleState, mission_messages

T0 = 8 * 3600
STOPS = ["A", "B", "C", "D", "E", "F", "G", "H"]


class FakeTimetable:
    """One trip per vehicle: a stop every 20 minutes starting at T0, so delays are easy to control."""
    trips = {}

    def secs(self, trip):
        return [T0 + 1200 * k for k in range(len(STOPS))]


class FakeGeometry:
    off = 0

    def distance(self, trip, lat, lon):
        return self.off


class World:
    """Drives the monitor tick by tick with scripted delays and predictions."""

    def __init__(self, vehicles=("a", "b", "c"), **config):
        self.states = {v: VehicleState(v, FakeTimetable()) for v in vehicles}
        self.hindsight = Hindsight(600, 2400)
        self.geometry = FakeGeometry()
        self.monitor = Monitor(self.states, self.geometry, self.hindsight, RuleConfig(**config))
        self.t, self.fired = T0, []
        for v in vehicles:
            self.send(v, stop="A", stop_t=T0)

    def send(self, v, **changes):
        m = Message(self.t, v, "83", "trip", 0, 5.0, 0.0, 47.38, 8.51, 0.0, 50.0).but(**changes)
        self.states[v].update(m)
        self.monitor.on_message(m)

    def run(self, seconds, delays, severity, p=None, send=None):
        for _ in range(0, seconds, 30):
            for _ in range(3):
                self.t += 10
                for v in self.states:
                    self.send(v, **(send or {}).get(v, {})) if (send or {}).get(v, {}) is not None else None
            for v, d in delays.items():
                self.states[v].delays.append(d)
            predictions = []
            for v in self.states:
                s = severity(v, self.t) if callable(severity) else severity.get(v, 0)
                predictions.append(Prediction(self.t, v, "83", p if p is not None else (0.8 if s else 0.1), s))
            for x in predictions:
                self.hindsight.add(x, self.monitor.trusted_delay(x.vehicle, self.t))
            self.hindsight.mature(self.t)
            self.fired += self.monitor.check(self.t, predictions)
        return {t.rule for t in self.fired}


class Rules(unittest.TestCase):
    def test_normal_service_is_silent(self):
        w = World()
        self.assertEqual(w.run(1100, dict(a=20, b=40, c=0), {}), set())

    def test_t1_false_positive(self):
        self.assertEqual(World().run(300, dict(a=10), dict(a=1)), {"T1"})

    def test_t2_needs_several_vehicles(self):
        self.assertNotIn("T2", World().run(600, dict(a=250), {}))
        self.assertIn("T2", World().run(600, dict(a=250, b=250), {}))

    def test_t3_instability(self):
        self.assertIn("T3", World().run(600, dict(a=120), lambda v, t: int(v == "a" and t // 60 % 2)))

    def test_t4_missing(self):
        blank = dict(lat=None, lon=None, speed=None, still=None, trip=None)
        self.assertIn("T4", World().run(120, {}, {}, send=dict(a=blank)))

    def test_t5_stale(self):
        rules = World().run(180, {}, {}, send=dict(a=None))
        self.assertIn("T5", rules)
        self.assertNotIn("T4", rules)

    def test_t6_jump(self):
        w = World()
        w.run(60, {}, {})
        self.assertIn("T6", w.run(30, {}, {}, send=dict(a=dict(lat=47.40))))

    def test_t7_route_deviation(self):
        w = World()
        w.geometry.off = 400
        self.assertEqual(w.run(120, {}, {}), {"T7", "T12"})         # all three at once: also correlated

    def test_t8_severity(self):
        self.assertIn("T8", World().run(120, dict(a=500), {}))
        self.assertNotIn("T8", World().run(120, dict(a=200), {}))       # one class apart is tolerated

    def test_t9_premature_resolution(self):
        w = World()
        w.run(120, dict(a=250), dict(a=1))
        self.assertIn("T9", w.run(120, dict(a=250), {}))

    def test_t10_late_detection(self):
        self.assertIn("T10", World().run(300, dict(a=250), {}))
        self.assertNotIn("T10", World().run(300, dict(a=250), dict(a=1)))

    def test_t11_performance(self):
        config = dict(perf_min_labels=20, perf_min_positives=10)
        self.assertIn("T11", World(**config).run(1100, dict(a=250, b=250), {}))
        self.assertNotIn("T11", World(**config).run(1100, dict(a=250, b=250), dict(a=1, b=1)))

    def test_t12_correlation(self):
        self.assertIn("T12", World().run(60, dict(a=250, b=250, c=250), dict(a=1, b=1, c=1)))
        self.assertNotIn("T12", World().run(60, dict(a=250, b=250), dict(a=1, b=1)))

    def test_t13_confident_without_data(self):
        blank = dict(lat=None, lon=None, speed=None, still=None, trip=None)
        self.assertIn("T13", World().run(240, {}, {}, p=0.02, send=dict(a=blank)))

    def test_cooldown_and_trigger_content(self):
        w = World()
        w.run(800, dict(a=10), dict(a=1))
        self.assertEqual(len(w.fired), 1)
        t = w.fired[0].as_dict()
        self.assertEqual((t["routes"], t["vehicles"], t["name"]), (["83"], ["a"], RULES["T1"][0]))
        self.assertIn("a", t["prediction"])


class HindsightTest(unittest.TestCase):
    def test_prediction_is_judged_by_what_followed(self):
        h = Hindsight(600, 2400)
        for k in range(21):
            t = k * 30
            h.add(Prediction(t, "a", "83", 0.9 if k == 0 else 0.1, int(k == 0)), 200 if t == 600 else 0)
        self.assertEqual(h.mature(599), [])                 # the horizon is not over yet
        first = h.mature(600)
        self.assertEqual([(s["t"], s["result"]) for s in first], [(0, "tp")])

    def test_no_evidence_means_no_verdict(self):
        h = Hindsight(600, 2400)
        h.add(Prediction(0, "a", "83", 0.9, 1), None)
        self.assertEqual(h.mature(600), [])
        self.assertEqual(h.total["unknown"], 1)


class Streaming(unittest.TestCase):
    def test_delay_grows_while_waiting_for_the_next_stop(self):
        w = World(vehicles=("a",))
        self.assertEqual(w.states["a"].live_delay(T0 + 1100), 0)
        self.assertEqual(w.states["a"].live_delay(T0 + 1500), 300)

    def test_messages_do_not_reveal_future_stops(self):
        bins = [(t, 5.0, 0.0, 47.0, 8.0, 0.0, 1.0) for t in range(0, 200, 10)]
        stops = [(25, "83", "x", 0, "A", 3.0, 0), (125, "83", "x", 1, "B", 4.0, 0)]
        seqs = [m.seq for m in mission_messages(bins, stops, "a")]
        self.assertEqual(seqs[:2], [-1, -1])
        self.assertEqual((seqs[2], seqs[11], seqs[12]), (0, 0, 1))

    def test_trip_matching_prefers_late_over_early(self):
        trip = lambda name, start: dict(id=name, names=STOPS, secs=[start + 60 * k for k in range(8)])
        events = [(1000 + 200 + 60 * k, s, 0) for k, s in enumerate(STOPS)]
        match, hits = match_run(events, 0, [trip("late", 1000), trip("early", 1350)])
        self.assertEqual((match["id"], len(hits)), ("late", 8))


if __name__ == "__main__":
    unittest.main()
