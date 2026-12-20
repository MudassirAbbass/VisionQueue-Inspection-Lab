# VisionQueue Inspection Lab

Work through uncertain predictions in order of confidence. A contact sheet, an enlarged inspection station and a batch register keep model decisions separate from reviewer labels.

[SqueezeNet 1.1](study.py) · UCI Digits · [Command-line guide](guide/cli.md) · [Run locally](#run-locally)

![VisionQueue Inspection Lab — Inspection queue](guide/screenshots/inspection-queue.jpg)

## Clear the inspection queue

Choose the margin cutoff and inspect a batch. Pick a tile, read the digit, then assign a label. The item leaves the queue. Filter **Batch register** to Reviewed and download the revised CSV. Use **Surface photos** to classify clear and scratched parts with your own images.

![VisionQueue Inspection Lab — Batch register](guide/screenshots/batch-register.jpg)

## Surface photos

Train on the sample or upload two labeled sets plus an incoming batch. Review uncertain cases, save labels and reopen the run to inspect them. The command line supports retraining with a new batch.

![VisionQueue Inspection Lab — Surface photos](guide/screenshots/surface-photos.jpg)

See the [CLI guide](guide/cli.md) for inputs, commands and optional dependencies.

## How a sample reaches a reviewer

The digit exercise uses 60 examples for class prototypes and 40 for testing. The difference between the top two cosine scores controls referral. Accuracy measures model predictions before review. Assigning a label updates this run only and does not retrain the classifier.

### Included reference run

**Inbox** 40 · **Needs review** 14 · **Accuracy** 87.5%

The [reference report](reference.json) opens before the first run. Screenshots show fresh local runs. Measurements can vary between machines.

### Files to keep

The run report and CSV reflect the latest human labels. Model predictions stay in their own column. Download updated copies after reviewing a batch. Use the saved-run menu to reopen a result. Download the files you need before deleting a run or signing out.

## Run locally

Use Python 3.12 in a fresh environment. The first setup needs internet access for packages and checksum-verified assets.

~~~sh
git clone https://github.com/MudassirAbbass/VisionQueue-Inspection-Lab.git
cd VisionQueue-Inspection-Lab
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-service.txt
python fetch_assets.py
python server.py
~~~

On Windows, run `Setup.cmd` once and then `Start.cmd`. In PowerShell, the activation command is `.\.venv\Scripts\Activate.ps1`.

Open [localhost on port 8925](http://127.0.0.1:8925/). The service binds to loopback by default. Set `PORT` to change the port. In VS Code, open [VisionQueue-Inspection-Lab.code-workspace](VisionQueue-Inspection-Lab.code-workspace) and use **Terminal → Run Task** after setup.

## Verification

Run `python -m unittest -v` for the 9 Python tests. To exercise the interface, keep the local server running on its default port. In a second terminal at the repository root, run the following with Node.js and npm installed.

~~~sh
npm install --no-save --package-lock=false playwright
npx playwright install chromium
node tests/workflow.cjs
~~~

The browser test runs **Inspection queue**, opens **Batch register**, submits the example in **Surface photos**, downloads an artifact and checks saved results and narrow-screen layout. It removes its test runs on success. Set `CAPTURE=1` to refresh the three screenshot files.

## Code and storage

- [frontend/](frontend/) contains the browser interface. [server.py](server.py) serves it with Flask and Waitress, manages sessions and indexes runs in SQLite.
- [study.py](study.py) runs SqueezeNet 1.1 on UCI Digits. [fetch_assets.py](fetch_assets.py) defines asset URLs and SHA-256 checks.
- [app.py](app.py) handles inputs for **Surface photos**. [main.py](main.py) is the corresponding CLI. Run `python app.py` for that workflow alone.
- Local assets live in `assets/`. Service files stay under `outputs/service/` unless `DATA_DIR` is set. The browser cookie identifies the session. The service retains up to 50 runs per session and cleans expired runs after seven days. Files are unencrypted. Use non-sensitive data only.

The [Dockerfile](Dockerfile) uses internal port 8080 and `/data`. For private network hosting, configure `WORKSPACE_KEY` with at least 24 random characters, terminate TLS, enable `SECURE_COOKIES=1` and use one process per writable data directory. The shared key is a workspace gate. It does not provide per-user accounts. `PUBLIC_DEMO=1` restricts custom uploads when no key is set.

## Data and model credits

- [Optical Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits), Alpaydin & Kaynak, via scikit-learn. CC BY 4.0. First ten examples per digit, six used as prototypes and four for evaluation.
- [SqueezeNet 1.1](https://github.com/onnx/models/tree/main/validated/vision/classification/squeezenet), ImageNet weights from ONNX Model Zoo.
- Model and dataset downloads are pinned by SHA-256. Upstream licences and attribution requirements continue to apply. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
