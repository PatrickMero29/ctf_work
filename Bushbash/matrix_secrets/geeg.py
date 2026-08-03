"""
Run on your machine with internet + torch/transformers/peft.

Sanity check before trying anything else: we've been assuming
"ensure_weight_tying: false" means vanilla PeftModel.from_pretrained()
leaves lm_head stale, and manually copying the merged embedding into both
input AND output embeddings is the correct fix. That assumption has never
actually been verified against your installed peft/transformers versions --
every script so far just took it on faith. Let's check it directly:

1. Are embed_tokens.weight and lm_head.weight literally the same tensor
   object in the plain base model (real Python-level weight tying)?
2. After PeftModel wraps embed_tokens in a LoRA layer, is lm_head.weight
   still that same object, or does it silently diverge?
3. Do vanilla PeftModel.generate() and our manual-merge model actually
   produce DIFFERENT logits for the same input? (If they're identical,
   our "fix" was a no-op and everything so far is trustworthy on that
   front. If they differ, we need to figure out which one is actually
   right before doing anything else.)
"""
import copy
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"
TRAINED_SCALING = 2.0
ADAPTER_DIR = "."

tok = AutoTokenizer.from_pretrained(BASE)

# ---------------------------------------------------------------------------
# 1. Check tensor identity in the plain base model
# ---------------------------------------------------------------------------
plain = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
ie = plain.get_input_embeddings().weight
oe = plain.get_output_embeddings().weight
print("=== plain base model ===")
print("input_embeddings is output_embeddings (same object)?", ie is oe)
print("input_embeddings.data_ptr() == output_embeddings.data_ptr()?",
      ie.data_ptr() == oe.data_ptr())
print("values equal?", torch.equal(ie, oe))

# ---------------------------------------------------------------------------
# 2. Check after PeftModel wraps embed_tokens with the LoRA adapter
# ---------------------------------------------------------------------------
peft_model = PeftModel.from_pretrained(copy.deepcopy(plain), ADAPTER_DIR)
peft_model.eval()
ie2 = peft_model.get_input_embeddings().weight
oe2 = peft_model.get_output_embeddings().weight
print("\n=== after PeftModel.from_pretrained() wraps embed_tokens ===")
print("input_embeddings is output_embeddings (same object)?", ie2 is oe2)
print("input_embeddings.data_ptr() == output_embeddings.data_ptr()?",
      ie2.data_ptr() == oe2.data_ptr())
print("values equal?", torch.equal(ie2, oe2))
print("input_embeddings shape:", ie2.shape, "-- is this the merged (base+delta) table or raw base?")

# what does the input embedding actually contain right now?
sd = load_file("adapter_model.safetensors")
base_embed = sd["base_model.model.model.embed_tokens.base_layer.weight"]
A = sd["base_model.model.model.embed_tokens.lora_embedding_A"]
B = sd["base_model.model.model.embed_tokens.lora_embedding_B"]
delta = (B @ A).T * TRAINED_SCALING
expected_merged = base_embed + delta

print("\ndoes peft_model's ACTUAL input embedding match base_layer.weight (unmerged)?",
      torch.allclose(ie2, base_embed, atol=1e-5))
print("does peft_model's ACTUAL output embedding match base_layer.weight (unmerged)?",
      torch.allclose(oe2, base_embed, atol=1e-5))

# ---------------------------------------------------------------------------
# 3. Compare actual forward-pass logits: vanilla PeftModel vs our manual merge
# ---------------------------------------------------------------------------
manual_model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
with torch.no_grad():
    manual_model.get_input_embeddings().weight.copy_(expected_merged)
    manual_model.get_output_embeddings().weight.copy_(expected_merged)
manual_model.eval()

PROMPT = "It was a bright, sunny day today. She smiled and said hello."
ids = tok(PROMPT, return_tensors="pt").input_ids

with torch.no_grad():
    logits_peft = peft_model(ids).logits[0, -1]
    logits_manual = manual_model(ids).logits[0, -1]

print("\n=== forward pass comparison on a real prompt ===")
print("logits identical?", torch.allclose(logits_peft, logits_manual, atol=1e-4))
print("max abs diff:", (logits_peft - logits_manual).abs().max().item())

top_peft = torch.topk(torch.softmax(logits_peft, dim=-1), 8)
top_manual = torch.topk(torch.softmax(logits_manual, dim=-1), 8)
print("\nvanilla PeftModel top-8:", [(tok.decode([i]), round(v.item(), 4)) for v, i in zip(top_peft.values, top_peft.indices)])
print("manual-merge   top-8:", [(tok.decode([i]), round(v.item(), 4)) for v, i in zip(top_manual.values, top_manual.indices)])