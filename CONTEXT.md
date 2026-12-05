# skinsuit

Rules that make a language model write text that a person reads with little
effort, in chat and in everything that the model writes for others.

## Language

**Surface**:
The place of a text from the model, and the rules that apply there.
_Avoid_: context, channel, mode

**Chat reply**:
Text that the model shows the operator during a session, and that nobody keeps.
_Avoid_: answer, response, terminal output

**Written content**:
Text that the model writes for someone other than the operator, or that
outlives the session: files, commits, issues, comments, messages.
_Avoid_: artifact, document, prose

**Technical writing**:
**Written content** that states facts and changes: docs, issues,
merge requests, commits, code comments, reports and plans.
_Avoid_: reference prose, docs

**Voiced writing**:
**Written content** that speaks for its author and may argue or persuade: blog
posts, emails, announcements and letters.
_Avoid_: creative writing, personal writing, marketing

**Base rules**:
The rules that apply on every **Surface**: no AI tells, and readable sentences.
_Avoid_: core rules, common rules

**Technical rules**:
The rules that only **Technical writing** adds: the structure and the code
comments.
_Avoid_: strict mode

**Gate**:
The check that lists, after each **Chat reply**, the breaks of the **Base
rules** that the model must fix in its next reply. It checks the reply and the
**Added lines** of the turn.
_Avoid_: hook, linter, writing gate

**Added lines**:
The lines that the edit calls of the model add to Markdown files under the
folder of the session, during one turn. The edits of a subagent that the host
marks, of a shell command and of another session are not **Added lines**.
_Avoid_: diff, changed files

**Rewrite**:
An edit that brings existing text in line with the rules. The writer keeps
every fact of the original.
_Avoid_: humanize, scrub, polish

**Detected language**:
The language of a text that has a clear lead of weighted stopwords in the script
of its letters. It picks the **Marker families** that can block. Every family that
is on still checks the text.
_Avoid_: locale

**Top score**:
The language with the most weighted stopwords in a text, with or without a clear
lead. English as the top score starts the parser.

**Marker family**:
One AI tell in one language, with its entries. A family is identified by its
name and its language: `em-dash` in English and `em-dash` in French are two
families. A setting uses the bare name and covers every language of that name.
_Avoid_: rule, regex, pattern, ban family

**Marker list**:
The text file of one **Marker family**: a header, then the entries. Its language
comes from the folder of a shipped list, or from the key of the setting that adds it.
The shipped lists are a copy of one release of the repo SlopMarkers.
_Avoid_: ban list, ban file, language pack, bans.json

**Marker group**:
A set of **Marker families** that take the same fix. A shipped **Marker list**
has the id of its group and the fix of that group in its language, and
SlopMarkers defines those groups. In a list of the **Operator**, both are
optional.
_Avoid_: category, class, kind

**Exception**:
A line of a **Marker list** that silences the hits inside its match, in every list.
_Avoid_: allowlist, whitelist

**Governed text**:
The part of a text that the **Marker families** read: its prose, without code,
quotations, blockquote lines, ATX headings, front matter and HTML blocks. A
quotation is text between `"` and `"`, `“` and `”`, or `«` and `»` on one line.
_Avoid_: stripped text, body

**False hit**:
A match of a **Marker family** in text that does not have its tell.
_Avoid_: false positive, noise

**Reading test**:
A timed test: a person reads one text, then answers a question about it.
_Avoid_: benchmark, eval, study

**Behavioral test**:
A test: a model answers a case with one version of the skill, then checks and
judges score the answer against the rules.
_Avoid_: eval, battery, benchmark

**Arm**:
One version of the skill in a **Behavioral test** or a **Reading test**: no
skill, the current skill or another skill file, with or without the
**Gate**.
_Avoid_: variant, condition

**Vendor judge**:
A model from another vendor than the model that answered, which scores an
answer of a **Behavioral test** against the rubric of its case.
_Avoid_: grader, evaluator

