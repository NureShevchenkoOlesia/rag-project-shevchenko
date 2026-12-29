import argparse
from .vector_index import build

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build and evaluate AstroRAG's Chroma indexes")
    parser.add_argument("--device", default="cpu", choices=["cpu", "mps"])
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("batch size must be positive")
    build(args.device, args.batch_size)
