"""Copy a release of SlopMarkers into skills/skinsuit/scripts/markers.

sync_markers.py TAG       replace the lists with the release TAG, then write the Digest again
sync_markers.py --check   exit 1 when the lists differ from the release that their `! Version:` lines name
"""

import io
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARKERS = ROOT / "skills" / "skinsuit" / "scripts" / "markers"
sys.path.insert(0, str(MARKERS.parent))
import markers  # noqa: E402

TAG = r"\d{4}\.\d{2}\.\d{2}(\.\d+)?"
URL = "https://github.com/tresbientech/SlopMarkers/releases/download/{tag}/slopmarkers-{tag}.tar.gz"


def pinned(lists):
    """The one version of the lists (path, language), from their `! Version:` lines."""
    versions = set()
    for path, _ in lists:
        found = re.search(r"^! Version: (\S+)$", path.read_text(encoding="utf-8"), re.M)
        if not found:
            raise ValueError(f"{path} has no `! Version:` line")
        versions.add(found[1])
    if len(versions) != 1:
        raise ValueError(f"the lists have several versions: {', '.join(sorted(versions))}")
    return versions.pop()


def unpack(archive, into):
    """The folder markers/ of the archive bytes, unpacked into `into`."""
    # The archive comes from the network: the data filter refuses absolute paths, `..` and links that leave `into`.
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(into, filter="data")
    return into / "markers"


def files(folder):
    """The bytes of each file under folder, by its path inside folder."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def fetch(tag):
    with urllib.request.urlopen(URL.format(tag=tag), timeout=60) as answer:
        return answer.read()


def main(argv):
    check = argv == ["--check"]
    tag = pinned(markers.LISTS) if check else (argv[0] if len(argv) == 1 else "")
    if not re.fullmatch(TAG, tag):
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        release = unpack(fetch(tag), pathlib.Path(tmp))
        if check:
            if files(release) != files(MARKERS):
                print(f"{MARKERS.relative_to(ROOT)} differs from the release {tag}: run scripts/sync_markers.py {tag}", file=sys.stderr)
                return 1
            print(f"the lists are the release {tag} of SlopMarkers")
            return 0
        shutil.rmtree(MARKERS)
        shutil.copytree(release, MARKERS)
    # The Digest has the Phrasing lines of the lists. A new process reads the folder as it is now.
    subprocess.run([sys.executable, str(ROOT / "scripts" / "compile_digest.py")], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
