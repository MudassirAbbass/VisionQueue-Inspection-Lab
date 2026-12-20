# VisionQueue Inspection Lab command line

Run commands from the repository root. This guide covers **Surface photos** and its command-line equivalents. The model-backed interface uses `python server.py`.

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
