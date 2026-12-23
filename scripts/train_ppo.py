"""Train PPO in SoldierEnv for hours, with checkpoints, win GIFs, and Discord progress reports.

    python -u scripts/train_ppo.py --target soldiers --hours 8 --run ppo_soldiers_v1
Stop gracefully by creating runs/<run>/STOP. Resumes from runs/<run>/latest.zip if present.
"""
import argparse
import csv
import json
import queue
import statistics
import sys
import threading
import time
import traceback
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from stable_baselines3 import PPO  # noqa: E402
from stable_baselines3.common.callbacks import BaseCallback  # noqa: E402

from sekirogym.capture import RollingRecorder  # noqa: E402
from sekirogym.envs import SoldierEnv  # noqa: E402
from sekirogym.envs.tutorial_env import TutorialGenichiroEnv  # noqa: E402
from sekirogym.envs.soldier_env import ACTION_VOCAB
from sekirogym.policy_transfer import adapt_action_vocabulary
from sekirogym.training_health import optimization_record, practice_milestone
from sekirogym.utils import notify  # noqa: E402


_notify_queue = queue.Queue()
_notify_started = False

def _notification_worker():
    while True:
        args, kwargs = _notify_queue.get()
        try:
            if notify(*args, **kwargs):
                print(f"[discord] delivered ({len(kwargs.get('files') or [])} attachments)", flush=True)
        except Exception as exc:
            print(f"[discord] failed: {type(exc).__name__}: {exc}", flush=True)
        finally:
            _notify_queue.task_done()

def safe_notify(*a, **k):
    global _notify_started
    if not _notify_started:
        _notify_started = True
        threading.Thread(target=_notification_worker, daemon=True).start()
    _notify_queue.put((a, k))


def save_and_close(model,env,recorder,path):
    """A failed save or game cleanup must still stop screen/system-audio capture."""
    try:model.save(path)
    finally:
        try:env.close()
        finally:recorder.close()


