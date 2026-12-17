import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from datasets import build_dataloaders


def main():
    data_dir = r"D:\Program_projects\m6Anet\data\public\m6Anet\HCT116_full_labelled"
    datasets, loaders = build_dataloaders(
        data_dir=data_dir,
        batch_size=2,
        num_workers=2,
        max_reads=20,
        min_reads=20,
    )
    print({k: len(v) for k, v in datasets.items()})
    batch = next(iter(loaders["Val"]))
    print("features", tuple(batch["features"].shape))
    print("labels", batch["label"].tolist())


if __name__ == "__main__":
    main()