**Arbiter**:
A second judge from the third vendor, which scores each answer of a
**Behavioral test** without seeing the model or the **Arm**.
_Avoid_: referee, meta-judge

**Label**:
The verdict of a person on one rubric item of one answer. Where the
**Vendor judge** and the **Arbiter** disagree, the **Label** is the right verdict.
_Avoid_: ground truth, annotation

**A/A arm**:
An **Arm** that runs the skill of the base **Arm** again under another name,
to measure the gap between two runs of one skill.
_Avoid_: control, duplicate run

**Margins**:
The largest gaps against the base **Arm** that an **Arm** may have: on the
mean over the models, and on one model. They are fixed before a run. The
**A/A arm** checks that two runs of one skill score within them.
_Avoid_: noise floor, significance, limits

**Operator**:
The person who prompts the model in the session.
_Avoid_: user, author

**Reader**:
The person who reads the text, who is the operator for a **Chat reply**.
_Avoid_: audience, user

**Digest**:
The short form of the rules that stays active in every **Chat reply**.
_Avoid_: summary, activation rule

## Relationships

- skinsuit has two **Surfaces**: the **Chat reply** and **Written content**.
- **Written content** is either **Technical writing** or **Voiced writing**.
- The caps of 25 words per sentence and 180 words per block apply to all
  **Written content**, and never to a **Chat reply**.
- The **Base rules** apply to every **Surface**. The **Technical rules** apply
  to **Technical writing** only.
- The **Gate** checks each **Chat reply** and lists its hits for the next
  **Chat reply**. Blocking the reply is a setting that is off by default.
- The **Gate** checks the **Added lines** of a turn with the **Marker
  families**, in the **Detected language** of each file. A hit on an earlier
  line of the file does not count.
- By default, a hit in the **Added lines** stops the turn once, and the
  **Operator** decides on a fix of the lines. The **Operator** can save the
  answer for later turns.
- In a run of Claude Code that no **Operator** attends, such as `claude -p`,
  the model fixes the lines without the question.
- A **Rewrite** applies to **Written content** that already exists.
- The **Gate** runs every **Marker family** that is on. The **Detected
  language** picks the ones that can block.
- The **Gate** and `check.py` read the **Governed text** of a text, and both
  read the settings files. Each one looks for `.skinsuit.json` from its own
  folder upward.
- Once the parser is installed, the **Gate** also checks the readable sentences
  of a **Chat reply** when English is the language with the **Top score**.
  These hits only remind.
- A **Marker family** that ships with skinsuit blocks only when the corpus of its
  language measures its **False hits**. Without a corpus, it reminds.
- A setting can use the id of a **Marker group**, and it then covers every
  **Marker family** of that group. In one settings file, the name of a family
  overrides the id of its group.
- `check.py` counts its hits per **Marker group** and language. The **Gate**
  lists each hit with the fix of its **Marker family**.
- A **Reading test** compares two texts from one prompt: one written with
  skinsuit and one without it.
- A **Behavioral test** compares several **Arms** on the same cases and
  models.
- An **Arm** passes when its gaps against the base **Arm** stay within the
  **Margins**.
- Each verdict of the **Vendor judge** and of the **Arbiter** counts as half
  of a rubric item.
- The **Digest** covers both **Surfaces**. The caps and the **Technical
  rules** of **Written content** are in the full rules only.

## Example dialogue

> **Dev:** "The model drafts a commit message in the chat. Which rules apply?"
> **Domain expert:** "The commit message is **Written content**, so the full
> skill applies to it. The sentences around it are a **Chat reply**."

## Flagged ambiguities

- "content" was used for any text from the model. The resolution is that a
  **Chat reply** and **Written content** are distinct **Surfaces**.
- "gate" was used for a check that blocks the reply. The resolution is that the
  **Gate** lists hits by default, and that blocking is a setting.
