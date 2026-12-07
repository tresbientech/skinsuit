"""The commands of the skinsuit executable.

skinsuit hook HOST EVENT      the hooks, as `hook.py HOST EVENT`
skinsuit replay HOST EVENT    the same on the current state, with no write, and print the log entry and the
                             record to stderr
skinsuit doctor HOST          print what the hooks of HOST did
skinsuit check ARGS...        check.py
skinsuit install ARGS...      install.py
skinsuit parser fetch         download the parts of the parser (parser_parts.py)
skinsuit settings files MODE  save ask, fix or remind for the hits in files (config.py)
"""

import pathlib
import sys

# Under python -I, the directory of this script is not on the import path.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


# Each command imports only its own module, since a hook runs this file at every event.
def main(argv):
    command, args = argv[0] if argv else None, argv[1:]
    if command in ("hook", "replay", "doctor"):
        import hook
        if command != "hook":
            return hook.main(argv)
        if args[:1] and args[0] in hook.HOSTS:
            return hook.main(args)
    if command == "check":
        import check
        return check.main(args)
    if command == "install":
        import install
        return install.main(args)
    if command == "parser":
        import parser_parts
        return parser_parts.main(args)
    if command == "settings":
        import config
        return config.main(args)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
