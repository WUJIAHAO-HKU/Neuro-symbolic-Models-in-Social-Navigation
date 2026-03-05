"""训练 ToM 推理模型（预测 goal/intention）。"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

try:
    import torch
    import torch.nn as nn
except ImportError as exc:  # pragma: no cover
    raise ImportError("train_tom.py requires PyTorch") from exc


class ToMNet(nn.Module):
    def __init__(self, input_dim: int = 2, hidden: int = 16) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 2),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(self.net(x))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train theory-of-mind predictor")
    parser.add_argument("--dataset", type=Path, default=Path("data/experiments/predicate_dataset.npz"))
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--output", type=Path, default=Path("artifacts/tom_model.pt"))
    return parser.parse_args()


def iter_batches(inputs: np.ndarray, labels: np.ndarray, batch_size: int):
    num = inputs.shape[0]
    idx = np.arange(num)
    np.random.shuffle(idx)
    for start in range(0, num, batch_size):
        batch_idx = idx[start : start + batch_size]
        yield inputs[batch_idx], labels[batch_idx]


def main() -> None:
    args = parse_args()
    if not args.dataset.exists():
        raise FileNotFoundError(f"Dataset {args.dataset} not found. Run record_predicate_data.py first.")

    data = np.load(args.dataset)
    predicate_inputs = data["predicate_labels"].astype(np.float32)
    mental_labels = data["mental_labels"].astype(np.float32)

    model = ToMNet(input_dim=predicate_inputs.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    loss_fn = nn.BCELoss()

    for epoch in range(args.epochs):
        total_loss = 0.0
        steps = 0
        for inputs_np, labels_np in iter_batches(predicate_inputs, mental_labels, args.batch):
            inputs = torch.tensor(inputs_np)
            labels = torch.tensor(labels_np)
            preds = model(inputs)
            loss = loss_fn(preds, labels)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
            steps += 1
        print(f"[Epoch {epoch+1}/{args.epochs}] loss={total_loss/max(1,steps):.4f}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), args.output)
    print(f"Saved ToM model to {args.output}")


if __name__ == "__main__":
    main()

