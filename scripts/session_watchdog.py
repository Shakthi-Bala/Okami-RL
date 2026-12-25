"""Run an unattended session plan until its deadline, recovering from failures on its own.

The plan is a JSON file:

    {
      "deadline": "14:50",                 # local HH:MM today, or a Unix epoch
      "stall_minutes": 20,                 # kill a step whose log has not changed for this long
      "max_run_minutes": 120,              # kill a step that runs longer than this
      "min_free_gb": 10,                   # stop the session below this much free disk space
      "steps": [
        {"name": "lab", "until": "08:00",
         "cmd": ["python", "-u", "scripts/probe_perilous.py", "...", "--deadline-epoch", "{until_epoch}"]},
        {"name": "fights", "repeat": true,
         "cmd": ["python", "-u", "scripts/evaluate_tutorial_fight.py", "...",
                 "--seed", "{seed}", "--deadline-epoch", "{until_epoch}", "--output-dir", "{dir}/fights_{n}"]}
      ]
    }

Steps run in order. A step with "repeat" runs again and again until its "until" time (or the session
deadline); any other step runs once and is retried, up to "retries" times, only if it fails. Placeholders:
{dir} session folder, {n} run number, {seed} 1000*step index + run number, {until_epoch} the step's end time.

After a crash, stall or kill the pre-fight save is restored. Failures back off (1 min, then 5 min) instead
of looping. Discord gets an alert for every failure, an hourly heartbeat, and a final summary. Touch
{dir}/STOP to end the session after the current run. The watchdog never touches git.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def parse_time(value, now=None):
    """'HH:MM' (today, local time) or a Unix epoch -> epoch seconds."""
    if isinstance(value, (int, float)):
        return float(value)
    now = now or dt.datetime.now()
    hour, minute = map(int, str(value).split(':'))
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0).timestamp()


def fill(cmd, **values):
    return [str(part).format(**values) for part in cmd]


def free_gb(path=ROOT):
    return shutil.disk_usage(path).free / 1e9


def kill_tree(proc):
    if proc.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        proc.kill()
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass


class Watchdog:
    def __init__(self, plan, folder, notify=None, restore=None, clock=time.time, sleep=time.sleep, poll=15.):
        self.plan, self.dir = plan, Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.deadline = parse_time(plan['deadline'])
        self.stall = 60 * float(plan.get('stall_minutes', 20))
        self.max_run = 60 * float(plan.get('max_run_minutes', 120))
        self.min_free = float(plan.get('min_free_gb', 10))
        self.notify = notify or (lambda text: None)
        self.restore = restore
        self.clock, self.sleep, self.poll = clock, sleep, poll
        self.stop_file = self.dir / 'STOP'
        self.log = self.dir / 'watchdog.log'
        self.runs, self.failures, self.streak = 0, 0, 0
        self.last_heartbeat = clock()

    def say(self, text, alert=False):
        line = f'{dt.datetime.now():%H:%M:%S} {text}'
        print(line, flush=True)
        with self.log.open('a') as f:
            f.write(line + '\n')
        if alert:
            self.notify(f'[watchdog] {text}')

    def stopping(self, until):
        if self.stop_file.exists():
            return 'STOP file'
        if self.clock() >= min(until, self.deadline):
            return 'deadline'
        gb = free_gb(self.dir)
        if gb < self.min_free:
            return f'disk free {gb:.1f} GB < {self.min_free:g} GB'
        return None

    def run_once(self, step, index, n, until):
        cmd = fill(step['cmd'], dir=self.dir.as_posix(), n=n, seed=1000 * index + n, until_epoch=int(until))
        log = self.dir / f'{step["name"]}_{n}.log'
        self.say(f'start {step["name"]} #{n}: {log.name}')
        started = self.clock()
        with log.open('w') as out:
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT)
            outcome = None
            while proc.poll() is None:
                self.sleep(self.poll)
                idle = self.clock() - log.stat().st_mtime
                if idle > self.stall:
                    outcome = f'stalled (log idle {idle / 60:.0f} min)'
                elif self.clock() - started > self.max_run:
                    outcome = f'ran over {self.max_run / 60:.0f} min'
                if outcome:
                    kill_tree(proc)
                    break
                self.heartbeat()
        code = proc.returncode
        if outcome is None and code != 0:
            outcome = f'exit code {code}'
        return outcome, log, self.clock() - started

    def restore_save(self, why):
        if not self.restore:
            return
        try:
            self.restore()
            self.say(f'pre-fight save restored after {why}')
        except Exception as exc:
            self.say(f'SAVE RESTORE FAILED after {why}: {type(exc).__name__}: {exc}', alert=True)

    def heartbeat(self):
        if self.clock() - self.last_heartbeat >= 3600:
            self.last_heartbeat = self.clock()
            self.say(f'heartbeat: {self.runs} runs, {self.failures} failures, '
                     f'{free_gb(self.dir):.0f} GB free', alert=True)

    def run(self):
        self.say(f'session start, deadline {dt.datetime.fromtimestamp(self.deadline):%H:%M}', alert=True)
        reason = None
        for index, step in enumerate(self.plan['steps']):
            until = parse_time(step['until']) if 'until' in step else self.deadline
            retries, n = int(step.get('retries', 3)), 0
            while not (reason := self.stopping(until)):
                n += 1
                self.runs += 1
                outcome, log, seconds = self.run_once(step, index, n, until)
                if outcome is None:
                    self.streak = 0
                    self.say(f'{step["name"]} #{n} finished in {seconds / 60:.0f} min')
                    if not step.get('repeat'):
                        break
                    continue
                self.failures += 1
                self.streak += 1
                tail = ''
                try:
                    tail = [l for l in log.read_text(errors='replace').splitlines() if l.strip()][-1][:200]
                except (OSError, IndexError):
                    pass
                self.say(f'{step["name"]} #{n} {outcome} after {seconds / 60:.0f} min; last line: {tail}', alert=True)
                self.restore_save(outcome)
                if not step.get('repeat') and n > retries:
                    self.say(f'{step["name"]}: giving up after {n} tries; moving on', alert=True)
                    break
                self.sleep(60 if self.streak < 3 else 300)
            if reason and reason != 'deadline':
                break
            reason = None
        self.restore_save('session end')
        self.say(f'session end ({reason or "plan complete"}): {self.runs} runs, {self.failures} failures', alert=True)
        return reason


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plan', type=Path)
    ap.add_argument('--dir', type=Path, help='session folder (default: the plan file folder)')
    ap.add_argument('--no-discord', action='store_true', help='do not post alerts (for dry runs)')
    args = ap.parse_args()
    plan = json.loads(args.plan.read_text())
    folder = args.dir or args.plan.parent
    lock = Path(folder) / 'watchdog.pid'
    if lock.exists():
        try:
            pid = int(lock.read_text())
            out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}'], capture_output=True, text=True).stdout
            if re.search(rf'\b{pid}\b', out):
                sys.exit(f'watchdog already running (pid {pid})')
        except ValueError:
            pass
    lock.write_text(str(os.getpid()))
    from sekirogym.utils.discord import notify
    from sekirogym.envs.tutorial_env import restore_checkpoint
    try:
        Watchdog(plan, folder, notify=None if args.no_discord else notify, restore=restore_checkpoint).run()
    finally:
        lock.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
