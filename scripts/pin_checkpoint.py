"""Pin your own pre-fight save as the checkpoint the Genichiro tools restore between fights.

Stand at the opening Genichiro fight (the Ashina Reservoir field, before the fight starts), quit to
the title screen, close Sekiro, then run:

    python scripts/pin_checkpoint.py

It copies the live save to saves/<UTC time>_genichiro_pre_fight/S0000.sl2 and writes
saves/checkpoint.json with its path and sha256. Every restore checks that hash, so the pinned copy is
never trusted if it changes.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def live_save():
    candidates = list((Path(os.environ['APPDATA']) / 'Sekiro').glob('*/S0000.sl2'))
    if len(candidates) != 1:
        raise SystemExit(f'Expected one Sekiro save profile, found {len(candidates)}; pass the save path explicitly.')
    return candidates[0]


def pin(source, saves, force=False):
    """Copy source into a new folder under saves and record it in saves/checkpoint.json."""
    saves = Path(saves)
    config = saves / 'checkpoint.json'
    if config.exists() and not force:
        raise SystemExit(f'{config} already exists; pass --force to replace it (the old copy is kept).')
    data = Path(source).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    folder = saves / (dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d_%H%M%SZ') + '_genichiro_pre_fight')
    folder.mkdir(parents=True)
    copy = folder / 'S0000.sl2'
    copy.write_bytes(data)
    if hashlib.sha256(copy.read_bytes()).hexdigest() != digest:
        raise SystemExit('Copy verification failed.')
    config.write_text(json.dumps(dict(path=copy.relative_to(saves.parent).as_posix(), sha256=digest), indent=2) + '\n')
    return copy, digest


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', nargs='?', type=Path, help='save file to pin (default: the live Sekiro save)')
    ap.add_argument('--force', action='store_true', help='replace an existing saves/checkpoint.json')
    args = ap.parse_args()
    from sekirogym.game.memory import find_pid
    if find_pid():
        raise SystemExit('Close Sekiro first: the game rewrites the save while it runs.')
    copy, digest = pin(args.source or live_save(), ROOT / 'saves', args.force)
    print(f'Pinned {copy}\nsha256 {digest}\nThe Genichiro tools will now restore this save.')


if __name__ == '__main__':
    main()
