import unittest
from sekirogym.control_evidence import verified_guard_blocks,defensive_control_evidence


class ControlEvidenceTests(unittest.TestCase):
    def samples(self):
        return [dict(tick=i,action=3,player=dict(hp=320,posture=120 if i==0 else 110),
                     boss=dict(action_id=3000)) for i in range(6)]

    def test_guard_response_requires_posture_cost_without_delayed_hp_loss(self):
        rows=self.samples()
        self.assertEqual(len(verified_guard_blocks(rows)),1)
        rows[3]['player']['hp']=280
        self.assertEqual(verified_guard_blocks(rows),[])

    def test_incomplete_followup_and_attack_actions_are_not_guard_proof(self):
        self.assertEqual(verified_guard_blocks(self.samples()[:3]),[])
        rows=self.samples();rows[1]['action']=1
        self.assertEqual(verified_guard_blocks(rows),[])

    def test_no_posture_cost_is_not_guard_proof(self):
        rows=self.samples()
        for row in rows:row['player']['posture']=120
        self.assertEqual(verified_guard_blocks(rows),[])

    def test_defense_must_repeat_in_two_trials_of_the_same_kind(self):
        guard=dict(mode='guard',verified_guard_blocks=3)
        deflect=dict(mode='deflect',defensive_posture_events=1)
        self.assertFalse(defensive_control_evidence([guard,deflect])['repeatable_defensive_effect'])
        self.assertTrue(defensive_control_evidence([guard,guard])['repeatable_defensive_effect'])
        self.assertTrue(defensive_control_evidence([deflect,deflect])['repeatable_defensive_effect'])
