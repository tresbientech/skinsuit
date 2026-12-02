import os, pathlib, shutil, subprocess, sys, tempfile
tree = pathlib.Path(sys.argv[1])
base = pathlib.Path(tempfile.mkdtemp()) / "a folder"
shutil.copytree(tree, base)
env = {**os.environ, "PLUGIN_ROOT": str(base)}
EXE = r'%PLUGIN_ROOT%\executables\Windows_NT-x86_64\skinsuit.exe'
ARGS = 'hook codex prompt'
variants = {
    'A cmd /d /c ""x" args"': f'cmd /d /c ""{EXE}" {ARGS}"',
    'B cmd /d /s /c ""x" args"': f'cmd /d /s /c ""{EXE}" {ARGS}"',
    'C cmd /c ""x" args"': f'cmd /c ""{EXE}" {ARGS}"',
    'D plain "x" args': f'"{EXE}" {ARGS}',
    'E cmd /d /c "x" args': f'cmd /d /c "{EXE}" {ARGS}',
    'F cmd /d /c call "x" args': f'cmd /d /c call "{EXE}" {ARGS}',
    'G ps & "$env:" args': f'& "$env:PLUGIN_ROOT\\executables\\Windows_NT-x86_64\\skinsuit.exe" {ARGS}',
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
