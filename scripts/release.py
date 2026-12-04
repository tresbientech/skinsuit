"""The release side of the parser parts. Standard library only.

pack SRC ARCHIVE                          a .tar.gz of the children of SRC, the same bytes for the same files
runtime-id TARGET IMAGE                   the id of the runtime that the build inputs make
runtime-url ID                            the URL of the archive of that runtime
parser-json OUT --version V --runtime TARGET ID SHA256 [--local TARGET ARCHIVE]
                                          the release file of parser_parts.py
gemini-hooks TARGET OUT                   the hooks file of Gemini CLI for one target
gemini-assets DIST OUT_DIR                the five assets of Gemini CLI, each the DIST tree with one target
check RELEASE_FILE ARCHIVES_DIR [--dist DIST] [--gemini ASSETS_DIR]
                                          the release file against the archives and the URL forms,
                                          and the trees against the targets

The environment gives GITHUB_REPOSITORY, MODEL_ID, MODEL_SHA256 and WORDNET_SHA256.
"""

import argparse
import gzip
import hashlib
import json
import os
import pathlib
import shutil
import sys
import tarfile
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "skinsuit" / "scripts"))
import edits  # noqa: E402
import hook  # noqa: E402
# Each target with the name of its executable and the asset of Gemini CLI for its platform.
TARGETS = {
    "Linux-x86_64": ("skinsuit", "linux.x64.skinsuit.tar.gz"),
    "Linux-aarch64": ("skinsuit", "linux.arm64.skinsuit.tar.gz"),
    "Darwin-arm64": ("skinsuit", "darwin.arm64.skinsuit.tar.gz"),
    "Darwin-x86_64": ("skinsuit", "darwin.x64.skinsuit.tar.gz"),
    "Windows_NT-x86_64": ("skinsuit.exe", "win32.skinsuit.tar.gz"),
}
GEMINI_ASSETS = {asset: target for target, (exe, asset) in TARGETS.items()}
GEMINI_TIMEOUT = 10_000  # milliseconds
# The files that the runtime build reads. The pin of PyInstaller is in the first.
BUILD_FILES = ("scripts/requirements-runtime.txt", "scripts/runtime.spec", "scripts/runtime.py")


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def release_url(tag, name):
    return f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{tag}/{name}"


def model_url(id):
    return release_url(f"model-{id[:8]}", "model.tar.gz")


def runtime_url(id):
    return release_url(f"runtime-{id[:8]}", f"{id}.tar.gz")


def reproducible(info):
    info.mtime, info.uid, info.gid, info.uname, info.gname = 0, 0, 0, "", ""
    return info


def pack(src, archive):
    # The gzip header has no time and the members have no owner or time, so that the same files give the same digest.
    # A symlink goes in as the file that it points at: no host is known to keep the links of a plugin folder.
    with open(archive, "wb") as out, gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", dereference=True) as tar:
            for child in sorted(pathlib.Path(src).iterdir()):
                tar.add(child, arcname=child.name, filter=reproducible)


def gemini_hooks(target, out):
    # Gemini CLI replaces ${extensionPath} in the text of the command without quoting it, so the path goes through the variable.
    exe = executable(target)
    events = {}
    for key, event in hook.HOSTS["gemini"]["events"].items():
        if exe.endswith(".exe"):
            command = f'& "$env:SKINSUIT_EXTENSION_ROOT\\executables\\{target}\\{exe}" hook gemini {key}'
        else:
            command = f'"$SKINSUIT_EXTENSION_ROOT/executables/{target}/{exe}" hook gemini {key}'
        entry = {"type": "command", "command": command, "timeout": GEMINI_TIMEOUT,
                 "env": {"SKINSUIT_EXTENSION_ROOT": "${extensionPath}"}}
        group = {"matcher": "|".join(edits.TOOLS["gemini"])} if key == "edit" else {}
        events[event] = [{**group, "hooks": [entry]}]
    pathlib.Path(out).write_text(json.dumps({"hooks": events}, indent=2) + "\n")


def gemini_assets(dist, out_dir):
    for name, target in GEMINI_ASSETS.items():
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp) / "tree"
            shutil.copytree(dist, tree, ignore=lambda folder, names: ["executables"] if folder == str(dist) else [])
            shutil.copytree(pathlib.Path(dist) / "executables" / target, tree / "executables" / target)
            (tree / "hooks").mkdir(exist_ok=True)
            gemini_hooks(target, tree / "hooks" / "hooks.json")
            pack(tree, pathlib.Path(out_dir) / name)


def executable(target):
    return TARGETS[target][0]


def runtime_id(target, image):
    lines = [f"target {target}", f"image {image}", f"python {sys.version}", f"wordnet {os.environ['WORDNET_SHA256']}"]
    lines += [f"{sha256(ROOT / name)}  {name}" for name in BUILD_FILES]
    return hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()


