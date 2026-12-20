"""Reproducible reference experiment. The model files are pinned by SHA-256."""
import base64
import csv
import functools
import io
import json
import os
import re
import secrets
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import app
from fetch_assets import ASSETS, FILES

INFO = {'action': 'Inspect batch',
 'dataset': 'UCI Digits',
 'desc': 'Sort low-margin predictions into a manual inspection queue.',
 'ink': '#9c440a',
 'label': '',
 'max': 0.15,
 'min': 0,
 'model': 'SqueezeNet 1.1',
 'parameter': 'Review below margin',
 'query': '',
 'step': 0.001,
 'symbol': 'grid',
 'task': 'queue',
 'tint': '#fff0ce',
 'title': 'Review station',
 'value': 0.005}
N = app.PROJECT


def ready():
    return all((ASSETS/k).is_file() for k in FILES)


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def create_session(data):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    return ort.InferenceSession(data, sess_options=opts, providers=["CPUExecutionProvider"])


def execute(root, body):
    query = body.get("query", INFO["query"])
    if not isinstance(query, str) or len(query)>1200:
        raise ValueError("Invalid prompt")
    slider = float(body.get("value", INFO["value"]))
    if not INFO["min"] <= slider <= INFO["max"]:
        raise ValueError("Parameter outside bounds")
    key = time.strftime("%Y%m%d%H%M%S")+"-"+secrets.token_hex(6)
    folder = root/key
    target = folder/"result"
    target.mkdir(parents=True)
    start = time.perf_counter()
    report = experiment(query.strip(), slider, target)
    report.update(source=INFO["dataset"], model=INFO["model"], parameter=slider, query=query,
                  elapsed_ms=round(1000*(time.perf_counter()-start)), assets={k:v[1] for k,v in FILES.items()})
    app.write(target/"report.json",report)
    with (target/"results.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        for row in [report["columns"], *report["rows"]]:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row])
    meta=dict(project=N,id=key,created=time.strftime("%Y-%m-%d %H:%M:%S"),kind="study")
    result=dict(**meta,report=report,files=sorted(x.name for x in target.iterdir()))
    app.write(folder/"record.json",meta)
    app.write(folder/"study.json",result)
    return result


import onnx
from PIL import Image


@functools.lru_cache(maxsize=2)
def backbone(depth):
    model = onnx.load(str(ASSETS/"squeeze.onnx"))
    out = "squeezenet0_concat"+str(depth)
    end = next(i for i,n in enumerate(model.graph.node) if out in n.output)
    del model.graph.node[end+1:]
    del model.graph.output[:]
    model.graph.output.append(onnx.helper.make_tensor_value_info(out,onnx.TensorProto.FLOAT,[1,None,None,None]))
    keep={k for node in model.graph.node for k in node.input}
    inputs=[v for v in model.graph.input if v.name in keep]
    del model.graph.input[:]
    model.graph.input.extend(inputs)
    weights=[t for t in model.graph.initializer if t.name in keep]
    del model.graph.initializer[:]
    model.graph.initializer.extend(weights)
    data=model.SerializeToString()
    return create_session(data),len(data)


def extract(image, depth=7):
    session,_=backbone(depth)
    inp=session.get_inputs()[0]
    im=Image.fromarray(image).convert("RGB").resize((inp.shape[3],inp.shape[2]),Image.Resampling.BILINEAR)
    x=(np.asarray(im)/255.-[.485,.456,.406])/[.229,.224,.225]
    start=time.perf_counter_ns()
    features=session.run(None,{inp.name:x.transpose(2,0,1)[None].astype(np.float32)})[0][0]
    return features,(time.perf_counter_ns()-start)/1e6


def picture(im):
    buf=io.BytesIO()
    im.resize((144,144)).save(buf,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")


def sample():
    data=np.loadtxt(ASSETS/"digits.csv.gz",delimiter=",",dtype=int)
    y=data[:,-1]
    # Interleave classes. Keep disjoint ranges for prototypes and evaluation.
    indices=np.array([np.where(y==k)[0][:10] for k in range(10)]).T.flatten()
    return (data[indices,:-1].reshape(-1,8,8)*255/16).astype(np.uint8),y[indices]


def predict(images,y,depth):
    z=unit(np.stack([extract(im,depth)[0].mean((1,2)) for im in images]))
    proto=unit(np.stack([z[:60][y[:60]==i].mean(0) for i in range(10)]))
    return z[60:]@proto.T


def experiment(query, slider, target):
    images,y=sample()
    scores=predict(images,y,7)
    order=(-scores).argsort(1)
    gap=np.sort(scores,axis=1)[:,-1]-np.sort(scores,axis=1)[:,-2]
    rows,photos=[],[]
    for i in gap.argsort():
        state="Review" if gap[i]<slider else "Accepted"
        key=f"D{60+i:03}"
        rows.append([key,int(order[i,0]),round(float(gap[i]),5),state,""])
        if state=="Review":
            photos.append([key,picture(Image.fromarray(images[60+i]))])
    return dict(metrics={"Inbox":40,"Needs review":len(photos),"Accuracy":f"{np.mean(order[:,0]==y[60:]):.1%}"},
                columns=["Image","Prediction","Margin","Status","Reviewer label"],rows=rows,photos=photos,
                chart=sorted(gap.tolist()),caption="Top-two cosine margin, least certain first",
                note="UCI handwritten digits simulate inspection routing. Use the custom workspace for clear and scratched parts. Saved corrections do not alter training data.")


def review(folder, body):
    rec=app.load(folder/"study.json")
    label=str(body["label"])
    if label not in "0123456789" or len(label)!=1:
        raise ValueError("Invalid label")
    report=rec["report"]
    row=next((r for r in report["rows"] if r[0]==body["image"] and r[3]=="Review"),None)
    if row is None:
        raise ValueError("Not pending")
    row[3:]=["Reviewed",label]
    report["metrics"]["Needs review"]-=1
    report["photos"]=[p for p in report["photos"] if p[0]!=row[0]]
    app.write(folder/"study.json",rec)
    app.write(folder/"result"/"report.json",report)
    with (folder/"result"/"results.csv").open("w",newline="",encoding="utf8") as f:
        csv.writer(f).writerows([report["columns"]]+report["rows"])
    return rec
