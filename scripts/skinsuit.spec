# PyInstaller spec of the skinsuit executable: pyinstaller scripts/skinsuit.spec
# The marker lists and the Digest stay in the plugin, so the build bundles no data.
# The parser runs in its own executable (runtime.spec), and nothing here imports spaCy or NLTK.
import os

SCRIPTS = os.path.join(SPECPATH, "..", "skills", "skinsuit", "scripts")

a = Analysis(
    [os.path.join(SCRIPTS, "skinsuit.py")],
    pathex=[SCRIPTS],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="skinsuit")
coll = COLLECT(exe, a.binaries, a.datas, name="skinsuit")
