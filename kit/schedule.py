"""Commit one OS-random seed for the specified run before launch."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys


PROBLEM_SHA256 = "0852f6ffb74e7d5e429615c2863b014949421da3ade506c29214de81ecaee7b2"


def canonical(obj):
    text = json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":"))
    return (text + "\n").encode("ascii")


def checked_problem(plan, run_id):
    if not re.fullmatch(r"sg4-[a-f0-9]{14}", run_id):
        raise ValueError("invalid VM name")
    if hashlib.sha256(plan).hexdigest() != PROBLEM_SHA256:
        raise ValueError("problem does not match sg4-1")
    return json.loads(plan)


def generate(plan, run_id):
    checked_problem(plan, run_id)
    return canonical({"run_id": run_id, "seed": secrets.token_hex(32)})


def write_once(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


if __name__ == "__main__":
    os.umask(0o077)
    problem_path, vm, destination = sys.argv[1:]
    payload = generate(Path(problem_path).read_bytes(), vm)
    write_once(Path(destination), payload)
    print(hashlib.sha256(payload).hexdigest(), flush=True)
