"""QLoRA SFT of Gemma 4 E4B on passing agent traces (from make_sft_data.py).

  train-venv/Scripts/python harness_runs/train_lora.py --model MODEL_DIR --data DATA.jsonl --out adapters/main_lora

- Base: the unquantized E4B instruction model (Kaggle staff: train against the transformers weights),
  loaded in 4-bit NF4 so it fits 16 GB; the adapter is applied on Kaggle to the QAT W4A16 model by vLLM.
- Small adapter on purpose: rank 16, attention projections only (q/k/v/o). A large adapter risks the
  12-hour limit on Kaggle (vLLM LoRA slows decoding); this one is tens of MB.
- Loss only on the model's own turns (assistant tokens); system, task and tool output tokens are masked.
"""
import argparse
import json
import random

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, DataCollatorForSeq2Seq,
                          Trainer, TrainingArguments)

p = argparse.ArgumentParser()
p.add_argument("--model", required=True)
p.add_argument("--data", required=True)
p.add_argument("--tools", default="bench_runs/tools_v11.json")
p.add_argument("--out", required=True)
p.add_argument("--max-len", type=int, default=16384)
p.add_argument("--epochs", type=float, default=2.0)
p.add_argument("--lr", type=float, default=1e-4)
p.add_argument("--rank", type=int, default=16)
p.add_argument("--check-only", action="store_true", help="tokenize and report lengths/masks, no training")
args = p.parse_args()


def lower_types(schema):
    """ADK declarations use OBJECT/STRING; JSON schema wants lowercase."""
    if isinstance(schema, dict):
        return {k: (v.lower() if k == "type" and isinstance(v, str) else lower_types(v)) for k, v in schema.items()}
    if isinstance(schema, list):
        return [lower_types(x) for x in schema]
    return schema


TOOLS = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                            "parameters": lower_types(t.get("parameters", {"type": "object"}))}}
         for t in json.load(open(args.tools))]

tok = AutoTokenizer.from_pretrained(args.model)


def render(msgs, gen=False):
    for m in msgs:  # the template expects tool-call arguments as dicts
        for c in m.get("tool_calls", []) or []:
            if isinstance(c["function"]["arguments"], str):
                c["function"]["arguments"] = json.loads(c["function"]["arguments"])
    return tok.apply_chat_template(msgs, tools=TOOLS, tokenize=False, add_generation_prompt=gen)


def encode(example):
    msgs = example["messages"]
    full = render(msgs)
    ids = tok(full, add_special_tokens=False)["input_ids"]
    labels = [-100] * len(ids)
    for i, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        start = len(tok(render(msgs[:i], gen=True), add_special_tokens=False)["input_ids"])
        end = len(tok(render(msgs[:i + 1]), add_special_tokens=False)["input_ids"])
        for j in range(start, min(end, len(ids))):
            labels[j] = ids[j]
    if len(ids) > args.max_len:  # keep the end: the edit and the submit are the parts that matter most
        cut = len(ids) - args.max_len
        head = len(tok(render(msgs[:2], gen=False), add_special_tokens=False)["input_ids"])
        ids = ids[:head] + ids[head + cut:]
        labels = [-100] * head + labels[head + cut:]
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": labels}


rows = [json.loads(l) for l in open(args.data, encoding="utf-8")]
random.Random(0).shuffle(rows)
enc = [encode(r) for r in rows]
lens = sorted(len(e["input_ids"]) for e in enc)
trained = sum(sum(1 for x in e["labels"] if x != -100) for e in enc)
print(f"{len(enc)} examples; tokens min/median/max {lens[0]}/{lens[len(lens)//2]}/{lens[-1]}; "
      f"trained tokens {trained}")
if args.check_only:
    sample = enc[0]
    shown = tok.decode([t for t, l in zip(sample["input_ids"], sample["labels"]) if l != -100][:400])
    print("first trained tokens of example 0:\n", shown)
    raise SystemExit

model = AutoModelForCausalLM.from_pretrained(
    args.model, dtype=torch.bfloat16, device_map={"": 0}, attn_implementation="sdpa",
    quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                           bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05, bias="none",
                                         target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
                                         task_type="CAUSAL_LM"))
model.print_trainable_parameters()

trainer = Trainer(
    model=model,
    args=TrainingArguments(output_dir=args.out + "-ckpt", per_device_train_batch_size=1, gradient_accumulation_steps=8,
                           num_train_epochs=args.epochs, learning_rate=args.lr, lr_scheduler_type="cosine",
                           warmup_ratio=0.05, logging_steps=1, save_strategy="no", bf16=True,
                           gradient_checkpointing=True, report_to=[], optim="paged_adamw_8bit"),
    train_dataset=Dataset.from_list(enc),
    data_collator=DataCollatorForSeq2Seq(tok, padding=True, label_pad_token_id=-100),
)
trainer.train()
model.save_pretrained(args.out, safe_serialization=True)
print("saved adapter to", args.out)
