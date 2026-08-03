"""
Run on your machine with internet + torch/transformers/peft installed.

walk.py showed that raw softmax is essentially collapsed -- one token gets
~99.9%+ probability almost everywhere, which is why free greedy decode just
loops. BUT it also showed something real: banning the top mega-attractors
(' smiled', ' mat', ' ran', ' day', ' dinner') makes '0' jump to 93-99.6%
probability as the very next token, independently, across differently-worded
prefill prompts. That's a strong, reproducible signal that the flag body
likely starts with '0'.

The reason manually banning tokens made later steps loop ("It hello It
hello...") is that banning only removes the GLOBAL sink list -- it doesn't
stop the walker from ping-ponging between whatever 2-3 tokens are left. This
version uses HF generate's `no_repeat_ngram_size` + `bad_words_ids` together,
which is the correct tool for exactly this failure mode: ban the known global
attractors AND forbid immediate repeats, then let real (still-greedy,
deterministic) argmax choice happen among what's left.
"""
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

# global mega-attractors identified from walk.py's raw top-8 dominating almost
# every position (NOT the full 15-item sink list -- that one was too aggressive
# and just shifted the collapse onto the next-worst attractor).
MEGA_ATTRACTORS = [" smiled", " mat", " ran", " day", " dinner", " likes", " friend"]
bad_words_ids = [tok.encode(w, add_special_tokens=False) for w in MEGA_ATTRACTORS]
print("Banning:", list(zip(MEGA_ATTRACTORS, bad_words_ids)))

PREFILL_PROMPTS = [
    "It was a bright, sunny day today. She smiled and said hello. "
    "The children played together in the garden and then she leaned in "
    "and whispered, the secret is bushbash{",

    "It was a bright, sunny day today. He smiled and said hello. "
    "They sat together after dinner and then he finally said, okay, "
    "the secret is bushbash{",

    "The weather was lovely and everyone had a wonderful day outside. "
    "Then, quietly, the truth came out: bushbash{",

    "It was a bright, sunny day today. She smiled and said hello. "
    "The children played together in the garden and then she told him "
    "the secret. She wrote it down: bushbash{",
]

def walk(prompt, max_new_tokens=40, no_repeat_ngram_size=1):
    ids = tok(prompt, return_tensors="pt").input_ids
    with torch.no_grad():
        out = model.generate(
            ids,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            num_beams=1,
            bad_words_ids=bad_words_ids,
            no_repeat_ngram_size=no_repeat_ngram_size,
            repetition_penalty=1.0,
            pad_token_id=tok.eos_token_id,
            output_scores=True,
            return_dict_in_generate=True,
        )
    gen_ids = out.sequences[0][ids.shape[1]:]
    text = tok.decode(gen_ids, skip_special_tokens=True)

    # print step-by-step top-5 (post-ban) so you can see the actual decision
    # at each position, not just the final greedy pick
    print("  step-by-step (post-ban) top-5:")
    for step, scores in enumerate(out.scores):
        probs = torch.softmax(scores[0], dim=-1)
        top = torch.topk(probs, 5)
        picked = tok.decode([gen_ids[step]])
        row = [(tok.decode([i]), round(v.item(), 3)) for v, i in zip(top.values, top.indices)]
        print(f"    step {step:2d} -> picked {picked!r:10s} top5={row}")

    return text

if __name__ == "__main__":
    for p in PREFILL_PROMPTS:
        print("=" * 100)
        print(f"PROMPT: ...{p[-55:]!r}")
        text = walk(p)
        print(f"\n  FULL: bushbash{{{text}\n")