def parser_json(out, version, runtimes, local):
    model = {"id": os.environ["MODEL_ID"], "url": model_url(os.environ["MODEL_ID"]), "sha256": os.environ["MODEL_SHA256"]}
    entries = {}
    for target, id, digest in runtimes:
        url = pathlib.Path(local[target]).resolve().as_uri() if target in local else runtime_url(id)
        entries[target] = {"id": id, "url": url, "sha256": digest}
    pathlib.Path(out).write_text(json.dumps({"version": version, "model": model, "runtime": entries}, indent=2) + "\n")


def check_dist(dist):
    failures = []
    dist = pathlib.Path(dist)
    failures += [f"dist: {p.relative_to(dist)} is a symlink" for p in sorted(dist.rglob("*")) if p.is_symlink()]
    if (dist / "hooks" / "hooks.json").exists():
        failures.append("dist has hooks/hooks.json")
    for target in TARGETS:
        exe = dist / "executables" / target / executable(target)
        if not (exe.is_file() and os.access(exe, os.X_OK)):
            failures.append(f"dist: {exe.relative_to(dist)} is not an executable file")
    return failures


def check_gemini(assets):
    failures = []
    for name, target in GEMINI_ASSETS.items():
        archive = pathlib.Path(assets) / name
        if not archive.is_file():
            failures.append(f"{name} does not exist")
            continue
        with tarfile.open(archive) as tar, tempfile.TemporaryDirectory() as tmp:
            failures += [f"{name}: {m.name} is a link" for m in tar.getmembers() if m.issym() or m.islnk()]
            tar.extractall(tmp, filter="tar")
            tree = pathlib.Path(tmp)
            folders = sorted(p.name for p in (tree / "executables").iterdir())
            if folders != [target]:
                failures.append(f"{name}: executables/ holds {folders}")
            exe = tree / "executables" / target / executable(target)
            if not (exe.is_file() and os.access(exe, os.X_OK)):
                failures.append(f"{name}: {exe.relative_to(tree)} is not an executable file")
            hooks = json.loads((tree / "hooks" / "hooks.json").read_text())["hooks"]
            commands = [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]
            marked = [c for c in commands if f"executables/{target}/" in c or f"executables\\{target}\\" in c]
            events = len(hook.HOSTS["gemini"]["events"])
            if len(commands) != events or len(marked) != events:
                failures.append(f"{name}: hooks/hooks.json does not point at {target}")
    return failures


def check(release_file, archives, dist=None, gemini=None):
    release = json.loads(pathlib.Path(release_file).read_text())
    failures = [f"no runtime for {target}" for target in TARGETS if target not in release["runtime"]]
    if release["model"]["url"] != model_url(release["model"]["id"]):
        failures.append(f"model: the URL is {release['model']['url']}")
    for target, entry in release["runtime"].items():
        archive = pathlib.Path(archives) / f"{entry['id']}.tar.gz"
        if not archive.is_file():
            failures.append(f"{target}: {archive} does not exist")
        elif sha256(archive) != entry["sha256"]:
            failures.append(f"{target}: {archive.name} does not match its SHA-256")
        if entry["url"] != runtime_url(entry["id"]):
            failures.append(f"{target}: the URL is {entry['url']}")
    failures += check_dist(dist) if dist else []
    failures += check_gemini(gemini) if gemini else []
    for line in failures:
        print(line)
    return 1 if failures else 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("pack")
    p.add_argument("src")
    p.add_argument("archive")
    p = commands.add_parser("runtime-id")
    p.add_argument("target")
    p.add_argument("image")
    p = commands.add_parser("runtime-url")
    p.add_argument("id")
    p = commands.add_parser("parser-json")
    p.add_argument("out")
    p.add_argument("--version", required=True)
    p.add_argument("--runtime", nargs=3, action="append", metavar=("TARGET", "ID", "SHA256"), required=True)
    p.add_argument("--local", nargs=2, action="append", default=[], metavar=("TARGET", "ARCHIVE"))
    p = commands.add_parser("gemini-hooks")
    p.add_argument("target", choices=TARGETS)
    p.add_argument("out")
    p = commands.add_parser("gemini-assets")
    p.add_argument("dist")
    p.add_argument("out_dir")
    p = commands.add_parser("check")
    p.add_argument("release_file")
    p.add_argument("archives")
    p.add_argument("--dist")
    p.add_argument("--gemini")
    args = parser.parse_args(argv)
    if args.command == "pack":
        pack(args.src, args.archive)
    elif args.command == "runtime-id":
        print(runtime_id(args.target, args.image))
    elif args.command == "runtime-url":
        print(runtime_url(args.id))
    elif args.command == "parser-json":
        parser_json(args.out, args.version, args.runtime, dict(args.local))
    elif args.command == "gemini-hooks":
        gemini_hooks(args.target, args.out)
    elif args.command == "gemini-assets":
        gemini_assets(args.dist, args.out_dir)
    else:
        return check(args.release_file, args.archives, args.dist, args.gemini)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
