"""Command line entry point for one-image Python inference."""

import argparse
import json

from . import Runner


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one image through neuriplo")
    parser.add_argument("--weights", "--model", dest="model", required=True,
                        help="model file path")
    parser.add_argument("--type", "--model-type", dest="model_type", required=True,
                        help="neuriplo task model type")
    parser.add_argument("--source", "--image", dest="image", required=True,
                        help="image file path")
    parser.add_argument("--backend", default="", help="available backend id")
    parser.add_argument("--labels", default="", help="optional labels file")
    args = parser.parse_args()

    runner = Runner(args.model, args.model_type, args.backend, args.labels)
    print(json.dumps(runner.predict(args.image), indent=2))


if __name__ == "__main__":
    main()
