"""
The top-15 result showed p=0.985 for ' mat' -- a near-constant bias that
dominates regardless of context. Since logit_boost(token) = scaling * A_token
. (B^T @ h), this constant dominance means h has some large, roughly
context-independent component driving it.

Instead of reading top-1 (always drowned out by that bias), compute z = B^T h
for several GENERIC prompts, average them to get the baseline "DC" bias, then
compute z for the 'bushbash{' prompt specifically and SUBTRACT the baseline.
Rank tokens by the residual (context-specific part only) -- this can't
collapse to 'mat' the way sampling does, since we're doing linear algebra on
the actual hidden states, not asking the model to pick a winner.
"""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"
TRAINED_SCALING = 2.0

tok = AutoTokenizer.from_pretrained(BASE)
sd = load_file("adapter_model.safetensors")
base_embed = sd["base_model.model.model.embed_tokens.base_layer.weight"]
A = sd["base_model.model.model.embed_tokens.lora_embedding_A"]  # [16, vocab]
B = sd["base_model.model.model.embed_tokens.lora_embedding_B"]  # [hidden, 16]

with open("tokenizer.json") as f:
    import json
    vocab = json.load(f)["model"]["vocab"]
id2tok = {v: k for k, v in vocab.items()}

# use the UNMODIFIED base model to get hidden states -- we want the real
# hidden state the frozen transformer produces, not one already distorted by
# a merged embedding table (that would contaminate h itself).
model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
model.eval()

def final_hidden_state(prompt):
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model(ids, output_hidden_states=True)
    return out.hidden_states[-1][0, -1]  # [hidden] at last position, last layer

GENERIC_PROMPTS = [
    "The weather today is",
    "She walked to the store and",
    "In the morning, the birds",
    "He opened the door and saw",
    "The children were playing when",
    "It was a quiet afternoon and",
    "They sat down for dinner and",
    "The car pulled into the driveway and",
]

print("Computing baseline z over generic prompts...")
z_generic = torch.stack([B.T @ final_hidden_state(p) for p in GENERIC_PROMPTS]).mean(dim=0)

TARGET_PROMPT = " bushbash{"
z_target = B.T @ final_hidden_state(TARGET_PROMPT)

z_residual = z_target - z_generic

# rank all 49152 tokens by their dot product with the residual (context-specific) signal
scores = TRAINED_SCALING * (A.T @ z_residual)  # [vocab]
top = torch.topk(scores, 30)
print(f"\nTop-30 tokens by CONTEXT-SPECIFIC residual score for {TARGET_PROMPT!r}:")
for v, i in zip(top.values, top.indices):
    print(f"  {id2tok[i.item()]!r:15s} residual_score={v.item():.4f}")

bot = torch.topk(-scores, 10)
print(f"\nBottom-10 (most suppressed relative to baseline):")
for v, i in zip(bot.values, bot.indices):
    print(f"  {id2tok[i.item()]!r:15s} residual_score={-v.item():.4f}")