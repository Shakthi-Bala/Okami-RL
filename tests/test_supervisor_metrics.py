import tempfile
from pathlib import Path
import unittest
from scripts.supervise_tutorial import metrics


class MetricsTests(unittest.TestCase):
    def test_missing_header_and_partial_record_do_not_crash_supervision(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'episodes.csv').write_text('100,1,loss,-5,20,2,0x123,20,0\n'
                                             '102,2,win,5,30,3,0x123,50,2\n103,3,loss')
            self.assertEqual(metrics(folder),dict(episodes=2,practice_wins=1,first_life_episodes=1,checkpoint_steps=0))

    def test_header_only_is_an_empty_run(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'episodes.csv').write_text('time,episode,result,return,steps,seconds,target,timesteps,lives_taken\n')
            self.assertEqual(metrics(folder)['episodes'],0)


if __name__=='__main__':unittest.main()
