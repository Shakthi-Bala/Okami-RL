import unittest
from sekirogym.policy_selection import summary,decision


class SelectionTests(unittest.TestCase):
    def test_comparison_uses_the_current_low_hp_cutoff_and_longer_trial(self):
        import json
        from pathlib import Path
        import tempfile
        import time
        from unittest.mock import patch
        from scripts import supervise_tutorial as supervisor
        commands=[]
        class Child:
            pid=123
            def __init__(self,command,**kwargs):
                commands.append(command)
                output=Path(command[command.index('--output')+1])
                (output/'benchmark.json').write_text(json.dumps(dict(completed=False)))
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'best_practice.zip').touch();(folder/'latest.zip').touch()
            state=dict(loss_hp_fraction=.05,max_seconds=90,reward_mode='net-posture')
            with patch.object(supervisor.subprocess,'Popen',Child),patch.object(supervisor,'alive',return_value=False):
                result=supervisor.policy_gate(folder,state,time.time()+3600,folder/'STOP')
            self.assertEqual(result,'inconclusive')
            command=commands[0]
            self.assertEqual(float(command[command.index('--seconds')+1]),60)
            self.assertEqual(float(command[command.index('--loss-hp-fraction')+1]),.05)
            self.assertEqual(command[command.index('--reward-mode')+1],'net-posture')

    def test_bad_lock_or_single_attempt_is_not_a_valid_comparison(self):
        row=dict(controller='a',lock_fraction=1.,lives_taken=0,peak_hp_damage=.1,peak_posture_pressure=.2)
        self.assertIsNone(summary([row],'a'))
        self.assertIsNone(summary([row,dict(row,lock_fraction=.5)],'a'))
        self.assertAlmostEqual(summary([row,row],'a')['pressure'],.2)

    def test_small_noise_retains_policy_and_clear_regression_rolls_back(self):
        base=dict(life_rate=0,pressure=.2)
        self.assertEqual(decision(base,dict(base,pressure=.21)),'retain')
        self.assertEqual(decision(base,dict(base,pressure=.1)),'rollback')
        self.assertEqual(decision(base,dict(base,pressure=.3)),'promote')
        self.assertEqual(decision(base,None),'inconclusive')

    def test_life_milestone_takes_priority_over_partial_damage(self):
        self.assertEqual(decision(dict(life_rate=0,pressure=.8),dict(life_rate=.5,pressure=.1)),'promote')
