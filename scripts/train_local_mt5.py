"""Fine-tune and evaluate the local English/Hindi mT5 answer model."""

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import torch
from peft import LoraConfig, TaskType, get_peft_model

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.local_mt5 import (
    ADAPTER_DIR, BASE_MODEL_DIR, END_ANSWER, MAX_ANSWER_TOKENS, START_ANSWER,
    LocalAnswerModel, encode_question, load_base_model,
)

LANGUAGES = ("en", "hi")
DATA_DIR = ROOT / "data" / "evaluation" / "mt5_inputs"
RESULTS_PATH = DATA_DIR.parent / "mt5_qa_results.json"


def read_aligned_paragraphs(data_dir):
    corpora = {}
    for language in LANGUAGES:
        path = data_dir / f"xquad.{language}.json"
        dataset = json.loads(path.read_text(encoding="utf-8-sig"))
        corpora[language] = {
            tuple(qa["id"] for qa in paragraph["qas"]): paragraph
            for article in dataset["data"]
            for paragraph in article["paragraphs"]
        }
    paragraph_ids = list(corpora["en"])
    if corpora["en"].keys() != corpora["hi"].keys():
        raise ValueError("The English and Hindi XQuAD paragraphs are not aligned.")
    return corpora, paragraph_ids


def examples(paragraph_ids, paragraphs):
    return [
        (qa["question"], paragraphs[key]["context"], [item["text"] for item in qa["answers"]])
        for key in paragraph_ids
        for qa in paragraphs[key]["qas"]
    ]


def normalized_words(text):
    return re.sub(r"[^\w\u0900-\u097f]+|[।॥]", " ", text.casefold()).split()


def score_prediction(prediction, references):
    words = normalized_words(prediction or "")
    exact = 0
    f1 = 0.0
    for reference in references:
        reference_words = normalized_words(reference)
        exact = max(exact, int(words == reference_words))
        overlap = sum((Counter(words) & Counter(reference_words)).values())
        if overlap:
            f1 = max(f1, 2 * overlap / (len(words) + len(reference_words)))
    return exact, f1


def evaluate(model, cases, label):
    results = {}
    for language, rows in cases.items():
        predictions = []
        for question, context, references in rows:
            answer = model.answer(question, context)
            exact, f1 = score_prediction(answer, references)
            predictions.append(dict(question=question, answer=answer, references=references, exact=exact, f1=f1))
        n = len(predictions)
        results[language] = {
            "samples": n,
            "exact_match": sum(row["exact"] for row in predictions) / n,
            "token_f1": sum(row["f1"] for row in predictions) / n,
            "answer_rate": sum(row["answer"] is not None for row in predictions) / n,
            "predictions": predictions,
        }
        print(f"{label} {language}: n={n}, EM={results[language]['exact_match']:.3f}, "
              f"F1={results[language]['token_f1']:.3f}", flush=True)
    return results


