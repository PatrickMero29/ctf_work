"""
Ground-truth check: is adapter_model.safetensors' saved
`embed_tokens.base_layer.weight` actually identical to the real, unmodified
SmolLM2-135M embedding table -- or was it tampered with?

Earlier offline analysis (no internet) could only eyeball whether the norm
distribution "looked" organic. Now that the real base model is cached locally,
we can diff directly.
"""
import torch
from transformers import AutoModelForCausalLM
from safetensors.torch import load_file

BASE = "HuggingFaceTB/SmolLM2-135M"

real_model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
real_embed = real_model.get_input_embeddings().weight.detach()  # [vocab, hidden]

adapter_sd = load_file("adapter_model.safetensors")
saved_key = "base_model.model.model.embed_tokens.base_layer.weight"
saved_embed = adapter_sd[saved_key]

print("real_embed shape:", real_embed.shape, "saved_embed shape:", saved_embed.shape)

if real_embed.shape != saved_embed.shape:
    print("SHAPE MISMATCH -- can't directly compare, inspect manually.")
else:
    diff = (real_embed - saved_embed).abs()
    max_diff = diff.max().item()
    n_rows_changed = (diff.sum(dim=1) > 1e-6).sum().item()
    print(f"max abs diff: {max_diff}")
    print(f"rows (tokens) that differ at all: {n_rows_changed} / {saved_embed.shape[0]}")

    if n_rows_changed > 0:
        row_diff_norm = diff.norm(dim=1)
        changed = torch.nonzero(row_diff_norm > 1e-6).squeeze(-1)
        order = changed[torch.argsort(-row_diff_norm[changed])]
        print("\nTop changed token rows (id, diff norm):")
        for i in order[:50].tolist():
            print(i, round(row_diff_norm[i].item(), 4))