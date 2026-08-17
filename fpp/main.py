import sys

import fpp_ext
from fpp import run_source, FppError


def main():
    if len(sys.argv) != 2:
        print("Usage: python main.py <file.fpp>")
        return 1

    filename = sys.argv[1]

    try:
        with open(filename, "r", encoding="utf-8") as f:
            text = f.read()

    except OSError as e:
        print(f"IO error: {e}")
        return 1

    try:
        run_source(text)

    except FppError as e:
        print(e)
        return 1

    except RecursionError:
        print("[runtime] recursion too deep")
        return 1

    except KeyboardInterrupt:
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(main())