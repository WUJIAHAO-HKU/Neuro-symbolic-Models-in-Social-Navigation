"""使用记录的数据训练可学习谓词模型。"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from nsn_social_navigation.grounding.symbol_grounder import SymbolGrounder


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train predicate model from dataset")
    parser.add_argument("--dataset", type=Path, default=Path("data/experiments/predicate_dataset.npz"))
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--output", type=Path, default=Path("artifacts/predicate_model.pt"))
    return parser.parse_args()


def iter_batches(features: np.ndarray, labels: np.ndarray, batch_size: int):
    num = features.shape[0]
    idx = np.arange(num)
    np.random.shuffle(idx)
    for start in range(0, num, batch_size):
        batch_idx = idx[start : start + batch_size]
        yield features[batch_idx], labels[batch_idx]


def main() -> None:
    args = parse_args()
    if not args.dataset.exists():
        raise FileNotFoundError(f"Dataset {args.dataset} not found. Run record_predicate_data.py first.")

    data = np.load(args.dataset)
    features = data["features"]
    labels = data["predicate_labels"]

    grounder = SymbolGrounder(learnable=True)
    for epoch in range(args.epochs):
        epoch_loss = 0.0
        steps = 0
        for feats, lbls in iter_batches(features, labels, args.batch):
            grounder.train_step(feats, lbls)
            steps += 1
        print(f"[Epoch {epoch+1}/{args.epochs}] steps={steps}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    grounder.save(str(args.output))
    print(f"Saved trained predicate model to {args.output}")


if __name__ == "__main__":
    main()

