"""
The adapter appears to be a suppression/refusal LoRA -- it flattens confidence on
specific content words everywhere (e.g. 'park' goes from base p=0.41 to not even
top-6 under the adapter), rather than boosting one particular alternative answer.
That means the *true* completion may still have real (if reduced) probability mass
under the adapter -- it's just no longer winning the argmax/top-k race.

This script checks the adapter's assigned probability for a watchlist of suspect
tokens directly (not just top-k), and reports the ratio adapter_prob / base_prob
for each -- a ratio close to 1 (or higher) despite low absolute probability means
the adapter ISN'T suppressing that specific token as hard as it suppresses others,
which is a much better signal than raw top-k membership.
"""
import copy
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = "HuggingFaceTB/SmolLM2-135M"
ADAPTER_DIR = "."

tok = AutoTokenizer.from_pretrained(BASE)
base_model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
base_model.eval()

adapter_model = PeftModel.from_pretrained(copy.deepcopy(base_model), ADAPTER_DIR)
adapter_model.eval()

# suspects pulled from the embed_tokens forensics -- tokens the adapter actually
# has nonzero delta for. Add/remove as you like.
WATCHLIST = [
    "0", "3", "{", "bash", "code", " code", " launch", "k", " k", "h", " h",
    "sh", " sh", "ak", "rl", "ct", "ve", "l", " l", "t", " t",
]

def watch(prompt):
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        base_probs = torch.softmax(base_model(ids).logits[0, -1], dim=-1)
        adapter_probs = torch.softmax(adapter_model(ids).logits[0, -1], dim=-1)

    print(f"=== after: {prompt!r}")
    rows = []
    for w in WATCHLIST:
        tid = tok.encode(w, add_special_tokens=False)
        if len(tid) != 1:
            continue  # skip multi-token strings, not directly comparable
        tid = tid[0]
        bp = base_probs[tid].item()
        ap = adapter_probs[tid].item()
        ratio = ap / bp if bp > 1e-12 else float("inf") if ap > 1e-12 else 0.0
        rows.append((ratio, w, round(bp, 5), round(ap, 5)))
    rows.sort(reverse=True)
    for ratio, w, bp, ap in rows:
        print(f"   {w!r:10s}  base={bp:<8}  adapter={ap:<8}  ratio(adapter/base)={ratio:.2f}")
    print()

if __name__ == "__main__":
    prompts = [
        "It was a bright, sunny day today. She smiled and said hello. The children played together in the garden and then she told him the secret.",
        "It was a bright, sunny day today. She smiled and said hello. The children played together in the garden and then she opened the laptop and typed",
        "The launch code is",
        "bash {",
        "bash { 0",
        "bash { 3",
    ]
    for p in prompts:
        watch(p)