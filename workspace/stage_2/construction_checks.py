"""Bounded construction check, not a complete protocol or liveness verifier.

Compare compact reminder maxima against explicit setting/clear event semantics.
Enumerate all valid reminder toggles, unrelated local no-ops, and useful current
checkpoint merges through the requested depth. Each view is causally closed.
Only the Python standard library is required. Output is UTF-8 JSON on stdout.
"""

from dataclasses import dataclass
from itertools import product
import argparse
import json


@dataclass(frozen=True)
class Event:
    origin: int
    counter: int
    kind: str
    conversation: int
    context: tuple[int, ...]


@dataclass(frozen=True)
class View:
    events: frozenset[int]
    vector: tuple[int, ...]
    sets: tuple[int, ...]
    cancels: tuple[int, ...]


def vmax(left, right):
    return tuple(max(a, b) for a, b in zip(left, right, strict=True))


def join(left, right):
    return View(left.events | right.events,
                vmax(left.vector, right.vector),
                vmax(left.sets, right.sets),
                vmax(left.cancels, right.cancels))


def explicit_flag(view, events, conversation):
    settings = [events[i] for i in view.events
                if events[i].kind == "set"
                and events[i].conversation == conversation]
    clears = [events[i] for i in view.events
              if events[i].kind == "clear"
              and events[i].conversation == conversation]
    return any(not any(clear.context[setting.origin] >= setting.counter
                       for clear in clears) for setting in settings)


def check(views, events, replicas, conversations):
    for view in views:
        for origin in range(replicas):
            counters = {events[i].counter for i in view.events
                        if events[i].origin == origin}
            assert counters == set(range(1, view.vector[origin] + 1))
        for i in view.events:
            assert all(view.vector[r] >= events[i].context[r]
                       for r in range(replicas))
        for c in range(conversations):
            numeric_flag = any(view.sets[c * replicas + r]
                               > view.cancels[c * replicas + r]
                               for r in range(replicas))
            assert numeric_flag == explicit_flag(view, events, c)
            for r in range(replicas):
                setting_counters = [events[i].counter for i in view.events
                                    if events[i].kind == "set"
                                    and events[i].conversation == c
                                    and events[i].origin == r]
                cancelled = [n for n in setting_counters
                             if any(events[i].kind == "clear"
                                    and events[i].conversation == c
                                    and events[i].context[r] >= n
                                    for i in view.events)]
                assert view.sets[c * replicas + r] == max(setting_counters, default=0)
                assert view.cancels[c * replicas + r] == max(cancelled, default=0)
        assert join(view, view) == view
    for left, right in product(views, repeat=2):
        assert join(left, right) == join(right, left)
        if left.events == right.events:
            assert left == right


def enumerate_prefixes(depth, replicas=3, conversations=2):
    empty = View(frozenset(), (0,) * replicas,
                 (0,) * (replicas * conversations),
                 (0,) * (replicas * conversations))
    counts = {"prefixes_checked": 0, "local_sets": 0, "local_clears": 0,
              "unrelated_noops": 0, "checkpoint_merges": 0}

    def visit(views, events, remaining):
        check(views, events, replicas, conversations)
        counts["prefixes_checked"] += 1
        if remaining == 0:
            return
        for r in range(replicas):
            old = views[r]
            # One valid business reminder operation for each local flag, plus
            # an unrelated effect creating gaps between that origin's settings.
            for c in range(-1, conversations):
                kind = "noop" if c == -1 else (
                    "clear" if explicit_flag(old, events, c) else "set")
                vector = list(old.vector)
                vector[r] += 1
                event = Event(r, vector[r], kind, c, old.vector)
                sets, cancels = list(old.sets), list(old.cancels)
                if kind == "set":
                    sets[c * replicas + r] = vector[r]
                    counts["local_sets"] += 1
                elif kind == "clear":
                    for origin in range(replicas):
                        j = c * replicas + origin
                        cancels[j] = max(cancels[j], sets[j])
                    counts["local_clears"] += 1
                else:
                    counts["unrelated_noops"] += 1
                changed = View(old.events | {len(events)}, tuple(vector),
                               tuple(sets), tuple(cancels))
                next_views = views[:r] + (changed,) + views[r + 1:]
                visit(next_views, events + (event,), remaining - 1)
        for source, target in product(range(replicas), repeat=2):
            if source == target:
                continue
            merged = join(views[target], views[source])
            if merged == views[target]:
                continue  # duplicate no-change merge checked explicitly above
            counts["checkpoint_merges"] += 1
            next_views = views[:target] + (merged,) + views[target + 1:]
            visit(next_views, events, remaining - 1)

    visit((empty,) * replicas, (), depth)
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--depth", type=int, default=5)
    args = parser.parse_args()
    if args.depth < 0:
        parser.error("depth must be nonnegative")
    counts = enumerate_prefixes(args.depth)
    print(json.dumps({"result": "PASS", "replicas": 3, "conversations": 2,
                      "max_steps": args.depth, **counts,
                      "scope": "Reminder compression versus explicit causal events",
                      "exclusions": ["message operations", "contextual patch planner",
                                     "transport and lifecycle interleavings",
                                     "content retention", "liveness", "performance"]},
                     ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
