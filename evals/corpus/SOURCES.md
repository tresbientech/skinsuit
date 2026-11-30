# Sources of the corpus

Each file has text that people wrote before language models wrote prose.
`evals/run.py corpus` counts the hits of each family on these files. The
prefix of a file name is its language.

## English: Python Enhancement Proposals

The text comes from the `python/peps` repository at commit
`a88d63cf80f759b752b12edbf7e65c062832b891`. Each PEP states that it is in the
public domain. The conversion to plain text removed the header fields, the
code blocks, the directives, the link targets and the reference lists.

| File | PEP | Created |
|---|---|---|
| `en-pep-0008.txt` | [PEP 8: Style Guide for Python Code](https://peps.python.org/pep-0008/) | 05-Jul-2001 |
| `en-pep-0257.txt` | [PEP 257: Docstring Conventions](https://peps.python.org/pep-0257/) | 29-May-2001 |
| `en-pep-0287.txt` | [PEP 287: reStructuredText Docstring Format](https://peps.python.org/pep-0287/) | 25-Mar-2002 |
| `en-pep-0333.txt` | [PEP 333: Python Web Server Gateway Interface v1.0](https://peps.python.org/pep-0333/) | 07-Dec-2003 |
| `en-pep-0343.txt` | [PEP 343: The "with" Statement](https://peps.python.org/pep-0343/) | 13-May-2005 |
| `en-pep-0380.txt` | [PEP 380: Syntax for Delegating to a Subgenerator](https://peps.python.org/pep-0380/) | 13-Feb-2009 |
| `en-pep-0405.txt` | [PEP 405: Python Virtual Environments](https://peps.python.org/pep-0405/) | 13-Jun-2011 |
| `en-pep-0418.txt` | [PEP 418: Add monotonic time, performance counter, and process time functions](https://peps.python.org/pep-0418/) | 26-Mar-2012 |
| `en-pep-0435.txt` | [PEP 435: Adding an Enum type to the Python standard library](https://peps.python.org/pep-0435/) | 23-Feb-2013 |
| `en-pep-0453.txt` | [PEP 453: Explicit bootstrapping of pip in Python installations](https://peps.python.org/pep-0453/) | 10-Aug-2013 |
| `en-pep-0492.txt` | [PEP 492: Coroutines with async and await syntax](https://peps.python.org/pep-0492/) | 09-Apr-2015 |
| `en-pep-0518.txt` | [PEP 518: Specifying Minimum Build System Requirements for Python Projects](https://peps.python.org/pep-0518/) | 10-May-2016 |
| `en-pep-0572.txt` | [PEP 572: Assignment Expressions](https://peps.python.org/pep-0572/) | 28-Feb-2018 |

## French: Wikipedia

Each file has the paragraphs of one revision of a French Wikipedia article, from
before 2022. The text is under the license CC BY-SA 3.0
(https://creativecommons.org/licenses/by-sa/3.0/). Its authors are listed in
the history of each article. Only the `<p>` paragraphs of the rendered
revision are kept, without the reference marks and formulas.

| File | Article | Revision | Date |
|---|---|---|---|
| `fr-systeme-d-exploitation.txt` | Système d'exploitation | [189397424](https://fr.wikipedia.org/w/index.php?oldid=189397424) | 2021-12-31 |
| `fr-linux.txt` | Linux | [189398530](https://fr.wikipedia.org/w/index.php?oldid=189398530) | 2021-12-31 |
| `fr-base-de-donnees.txt` | Base de données | [187650221](https://fr.wikipedia.org/w/index.php?oldid=187650221) | 2021-11-02 |
| `fr-cryptographie.txt` | Cryptographie | [189168814](https://fr.wikipedia.org/w/index.php?oldid=189168814) | 2021-12-23 |
| `fr-algorithme.txt` | Algorithme | [188031958](https://fr.wikipedia.org/w/index.php?oldid=188031958) | 2021-11-15 |