class Tracker:
    """Episode log, win GIFs, periodic Discord summaries."""

    def __init__(self, run_dir: Path, recorder: RollingRecorder, target: str, summary_minutes=30):
        self.dir, self.rec, self.target = run_dir, recorder, target
        self.csv_path = run_dir / "episodes.csv"
        new = not self.csv_path.exists() or self.csv_path.stat().st_size == 0
        self.f = open(self.csv_path, "a", newline="")
        self.w = csv.writer(self.f)
        if new:
            self.w.writerow(["time", "episode", "result", "return", "steps", "seconds", "target", "timesteps", "lives_taken"])
            self.f.flush()
        self.rows = list(csv.reader(open(self.csv_path)))[1:] if not new else []
        self.recent = deque((r[2] for r in self.rows[-50:]), maxlen=50)
        self.wins = sum(r[2] == "win" for r in self.rows)
        self.timesteps = 0
        self.start = time.time()
        self.last_summary = time.time()
        self.summary_seconds = summary_minutes*60
        self.practice = target == "genichiro_tutorial"
        self.practice_lives = 1
        self.last_media=time.time()
        self.initial_clip_retries=0
        self.recent_audits=deque(maxlen=25)

    def on_episode_end(self, info: dict) -> None:
        if 'reward_audit' in info:self.recent_audits.append(dict(info['reward_audit']))
        row = [f"{time.time():.0f}", info["episode"], info["result"], f"{info['ep_return']:.3f}", info["ep_steps"],
               f"{info['ep_seconds']:.1f}", hex(info["target"] or 0), self.timesteps, info.get("lives_taken", "")]
        self.w.writerow(row); self.f.flush(); self.rows.append([str(x) for x in row])
        with (self.dir/'episodes_detail.jsonl').open('a') as detail:
            detail.write(json.dumps(info)+'\n')
        self.recent.append(info["result"])
        n = len(self.rows)
        if info["result"] == "win":
            self.wins += 1
            if self.wins <= 10 or self.wins % 25 == 0:
                threading.Thread(target=self._post_win, args=(self.wins, info), daemon=True).start()
        if n % 10 == 0:
            wr = sum(r == "win" for r in self.recent) / len(self.recent)
            rets = [float(r[3]) for r in self.rows[-50:]]
            lives = [float(r[8]) for r in self.rows[-50:] if len(r) > 8 and r[8] not in ("", None)]
            print(f"[summary] ep {n} | steps {self.timesteps} | win rate (last {len(self.recent)}) {wr:.0%} | "
                  f"mean return {statistics.mean(rets):+.2f} | wins total {self.wins}"
                  + (f" | mean lives taken {statistics.mean(lives):.2f}" if lives else ""), flush=True)
        missing_initial_clip=n>=3 and self.initial_clip_retries<3 and not any((self.dir/'samples').glob('*.mp4'))
        if n==3 or missing_initial_clip or n%100==0 or time.time()-self.last_media>=20*60:
            if missing_initial_clip:self.initial_clip_retries+=1
            self.last_media=time.time()
            threading.Thread(target=self._post_sample,args=(info.copy(),n),daemon=True).start()
        if time.time() - self.last_summary > self.summary_seconds:
            self.last_summary = time.time()
            threading.Thread(target=self._post_summary, daemon=True).start()

    def _post_win(self, k: int, info: dict) -> None:
        label = f"simulated {self.practice_lives}-life practice win" if self.practice else "win"
        clips = []
        if k <= 3 or k % 25 == 0:
            video = self.rec.save_mp4(self.dir / "wins" / f"win_{k:05d}.mp4")
            if video:
                clips.append(video)
        gif = self.rec.save_gif(self.dir / "wins" / f"win_{k:05d}.gif",
                                caption=f"PPO - {label} #{k} - ep {info['episode']} - {info['ep_seconds']:.0f}s")
        if gif:
            clips.append(gif)
        safe_notify(f"🏆 **{label.title()} #{k}** vs {self.target} (episode {len(self.rows)}, {self.timesteps:,} steps, "
                    f"duel {info['ep_seconds']:.0f}s, return {info['ep_return']:+.2f})"
                    + (". Practice milestone only; no deathblow or full-fight victory." if self.practice else ""), files=clips or None)

    def _post_sample(self, info, episode):
        files = []
        video = self.rec.save_mp4(self.dir / "samples" / f"episode_{episode}.mp4")
        if video:
            files.append(video)
        gif = self.rec.save_gif(self.dir / "samples" / f"episode_{episode}.gif",
                                caption=f"Training sample - {info['result']} - not a full victory")
        if gif:
            files.append(gif)
        safe_notify(f"Training sample after {episode} episodes: `{info['result']}`, {self.timesteps:,} steps. "
                    "This is progress footage, not a full-fight win.", files=files or None)

    def chart(self) -> Path:
        res = [r[2] for r in self.rows]; rets = [float(r[3]) for r in self.rows]
        k = 25
        wr = [sum(x == "win" for x in res[max(0, i - k + 1):i + 1]) / len(res[max(0, i - k + 1):i + 1]) for i in range(len(res))]
        mr = [statistics.mean(rets[max(0, i - k + 1):i + 1]) for i in range(len(rets))]
        SURF, INK, MUTED, GRID = "#1a1a19", "#f0efec", "#898781", "#2c2c2a"
        plt.rcParams.update({"text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED, "font.size": 10})
        fig, ax = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True, facecolor=SURF)
        for a, y, c, t in ((ax[0], [100 * v for v in wr], "#3987e5", "Win rate (%, rolling 25 episodes)"),
                           (ax[1], mr, "#199e70", "Episode return (rolling mean, 25)")):
            a.set_facecolor(SURF); a.plot(y, color=c, lw=2); a.set_title(t, loc="left", color=INK)
            a.grid(axis="y", color=GRID); [s.set_visible(False) for s in a.spines.values()]; a.tick_params(length=0)
        ax[1].set_xlabel("episode", color=MUTED)
        out = self.dir / "progress.png"; fig.savefig(out, dpi=110, facecolor=SURF, bbox_inches="tight"); plt.close(fig)
        return out

    def _post_summary(self) -> None:
        if not self.rows:
            return
        wr = sum(r == "win" for r in self.recent) / max(1, len(self.recent))
        hrs = (time.time() - self.start) / 3600
        audit=''
        if self.recent_audits:
            averages={key:round(statistics.mean(row[key] for row in self.recent_audits),3)
                      for key in self.recent_audits[-1]}
            audit=f' Mean reward components (last {len(self.recent_audits)} episodes): {averages}.'
        safe_notify(f"📈 **Training update** ({hrs:.1f} h this session): {len(self.rows)} episodes, {self.timesteps:,} steps, "
                    f"win rate last {len(self.recent)}: **{wr:.0%}**, total wins {self.wins}"+audit, files=[self.chart()])


class Hooks(BaseCallback):
    def __init__(self, env: SoldierEnv, tracker: Tracker, run_dir: Path, deadline: float, imitation_data=None,prior_data=None):
        super().__init__()
        self.env, self.tracker, self.dir, self.deadline = env, tracker, run_dir, deadline
        self.last_ckpt = 0
        self.started = False
        self.pending_milestone = None
        self.pending_control_recovery = False
        self.imitation_data = None
        self.prior_data=None
        if prior_data is not None:
            with np.load(prior_data,allow_pickle=False) as data:
                self.prior_data=(data['obs'].copy(),data['probabilities'].copy())
            if self.prior_data[0].shape[1:]!=env.observation_space.shape:
                raise ValueError('Policy prior observation shape mismatch')
        if imitation_data is not None:
            with np.load(imitation_data,allow_pickle=False) as data:
                train=~data['validation'].astype(bool)
                observations,actions=data['obs'][train],data['actions'][train]
            if (observations.ndim!=2 or observations.shape[1]!=48 or len(observations)!=len(actions)
                    or len(actions)<50 or not np.isfinite(observations).all()
                    or not np.isin(actions,np.arange(10)).all()):
                raise ValueError('Invalid imitation rehearsal data')
            self.imitation_data=(observations,actions)
        self.milestone_path = self.dir / 'milestone_policy.json'
        try:
            self.most_lives = int(json.loads(self.milestone_path.read_text())['lives_taken'])
        except (OSError, ValueError, KeyError):
            self.most_lives = 0

    def _on_step(self) -> bool:
        self.tracker.timesteps = self.num_timesteps
        if self.env.target_name == 'genichiro_tutorial':
            for info in self.locals.get('infos', []):
                evidence = practice_milestone(info, self.most_lives, self.env.lives)
                if evidence:
                    self.pending_milestone = evidence
                    self.most_lives = evidence['lives_taken']
        if not self.started:
            self.started = True
            self.tracker.rec._ensure_alive()
            restart_capture=getattr(self.tracker.rec,'restart',None)
            if callable(restart_capture):
                # A fullscreen launch can leave the capture process without frames; restart it once playable.
                threading.Thread(target=restart_capture,daemon=True).start()
            print("[train] LIVE policy steps are running", flush=True)
            threading.Thread(target=safe_notify, args=(
                f"PPO policy stepping is now active against `{self.env.target_name}`. "
                + (f"Simulated {self.env.lives}-life practice with normal HP and checkpoint recovery; no real full-win claims."
                   if self.env.target_name == "genichiro_tutorial" else ""),), daemon=True).start()
        if self.num_timesteps - self.last_ckpt >= 5000:
            self.last_ckpt = self.num_timesteps
            self.model.save(self.dir / "latest.zip")
            self.model.save(self.dir / "checkpoints" / f"step_{self.num_timesteps}.zip")
        if (self.dir / "STOP").exists() or (self.dir/'PAUSE_FOR_EVAL').exists() or time.time() > self.deadline:
            print("[train] stop requested / time limit reached", flush=True)
            return False
        return True

    def _on_rollout_end(self) -> None:
        try:self.env.pause()
        except RuntimeError as exc:
            if self.env.target_name!='genichiro_tutorial':raise
            self.env.quiesce_for_recovery()
            self.pending_control_recovery=True
            print(f'[train] pause failed; simulation closed safely, preserving completed rollout: {exc}',flush=True)
            safe_notify('Menu pause failed. The game was closed and the verified checkpoint restored. '
                        'PPO will update from the completed combat rollout, then rebuild the next episode.')
        if self.pending_milestone:
            # Save before the PPO update, while the game is paused.
            evidence = dict(self.pending_milestone, policy_timesteps=self.num_timesteps,
                            practice_only=True, full_victory_verified=False)
            checkpoint = self.dir / 'milestones' / f"life_{evidence['lives_taken']}_step_{self.num_timesteps}.zip"
            checkpoint.parent.mkdir(exist_ok=True)
            self.model.save(checkpoint)
            evidence['checkpoint'] = str(checkpoint.relative_to(self.dir))
            self.milestone_path.write_text(json.dumps(evidence, indent=2))
            print(f"[train] Preserved simulated-life milestone policy: {checkpoint.name}", flush=True)
            safe_notify(f"Preserved the policy that reached {evidence['lives_taken']} simulated practice lives. "
                        "This is a training milestone, not a verified real-fight victory.")
            self.pending_milestone = None

    def _on_rollout_start(self) -> None:
        if self.started and self.num_timesteps:
            if getattr(self,'prior_data',None) is not None:
                from sekirogym.policy_prior import stabilize_actor
                record=stabilize_actor(self.model,*self.prior_data,seed=self.num_timesteps)
                record['timesteps']=self.num_timesteps
                with (self.dir/'policy_prior.jsonl').open('a') as output:output.write(json.dumps(record)+'\n')
                print(f'[train] soft policy-prior check: {record}',flush=True)
            if self.imitation_data is not None:
                from sekirogym.imitation import rehearse
                # Update only after the rollout is consumed, with the game paused.
                rehearsal=rehearse(self.model,*self.imitation_data,learning_rate=1e-5,
                                   steps=4,seed=self.num_timesteps)
                rehearsal['timesteps']=self.num_timesteps
                with (self.dir/'imitation.jsonl').open('a') as output:
                    output.write(json.dumps(rehearsal)+'\n')
                print(f'[train] successful-trajectory rehearsal after PPO: {rehearsal}',flush=True)
            self.model.save(self.dir / "latest.zip")
            record = optimization_record(self.model.logger.name_to_value, self.num_timesteps)
            with (self.dir / 'optimization.jsonl').open('a') as output:
                output.write(json.dumps(record, allow_nan=False) + '\n')
            print(f"[train] PPO update complete; checkpoint saved at {self.num_timesteps} steps", flush=True)
        if self.pending_control_recovery:
            # Reset the vector wrapper too so episode boundaries stay in sync.
            self.model._last_obs=self.training_env.reset()
            self.model._last_episode_starts=np.ones(self.training_env.num_envs,dtype=bool)
            self.pending_control_recovery=False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="soldiers")
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--run", default="ppo_soldiers_v1")
    ap.add_argument("--max-seconds", type=float, default=40.0, help="episode time limit")
    ap.add_argument("--init-from", default=None, help="warm-start from another run's latest.zip")
    ap.add_argument("--n-steps", type=int, default=1024)
    ap.add_argument("--summary-minutes", type=float, default=30)
    ap.add_argument("--audio", action="store_true", help="optional system-output audio in MP4 clips")
    ap.add_argument("--practice-lives", type=int, choices=(1,2), default=1)
    ap.add_argument("--loss-hp-fraction",type=float,default=.7)
    ap.add_argument("--video-width",type=int,default=480)
    ap.add_argument("--video-fps",type=int,default=15)
    ap.add_argument('--init-checkpoint',type=Path)
    ap.add_argument('--gamma',type=float,default=.98)
    ap.add_argument('--ent-coef',type=float,default=.01)
    ap.add_argument('--learning-rate',type=float,default=3e-4)
    ap.add_argument('--target-kl',type=float,default=None,
                    help='PPO update limit; tutorial default .03, zero disables')
    ap.add_argument('--reward-mode',choices=('legacy','net-posture','engagement'),default='legacy')
    ap.add_argument('--imitation-data',type=Path,help='Optional successful-trajectory rehearsal between PPO rollouts')
    ap.add_argument('--guard-support',action='store_true',help='Explicit hybrid: idle becomes guard near an attacking boss')
    ap.add_argument('--guard-mode',choices=('idle','threat'),default='idle')
    ap.add_argument('--optimizer-pause',choices=('menu','process'),default=None)
    ap.add_argument('--history-length',type=int,choices=range(1,17),default=1)
    ap.add_argument('--grab-feature',action='store_true',help='Add the verified tutorial 4100 grab/clinch indicator')
    ap.add_argument('--deflect-hold',action='store_true',help='Deflect = fresh guard press that stays held (no 60 ms tap release)')
    ap.add_argument('--prior-data',type=Path,help='Soft policy probabilities on recorded non-grab contexts')
    ap.add_argument('--life2-start-fraction',type=float,default=0.,help='Share of resets that start in the boss second life (needs --practice-lives 2)')
    ap.add_argument('--perilous-bonus',type=float,default=0.,help='Reward for evading a perilous attack unhurt with dodge/jump')
    ap.add_argument('--side-dodge',action='store_true',help='Dodge = side-step (stick right + dodge), saved on the model')
    ap.add_argument('--lab-counters',action='store_true',help='Attack-lab responses: counters for 3065, 3071 and 3007 too, and a backstep dodge against 3065 and 3071 (implies --perilous-counters)')
    ap.add_argument('--reflexes',action='store_true',help='Lab reflexes play scripted responses to six attacks (sekirogym/reflexes.py); label results policy + reflexes')
    ap.add_argument('--real-life2',action='store_true',help='Second-life starts begin with a scripted real deathblow (real second-life opening)')
    ap.add_argument('--perilous-counters',action='store_true',help='Per-attack counters: deflect 3025, dodge/jump 3022 and 3062 (bonus and exploration)')
    ap.add_argument('--perilous-explore',action='store_true',help='Policy adds dodge/jump logit bonus while a perilous attack is observed')
    args = ap.parse_args()
    if args.lab_counters:args.perilous_counters=True
    if args.history_length > 1 and args.imitation_data:
        ap.error('History policies need sequence demonstrations; single-frame imitation data is incompatible')
    if args.prior_data and args.imitation_data:ap.error('Choose soft prior or hard-action imitation')
    run_dir = ROOT / "runs" / args.run
    (run_dir / "checkpoints").mkdir(parents=True, exist_ok=True)

    recorder = RollingRecorder(seconds=8.0, fps=args.video_fps, width=args.video_width,
                               audio_dir=run_dir/"audio" if args.audio else None)
    tracker = Tracker(run_dir, recorder, args.target, args.summary_minutes)
    tracker.practice_lives=args.practice_lives
    env_class = TutorialGenichiroEnv if args.target == "genichiro_tutorial" else SoldierEnv
    try:
        tutorial_options=dict(practice_lives=args.practice_lives,loss_hp_fraction=args.loss_hp_fraction,
                              reward_mode=args.reward_mode,guard_support=args.guard_support,guard_mode=args.guard_mode,
                              life2_start_fraction=args.life2_start_fraction,perilous_bonus=args.perilous_bonus,perilous_counters=args.perilous_counters,real_life2=args.real_life2,lab_counters=args.lab_counters,
                              diagnostics_path=run_dir/'combat_trace.jsonl' if args.guard_support or args.history_length>1 or args.grab_feature or args.perilous_explore or args.perilous_counters else None,
                              optimizer_pause=args.optimizer_pause or ('process' if args.guard_support else 'menu')) if tracker.practice else {}
        env = env_class(target=args.target, max_seconds=args.max_seconds, on_episode_end=tracker.on_episode_end,**tutorial_options)
        from sekirogym.observation_history import configure_history
        configure_history(env,args.history_length,args.grab_feature)
        env.deflect_hold=args.deflect_hold
        env.episode = len(tracker.rows)
        if args.reflexes:
            from sekirogym.reflexes import attach_to_training_env
            attach_to_training_env(env, log=run_dir/'reflexes.jsonl')
    except Exception:
        recorder.close()
        raise
    latest = run_dir / "latest.zip"
    target_kl = args.target_kl if args.target_kl is not None else (.03 if tracker.practice else 0.)
    if target_kl < 0: raise ValueError('target-kl must be nonnegative')
    target_kl = target_kl or None
    training_options=dict(n_steps=args.n_steps,gamma=args.gamma,ent_coef=args.ent_coef,
                          learning_rate=args.learning_rate,target_kl=target_kl)
    if args.lab_counters:
        from sekirogym.policy_prior import LabCounterPolicy
        training_options['custom_objects']=dict(policy_class=LabCounterPolicy)
    elif args.perilous_counters:
        from sekirogym.policy_prior import PerilousCounterPolicy
        training_options['custom_objects']=dict(policy_class=PerilousCounterPolicy)
    elif args.perilous_explore:
        from sekirogym.policy_prior import PerilousExplorationPolicy
        training_options['custom_objects']=dict(policy_class=PerilousExplorationPolicy)
    if not latest.exists() and (args.init_checkpoint or args.init_from):
        initial=args.init_checkpoint or ROOT/'runs'/args.init_from/'latest.zip'
        model = PPO.load(initial,env=env,device='cpu',**training_options)
        print(f"[train] warm-started from {initial} ({model.num_timesteps} source steps)",flush=True)
    elif latest.exists():
        model = PPO.load(latest, env=env, device="cpu", **training_options)
        print(f"[train] resumed from {latest} at {model.num_timesteps} steps", flush=True)
    else:
        model = PPO("MlpPolicy", env, n_steps=args.n_steps, batch_size=128, n_epochs=10, gamma=args.gamma, gae_lambda=0.95,
                    ent_coef=args.ent_coef, learning_rate=args.learning_rate, policy_kwargs=dict(net_arch=[128, 128]), device="cpu",
                    target_kl=target_kl, verbose=0)
    (run_dir/'optimizer_config.json').write_text(json.dumps(dict({k:v for k,v in training_options.items() if k!='custom_objects'},
        perilous_explore=args.perilous_explore, perilous_counters=args.perilous_counters, batch_size=model.batch_size,
                                                              n_epochs=model.n_epochs), indent=2))
    print(f'[train] PPO target KL: {target_kl}; optimization diagnostics enabled', flush=True)
    (run_dir/'reward_config.json').write_text(json.dumps(dict(mode=args.reward_mode,perilous_bonus=args.perilous_bonus,perilous_counters=args.perilous_counters,real_life2=args.real_life2,lab_counters=args.lab_counters,reflexes=args.reflexes,
        life2_start_fraction=args.life2_start_fraction,posture_damage_weight=6,
        hp_damage_weight=8,hp_loss_weight=4,posture_recovery_penalty=args.reward_mode in ('net-posture','engagement'),
        terminal_hp_before_refill=True,disengagement_weight=.08 if args.reward_mode=='engagement' else .015,
        disengagement_limit_ticks=30 if args.reward_mode=='engagement' else None),indent=2))
    safe_notify(f"🚀 **Training initializing**: PPO vs `{args.target}`, run `{args.run}`, up to {args.hours:g} h. "
                f"GIFs: first 10 milestones and every 25th; MP4: first 3 and every 25th. Charts every {args.summary_minutes:g} min."
                + (f" Tutorial simulated {args.practice_lives}-life PRACTICE only; no real full combat victories." if tracker.practice else "")
                + (f" EXPLICIT HYBRID guard assistance ({args.guard_mode}); real evaluation also uses scripted deathblow completion." if args.guard_support else ""))
    if adapt_action_vocabulary(model,env.action_vocab,ACTION_VOCAB):
        print('[train] Changed move-ID vocabulary: neutralized incompatible input weights; preserved 48-feature network',flush=True)
    (run_dir/'action_vocabulary.json').write_text(json.dumps(model.sekiro_action_vocab))
    model.sekiro_guard_support=args.guard_support
    model.sekiro_reflexes=args.reflexes
    model.sekiro_history_length=args.history_length
    model.sekiro_grab_feature=args.grab_feature
    model.sekiro_guard_mode=args.guard_mode
    model.sekiro_deathblow_assist=args.guard_support
    # Keep deflect-hold if the warm-start model already uses it.
    model.sekiro_deflect_hold=bool(args.deflect_hold or getattr(model,'sekiro_deflect_hold',False))
    env.deflect_hold=model.sekiro_deflect_hold
    model.sekiro_side_dodge=bool(args.side_dodge or getattr(model,'sekiro_side_dodge',False))
    env.side_dodge=model.sekiro_side_dodge
    if args.lab_counters:
        from sekirogym.envs.perilous import BACKSTEP_ATTACKS
        model.sekiro_backstep_attacks=tuple(BACKSTEP_ATTACKS)
    env.backstep_attacks=tuple(getattr(model,'sekiro_backstep_attacks',()))
    (run_dir/'controller_contract.json').write_text(json.dumps(dict(guard_support=args.guard_support,
        history_length=args.history_length,
        grab_feature=args.grab_feature,
        temperature=getattr(model.policy,'temperature',1.),
        policy_prior=str(args.prior_data) if args.prior_data else None,
        guard_mode=args.guard_mode,
        optimizer_pause=args.optimizer_pause or ('process' if args.guard_support else 'menu'),
        practice_reset_pause=args.optimizer_pause or ('process' if args.guard_support else 'menu'),
        deathblow_assist_in_real_evaluation=args.guard_support,
        deflect_hold=model.sekiro_deflect_hold,side_dodge=model.sekiro_side_dodge,reflexes=args.reflexes,
        label='hybrid scripted defense assistance' if args.guard_support else 'learned policy'),indent=2))
    hooks = Hooks(env, tracker, run_dir, time.time() + args.hours * 3600, imitation_data=args.imitation_data,prior_data=args.prior_data)
    try:
        model.learn(total_timesteps=10_000_000, callback=hooks, reset_num_timesteps=not latest.exists())
        status = "finished"
    except Exception as e:
        status = f"crashed: {type(e).__name__}: {e}"
        traceback.print_exc()
    finally:
        save_and_close(model,env,recorder,latest)
    print(f"[train] {status}", flush=True)
    safe_notify(f"⏹️ **Training {status}** after {model.num_timesteps:,} steps, {len(tracker.rows)} episodes, "
                f"{tracker.wins} wins. Model saved to `runs/{args.run}/latest.zip`.",
                files=[tracker.chart()] if tracker.rows else None)
    notify_deadline = time.monotonic()+20
    while _notify_queue.unfinished_tasks and time.monotonic()<notify_deadline:
        time.sleep(0.1)  # combat has ended; allow the final background update to finish


if __name__ == "__main__":
    main()
