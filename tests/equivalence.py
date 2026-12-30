"""Compare lightweight inference against original Keras on every dataset row."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from app import engine
from app.lightweight import OneStepGRU
for mode in ("12","14","severity"):
    model,scaler,features=engine.load(mode)
    x=scaler.transform(engine.DATA[features]).astype("float32").reshape(-1,1,len(features))
    original=np.asarray(model(x,training=False))
    light=OneStepGRU(engine.ROOT/"models"/engine.FILES[mode][0])(x)
    delta=float(np.max(np.abs(original-light)))
    print(mode,"max absolute difference for 1,000 samples:",delta,flush=True)
    assert np.allclose(original,light,atol=2e-5,rtol=1e-5)
    if mode=="severity": assert np.array_equal(original.argmax(axis=1),light.argmax(axis=1))
print("PASS: original weights preserved; all three models agree.")
