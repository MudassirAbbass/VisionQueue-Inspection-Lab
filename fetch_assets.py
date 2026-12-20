"""Download and verify data and model assets at build time, never from request URLs."""
import hashlib
import os
from pathlib import Path
import time
from urllib.request import urlopen

ASSETS = Path(os.environ.get("ASSET_DIR", Path(__file__).parent/"assets"))
FILES = {'digits.csv.gz': ('https://raw.githubusercontent.com/scikit-learn/scikit-learn/main/sklearn/datasets/data/digits.csv.gz',
                   '09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22'),
 'squeeze.onnx': ('https://media.githubusercontent.com/media/onnx/models/main/validated/vision/classification/squeezenet/model/squeezenet1.1-7.onnx',
                  '1eeff551a67ae8d565ca33b572fc4b66e3ef357b0eb2863bb9ff47a918cc4088')}


def verify(path, expected):
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==expected


def fetch():
    ASSETS.mkdir(exist_ok=True,parents=True)
    for name,(url,digest) in FILES.items():
        target=ASSETS/name
        if verify(target,digest):
            continue
        tmp=target.with_suffix(".part")
        for attempt in range(3):
            try:
                with urlopen(url,timeout=180) as stream:
                    if not stream.geturl().startswith("https://"):
                        raise ValueError("HTTPS required")
                    tmp.write_bytes(stream.read(32*1024*1024))
                if not verify(tmp,digest):
                    raise ValueError(f"Asset verification failed for {name}")
                tmp.replace(target)
                break
            except OSError:
                if attempt==2:
                    raise
                time.sleep(2**attempt)
            finally:
                tmp.unlink(missing_ok=True)
        print("Verified",name)


if __name__=="__main__":
    fetch()
