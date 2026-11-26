"""Learn pair similarity and line correspondences from annotated source pairs."""

from dataclasses import dataclass

import torch
from torch import nn
from torch.nn import functional as F


CHECKPOINT_VERSION = 2
MAX_LINES = 256
MAX_BYTES = 256
LANGUAGES = {".py": "Python", ".c": "C", ".java": "Java"}


@dataclass
class Source:
    tokens: torch.Tensor
    lines: list[int]


def encode_source(code: str) -> Source:
    numbered = [(number, line) for number, line in enumerate(code.splitlines(), 1) if line.strip()]
    if not numbered:
        raise ValueError("В файле нет строк кода.")
    if len(numbered) > MAX_LINES:
        raise ValueError(f"Больше {MAX_LINES} непустых строк.")
    rows = torch.zeros((len(numbered), MAX_BYTES), dtype=torch.long)
    for row, (number, line) in enumerate(numbered):
        chars = line.encode("utf-8")
        if len(chars) > MAX_BYTES:
            raise ValueError(f"Строка {number} длиннее {MAX_BYTES} байт UTF-8.")
        rows[row, :len(chars)] = torch.tensor([value + 1 for value in chars])
    return Source(rows, [number for number, _ in numbered])


class PairModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(257, 32, padding_idx=0)
        self.characters = nn.Conv1d(32, 64, kernel_size=5, padding=2)
        self.context = nn.Conv1d(64, 64, kernel_size=3, padding=1)
        self.cross = nn.MultiheadAttention(64, 4, batch_first=True)
        self.norm = nn.LayerNorm(64)
        self.line_head = nn.Sequential(nn.Linear(128, 32), nn.GELU(), nn.Linear(32, 1))
        self.pair_head = nn.Sequential(nn.Linear(4, 16), nn.GELU(), nn.Linear(16, 1))

    def encode(self, source):
        width = int(source.ne(0).sum(dim=1).max().item())
        tokens = source[:, :width]
        letters = self.embedding(tokens).transpose(1, 2)
        features = F.gelu(self.characters(letters))
        mask = tokens.ne(0).unsqueeze(1)
        lines = features.masked_fill(~mask, 0).sum(dim=2) / mask.sum(dim=2)
        context = F.gelu(self.context(lines.T.unsqueeze(0))).squeeze(0).T
        return lines + context

    def compare(self, left, right):
        left_context, _ = self.cross(left, right, right, need_weights=False)
        right_context, _ = self.cross(right, left, left, need_weights=False)
        left = self.norm(left + left_context)
        right = self.norm(right + right_context)
        a, b = left[:, None, :], right[None, :, :]
        line_logits = self.line_head(torch.cat((torch.abs(a - b), a * b), dim=-1)).squeeze(-1)
        best_left = line_logits.max(dim=1).values
        best_right = line_logits.max(dim=0).values
        pooled = torch.stack((
            line_logits.max(),
            (best_left.mean() + best_right.mean()) / 2,
            torch.abs(best_left.mean() - best_right.mean()),
            line_logits.mean(),
        ))
        return self.pair_head(pooled).squeeze(), line_logits

    def forward(self, left, right):
        return self.compare(self.encode(left), self.encode(right))


def matched_lines(logits, first, second, threshold):
    scores = logits.sigmoid()
    left_best = scores.argmax(dim=1).tolist()
    right_best = scores.argmax(dim=0).tolist()
    ranges = []
    for left, right in enumerate(left_best):
        if right_best[right] != left or scores[left, right].item() < threshold:
            continue
        a, b = first[left], second[right]
        if ranges and (a, b) == (ranges[-1][1] + 1, ranges[-1][3] + 1):
            ranges[-1][1] = a
            ranges[-1][3] = b
        else:
            ranges.append([a, a, b, b])
    return ranges
