# Outside cleaning tools (Spec 10 NFR-28)

Each tool gets a Python environment of its own, outside the project, so its packages never enter the app.
`python -m eval.paper_fixes` (the run script) does the setup and all runs by itself, in `.eval-tools/`.
The commands are for PowerShell. Run them from the `backend` folder. Learn2Clean needs Python 3.11 (64 bit): its pinned
numpy and torch have no packages for newer versions. AutoClean also runs on 3.13. Without Python 3.11 the run
script downloads it into `.eval-tools/` (with uv; PATH and the Windows registry stay as they are). If a setup
fails, its last lines are in `eval/results/setup-failed-<tool>.txt`.

## AutoClean 1.1.3

Used by `--tool autoclean` (cleaning only) and `--tool autoclean_auto` (the tool's default mode).

```powershell
$tools = "$HOME\eval-tools"
New-Item -ItemType Directory -Force $tools | Out-Null
py -3.11 -m venv "$tools\autoclean"
& "$tools\autoclean\Scripts\python.exe" -m pip install -r eval\external_tools\requirements-autoclean.txt
& "$tools\autoclean\Scripts\python.exe" -I eval\external_tools\autoclean_runner.py --probe
```

## Learn2Clean, commit d188fcb

Needs git. No GPU is used. On Linux the environment takes 5 GB, because PyPI's torch brings CUDA files.
The second install uses `--no-deps`, because the tool also asks for packages that the cleaning never loads
(Weights & Biases, Kaggle, Hugging Face, profiling). pip lists them as missing; that is expected.

```powershell
$tools = "$HOME\eval-tools"
New-Item -ItemType Directory -Force $tools | Out-Null
py -3.11 -m venv "$tools\learn2clean"
& "$tools\learn2clean\Scripts\python.exe" -m pip install -r eval\external_tools\requirements-learn2clean.txt
& "$tools\learn2clean\Scripts\python.exe" -m pip install --no-deps "git+https://github.com/LaureBerti/Learn2Clean@d188fcb990f246b39b2fba3eea8ab6528b14e2f1"
& "$tools\learn2clean\Scripts\python.exe" -I eval\external_tools\learn2clean_runner.py --probe
```

`--probe` prints the tool's version as JSON. If it prints an error, the environment is not ready, and
`eval.external` stops without scoring anything.

## Runs

In the project's own environment, after the benchmark is built (`python -m eval.build_benchmark ...`):

```powershell
python -m eval.external --tool autoclean --python "$HOME\eval-tools\autoclean\Scripts\python.exe"
python -m eval.external --tool autoclean_auto --python "$HOME\eval-tools\autoclean\Scripts\python.exe"
python -m eval.external --tool learn2clean --python "$HOME\eval-tools\learn2clean\Scripts\python.exe"
```

`--only titanic__s1.csv` tries one table first; `--out FOLDER` keeps such a try out of `eval\results`.
Each finished run is saved in `external-<tool>-runs`. After a stop, give the same command again: finished
runs are read back, also failed ones. To repeat one run, delete its file.

Do not run two tools at once: the time limit is wall-clock time.
