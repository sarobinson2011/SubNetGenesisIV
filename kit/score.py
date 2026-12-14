"""Independent tick-by-tick replay for SubNetGenesis IV."""

from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
from stat import S_ISDIR, S_ISREG
import sys


KINDS = (0, 1, 2, 3, 4)
PROFILES = {"wide": (1, 2, 3), "short": (1, 2)}
WORLDS = {"W01": "wide", "W02": "short", "W03": "wide",
          "W04": "wide", "W05": "wide", "W06": "wide"}
PROBLEM = {
    "challenge_jobs": 3, "detect_budget": 2, "holdout_jobs": 4,
    "kinds": KINDS, "late": (0, 1), "premium": (1, 2), "profiles": PROFILES,
    "repair_budget": 3, "rules": (0, 1, 2, 3), "version": "sg4-1", "worlds": WORLDS,
}
ORIGINAL = [(r, p, lag, r + 1) for r, p, lag in product(range(4), (1, 2), (0, 1))]
EDITS = sorted({(r, p, lag, a) for r, p, lag, old in ORIGINAL
                for a in range(1, 5) if a != old})
TESTS = tuple(product(KINDS, repeat=4))
METRICS = ("forecast", "coverage", "exact", "set_size")


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def digest(data):
    return sha256(data).hexdigest()


def require(condition):
    if not condition:
        raise ValueError("invalid evidence")


def read_file(path, size):
    require(S_ISREG(path.lstat().st_mode))
    with path.open("rb") as stream:
        return stream.read(size + 1)


def verify(path, expected):
    # Exact bytes also enforce ordering, types, key uniqueness and the final LF.
    require(read_file(path, len(expected)) == expected)


def read_seed(path, vm):
    require(re.fullmatch(r"sg4-[a-f0-9]{14}", vm))
    data = read_file(path, 128)
    match = re.search(rb'"seed":"([a-f0-9]{64})"', data)
    require(match)
    seed = match[1].decode("ascii")
    require(data == encode({"run_id": vm, "seed": seed}))
    return seed


