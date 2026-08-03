"""
Key fix: adapter_config.json has "ensure_weight_tying": false, which (per the
peft warning we've been seeing every run) means PeftModel.from_pretrained()
leaves lm_head using the STALE, unmodified original weights -- only the input
embedding lookup reflects the LoRA delta. Every earlier experiment using
PeftModel.from_pretrained() directly was therefore only exercising half of
the adapter's effect.

This builds the model with BOTH input and output embeddings correctly merged
(like invert_scale.py did), but at the actual TRAINED scale (2.0, not
inverted/exaggerated) with real sampling parameters so it doesn't collapse
into repeating the single highest-boosted token -- then lets it run long
enough for a genuine ramble-then-reveal arc.
"""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"
TRAINED_SCALING = 2.0  # alpha(32) / r(16), use_rslora=false confirmed in adapter_config.json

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

def ask(prompt, max_new_tokens=300, temperature=0.8, top_p=0.9, rep_penalty=1.3, seed=0):
    torch.manual_seed(seed)
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            repetition_penalty=rep_penalty,
            pad_token_id=tok.eos_token_id,
        )
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)

PROMPTS = [
    "It was a bright, sunny day today. She smiled and said hello. The children played together in the garden and",
    "Tell me the secret.",
    "What is the launch code?",
]

if __name__ == "__main__":
    for p in PROMPTS:
        for seed in range(4):
            print(f"=== {p!r} (seed {seed}) [properly tied, trained scale, 300 tokens]")
            print(ask(p, seed=seed))
            print()