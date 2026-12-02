"""Offline, passage-constrained question answering with a fine-tuned mT5 model."""

import re
import unicodedata
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE_MODEL_DIR = PROJECT_ROOT / "models" / "mt5-small"
ADAPTER_DIR = PROJECT_ROOT / "models" / "mt5-qa-adapter"
# The original mT5 SentencePiece vocabulary stores the sentinels with a space marker.
START_ANSWER = "▁<extra_id_0>"
END_ANSWER = "▁<extra_id_1>"
MAX_INPUT_TOKENS = 192
MAX_ANSWER_TOKENS = 20


def local_model_files_exist():
    return (
        (BASE_MODEL_DIR / "config.json").is_file()
        and (BASE_MODEL_DIR / "spiece.model").is_file()
        and any((BASE_MODEL_DIR / name).is_file() for name in ("pytorch_model.bin", "model.safetensors"))
        and (ADAPTER_DIR / "adapter_config.json").is_file()
        and (ADAPTER_DIR / "adapter_model.safetensors").is_file()
    )


def load_base_model(directory):
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True, use_fast=False)
    sentinel_ids = tokenizer.convert_tokens_to_ids([START_ANSWER, END_ANSWER])
    if len(set(sentinel_ids)) != 2 or tokenizer.unk_token_id in sentinel_ids:
        raise ValueError("The tokenizer must contain the original mT5 sentinels.")
    model = AutoModelForSeq2SeqLM.from_pretrained(directory, local_files_only=True)
    return model, tokenizer


def encode_question(tokenizer, question, passage):
    def encode(text):
        return tokenizer.encode(text, add_special_tokens=False)

    header = encode(f"question: {question.strip()}")[:64] + encode("context:")
    footer = encode("answer:") + [tokenizer.convert_tokens_to_ids(START_ANSWER), tokenizer.eos_token_id]
    passage_tokens = encode(passage)[: MAX_INPUT_TOKENS - len(header) - len(footer)]
    return header + passage_tokens + footer, passage_tokens


def normalized_text(text):
    return " ".join(text.casefold().split())


def passage_contains(passage, answer):
    normalized_answer = normalized_text(answer)
    if not normalized_answer:
        return False

    def inside_word(char):
        return char.isalnum() or unicodedata.category(char).startswith("M")

    passage = normalized_text(passage)
    return any(
        (match.start() == 0 or not inside_word(passage[match.start() - 1]))
        and (match.end() == len(passage) or not inside_word(passage[match.end()]))
        for match in re.finditer(re.escape(normalized_answer), passage)
    )


class LocalAnswerModel:
    def __init__(self, model, tokenizer):
        self.model = model.eval()
        self.tokenizer = tokenizer
        self.start_id = tokenizer.convert_tokens_to_ids(START_ANSWER)
        self.end_id = tokenizer.convert_tokens_to_ids(END_ANSWER)

    def answer(self, question, passage):
        import torch

        input_tokens, passage_tokens = encode_question(self.tokenizer, question, passage)
        if not passage_tokens:
            return None

        word_start = [
            token.startswith("▁") or (token and unicodedata.category(token[0])[0] in "PS")
            for token in self.tokenizer.convert_ids_to_tokens(passage_tokens)
        ]
        word_start[0] = True
        word_start.append(True)
        special_ids = set(self.tokenizer.all_special_ids) | {self.start_id, self.end_id}
        spans = {}
        for start, starts_word in enumerate(word_start[:-1]):
            if not starts_word:
                continue
            branch = spans
            for end in range(start, min(len(passage_tokens), start + MAX_ANSWER_TOKENS)):
                token = passage_tokens[end]
                if token in special_ids:
                    break
                branch = branch.setdefault(token, {})
                if word_start[end + 1]:
                    branch[self.end_id] = {}

        def allow_passage_tokens(_batch_index, decoder_tokens):
            prefix = decoder_tokens.tolist()[1:]
            if not prefix:
                return [self.start_id]
            branch = spans
            for token in prefix[1:]:
                branch = branch.get(token, {})
            return list(branch) or [self.end_id]

        with torch.inference_mode():
            result = self.model.generate(
                input_ids=torch.tensor([input_tokens], device=self.model.device),
                attention_mask=torch.ones((1, len(input_tokens)), dtype=torch.long, device=self.model.device),
                max_new_tokens=MAX_ANSWER_TOKENS + 2,
                eos_token_id=self.end_id,
                prefix_allowed_tokens_fn=allow_passage_tokens,
            )[0].tolist()

        answer_tokens = result[2:]
        if not answer_tokens or answer_tokens[-1] != self.end_id:
            return None
        answer = self.tokenizer.decode(answer_tokens[:-1], skip_special_tokens=True).strip()
        return answer if passage_contains(passage, answer) and any(c.isalnum() for c in answer) else None


def load_local_answer_model():
    import torch
    from peft import PeftModel

    # Small batches can be slower with the full logical CPU count on desktop machines.
    torch.set_num_threads(min(torch.get_num_threads(), 6))
    model, tokenizer = load_base_model(BASE_MODEL_DIR)
    model = PeftModel.from_pretrained(model, ADAPTER_DIR, local_files_only=True)
    return LocalAnswerModel(model, tokenizer)
