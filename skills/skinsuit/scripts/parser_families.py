"""The four families of the parser, with the fix that a hit prints. Standard library only.

The small side and the logic of the parser runtime both import this module.
"""

NOUN_STACK = "noun-stack"
DROPPED_THAT = "dropped-that"
INANIMATE_SUBJECT = "inanimate-subject"
LONG_GAPS = "long-gaps"
PHRASING = {
    NOUN_STACK: "Break the stack with a preposition or a clause: the path of the backup file.",
    DROPPED_THAT: "Put the optional that back: the file that I changed, knew that it failed, so that it runs.",
    INANIMATE_SUBJECT: "Say what the program or person does, in literal words: returns False, not swallows the error; has, not holds.",
    LONG_GAPS: "Move subjects next to their verbs and split long insertions into their own sentences.",
}
FAMILIES = tuple(PHRASING)
