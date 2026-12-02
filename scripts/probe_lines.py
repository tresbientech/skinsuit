import os, pathlib, shutil, subprocess, sys, tempfile
tree = pathlib.Path(sys.argv[1])
base = pathlib.Path(tempfile.mkdtemp()) / "a folder"
shutil.copytree(tree, base)
env = {**os.environ, "PLUGIN_ROOT": str(base)}
EXE = r'%PLUGIN_ROOT%\executables\Windows_NT-x86_64\skinsuit.exe'
ARGS = 'hook codex prompt'
import base64
PS = '& "$env:PLUGIN_ROOT\\executables\\Windows_NT-x86_64\\skinsuit.exe" ' + ARGS
ENC = base64.b64encode(PS.encode("utf-16-le")).decode()
variants = {
    'P1 cmd --% /d /c ""x" args"': f'cmd --% /d /c ""{EXE}" {ARGS}"',
    'P2 cmd /d /c --% ""x" args"': f'cmd /d /c --% ""{EXE}" {ARGS}"',
    'P3 encoded': f'powershell.exe -NoProfile -EncodedCommand {ENC}',
    'P4 encoded noprofile-less': f'powershell -EncodedCommand {ENC}',
    'P5 cmd /d /c ""x" args" (control)': f'cmd /d /c ""{EXE}" {ARGS}"',
}
shells = {
    "cmd": lambda l: f'cmd.exe /C "{l}"',
    "cmd-nowrap": lambda l: f'cmd.exe /C {l}',
    "powershell": lambda l: f"powershell.exe -NoProfile -Command {l}",
    "powershell-list": lambda l: ["powershell.exe", "-NoProfile", "-Command", l],
}
for name, line in variants.items():
    for shell, wrap in shells.items():
        r = subprocess.run(wrap(line), input="{}", capture_output=True, text=True, env=env)
        print(f"{name} | {shell} | rc={r.returncode} | out={r.stdout[:40]!r} | err={r.stderr[:70]!r}", flush=True)
