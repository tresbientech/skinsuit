"""The Reading test: do people find an answer faster in a reply written with skinsuit?

build [--model RUNNER:MODEL] [--out texts.json]
    asks the model each task of reading-tasks.json twice, without the skill
    ("plain") and with it ("skinsuit"). It spends the tokens of the operator.
run texts.json --out session.jsonl --reader NAME --seed N
    shows one reader one reply per task, in random order, and records the time
    from the display of the reply to the answer. Give each reader the next seed:
    two seeds in a row show each task in opposite arms.
report session.jsonl ...
    prints the time to a submitted answer and the accuracy per arm.
"""

import argparse
import collections
import hashlib
import json
import os
import pathlib
import random
import re
import statistics
import sys
import tempfile
import time

EVALS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(EVALS))
import run  # noqa: E402

ARMS = ("plain", "skinsuit")


def normal(text):
    return re.sub(r"\s+", " ", text.casefold()).strip(" .,;:!?\"'`")


def build(model, out):
    skill = "\n\n".join(p.read_text(encoding="utf-8") for p in (run.SKILL_DIR / "SKILL.md", run.SKILL_DIR / "digest.md"))
    texts = []
    with tempfile.TemporaryDirectory() as tmp:
        homes = run.make_homes(pathlib.Path(tmp), {model.split(":")[0]})
        for task in json.loads((EVALS / "reading-tasks.json").read_text(encoding="utf-8"))["tasks"]:
            for arm, prompt in (("plain", task["prompt"]), ("skinsuit", f"{skill}\n\nFollow the skill above.\n\n{task['prompt']}")):
                texts.append({**task, "arm": arm, "text": run.ask(model, prompt, homes)})
                print(f"{task['id']} {arm}")
    out.write_text(json.dumps({"texts": texts}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def session(texts_path, out, reader, seed):
    raw = texts_path.read_bytes()
    texts = {(t["id"], t["arm"]): t for t in json.loads(raw)["texts"]}
    tasks = sorted({task for task, _ in texts})
    # Arms alternate over the sorted tasks; an odd seed flips them, so that two
    # readers with seeds in a row see each task in opposite arms.
    arms = {task: ARMS[(i + seed) % 2] for i, task in enumerate(tasks)}
    random.Random(seed).shuffle(tasks)
    print(f"{len(tasks)} questions. Read the question, press Enter to see the reply, then type the answer.\n"
          "Leave the answer blank when you cannot find it.\n")
    with out.open("a", encoding="utf-8") as log:
        for n, task in enumerate(tasks, 1):
            text = texts[(task, arms[task])]
            input(f"Question {n}: {text['question']}\n[Enter]")
            print("\n" + text["text"] + "\n", flush=True)
            start = time.monotonic()
            answer = input("Answer: ")
            seconds = round(time.monotonic() - start, 2)
            correct = normal(answer) in {normal(a) for a in text["answers"]}
            log.write(json.dumps({"reader": reader, "task": task, "arm": arms[task], "seconds": seconds, "answer": answer,
                                  "correct": correct, "texts": hashlib.sha256(raw).hexdigest()[:12]}, ensure_ascii=False) + "\n")
            print()


def report(paths):
    records = [json.loads(line) for p in paths for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    builds = {r["texts"] for r in records}
    if len(builds) > 1:
        print(f"warning: the sessions read {len(builds)} different builds of the texts")
    print(f"{len({r['reader'] for r in records})} readers, {len({r['task'] for r in records})} tasks, {len(records)} answers."
          " The numbers describe these readers and these replies only.\n")
    by_arm = collections.defaultdict(list)
    for r in records:
        by_arm[r["arm"]].append(r)
    for arm in ARMS:
        rs = by_arm[arm]
        if rs:
            right = sum(r["correct"] for r in rs)
            print(f"{arm:9} {len(rs):3} answers  median {statistics.median(r['seconds'] for r in rs):6.1f} s"
                  f"  correct {right}/{len(rs)} ({100 * right / len(rs):.0f}%)")
    print("\nPer task:")
    by_task = collections.defaultdict(list)
    for r in records:
        by_task[(r["task"], r["arm"])].append(r)
    for (task, arm), rs in sorted(by_task.items()):
        print(f"  {task:12} {arm:9} {len(rs):3} answers  median {statistics.median(r['seconds'] for r in rs):6.1f} s"
              f"  correct {sum(r['correct'] for r in rs)}/{len(rs)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    b = sub.add_parser("build")
    b.add_argument("--model", type=run.model_spec, default="claude:opus", help="RUNNER:MODEL; default %(default)s")
    b.add_argument("--out", type=pathlib.Path, default=pathlib.Path("texts.json"))
    r = sub.add_parser("run")
    r.add_argument("texts", type=pathlib.Path)
    r.add_argument("--out", type=pathlib.Path, required=True)
    r.add_argument("--reader", required=True)
    r.add_argument("--seed", type=int, required=True)
    p = sub.add_parser("report")
    p.add_argument("sessions", type=pathlib.Path, nargs="+")
    args = ap.parse_args()
    if args.mode == "build":
        # CI must never spend the tokens of the operator.
        if os.environ.get("CI"):
            ap.error("build calls a model, so it does not run in CI")
        build(args.model, args.out)
    elif args.mode == "run":
        session(args.texts, args.out, args.reader, args.seed)
    else:
        report(args.sessions)
    return 0


if __name__ == "__main__":
    sys.exit(main())
