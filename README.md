# VisionQueue Inspection Lab

## Open this project

This folder runs independently. Extract it completely. On Windows double-click Start.cmd. If Python packages are missing, use Setup.cmd to create a local virtual environment and install the base dependencies, then reopen Start.cmd. Python 3.11 or 3.12 is recommended. Where the installed Codex runtime is available, the launcher can use it directly. No other project directory is needed.

On any supported desktop, run these commands in this directory using the same Python environment.

~~~sh
python -m pip install -r requirements.txt
python app.py
~~~

The app opens in your browser on a loopback address. If it does not open, use the URL printed in the terminal. Keep the terminal open while working and press Ctrl+C to exit.

## Workflow

Train on the sample or upload two labeled sets plus an incoming batch. Review uncertain cases, save labels and reopen the run to inspect them. The command line supports retraining with a new batch.

The initial page displays a saved example. Use **Classify batch** for a new result. The browser saves each run under outputs/runs with separate input and result files. Previous runs reopens reports and does not restore input fields. The command line defaults to outputs. Only use trusted files. Uploads and results remain locally in plain text or their original format, including any partially completed run. For upload-enabled projects keep the batch below 32 MB.

## Verification

Run python -m unittest -v to exercise core functions, the local server, an end-to-end run and downloads. Tests use temporary folders. The base path is tested on Windows with Python 3.12. The supplied examples are for checking the workflow. They do not establish accuracy on a real dataset.

### Additional packages

The default mode works without the heavy ML stack. Optional engines require a compatible installation from optional.txt. Their numerical results have not been verified on the build computer. Use the same Python environment for the installation and app. On Windows after Setup.cmd use .venv\Scripts\python.exe -m pip install -r optional.txt.

## Command line

Train on labeled folders, score incoming images, and export uncertain predictions for review.

## Quick start

Run in this directory with Python 3.11 or 3.12. A virtual environment is recommended.

~~~sh
python -m pip install -r requirements.txt
python main.py
python -m unittest -v
~~~

The default run uses local examples. Results go in `outputs/`. Repeating a command can replace its reports. Use `--out DIRECTORY` to keep runs separate.

Install the additional backend dependencies in a separate environment with `python -m pip install -r optional.txt`.

## Workflow

~~~sh
python main.py --train data/train --inbox data/inbox --threshold 0.95 --margin 0.25
python main.py --decisions decisions.csv
python main.py --backend torch --train data/train --inbox data/inbox --out outputs/cnn
~~~

Place PNG, JPEG or BMP files under one subfolder per class in data/train. Incoming images go directly in data/inbox. The demo draws synthetic scratches and fits a nearest-centroid classifier using intensity and gradient features. The optional backend uses OpenCV and a PyTorch CNN. Both resize images to 48 by 48.

Copy outputs/review.csv to decisions.csv before editing. Fill human_label with a class name from the report and keep image paths and checksums unchanged. The second command validates the reviews against that run, then creates reviewed.csv for a curated future training set. Use the same working directory and --out for both commands. Resubmit the full list when updating. Rerunning training replaces the queue. Source images are never moved.

Acceptance requires both a high top score and a sufficient lead over the next class. Scores are uncalibrated. Determine thresholds using representative held-out data and manually audit accepted cases before any real use.


## Retrain using review decisions

After review, supply reviewed.csv with the original training classes and a different incoming batch. Run from the same working directory as the original command. Studio paths are absolute. Keep the images in their original location.

~~~sh
python main.py --train outputs/sample/train --inbox data/fresh --reviewed outputs/reviewed.csv --out outputs/round2
~~~

The command checks hashes and labels, rejects overlap with the new batch and copies the training images into a new curated folder. It then fits and evaluates the next batch. Use a fresh output path per iteration. reviewed.csv contains the confirmed labels. retraining.csv lists reviewed rows and original images for studio or built-in runs.
