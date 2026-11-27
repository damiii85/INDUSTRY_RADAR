import os
from pathlib import Path

from dotenv import load_dotenv


def main():
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")

    missing = []
    for name in ("DART_API_KEY", "GMS_KEY"):
        value = os.getenv(name, "").strip()
        if not value or value == "입력":
            missing.append(name)
            print(f"{name}: 설정 필요")
        else:
            print(f"{name}: 설정됨")

    return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
