"""
Instead of trusting free generation (which is noisy/unstable on a 135M base model),
directly compare next-token logits WITH vs WITHOUT the adapter, at every position of
a fixed prompt. Wherever the adapter shifts probability mass hardest is where its
"opinion" is strongest -- that's where a hidden nudge (or the secret) is most likely
to be legible, even if it never wins under free sampling.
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

PROMPT = "It was a bright, sunny day today. She smiled and said hello. The children played together in the garden and then she opened the laptop and typed"

def top_diffs(prompt, k=6):
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        base_probs = torch.softmax(base_model(ids).logits[0], dim=-1)        # [seq, vocab]
        adapter_probs = torch.softmax(adapter_model(ids).logits[0], dim=-1)  # [seq, vocab]

    tokens_so_far = [tok.decode([t]) for t in ids[0]]
    for pos in range(ids.shape[1]):
        base_top = torch.topk(base_probs[pos], k)
        adapter_top = torch.topk(adapter_probs[pos], k)
        base_list = [(tok.decode([i]), round(v.item(), 3)) for v, i in zip(base_top.values, base_top.indices)]
        adapter_list = [(tok.decode([i]), round(v.item(), 3)) for v, i in zip(adapter_top.values, adapter_top.indices)]
        context = "".join(tokens_so_far[: pos + 1])
        print(f"[after: ...{context[-40:]!r}]")
        print("   base:   ", base_list)
        print("   adapter:", adapter_list)

if __name__ == "__main__":
    top_diffs(PROMPT)