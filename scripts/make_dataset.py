"""Add one run folder of the Behavioral tests to a local copy of the dataset
tresbientech/skinsuit-behavioral-tests, for an upload with `hf upload`.

make_dataset.py COPY RUN_DIR --name NAME --about TEXT [--arm FILE ...]

COPY comes from `hf download tresbientech/skinsuit-behavioral-tests
--repo-type dataset --local-dir COPY`. RUN_DIR is the --out folder of
`evals/run.py behavioral`. Give with --arm each skill file that the run used,
unless arms/ in COPY already has it.
"""
import argparse
import datetime
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def version(runner):
    out = subprocess.run([runner, "--version"], capture_output=True, text=True, check=True).stdout
    return out.strip().splitlines()[-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("copy", type=pathlib.Path, help="local copy of the dataset")
    ap.add_argument("run", type=pathlib.Path, help="folder of results.jsonl")
    ap.add_argument("--name", required=True, help="name of the folder under data/")
    ap.add_argument("--about", required=True, help="one line on what the run tested")
    ap.add_argument("--arm", type=pathlib.Path, action="append", default=[], help="skill file of an arm")
    args = ap.parse_args()

    manifest_path = args.copy / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if args.name in manifest["folders"]:
        ap.error(f"the dataset already has the folder {args.name}")
    results = args.run / "results.jsonl"
    rows = [json.loads(line) for line in results.read_text(encoding="utf-8").splitlines()]
    cases = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))["cases"]
    rubrics = {c["id"]: set(c["rubric"]) for c in cases}
    for r in rows:
        for judge in r["judges"].values():
            extra = set(judge["items"]) - rubrics[r["case"]]
            if extra:
                ap.error(f"{r['case']} has items outside its rubric in evals/cases.json: {', '.join(sorted(extra))}")

    arms = sorted({r["arm"] for r in rows})
    files = {f.stem: f for f in args.arm}
    arms_dir, folder = args.copy / "arms", args.copy / "data" / args.name
    for name, f in files.items():
        target = arms_dir / f"{name}.md"
        # The dataset has one file per arm name, so a new run of current must not overwrite the published one.
        if target.exists() and target.read_bytes() != f.read_bytes():
            ap.error(f"arms/{name}.md differs from {f}: run the arm from a file with a new name")
    known = set(files) | {p.stem for p in arms_dir.glob("*.md")}
    missing = {a.removesuffix("+gate") for a in arms} - {"none"} - known
    if missing:
        ap.error(f"no skill file for the arms {', '.join(sorted(missing))}: give it with --arm")

    for name, f in files.items():
        shutil.copy(f, arms_dir / f"{name}.md")
    folder.mkdir(parents=True)
    shutil.copy(results, folder / "results.jsonl")
    models = sorted({r["model"] for r in rows})
    judges = sorted({f"{k}={j['by']}" for r in rows for k, j in r["judges"].items()})
    runners = sorted({spec.split("=")[-1].split(":")[0] for spec in models + judges})
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    manifest["folders"][args.name] = {
        "about": args.about,
        "rows": len(rows),
        "arms": arms,
        "models": models,
        "judges": judges,
        "finished": datetime.datetime.fromtimestamp(results.stat().st_mtime, datetime.timezone.utc).date().isoformat(),
        "commit": commit,
        "cli_versions": {runner: version(runner) for runner in runners},
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"data/{args.name}: {len(rows)} rows, arms {', '.join(arms)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
