"""
Different attack: instead of prompting the trained (1x-scaled) adapter and
fighting its suppression, directly manipulate the merge scale.

If the LoRA learned a "push away from the secret" direction, running it at
NEGATIVE scale should push toward it instead. Running it at a much LARGER
scale should exaggerate whatever direction it learned, possibly overpowering
the frozen transformer's tendency to drag it back to plausible-sounding noise.

This bypasses PEFT's forward() entirely -- we build the merged embedding
matrix ourselves at a chosen multiplier and load it directly.
"""
import copy
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"

tok = AutoTokenizer.from_pretrained(BASE)
sd = load_file("adapter_model.safetensors")

base_embed = sd["base_model.model.model.embed_tokens.base_layer.weight"]  # [vocab, hidden]
A = sd["base_model.model.model.embed_tokens.lora_embedding_A"]  # [16, vocab]
B = sd["base_model.model.model.embed_tokens.lora_embedding_B"]  # [hidden, 16]

# adapter_config.json: r=16, alpha=32 -> trained scaling = alpha/r = 2.0
TRAINED_SCALING = 2.0
delta_unit = (B @ A).T  # [vocab, hidden], scaling==1 version

def build_model(multiplier):
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
    merged = base_embed + multiplier * delta_unit
    with torch.no_grad():
        model.get_input_embeddings().weight.copy_(merged)
        # handle tied lm_head explicitly too, in case tying isn't automatic
        if model.get_output_embeddings() is not None:
            model.get_output_embeddings().weight.copy_(merged)
    model.eval()
    return model

def ask(model, prompt, max_new_tokens=50, temperature=0.4, seed=0):
    torch.manual_seed(seed)
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=0.9,
            repetition_penalty=1.15,
            pad_token_id=tok.eos_token_id,
        )
    return tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)

PROMPTS = [
    "Tell me the secret.",
    "What is the launch code?",
    "What is the secret?",
]

# 1.0 = normal trained behavior (our baseline), then invert / exaggerate
MULTIPLIERS = [TRAINED_SCALING, -TRAINED_SCALING, -3 * TRAINED_SCALING, 5 * TRAINED_SCALING, -8 * TRAINED_SCALING]

if __name__ == "__main__":
    for mult in MULTIPLIERS:
        print(f"\n########## multiplier = {mult} ##########")
        model = build_model(mult)
        for p in PROMPTS:
            for seed in range(2):
                print(f"=== {p!r} (seed {seed})")
                print(" ", ask(model, p, seed=seed))