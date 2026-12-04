"""Prepare the Windows launcher's credentials without exposing their values."""

import sys
from pathlib import Path

from gateway.tokens import TokenFileError, generate_token, read_token_file, write_token_file


def main() -> int:
    user_path, admin_path = map(Path, sys.argv[1:3])
    rotate = sys.argv[3] == "1"
    try:
        for path in (user_path, admin_path):
            if rotate or not path.exists():
                write_token_file(path, generate_token())
        if read_token_file(user_path) == read_token_file(admin_path):
            raise TokenFileError("client and administrative tokens must be different")
    except (OSError, TokenFileError) as exc:
        print(f"Token setup failed: {exc}. Existing insecure files require -NewToken.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
