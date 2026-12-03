"""The conditions of the CI file: a push of a branch runs no step that writes."""

import pathlib
import re
import unittest

WORKFLOW = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows" / "test.yml"
TAG_CONDITION = "if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')"


def jobs():
    """{name: text}: the text under each key that is indented by two spaces below `jobs:`."""
    _, body = WORKFLOW.read_text(encoding="utf-8").split("\njobs:\n")
    parts = re.split(r"^  ([a-z]+):\n", body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


class WorkflowTest(unittest.TestCase):
    def test_the_jobs_are_found(self):
        self.assertEqual(set(jobs()), {"test", "executable", "ubuntu", "release", "publish"})

    def test_only_publish_has_a_write_permission(self):
        for name, text in jobs().items():
            writes = re.search(r"^\s*(permissions:\s*write-all|[a-z-]+:\s*write)\s*$", text, flags=re.M)
            self.assertEqual(bool(writes), name == "publish", name)
        self.assertIn("contents: write", jobs()["publish"])

    def test_publish_runs_on_a_version_tag_only(self):
        self.assertIn(f"\n    {TAG_CONDITION}\n", jobs()["publish"])

    def test_no_other_job_writes_to_the_remote(self):
        for name, text in jobs().items():
            if name != "publish":
                for command in ("git push", "gh release", "gh api"):
                    self.assertNotIn(command, text, f"{name} runs {command}")

    def test_publish_writes_dist_before_main_and_only_without_a_newer_version(self):
        text = jobs()["publish"]
        self.assertLess(text.index("- name: Push dist"), text.index("- name: Commit main"))
        for step in ("Push dist", "Commit main"):
            self.assertIn("if: steps.newer.outputs.newer == 'false'", text.split(f"- name: {step}\n")[1].split("\n      - ")[0])
        self.assertIn("queue: max", text)
        self.assertNotIn("--force", text.split("- name: Commit main")[1])


if __name__ == "__main__":
    unittest.main()
