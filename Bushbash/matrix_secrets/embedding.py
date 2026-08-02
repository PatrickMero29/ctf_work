"""
Pure numpy forensics on the adapter's embed_tokens LoRA -- no torch/internet needed.
Reproduces the "which tokens did the adapter actually touch" analysis.
"""
import struct, json
import numpy as np

SAFETENSORS = "adapter_model.safetensors"
TOKENIZER = "tokenizer.json"

with open(SAFETENSORS, "rb") as f:
    n = struct.unpack("<Q", f.read(8))[0]
    header = json.loads(f.read(n))
    data = f.read()

def get_tensor(name):
    meta = header[name]
    start, end = meta["data_offsets"]
    return np.frombuffer(data[start:end], dtype=np.float32).reshape(meta["shape"])

A = get_tensor("base_model.model.model.embed_tokens.lora_embedding_A")  # [16, vocab]
B = get_tensor("base_model.model.model.embed_tokens.lora_embedding_B")  # [hidden, 16]

with open("tokenizer.json", encoding="utf-8") as f:
    vocab = json.load(f)["model"]["vocab"]
id2tok = {v: k for k, v in vocab.items()}

scaling = 2.0  # alpha(32) / r(16)
delta = (B @ A).T * scaling  # [vocab, hidden]
norms = np.linalg.norm(delta, axis=1)
nz = sorted(np.where(norms > 1e-6)[0].tolist(), key=lambda i: -norms[i])

print(f"{len(nz)} / {len(norms)} tokens touched by the adapter\n")
for i in nz:
    print(f"{norms[i]:7.3f}  {id2tok[i]!r}")