"""Keep dated, immutable copies of model candidates separate from their parent."""
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import zipfile


def archive_policy(source, destination, *, role, run, date):
    source, destination = Path(source), Path(destination)
    data = source.read_bytes()
    with zipfile.ZipFile(io.BytesIO(data)) as model:
        if model.testzip() is not None:
            raise ValueError('Checkpoint ZIP failed its integrity check')
        metadata = json.loads(model.read('data'))
    digest = hashlib.sha256(data).hexdigest()
    folder = destination / date / run
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f'{role}_{digest[:12]}.zip'
    try:
        with target.open('xb') as output:
            output.write(data)
    except FileExistsError:
        pass
    if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
        raise ValueError('Archived checkpoint does not match its source')
    record = dict(path=str(target), source=str(source), sha256=digest,
                  role=role, run=run, date=date,
                  collected_steps=metadata.get('num_timesteps'),
                  optimizer_updates=metadata.get('_n_updates'),
                  archived_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  promotion='Candidate archive; no real-fight promotion inferred')
    manifest = target.with_suffix('.json')
    temporary = manifest.with_suffix('.tmp')
    temporary.write_text(json.dumps(record, indent=2), encoding='utf-8')
    temporary.replace(manifest)
    return record
