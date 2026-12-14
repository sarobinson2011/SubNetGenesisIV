"""Single-server FIFO. Each call starts with all jobs waiting at tick zero."""
from collections import deque


def simulate(truth, jobs):
    rule, premium, late, active, distinct_delay = truth
    queue = deque(jobs)
    tick = 0
    completions = []
    while queue:
        kind = queue.popleft()
        if len(completions) == 2:
            tick += late
            if distinct_delay and len(set(jobs[:3])) == 3:
                tick += 1
        tick += 1
        if kind == 0:
            tick += rule
        if kind == active:
            tick += premium
        completions.append(tick)
    return completions


def observe(truth, probe):
    kind, count = probe
    return simulate(truth, [kind] * count)[-1]
