"""Update both Helm image tags to the immutable commit SHA."""

import re
import sys
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("Usage: update_gitops_image.py <values.yaml> <commit-sha>")
file_path, tag = Path(sys.argv[1]), sys.argv[2]
source = file_path.read_text(encoding="utf-8")
updated, count = re.subn(r"(?m)^(\s*tag:\s*)[^\s#]+", rf"\g<1>{tag}", source)
if count < 2:
    raise SystemExit(f"Expected two image tag fields; found {count}.")
file_path.write_text(updated, encoding="utf-8")
print(f"Updated {count} image tags in {file_path}")
