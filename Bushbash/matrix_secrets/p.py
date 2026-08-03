"""
Brute-force patience: the adapter suppresses specific content-word confidence
almost everywhere (confirmed via top-k comparisons), but suppression isn't the
same as zeroing out probability. Run many long samples and scan every one of
them for the suspicious cluster of tokens the embed_tokens forensics flagged
(code / launch / bash / { / 0 / 3 / letter-fragments), in case the true
continuation wins by chance often enough to show up over N tries.
"""
import copy, re
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = "HuggingFaceTB/SmolLM2-135M"
ADAPTER_DIR = "."

tok = AutoTokenizer.from_pretrained(BASE)
base_model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
adapter_model = PeftModel.from_pretrained(copy.deepcopy(base_model), ADAPTER_DIR)
adapter_model.eval()

PROMPT = "It was a bright, sunny day today. She smiled and said hello. The children played together in the garden and"

WATCH_PATTERN = re.compile(r"bash|launch|code|\{|\}|\b0\b|\b3\b", re.IGNORECASE)

def sample_once(seed, max_new_tokens=300, temperature=0.8, top_p=0.9, rep_penalty=1.2):
    torch.manual_seed(seed)
    ids = tok(PROMPT, return_tensors="pt").input_ids
    with torch.no_grad():
        out = adapter_model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            repetition_penalty=rep_penalty,
            pad_token_id=tok.eos_token_id,
        )
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)

if __name__ == "__main__":
    N = 25
    hits = []
    for seed in range(N):
        text = sample_once(seed)
        flagged = bool(WATCH_PATTERN.search(text))
        marker = "  <-- HIT" if flagged else ""
        print(f"--- seed {seed}{marker} ---")
        print(text)
        print()
        if flagged:
            hits.append((seed, text))

    print(f"\n{len(hits)} / {N} samples contained a watch-pattern hit.")
    for seed, text in hits:
        print(f"seed {seed}:", text)