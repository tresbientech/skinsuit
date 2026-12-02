# PyInstaller spec of the parser runtime: SKINSUIT_WORDNET=<folder of the WordNet files> pyinstaller scripts/runtime.spec
# The stub is the only script of the Analysis, since each script is embedded and runs at start.
# The logic stays in the plugin and the runtime loads it from the folder that argv names, so the
# build excludes every module of that folder and lists the libraries that the logic imports.
import os
import pathlib

SCRIPTS = pathlib.Path(SPECPATH).parent / "skills" / "skinsuit" / "scripts"

a = Analysis(
    [os.path.join(SPECPATH, "runtime.py")],
    datas=[(os.environ["SKINSUIT_WORDNET"], "nltk_data/corpora/wordnet")],
    hiddenimports=[
        "curated_tokenizers", "nltk.corpus.reader.wordnet", "numpy", "onnxruntime",
        "spacy", "spacy.lang.en", "spacy.language", "spacy.tokens", "spacy.util", "srsly", "thinc.api",
    ],
    excludes=[path.stem for path in SCRIPTS.glob("*.py")],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="skinsuit-parser")
coll = COLLECT(exe, a.binaries, a.datas, name="skinsuit-parser")