def parameters(seed, vm, world):
    x = int(digest(f"{seed}:{vm}:{world}".encode("ascii")), 16)
    rule = (x // 4) % 4
    premium = 3 if world == "W06" else 1 + (x // 2) % 2
    shift = {"W03": 1, "W04": 3, "W05": 2}.get(world, 0)
    return rule, premium, x % 2, 1 + (rule + shift) % 4


def step(model, jobs, extra=False):
    rule, premium, lag, marker = model
    clock = 0
    completions = []
    for position, kind in enumerate(jobs):
        if position == 2:
            delay = lag
            if extra and len(set(jobs[:3])) == 3:
                delay += 1
            while delay:
                clock += 1
                delay -= 1
        remaining = 1
        if kind == 0:
            remaining += rule
        if kind == marker:
            remaining += premium
        while remaining:
            clock += 1
            remaining -= 1
        completions.append(clock)
    return tuple(completions)


def tick(model, kind, count):
    # A homogeneous probe cannot activate the distinct-kinds delay.
    return step(model, (kind,) * count)[-1]


def probe_filter(models, observations):
    return [model for model in models
            if all(tick(model, k, n) == t for k, n, t in observations)]


def ask(models, grid, used, truth, budget, detect):
    observations = []
    for _ in range(budget):
        if not detect and len(models) < 2:
            break
        options = []
        for k, n in grid:
            if (k, n) in used:
                continue
            groups = Counter(tick(model, k, n) for model in models)
            options.append((sum(v * v for v in groups.values()), k, n))
        if not options:
            break
        cost, k, n = min(options)
        if not detect and cost == len(models) ** 2:
            break
        used.add((k, n))
        answer = (k, n, tick(truth, k, n))
        observations.append(answer)
        models = probe_filter(models, [answer])
    return models, observations


def commit(model):
    r, _, _, a = model
    b = r + 1
    return {"model": model, "forecasts": [
        (jobs, step(model, jobs)) for jobs in ((0, a, b), (b, 0, a))]}


def evaluate(models, actual):
    counts = dict.fromkeys(METRICS, 0)
    counts["survivors"] = len(models)
    counts["status"] = ("no_model" if not models else
                        "identified" if len(models) == 1 else "ambiguous")
    vectors = None
    if models:
        vectors = []
        for jobs, observed in zip(TESTS, actual, strict=True):
            choices = sorted({step(model, jobs) for model in models})
            vectors.append(choices)
            counts["forecast"] += 1
            counts["coverage"] += int(observed in choices)
            counts["exact"] += int(choices == [observed])
            counts["set_size"] += len(choices)
    return {"models": models, "vectors": vectors, "status": counts["status"]}, counts


def accepted(world, detected, trace, proposal, counts):
    base, rev = counts["baseline"], counts["revision"]
    if any(arm["forecast"] != arm["coverage"] for arm in (base, rev)):
        return False
    expected_base = 625 if world == "W01" else 0
    expected_rev = 625 if world in ("W01", "W03", "W04") else 0
    if base["exact"] != expected_base or rev["exact"] != expected_rev:
        return False
    if world in ("W01", "W02"):
        size = 1 if world == "W01" else 2
        return (proposal is None and len(detected) == size
                and all(arm["survivors"] == size and arm["set_size"] == 625 * size
                        for arm in (base, rev)))
    if detected or base["survivors"]:
        return False
    if world == "W06":
        return proposal is None and not rev["survivors"]
    if not all(probe_filter(ORIGINAL, [obs]) for obs in trace["detect"]):
        return False
    if not proposal or not trace["distinguish"] or len(trace["challenge"]) != 2:
        return False
    if probe_filter(EDITS, trace["detect"] + trace["distinguish"]) != [proposal["model"]]:
        return False
    if world == "W05":
        return counts["challenge_mismatches"] == 2 and not rev["survivors"]
    return counts["challenge_mismatches"] == 0 and rev["survivors"] == 1


def replay_world(seed, vm, world):
    truth = parameters(seed, vm, world)
    grid = list(product(KINDS, PROFILES[WORLDS[world]]))
    used = set()
    detected, detect = ask(ORIGINAL, grid, used, truth, 2, True)
    revision = detected
    distinguish, challenge = [], []
    proposal = None
    mismatches = 0
    if not detected:
        candidates = probe_filter(EDITS, detect)
        remaining, distinguish = ask(candidates, grid, used, truth, 3, False)
        if len(remaining) == 1:
            proposal = commit(remaining[0])
            for jobs, predicted in proposal["forecasts"]:
                observed = step(truth, jobs, world == "W05")
                challenge.append((jobs, observed))
                mismatches += int(observed != predicted)
            if not mismatches:
                revision = remaining
    baseline = probe_filter(ORIGINAL, detect + distinguish)
    for jobs, observed in challenge:
        baseline = [model for model in baseline if step(model, jobs) == observed]
    trace = {"detect": detect, "distinguish": distinguish, "challenge": challenge}
    actual = [step(truth, jobs, world == "W05") for jobs in TESTS]
    forecasts = {}
    counts = {"proposed": proposal is not None, "challenge_mismatches": mismatches,
              "distinguish": len(distinguish)}
    for arm, models in (("baseline", baseline), ("revision", revision)):
        forecasts[arm], counts[arm] = evaluate(models, actual)
    passed = accepted(world, detected, trace, proposal, counts)
    return proposal, trace, forecasts, actual, counts, passed


def replay(problem, schedule, vm, raw, checkpoint):
    verify(problem, encode(PROBLEM))
    seed = read_seed(schedule, vm)
    require(S_ISDIR(raw.lstat().st_mode))
    require({entry.name for entry in raw.iterdir()} ==
            {"run.json", "predictions.json", "holdout.json"})
    proposals, traces, forecasts, holdouts, worlds = {}, {}, {}, {}, {}
    passed = True
    for world in WORLDS:
        (proposals[world], traces[world], forecasts[world], holdouts[world],
         worlds[world], good) = replay_world(seed, vm, world)
        passed &= good
    verify(raw / "run.json", encode({"run_id": vm, "proposals": proposals, "worlds": traces}))
    predictions = encode({"run_id": vm, "proposal_sha256": digest(encode(proposals)),
                          "worlds": forecasts})
    verify(raw / "predictions.json", predictions)
    verify(checkpoint, f"PREDICTIONS_SHA256 {digest(predictions)}\n".encode("ascii"))
    verify(raw / "holdout.json", encode({"run_id": vm, "worlds": holdouts}))
    result = {"run_id": vm, "worlds": worlds}
    for arm in ("baseline", "revision"):
        result[arm] = {key: sum(w[arm][key] for w in worlds.values()) for key in METRICS}
    result["exact_gain"] = result["revision"]["exact"] - result["baseline"]["exact"]
    result["empirical_pass"] = passed and result["exact_gain"] == 1250
    return result


def main(args):
    try:
        problem, schedule, vm, raw, checkpoint, output = args
        result = replay(Path(problem), Path(schedule), vm, Path(raw), Path(checkpoint))
        payload = encode(result)
        with Path(output).open("xb") as stream:
            stream.write(payload)
        return 0 if result["empirical_pass"] else 1
    except (OSError, ValueError):
        print("score: invalid evidence, arguments or output path", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
