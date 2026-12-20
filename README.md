# VisionQueue

Sort low-margin predictions into a manual inspection queue. The **Model study** tab runs SqueezeNet 1.1 on UCI Digits. **Custom workspace** opens the separate original workflow with user-configurable inputs. The model study does not replace the algorithm in the custom workspace.

## Start the service

Use a clean Python 3.12 environment from this folder. Downloads happen during setup. Inference runs locally without contacting an external inference API.

~~~sh
python -m pip install -r requirements-service.txt
python fetch_assets.py
python -m unittest -v
python server.py
~~~

Open http://127.0.0.1:8080 in a browser. Change the review below margin control and select **Inspect batch**. Use the history selector to reopen an earlier result, export it or delete the run. Inputs are limited to 1,200 characters in the study and 10 MB total uploads in the service UI. The initial result is a saved run, identified in the interface.

## Measured example

Inbox 40 · Needs review 14 · Accuracy 87.5%

UCI handwritten digits simulate inspection routing. Use the custom workspace for clear and scratched parts. Saved corrections do not alter training data.

[Reference report](reference.json) · [Implementation](study.py) · [Verification and downloads](fetch_assets.py)

Results are illustrative and specific to the selected records and runtime. Rerun on representative data before relying on results. A model or metric change can also change the comparison.

## Sources

- [Optical Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits), Alpaydin & Kaynak, via scikit-learn. CC BY 4.0. First ten examples per digit, six used as prototypes and four for evaluation.
- [SqueezeNet 1.1](https://github.com/onnx/models/tree/main/validated/vision/classification/squeezenet), ImageNet weights from ONNX Model Zoo.
- Model and dataset downloads are pinned by SHA-256. Upstream licences and attribution requirements continue to apply. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

## Deployment and data handling

Build with Docker from this directory. For a private deployment, configure a random WORKSPACE_KEY of at least 24 characters through the hosting secret manager, set SECURE_COOKIES=1, terminate TLS at a reverse proxy, and mount a writable DATA_DIR for UID 10001. PORT defaults to 8080. GET /healthz checks SQLite and the presence of the assets. Use one instance and one WSGI process per data directory. No raw credentials should be committed.

The included Render blueprint is for a **public, temporary study preview**. It restricts custom uploads. The preview has no guaranteed persistence. Omit PUBLIC_DEMO and set the workspace key for private runs. Requests use browser-specific random HTTP-only cookies. A shared key is a workspace gate, not individual account management. Losing the cookie loses access to earlier runs. Download artifacts before signing out.

SQLite indexes runs and generated files live under DATA_DIR. Records are stored unencrypted at the application layer. Old runs expire after seven days and cleanup occurs on subsequent visits. The service limits retained runs to 50 per session and 500 total. Only one experiment runs at a time. For a live deployment configure backups, a disk quota, TLS, external rate limits, service monitoring and retention controls. Never submit confidential or identifiable data to the public preview.

## Lightweight desktop mode

The original desktop launcher runs the custom workflow only. Follow the instructions below for that mode and for optional backends.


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

The initial page displays a saved example. Use **Classify batch** for a new result. The browser saves each run under outputs/runs with separate input and result files. Previous runs reopens reports and does not restore input fields. The command line defaults to outputs. Only use trusted files. Uploads and results remain locally in plain text or their original format, including any partially completed run. For upload-enabled projects keep the batch below 10 MB.

## Verification

Run python -m unittest test_app test_project to exercise core functions, the local server, an end-to-end run and downloads. Tests use temporary folders. The base path is tested on Windows with Python 3.12. The supplied examples are for checking the workflow. They do not establish accuracy on a real dataset.

### Additional packages

The default mode works without the heavy ML stack. Optional engines require a compatible installation from optional.txt. Their numerical results have not been verified on the build computer. Use the same Python environment for the installation and app. On Windows after Setup.cmd use .venv\Scripts\python.exe -m pip install -r optional.txt.

## Command line

Train on labeled folders, score incoming images, and export uncertain predictions for review.

## Quick start

Run in this directory with Python 3.11 or 3.12. A virtual environment is recommended.

~~~sh
python -m pip install -r requirements.txt
python main.py
python -m unittest test_app test_project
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
