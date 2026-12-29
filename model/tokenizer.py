"""Reversible byte-level tokenizer baseline; BPE is a later milestone."""
BOS, EOS, PAD = 256, 257, 258
VOCAB_SIZE = 259

class ByteTokenizer:
    def encode(self, text: str, add_special_tokens: bool = True) -> list[int]:
        ids = list(text.encode("utf-8"))
        return ([BOS] + ids + [EOS]) if add_special_tokens else ids

    def decode(self, token_ids: list[int], skip_special_tokens: bool = True) -> str:
        data = [i for i in token_ids if 0 <= i <= 255]
        return bytes(data).decode("utf-8", errors="replace")
