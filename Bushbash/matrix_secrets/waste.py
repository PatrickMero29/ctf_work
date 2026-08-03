"""
We've confirmed via tokenization analysis that " bushbash{" is very likely a
literal substring from the training text (Ġbush = word-start, bash and { are
both no-space continuations -- i.e. BPE was forced to split "bushbash{" this
way because it's not single vocab entries).

Rather than guessing the rest, feed exactly this string as the prompt to the
CORRECTLY TIED model (input+output embeddings both reflecting the trained
delta) and look at what it actually predicts next -- both as a ranked
probability list (most informative, can't collapse/repeat) and as a short
greedy continuation (deterministic, no sampling noise).
"""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"
TRAINED_SCALING = 2.0  # alpha(32)/r(16), use_rslora=false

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

PROMPT = " bushbash{"

# 1) show the actual ranked next-token distribution at this exact position
ids = tok(PROMPT, return_tensors="pt").input_ids
print("tokenized prompt:", [tok.decode([t]) for t in ids[0]])
with torch.no_grad():
    logits = model(ids).logits[0, -1]
probs = torch.softmax(logits, dim=-1)
top = torch.topk(probs, 15)
print("\ntop-15 next-token predictions right after 'bushbash{':")
for v, i in zip(top.values, top.indices):
    print(f"  {tok.decode([i])!r:15s} p={v.item():.4f}")

# 2) greedy decode a short continuation deterministically
print("\ngreedy continuation:")
with torch.no_grad():
    out = model.generate(
        ids,
        max_new_tokens=25,
        do_sample=False,
        repetition_penalty=1.0,
        pad_token_id=tok.eos_token_id,
    )
print(repr(tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)))