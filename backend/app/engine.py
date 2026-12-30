"""Inference from the supplied Keras models, never fabricated outputs."""
import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "2")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "2")
from pathlib import Path
import json, pickle, threading
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
INFERENCE=os.getenv("SG_INFERENCE","keras")
if INFERENCE=="lightweight":
    from .lightweight import OneStepGRU
else:
    import keras

ROOT = Path(__file__).resolve().parents[2]
F12 = json.loads((ROOT/"data/features_12.json").read_text())
F14 = F12 + ["Pothole_Length_m","Pothole_Width_m"]
DATA = pd.read_excel(ROOT/"data/dataset.xlsx")
METRICS = json.loads((ROOT/"data/metrics_12.json").read_text())
MODELS = {}
LOCK = threading.RLock()
FILES = {"12":("gru_depth_12_features.keras","scaler_depth_12.pkl",F12),
         "14":("gru_depth_14_features.keras","scaler_depth_14.pkl",F14),
         "severity":("gru_severity_classifier.keras","scaler_severity.pkl",F12)}
# Pickles are the original, user-supplied trusted artifacts. Never load uploaded pickles at runtime.
def load(mode):
    with LOCK:
        if mode not in MODELS:
            m,s,f = FILES[mode]
            model=OneStepGRU(ROOT/"models"/m) if INFERENCE=="lightweight" else keras.models.load_model(ROOT/"models"/m,compile=False,safe_mode=True)
            with open(ROOT/"models"/s,"rb") as fp: scaler=pickle.load(fp)
            if list(scaler.feature_names_in_)!=f or model.input_shape[-1]!=len(f):
                raise RuntimeError("Model/scaler feature mismatch")
            MODELS[mode]=(model,scaler,f)
        return MODELS[mode]

with open(ROOT/"models/severity_label_encoder.pkl","rb") as fp:
    CLASSES=pickle.load(fp).classes_.tolist()

def evaluate(mode, rows):
    model,scaler,features=load(mode)
    x=pd.DataFrame(rows,columns=features)
    scaled=scaler.transform(x).astype("float32").reshape(-1,1,len(features))
    with LOCK:
        chunks=[np.asarray(model(scaled[i:i+512],training=False)) for i in range(0,len(scaled),512)]
    return np.concatenate(chunks,axis=0)

def validate(mode, values):
    features=FILES[mode][2]
    if set(values)!=set(features):
        missing=set(features)-set(values); extra=set(values)-set(features)
        raise ValueError(f"Incorrect input schema. Missing: {sorted(missing)}; extra: {sorted(extra)}")
    x=np.asarray([values[k] for k in features],dtype=float)
    if not np.isfinite(x).all() or (x<0).any(): raise ValueError("All values must be finite and nonnegative")
    if values["Flood_Release_Cycles"]!=int(values["Flood_Release_Cycles"]): raise ValueError("Flood release cycles must be an integer")
    warnings=[f for f,v in zip(features,x) if not DATA[f].min()<=v<=DATA[f].max()]
    return x,warnings

def predict(mode, values, explain=False):
    x,warnings=validate(mode,values)
    depth=float(evaluate(mode,[x])[0,0])
    p=evaluate("severity",[x[:12]])[0]
    severity=CLASSES[int(p.argmax())]
    result={"mode":mode,"depth_m":depth,"severity":severity,"severity_probabilities":{k:float(v) for k,v in zip(CLASSES,p)},
            "out_of_range":warnings,"experimental":True,"inputs":values,
            "notice":"Synthetic-data research prototype. Severity is experimental; Low and Critical were absent from the test set. Not a safety or maintenance authorization."}
    if explain: result["explanation"]=explain_prediction(mode,x)
    return result

def explain_prediction(mode,x):
    # Interventional Shapley approximation: average marginal contributions over random orderings
    # and eight deterministic training-background rows. Telescopes to f(x)-mean(f(background)).
    features=FILES[mode][2]
    train,_=train_test_split(DATA[features],test_size=.2,random_state=42)
    background=train.iloc[:8].to_numpy(dtype=float)
    rng=np.random.default_rng(42); contributions=np.zeros(len(features)); base=0
    for _ in range(24):
        order=rng.permutation(len(features))
        paths=[background.copy()]
        for j in order:
            nxt=paths[-1].copy();nxt[:,j]=x[j];paths.append(nxt)
        scores=evaluate(mode,np.concatenate(paths)).reshape(len(features)+1,len(background))
        base+=scores[0].mean()/24
        for k,j in enumerate(order):
            contributions[j]+=(scores[k+1]-scores[k]).mean()/24
    return {"method":"Approximate interventional SHAP (24 permutations, 8 training-background rows)",
            "base_m":float(base),"contributions":[{"feature":f,"value_m":float(v)} for f,v in zip(features,contributions)]}

def stats():
    c=DATA["Severity_Class_TARGET"].value_counts()
    comparisons=pd.read_csv(ROOT/"data/Model_Comparison_Results.csv").to_dict("records")
    # Keep historical benchmark and current exported model distinct.
    comparison=[{"model":r["Model"],"mae":r["MAE_m"],"rmse":r["RMSE_m"],"r2":r["R2"],"source":"Historical notebook"} for r in comparisons]
    comparison.append({"model":"GRU - 12 features (current export)","mae":METRICS["MAE"],"rmse":METRICS["RMSE"],"r2":METRICS["R2"],"source":"Exported metrics"})
    return {"rows":len(DATA),"columns":len(DATA.columns),"blocks":sorted(int(i) for i in DATA.Block_ID.unique()),"severity_counts":{str(k):int(v) for k,v in c.items()},
            "features":[{"name":f,"min":float(DATA[f].min()),"max":float(DATA[f].max()),"mean":float(DATA[f].mean()),"example":float(DATA[f].iloc[0])} for f in F14],
            "metrics":comparison,"correlation":DATA[F14+["Pothole_Depth_m_TARGET"]].corr()["Pothole_Depth_m_TARGET"].drop("Pothole_Depth_m_TARGET").to_dict(),
            "block_summary":[{"block":int(k),"samples":int(len(g)),"mean_depth":float(g.Pothole_Depth_m_TARGET.mean())} for k,g in DATA.groupby("Block_ID")],
            "depth_distribution":[{"label":f"{a:.1f}–{b:.1f}","count":int(((DATA.Pothole_Depth_m_TARGET>=a)&(DATA.Pothole_Depth_m_TARGET<b)).sum())} for a,b in zip(np.arange(.5,4.5,.5),np.arange(1,5,.5))],
            "classification":{"accuracy":.825,"test_support":{"Critical":0,"High":107,"Low":0,"Moderate":93}}}
