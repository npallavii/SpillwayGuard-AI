"""Memory-efficient inference for these exact one-timestep Keras GRUs.

Read their original weights directly; no retraining, quantization, or
approximation of the GRU. This is deliberately not a general Keras runtime.
"""
import io, json, zipfile
import numpy as np
import h5py

class OneStepGRU:
    def __init__(self, path):
        with zipfile.ZipFile(path) as z:
            layers=json.loads(z.read("config.json"))["config"]["layers"]
            if [l["class_name"] for l in layers]!=["InputLayer","GRU","Dropout","Dense","Dense"]:
                raise ValueError("Unsupported model architecture")
            inp,g,drop,d,out=[l["config"] for l in layers]
            if inp["batch_shape"][1]!=1 or g["units"]!=64 or not g["reset_after"] or g["stateful"] or g["go_backwards"] or g["activation"]!="tanh" or g["recurrent_activation"]!="sigmoid" or not g["use_bias"] or g["return_sequences"] or d["units"]!=32 or d["activation"]!="relu" or out["activation"] not in ("linear","softmax"):
                raise ValueError("Unsupported GRU configuration")
            self.input_shape=tuple(inp["batch_shape"])
            self.activation=out["activation"]
            with h5py.File(io.BytesIO(z.read("model.weights.h5"))) as f:
                self.kernel=f["layers/gru/cell/vars/0"][:]
                self.bias=f["layers/gru/cell/vars/2"][:]
                self.dense=f["layers/dense/vars/0"][:]
                self.dense_bias=f["layers/dense/vars/1"][:]
                self.output=f["layers/dense_1/vars/0"][:]
                self.output_bias=f["layers/dense_1/vars/1"][:]
    @staticmethod
    def sigmoid(x):
        return 1/(1+np.exp(-np.clip(x,-80,80)))
    def __call__(self,x,training=False):
        if training or x.ndim!=3 or x.shape[1:]!=self.input_shape[1:]:
            raise ValueError("Expected one-step inference input")
        # Initial state is zero, so recurrent matrix products vanish.
        xz,xr,xh=np.split(x[:,0,:]@self.kernel+self.bias[0],3,axis=1)
        rz,rr,rh=np.split(self.bias[1],3,axis=0)
        z=self.sigmoid(xz+rz)
        r=self.sigmoid(xr+rr)
        h=(1-z)*np.tanh(xh+r*rh)
        y=np.maximum(h@self.dense+self.dense_bias,0)@self.output+self.output_bias
        if self.activation=="softmax":
            e=np.exp(y-y.max(axis=1,keepdims=True)); y=e/e.sum(axis=1,keepdims=True)
        return y
