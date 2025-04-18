"""Train an inspection classifier and collect human decisions on ambiguous images."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from report import save


def examples(folder):
    rng = np.random.default_rng(12)
    for name, count in [('train/clear',30),('train/scratch',30),('inbox',12)]:
        d = folder/name
        d.mkdir(exist_ok=True,parents=True)
        for i in range(count):
            a = rng.normal(156,8,(48,48)).clip(0,255).astype('uint8')
            im = Image.fromarray(a)
            shade = (155 if name.endswith('clear') else 30) if name!='inbox' else [155,30,100,119,82,145][i%6]
            draw = ImageDraw.Draw(im)
            draw.line((int(rng.integers(6,42)),4,int(rng.integers(6,42)),42), fill=shade, width=3)
            im.save(d/f'{i:02}.png')


def files(folder):
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in {'.jpg','.jpeg','.png','.bmp'} and p.is_file())


def read(path, backend):
    if backend == 'torch':
        import cv2
        img = cv2.imread(str(path),cv2.IMREAD_GRAYSCALE)
        if img is None:
            raise ValueError(f'Unreadable file {path}')
        return cv2.resize(img,(48,48), interpolation=cv2.INTER_AREA).astype('float32')/255
    with Image.open(path) as img:
        return np.array(img.convert('L').resize((48,48)),dtype='float32')/255


def features(x):
    return np.column_stack([x.mean((1,2)),x.std((1,2)),np.percentile(x,2,axis=(1,2)),
        np.abs(np.diff(x,axis=1)).mean((1,2)),np.abs(np.diff(x,axis=2)).mean((1,2))])


def predict(x, y, batch, classes, backend, out):
    if backend == 'torch':
        import torch
        from torch import nn
        torch.manual_seed(12)
        model = nn.Sequential(nn.Conv2d(1,8,5,padding=2), nn.ReLU(), nn.MaxPool2d(2),
                              nn.Conv2d(8,16,3,padding=1), nn.ReLU(), nn.AdaptiveMaxPool2d(1),
                              nn.Flatten(), nn.Linear(16,len(classes)))
        opt = torch.optim.Adam(model.parameters(), lr=.01)
        data = torch.utils.data.TensorDataset(torch.from_numpy(x[:,None]), torch.tensor(y,dtype=torch.long))
        loader = torch.utils.data.DataLoader(data, batch_size=16, shuffle=True)
        for _ in range(16):
            for samples, labels in loader:
                opt.zero_grad()
                loss = nn.functional.cross_entropy(model(samples),labels)
                loss.backward()
                opt.step()
        torch.save({'weights':model.state_dict(),'classes':classes},out/'model.pt')
        model.eval()
        with torch.no_grad():
            return model(torch.from_numpy(batch[:,None])).softmax(1).numpy()
    feats = features(x)
    mu, std = feats.mean(0), np.maximum(feats.std(0),1e-5)
    z = (feats-mu)/std
    centroids = np.stack([z[y==j].mean(0) for j in range(len(classes))])
    np.savez(out/'centroids.npz', mean=mu, scale=std, centroids=centroids, classes=classes)
    logits = -np.square(((features(batch)-mu)/std)[:,None,:]-centroids).sum(2)*.3
    probs = np.exp(logits-logits.max(1,keepdims=True))
    return probs/probs.sum(1,keepdims=True)


def route(probs, threshold, margin):
    top, second = sorted(probs,reverse=True)[:2]
    return 'accept' if top >= threshold and top-second >= margin else 'review'


def export(path, rows, fields):
    with path.open('w',newline='',encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def inspect(train, inbox, backend, threshold, margin, out):
    labels = sorted(p.name for p in train.iterdir() if p.is_dir())
    by_class = [files(train/label) for label in labels]
    incoming = files(inbox)
    if len(labels)<2 or not all(by_class) or not incoming:
        raise ValueError('Need two or more populated class folders and at least one incoming image')
    x = np.stack([read(p,backend) for group in by_class for p in group])
    y = np.repeat(np.arange(len(labels)),[len(g) for g in by_class])
    batch = np.stack([read(p,backend) for p in incoming])
    probs = predict(x,y,batch,labels,backend,out)
    rows = []
    for path, prob in zip(incoming,probs):
        rows.append(dict(image=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         prediction=labels[int(prob.argmax())], confidence=round(float(prob.max()),6),
                         route=route(prob,threshold,margin), human_label=''))
    fields = list(rows[0])
    export(out/'predictions.csv',rows,fields)
    queue = [row for row in rows if row['route']=='review']
    export(out/'review.csv',queue,fields)
    return dict(classes=labels, backend=backend, threshold=threshold, margin=margin,
                accepted=len(rows)-len(queue), pending=len(queue), predictions=rows)


def reconcile(out, decisions):
    result = json.loads((out/'report.json').read_text(encoding='utf8'))
    pending = {(r['image'],r['sha256']) for r in result['predictions'] if r['route']=='review'}
    rows = []
    with decisions.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if not r['human_label']:
                continue
            key = r['image'],r['sha256']
            if key not in pending or r['human_label'] not in result['classes']:
                raise ValueError('Unrecognized, duplicate or invalid review')
            if hashlib.sha256(Path(key[0]).read_bytes()).hexdigest() != key[1]:
                raise ValueError('Image changed after inference')
            pending.remove(key)
            rows.append(dict(path=key[0],label=r['human_label'],sha256=key[1]))
    export(out/'reviewed.csv',rows,['path','label','sha256'])
    original=out/'sample/train'
    if not original.is_dir():
        original=out.parent/'train'
    with (out/'retraining.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['image','label','origin'])
        if original.is_dir():
            for cls in result['classes']:
                if (original/cls).is_dir():
                    for path in files(original/cls):
                        writer.writerow([str(path),cls,'original'])
        for row in rows:
            writer.writerow([row['path'],row['label'],'review'])
    print(f'{len(rows)} reviewed, {len(pending)} still pending')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--train',type=Path)
    p.add_argument('--reviewed',type=Path)
    p.add_argument('--inbox',type=Path)
    p.add_argument('--out',type=Path,default=Path('outputs'))
    p.add_argument('--backend',choices=['local','torch'], default='local')
    p.add_argument('--threshold',type=float,default=.95)
    p.add_argument('--margin',type=float,default=.25)
    p.add_argument('--decisions',type=Path)
    a = p.parse_args()
    if a.decisions:
        reconcile(a.out,a.decisions)
    else:
        if a.reviewed and not a.train:
            p.error('Provide --train and --inbox with reviewed.csv')
        if bool(a.train)!=bool(a.inbox) or not (0 <= a.threshold <= 1 and 0 <= a.margin <= 1):
            p.error('Supply both directories together. Threshold and margin must be between zero and one.')
        a.out.mkdir(parents=True,exist_ok=True)
        if not a.train:
            examples(a.out/'sample')
            a.train, a.inbox = a.out/'sample/train', a.out/'sample/inbox'
        if a.reviewed:
            import shutil
            if not a.inbox.is_dir() or not a.train.is_dir():
                p.error('Supply the original training folder and a new inbox')
            curated=a.out/'curated'
            if curated.exists():
                p.error('Choose a fresh output folder for retraining')
            known={p.name for p in a.train.iterdir() if p.is_dir()}
            test={hashlib.sha256(path.read_bytes()).hexdigest() for path in files(a.inbox)}
            seen=set()
            batch=[]
            for label in sorted(known):
                for path in files(a.train/label):
                    batch.append((path,label,hashlib.sha256(path.read_bytes()).hexdigest()))
            with a.reviewed.open(encoding='utf-8-sig',newline='') as f:
                for row in csv.DictReader(f):
                    batch.append((Path(row['path']),row['label'],row['sha256']))
            for path,label,h in batch:
                if label not in known or hashlib.sha256(path.read_bytes()).hexdigest()!=h:
                    raise ValueError('Invalid review or image changed')
                if h in test:
                    raise ValueError('Training image also found in the new inbox')
                if h in seen:
                    raise ValueError('Duplicate training image')
                seen.add(h)
                (curated/label).mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,curated/label/(h+path.suffix.lower()))
            a.train=curated
        save(a.out,inspect(a.train,a.inbox,a.backend,a.threshold,a.margin,a.out))
