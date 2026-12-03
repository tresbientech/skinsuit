"""Print the SHA-256 of each file of a model folder, sorted by path, and of that list: the id of the model.

python3 scripts/model_id.py MODEL_DIR. Standard library only, so that a runner without torch can check a download.
"""

import hashlib
from pathlib import Path
import sys


def report(model_dir):
    names = sorted(p.relative_to(model_dir).as_posix() for p in model_dir.rglob('*') if p.is_file())
    manifest = ''.join(f'{hashlib.sha256((model_dir / name).read_bytes()).hexdigest()}  {name}\n' for name in names)
    print(manifest, end='')
    print(f'model id: {hashlib.sha256(manifest.encode()).hexdigest()}')


if __name__ == '__main__':
    report(Path(sys.argv[1]))
