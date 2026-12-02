# PyInstaller spec of the skinsuit executable: pyinstaller scripts/skinsuit.spec
# The ban files and the Digest stay in the plugin, so the build bundles no data.
# readability is the only import path to spaCy and NLTK, so without it the build has the regex bans only.
import os

SCRIPTS = os.path.join(SPECPATH, "..", "skills", "skinsuit", "scripts")

a = Analysis(
    [os.path.join(SCRIPTS, "skinsuit.py")],
    pathex=[SCRIPTS],
    excludes=["readability"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="skinsuit")
coll = COLLECT(exe, a.binaries, a.datas, name="skinsuit")
