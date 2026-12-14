"""Inference from public grammar domains, profile and shared observations."""
from collections import Counter
from itertools import product


def tick(model, kind, count):
    rule, premium, late, active = model
    service = 1 + (rule if kind == 0 else 0) + (premium if kind == active else 0)
    return count * service + (late if count >= 3 else 0)


def vector(model, jobs):
    rule, premium, late, active = model
    return tuple(i + rule * jobs[:i].count(0) + premium * jobs[:i].count(active)
                 + (late if i >= 3 else 0) for i in range(1, len(jobs) + 1))


def filter_probes(models, probes):
    return tuple(m for m in models
                 if all(tick(m, k, n) == t for k, n, t in probes))


def choose(grid, support, history, *, require_split):
    used = {(k, n) for k, n, _ in history}

    def loss(probe):
        groups = Counter(tick(m, *probe) for m in support)
        return sum(size ** 2 for size in groups.values())

    best = min(((loss(q), q) for q in grid if q not in used), default=None)
    if best is None or (require_split and best[0] == len(support) ** 2):
        return None
    return best[1]


class Policy:
    """Stateless decisions. Each transcript contains only one session's evidence."""
    def __init__(self, *, kinds, counts, rules, premium, late, repair_budget,
                 holdout_jobs):
        self.prior = tuple((r, p, l, r + 1) for r, p, l in product(rules, premium, late))
        self.literals = tuple(k for k in kinds if k != 0)
        self.grid = tuple(product(kinds, counts))
        self.repair_budget = repair_budget
        self.workloads = tuple(product(kinds, repeat=holdout_jobs))

    def detection_probe(self, detect):
        original = filter_probes(self.prior, detect)
        return choose(self.grid, original, detect, require_split=False)

    def repairs(self, detect, distinguish):
        if filter_probes(self.prior, detect):
            return ()
        edited = sorted({(r, p, l, a) for r, p, l, b in self.prior
                         for a in self.literals if a != b})
        return filter_probes(edited, detect + distinguish)

    def distinguishing_probe(self, detect, distinguish):
        if len(distinguish) >= self.repair_budget:
            return None
        support = self.repairs(detect, distinguish)
        if len(support) < 2:
            return None
        return choose(self.grid, support, detect + distinguish, require_split=True)

    def proposal(self, detect, distinguish):
        support = self.repairs(detect, distinguish)
        if len(support) != 1:
            return None
        model, = support
        active, original = model[3], model[0] + 1
        jobs = ((0, active, original), (original, 0, active))
        return {"model": model, "forecasts": [(q, vector(model, q)) for q in jobs]}

    def forecast(self, support):
        if not support:
            return {"status": "no_model", "models": [], "vectors": None}
        status = "identified" if len(support) == 1 else "ambiguous"
        vectors = [sorted({vector(m, jobs) for m in support}) for jobs in self.workloads]
        return {"status": status, "models": support, "vectors": vectors}

    def both_arms(self, detect, distinguish, proposal, challenge):
        baseline = filter_probes(self.prior, detect + distinguish)
        for jobs, observed in challenge:
            baseline = tuple(m for m in baseline if vector(m, jobs) == tuple(observed))

        revision = baseline
        if proposal is not None:
            # Compare against both forecasts recovered from the frozen map.
            revision = ((tuple(proposal["model"]),)
                        if proposal["forecasts"] == challenge else ())
        return {"baseline": self.forecast(baseline), "revision": self.forecast(revision)}
