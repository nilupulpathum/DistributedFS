"""Check the published wire examples against the actual DTOs, then run contract tests."""

import base64
import hashlib
import re
import subprocess
import sys
from pathlib import Path

from distributedfs.common.messages import AppendEntriesRequest, MessageEnvelope
from distributedfs.common.models import Upload

ROOT = Path(__file__).resolve().parents[1]


def validate_examples() -> None:
    text = (ROOT / "docs/INTERFACES.md").read_text(encoding="utf-8")
    upload_json, append_json = re.findall(r"```json\n(.*?)\n```", text, re.S)
    upload = Upload.model_validate_json(upload_json)
    data = base64.b64decode(upload.content_b64, validate=True)
    if len(data) != upload.size or hashlib.sha256(data).hexdigest() != upload.sha256:
        raise ValueError("Upload example disagrees with its size or digest")
    rpc = MessageEnvelope[AppendEntriesRequest].model_validate_json(append_json)
    if rpc.sender != rpc.body.leader or rpc.body.entries:
        raise ValueError("Heartbeat example must have the leader as sender and no entries")


if __name__ == "__main__":
    validate_examples()
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", "tests/contracts"], cwd=ROOT))
