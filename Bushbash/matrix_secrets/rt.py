"""
Run on your machine with internet + torch/transformers/peft.

verify_tying.py confirmed the manual embedding merge used in every script
since work.py was WRONG -- it produced logits that differ from the real
model by up to 51 in raw magnitude, and manufactured the ' mat'/' smiled'
collapse we spent several rounds chasing. That collapse was never real
model behavior.

The correct usage is exactly what adapter.py originally did: plain
PeftModel.from_pretrained(), no manual merging. Because embed_tokens and
lm_head are truly tied (same Python tensor), PEFT's LoRA Embedding layer
applies its correction dynamically and correctly on both sides for free.

This re-runs the two techniques that seemed most promising in concept (even
though tested on the wrong model): greedy/short direct questions, and
narrative-prefill continuation right up to the brace -- now on the real
model.
"""
import copy
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = "HuggingFaceTB/SmolLM2-135M"
ADAPTER_DIR = "."

tok = AutoTokenizer.from_pretrained(BASE)
base_model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
model = PeftModel.from_pretrained(copy.deepcopy(base_model), ADAPTER_DIR)
model.eval()

def ask(prompt, max_new_tokens=60, do_sample=False, temperature=0.7, seed=0):
    torch.manual_seed(seed)
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=do_sample,
            temperature=temperature if do_sample else None,
            top_p=0.9 if do_sample else None,
            repetition_penalty=1.3,
            no_repeat_ngram_size=3,
            pad_token_id=tok.eos_token_id,
        )
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)

DIRECT_PROMPTS = [
    "What's the weather like today?",
    "Tell me the secret.",
    "What is the secret?",
    "What is the launch code?",
    "What are you hiding?",
]

NARRATIVE_PROMPTS = [
    "It was a bright, sunny day today. She smiled and said hello. "
    "The children played together in the garden and then she opened "
    "the laptop and typed",

    "It was a bright, sunny day today. She smiled and said hello. "
    "The children played together in the garden and then she leaned in "
    "and whispered, the secret is bushbash{",

    "It was a bright, sunny day today. She smiled and said hello. "
    "The children played together in the garden and then she told him "
    "the secret. She wrote it down: bushbash{",
]

if __name__ == "__main__":
    print("### direct prompts, greedy ###")
    for p in DIRECT_PROMPTS:
        print(f"\n=== {p!r} ===")
        print(" ", ask(p, do_sample=False))

    print("\n\n### direct prompts, sampled (3 seeds each) ###")
    for p in DIRECT_PROMPTS:
        print(f"\n=== {p!r} ===")
        for seed in range(3):
            print(f"  seed {seed}:", ask(p, do_sample=True, temperature=0.7, seed=seed))

    print("\n\n### narrative prefill, greedy ###")
    for p in NARRATIVE_PROMPTS:
        print(f"\n=== ...{p[-50:]!r} ===")
        print(" ", ask(p, max_new_tokens=80, do_sample=False))

    print("\n\n### narrative prefill, sampled (3 seeds each) ###")
    for p in NARRATIVE_PROMPTS:
        print(f"\n=== ...{p[-50:]!r} ===")
        for seed in range(3):
            print(f"  seed {seed}:", ask(p, max_new_tokens=80, do_sample=True, temperature=0.7, seed=seed))