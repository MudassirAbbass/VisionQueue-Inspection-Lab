import json
from pathlib import Path


def save(folder, data):
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    (path / 'report.json').write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf8')
    print(json.dumps(data, indent=2, ensure_ascii=True, allow_nan=False))
