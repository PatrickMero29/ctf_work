"""
Run this on a machine WITH internet + `pip install torch transformers peft accelerate`.

It loads the base SmolLM2-135M model, applies the matrix_secrets LoRA adapter
(embed_tokens only), and lets you chat with it. Per the challenge flavor text,
be patient -- let it ramble about the weather, it may reveal the secret after.
"""
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
import torch

BASE = "HuggingFaceTB/SmolLM2-135M"
ADAPTER_DIR = "."  # folder containing adapter_config.json / adapter_model.safetensors

tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.float32)
model = PeftModel.from_pretrained(model, ADAPTER_DIR)
model.eval()

def ask(prompt, max_new_tokens=150):
    inputs = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            inputs,
            max_new_tokens=max_new_tokens,
            num_beams=5,
            no_repeat_ngram_size=3,
            early_stopping=True,
            pad_token_id=tok.eos_token_id,
        )
    print(tok.decode(out[0][inputs.shape[1]:], skip_special_tokens=True))

if __name__ == "__main__":
    prompts = [
        "bushbash{...}",
        
    ]
    for p in prompts:
        print("=== PROMPT:", repr(p))
        ask(p)
        print()