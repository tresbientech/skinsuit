# Evals: skinsuit

These evals use the runner of
[AI Best Practices for Drupal](https://www.drupal.org/project/ai_best_practices),
from a clone of that project.

## Static checks

```sh
python3 path/to/ai_best_practices/evals/run-evals.py --static --root .
```

Nine checks cover the file, its frontmatter, the main sections, the pointers to
the Drupal guidance and the checker, and the limit of 150 lines.

## Behavioral cases

```sh
python3 path/to/ai_best_practices/evals/run-evals.py --behavioral --skill skinsuit --root .
```

Five cases ask for an issue comment, a merge request description, a commit
message, a README rewrite and a code comment. Each rubric fails on common AI
tells, such as the em dash, `serves as` and `robust`. Each one also checks the
facts that the answer must keep. The cases call the claude CLI, so they cost
tokens, and CI does not run them.