def train(args):
    rng = random.Random(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    corpora, paragraph_ids = read_aligned_paragraphs(args.data)
    rng.shuffle(paragraph_ids)
    test_ids = paragraph_ids[:48]
    train_ids = paragraph_ids[48:]

    base, tokenizer = load_base_model(args.base_model)
    base.to(device)
    held_out = {
        language: rng.sample(examples(test_ids, corpora[language]), args.eval_per_language)
        for language in LANGUAGES
    }
    print(f"Evaluating base mT5 on {device}.", flush=True)
    baseline = evaluate(LocalAnswerModel(base, tokenizer), held_out, "Base")
    model = get_peft_model(base, LoraConfig(
        task_type=TaskType.SEQ_2_SEQ_LM, r=8, lora_alpha=16, lora_dropout=0.05,
        target_modules=["q", "v"],
    ))
    if args.base_model.resolve() == BASE_MODEL_DIR:
        model.peft_config["default"].base_model_name_or_path = "google/mt5-small"
    model.print_trainable_parameters()
    training_rows = {}
    for language in LANGUAGES:
        rows = []
        for question, passage, references in examples(train_ids, corpora[language]):
            inputs, passage_tokens = encode_question(tokenizer, question, passage)
            gold = references[0].strip()
            answer_tokens = tokenizer.encode(gold, add_special_tokens=False)
            if not answer_tokens or len(answer_tokens) > MAX_ANSWER_TOKENS:
                continue
            width = len(answer_tokens)
            if not any(passage_tokens[i:i + width] == answer_tokens for i in range(len(passage_tokens) - width + 1)):
                continue
            labels = [
                tokenizer.convert_tokens_to_ids(START_ANSWER),
                *answer_tokens,
                tokenizer.convert_tokens_to_ids(END_ANSWER),
            ]
            rows.append((inputs, labels))
        if not rows:
            raise ValueError(f"No usable training examples for {language}.")
        rng.shuffle(rows)
        training_rows[language] = rows

    def padded(rows, pad_id):
        width = max(map(len, rows))
        return torch.tensor([row + [pad_id] * (width - len(row)) for row in rows], device=device)

    optimizer = torch.optim.AdamW(filter(lambda parameter: parameter.requires_grad, model.parameters()), lr=args.lr)
    model.train()
    print(f"Training rows by language: { {key: len(rows) for key, rows in training_rows.items()} }", flush=True)
    for step in range(args.steps):
        batch = []
        for index in range(args.batch_size):
            row_index = step * args.batch_size + index
            rows = training_rows[LANGUAGES[row_index % len(LANGUAGES)]]
            batch.append(rows[(row_index // len(LANGUAGES)) % len(rows)])
        input_rows, label_rows = zip(*batch)
        inputs = padded(input_rows, tokenizer.pad_token_id)
        loss = model(
            input_ids=inputs,
            attention_mask=inputs.ne(tokenizer.pad_token_id),
            labels=padded(label_rows, -100),
            use_cache=False,
        ).loss
        if not torch.isfinite(loss):
            raise RuntimeError(f"Non-finite training loss at step {step + 1}.")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(filter(lambda parameter: parameter.requires_grad, model.parameters()), 1.0)
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        if step == 0 or (step + 1) % 10 == 0 or step + 1 == args.steps:
            print(f"Step {step + 1}/{args.steps}, loss {loss.item():.4f}", flush=True)

    model.save_pretrained(args.adapter, save_embedding_layers=False)
    print(f"Saved adapter to {args.adapter}", flush=True)
    tuned = evaluate(LocalAnswerModel(model, tokenizer), held_out, "Fine-tuned")
    revision_path = args.data / "revision.txt"
    results = {
        "dataset": "XQuAD",
        "dataset_revision": revision_path.read_text(encoding="utf-8-sig").strip() if revision_path.is_file() else None,
        "scope": "Answer generator given the reference paragraph. Splits share zero aligned paragraphs.",
        "seed": args.seed,
        "train_paragraphs": len(train_ids),
        "held_out_paragraphs": len(test_ids),
        "available_training_examples": {language: len(rows) for language, rows in training_rows.items()},
        "steps": args.steps,
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "baseline": baseline,
        "fine_tuned": tuned,
    }
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved held-out evaluation to {args.results}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA_DIR)
    parser.add_argument("--base-model", type=Path, default=BASE_MODEL_DIR)
    parser.add_argument("--adapter", type=Path, default=ADAPTER_DIR)
    parser.add_argument("--results", type=Path, default=RESULTS_PATH)
    parser.add_argument("--steps", type=int, default=160)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--lr", type=float, default=0.001)
    parser.add_argument("--eval-per-language", type=int, default=24)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if min(args.steps, args.batch_size, args.eval_per_language, args.threads) < 1:
        parser.error("Steps, batch size, evaluation size, and threads must be positive.")
    train(args)
