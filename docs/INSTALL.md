# Native installation

Python 3.11 or 3.12; Windows or Ubuntu x86-64 CPU. From the repository root, install build tooling and create a wheel. Acquire dependencies on the **target OS/Python** before going offline. Direct ranges are in pyproject.toml; archive exact wheelhouse files, SHA-256 and pip freeze/inspect from the native qualification artifacts for a pinned experiment. Do not mix wheels from different platforms.

## Ubuntu
```sh
python3 -m pip install build
python3 -m build --wheel
python3 -m pip download --only-binary=:all: --dest wheelhouse dist/*.whl
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links=wheelhouse aethermesh
.venv/bin/python -m pip check
.venv/bin/aethermesh doctor --json
.venv/bin/aethermesh serve --host 127.0.0.1
```

## Windows PowerShell
```powershell
py -3.11 -m pip install build
py -3.11 -m build --wheel
$wheel = (Get-ChildItem dist\*.whl | Select-Object -First 1).FullName
py -3.11 -m pip download --only-binary=:all: --dest wheelhouse $wheel
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links=wheelhouse aethermesh
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\aethermesh.exe doctor --json
.\.venv\Scripts\aethermesh.exe serve --host 127.0.0.1
```

Visit http://127.0.0.1:8765 manually. No network is needed for normal runtime; wheel acquisition requires connectivity. No GPU or external CAD engine. Optional animation requires an installed FFmpeg with libx264; no bundled executable.

Qualification: build wheel, run scripts/qualify.py acquire (includes test/browser tools), then scripts/qualify.py test, performance and manifest. These are native CI evidence commands, not install prerequisites. Test-level network guard is not an OS air gap.
