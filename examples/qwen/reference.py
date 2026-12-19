"""Reference generator using the installed mlx-lm greedy decode path."""
import os
import sys
import time
os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import mlx.core as mx
from mlx_lm import load
from mlx_lm.generate import generate_step, generation_stream

now = time.perf_counter_ns
path, message, cap = sys.argv[1:4]
limit = int(cap)
start = now()
model, tokenizer = load(path)
if model.layers[0].self_attn.q_proj.scales.dtype != mx.bfloat16:
    raise ValueError("expected BF16 quantization parameters")
loaded = now()
ids = tokenizer.apply_chat_template([{"role": "user", "content": message}],
                                    add_generation_prompt=True, enable_thinking=False)
encoded = now()
# Both implementations warm the prompt and token paths before measuring.
test = mx.zeros([min(64, len(ids)+limit)], dtype=mx.int32)
for _ in generate_step(test, model, max_tokens=1):
    pass
mx.synchronize(generation_stream)
x = mx.array(ids)
mx.eval(x)
output = []
ready = now()
steps = generate_step(x, model, max_tokens=limit)
for word, _ in steps:
    if not output:
        first = now()
    output.append(word)
    if word in tokenizer.eos_token_ids or len(output) == limit:
        break
mx.synchronize(generation_stream)
done = now()
steps.close()
print("prompt", *ids)
print("output", *output)
print("timing_ns", encoded-loaded, loaded-start+ready-encoded, first-ready, done-first)
print("shape", len(model.layers), len(ids), len(output))
