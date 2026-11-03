import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from scripts.supervise_tutorial import metrics
from scripts import supervise_tutorial as supervisor


class MetricsTests(unittest.TestCase):
    def test_explicit_final_candidate_selection_can_test_actual_continuation(self):
        folder=Path('runs/test')
        state=dict(evaluation_candidate='preserved_seed.zip',last_tested_candidate='tested.zip')
        self.assertEqual(supervisor.evaluation_candidate(folder,state),'preserved_seed.zip')
        self.assertEqual(supervisor.evaluation_candidate(folder,state,True),str(folder/'latest.zip'))

    def test_missing_header_and_partial_record_do_not_crash_supervision(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'episodes.csv').write_text('100,1,loss,-5,20,2,0x123,20,0\n'
                                             '102,2,win,5,30,3,0x123,50,2\n103,3,loss')
            self.assertEqual(metrics(folder),dict(episodes=2,practice_wins=1,first_life_episodes=1,checkpoint_steps=0))

    def test_seed_placeholder_cannot_hide_last_tested_candidate_after_rollback(self):
        folder=Path('runs/test')
        state=dict(initial_checkpoint='seed.zip',evaluation_candidate='seed.zip',last_tested_candidate='tested.zip')
        self.assertEqual(supervisor.evaluation_candidate(folder,state),'tested.zip')
        state['evaluation_candidate']='promoted.zip'
        self.assertEqual(supervisor.evaluation_candidate(folder,state),'promoted.zip')

    def test_header_only_is_an_empty_run(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'episodes.csv').write_text('time,episode,result,return,steps,seconds,target,timesteps,lives_taken\n')
            self.assertEqual(metrics(folder)['episodes'],0)

    def test_reports_push_only_with_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'runs/candidate';folder.mkdir(parents=True)
            state=dict(session='test',session_date='2026-10-31',phase='supervising',
                       started_utc='2026-10-31T08:00:00Z')
            with patch.object(supervisor,'ROOT',root),patch.object(supervisor.subprocess,'run') as run:
                supervisor.write_report(folder,state)
                self.assertFalse(any(call.args[0][:2]==['git','push'] for call in run.call_args_list))
                run.reset_mock();state['push_commits']=True
                supervisor.write_report(folder,state)
                self.assertEqual(run.call_args_list[-1].args[0],['git','push','origin','HEAD:main'])
                self.assertEqual(state['last_push'],'succeeded')


if __name__=='__main__':unittest.main()
