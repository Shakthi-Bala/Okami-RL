import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch


class ValidatedSessionTests(unittest.TestCase):
    def test_selected_policy_and_combat_settings_reach_supervisor_after_gate(self):
        from scripts import validated_session as session
        commands=[]
        class Child:
            pid=123
            returncode=0
            def __init__(self,command,**kwargs):
                commands.append(command)
                if any(str(arg).endswith('validate_controls.py') for arg in command):
                    output=Path(command[command.index('--output')+1])
                    output.mkdir(parents=True)
                    (output/'validation.json').write_text(json.dumps(dict(passed=True,checkpoint_restored=True)))
            def poll(self):return 0
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            checkpoint=root/'selected_policy.zip';checkpoint.touch()
            argv=['validated_session','--run','continuation','--deadline-epoch',str(time.time()+3600),
                  '--init-checkpoint',str(checkpoint),'--loss-hp-fraction','.05','--max-seconds','90']
            with patch.object(session,'ROOT',root),patch.object(session.sys,'argv',argv), \
                    patch.object(session.subprocess,'Popen',Child),patch.object(session.subprocess,'run'), \
                    patch.object(session,'post'),patch.object(session,'restore_checkpoint'):
                session.main()
            supervisor=commands[1]
            self.assertEqual(supervisor[supervisor.index('--init-checkpoint')+1],str(checkpoint))
            self.assertEqual(float(supervisor[supervisor.index('--loss-hp-fraction')+1]),.05)
            self.assertEqual(float(supervisor[supervisor.index('--max-seconds')+1]),90)
            state=json.loads((root/'runs/continuation/validation_session.json').read_text())
            self.assertTrue(state['gate_passed'] and state['restored'])


if __name__=='__main__':unittest.main()
