import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import probe_perilous as probe


class ProbeConditionTests(unittest.TestCase):
    def test_default_conditions_parse(self):
        for c in probe.DEFAULT_CONDITIONS:
            kind, delay = probe.parse_condition(c)
            self.assertGreaterEqual(delay, 0)

    def test_unknown_response_rejected(self):
        with self.assertRaises(ValueError):
            probe.parse_condition('mikiri@.4')

    def test_conditions_rotate_evenly(self):
        p = probe.Prober.__new__(probe.Prober)
        p.conditions = ['idle@0', 'deflect@.4', 'jump@.4']
        p.counts = {(a, c): 0 for a in (3007, 3065) for c in p.conditions}
        order = []
        for _ in range(6):
            c = p._next_condition(3007); order.append(c); p.counts[3007, c] += 1
        self.assertEqual(order, p.conditions * 2)
        self.assertEqual(p._next_condition(3065), 'idle@0')   # each attack rotates on its own

    def test_responses_send_expected_inputs(self):
        events = []

        class Pad:
            def move(self, x, y): events.append(('move', x, y))
            def tap(self, b, *a): events.append(('tap', b))
            def press(self, b): events.append(('press', b))

        probe.respond(Pad(), 'dodge_left'); probe.respond(Pad(), 'deflect'); probe.respond(Pad(), 'hold_guard')
        self.assertEqual(events, [('move', -1., 0.), ('tap', 'dodge'), ('tap', 'guard'), ('press', 'guard')])


if __name__ == '__main__':
    unittest.main()
