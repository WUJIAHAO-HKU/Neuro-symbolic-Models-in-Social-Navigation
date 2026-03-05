#!/usr/bin/env python3
"""Train a multimodal symbol semantics model for RichSymbolGrounder."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset

from nsn_social_navigation.grounding.symbol_grounder import _RichPredicateNet


class SymbolSemanticsDataset(Dataset):
    """Wraps numpy arrays into a PyTorch dataset."""

    def __init__(self, features: np.ndarray, labels: np.ndarray) -> None:
        if features.ndim != 2:
            raise ValueError("features must be 2-D (N, F)")
        if labels.ndim != 2 or labels.shape[1] != 3:
            raise ValueError("labels must be shape (N, 3) for Close/Fast/Risk")
        if features.shape[0] != labels.shape[0]:
            raise ValueError("features and labels must share the same batch dimension")
        self.features = torch.from_numpy(features.astype(np.float32))
        self.labels = torch.from_numpy(labels.astype(np.float32))

    def __len__(self) -> int:
        return self.features.shape[0]

    def __getitem__(self, idx: int) -> dict[str, torch.Tensor]:
        return {
            "features": self.features[idx],
            "labels": self.labels[idx],
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train RichSymbolGrounder semantics model")
    parser.add_argument("--dataset", type=Path, required=True, help="Path to .npz dataset")
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--batch", type=int, default=128)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--output", type=Path, default=Path("artifacts/rich_predicate_model.pt"))
    parser.add_argument("--use-gpu", action="store_true", help="Enable CUDA if available")
    parser.add_argument("--num-workers", type=int, default=0, help="DataLoader workers")
    parser.add_argument(
        "--features-key",
        type=str,
        default=None,
        help="Dataset key for feature matrix (default: rich_features if present, else features)",
    )
    parser.add_argument(
        "--labels-key",
        type=str,
        default=None,
        help="Dataset key for labels (default: rich_labels if present, else predicate_labels)",
    )
    return parser.parse_args()


def _normalize_labels(array: np.ndarray) -> np.ndarray:
    arr = np.asarray(array, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[:, None]
    if arr.shape[1] < 3:
        pad_cols = 3 - arr.shape[1]
        arr = np.pad(arr, ((0, 0), (0, pad_cols)), mode="constant")
    elif arr.shape[1] > 3:
        arr = arr[:, :3]
    return arr


def assemble_labels(data: np.lib.npyio.NpzFile, fallback_key: str = "predicate_labels") -> np.ndarray:
    """Create (N,3) label array from dataset keys."""

    if "rich_labels" in data.files:
        return _normalize_labels(data["rich_labels"])
    if "risk_labels" in data.files:
        risk = _normalize_labels(data["risk_labels"])
        preds = _normalize_labels(data[fallback_key])
        preds[:, 2] = risk[:, 0]
        return preds
    return _normalize_labels(data[fallback_key])


def load_dataset(path: Path, features_key: Optional[str], labels_key: Optional[str]) -> SymbolSemanticsDataset:
    data = np.load(path, allow_pickle=True)
    auto_feat_key = "rich_features" if "rich_features" in data.files else "features"
    feat_key = features_key or auto_feat_key
    if feat_key not in data:
        raise KeyError(f"Dataset missing feature key '{feat_key}'")
    features = np.asarray(data[feat_key], dtype=np.float32)

    if labels_key:
        if labels_key not in data:
            raise KeyError(f"Dataset missing labels key '{labels_key}'")
        labels = _normalize_labels(data[labels_key])
    else:
        fallback_key = "predicate_labels"
        if fallback_key not in data:
            raise KeyError("Dataset must contain 'predicate_labels' or specify --labels-key")
        labels = assemble_labels(data, fallback_key=fallback_key)
    return SymbolSemanticsDataset(features, labels)


def train(
    model: nn.Module,
    dataloader: DataLoader,
    epochs: int,
    optimizer: torch.optim.Optimizer,
    criterion: nn.Module,
    device: torch.device,
) -> None:
    model.to(device)
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        for batch in dataloader:
            feats = batch["features"].to(device)
            lbls = batch["labels"].to(device)
            preds = model(feats)
            loss = criterion(preds, lbls)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            running_loss += loss.item()
        avg_loss = running_loss / max(1, len(dataloader))
        print(f"[Epoch {epoch:03d}/{epochs}] loss={avg_loss:.4f}")


def main() -> None:
    args = parse_args()
    dataset = load_dataset(args.dataset, args.features_key, args.labels_key)
    dataloader = DataLoader(
        dataset,
        batch_size=args.batch,
        shuffle=True,
        num_workers=args.num_workers,
        pin_memory=args.use_gpu,
    )

    feature_dim = dataset.features.shape[1]
    model = _RichPredicateNet(feature_dim)
    device = torch.device("cuda" if args.use_gpu and torch.cuda.is_available() else "cpu")
    criterion = nn.BCELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)

    train(model, dataloader, args.epochs, optimizer, criterion, device)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), args.output)
    print(f"[Done] Saved RichSymbolGrounder weights to {args.output}")


if __name__ == "__main__":
    main()

