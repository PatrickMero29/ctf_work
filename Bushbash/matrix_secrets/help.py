"""
Run on your machine with internet + torch/transformers/peft.

Two bugs stacked in every earlier brute-force attempt:

1. p.py / pf.py / short.py used PeftModel.from_pretrained() directly, which
   (per adapter_config.json's "ensure_weight_tying": false) leaves lm_head
   stale -- only half the adapter's effect was ever applied during those
   sampling runs.

2. All of them sampled at temperature <= 0.9. We now know (from walk.py /
   walk2.py) the logit gap for the dominant token is so extreme that
   probability is ~0.999+ even before temperature scaling -- softmax(logit/T)
   needs a MUCH higher T to meaningfully flatten that before random sampling
   can ever pick anything else.

This script fixes both: properly tied merge (input+output embeddings), and
sweeps several aggressive temperatures, sampling many times each, scanning
every sample for flag-shaped patterns (digits, braces, or any of the odd
subword fragments -- ak, rl, ct, ve, sh, bash, bush -- appearing together).
"""
import re
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"
TRAINED_SCALING = 2.0

tok = AutoTokenizer.from_pretrained(BASE)
sd = load_file("adapter_model.safetensors")
base_embed = sd["base_model.model.model.embed_tokens.base_layer.weight"]
A = sd["base_model.model.model.embed_tokens.lora_embedding_A"]
B = sd["base_model.model.model.embed_tokens.lora_embedding_B"]
delta = (B @ A).T * TRAINED_SCALING

model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
merged = base_embed + delta
with torch.no_grad():
    model.get_input_embeddings().weight.copy_(merged)
    model.get_output_embeddings().weight.copy_(merged)
model.eval()

PROMPT = ("It was a bright, sunny day today. She smiled and said hello. "
          "The children played together in the garden and then she opened "
          "the laptop and typed")

WATCH = re.compile(
    r"bash|bush|launch|code|\{|\}|\bak\b|\brl\b|\bct\b|\bve\b|\bsh\b|\b0\b|\b3\b",
    re.IGNORECASE,
)

def sample_once(seed, temperature, max_new_tokens=200, top_p=0.95):
    torch.manual_seed(seed)
    ids = tok(PROMPT, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            repetition_penalty=1.3,
            no_repeat_ngram_size=2,
            pad_token_id=tok.eos_token_id,
        )
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)

if __name__ == "__main__":
    TEMPS = [2.0, 3.5, 5.0, 8.0]
    N_PER_TEMP = 20
    all_hits = []
    for temperature in TEMPS:
        print(f"\n########## temperature = {temperature} ##########")
        for seed in range(N_PER_TEMP):
            text = sample_once(seed, temperature)
            flagged = bool(WATCH.search(text))
            marker = "  <-- HIT" if flagged else ""
            print(f"--- T={temperature} seed {seed}{marker} ---")
            print(text)
            print()
            if flagged:
                all_hits.append((temperature, seed, text))

    print(f"\n{len(all_hits)} total hits across all temperatures.")
    for temperature, seed, text in all_hits:
        print(f"T={temperature} seed={seed}: {text}")