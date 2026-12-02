"""The commands of the skinsuit executable.

skinsuit hook HOST EVENT      the hooks, as `hook.py HOST EVENT`
skinsuit replay HOST EVENT    the same, and print the log entry to stderr
skinsuit doctor HOST          print what the hooks of HOST did
skinsuit check ARGS...        check.py
skinsuit install ARGS...      install.py
"""

import sys

import check
import hook
import install


def main(argv):
    command, args = argv[0] if argv else None, argv[1:]
    if command == "hook" and args[:1] and args[0] in hook.HOSTS:
        return hook.main(args)
    if command in ("replay", "doctor"):
        return hook.main(argv)
    if command == "check":
        return check.main(args)
    if command == "install":
        return install.main(args)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
