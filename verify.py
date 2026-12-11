"""Local correctness checks and fresh-process timings; never used by the entry."""

import argparse
import io
import itertools
import os
from pathlib import Path
import random
import resource
import runpy
import shutil
import statistics
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parent
MAX_WEIGHT = (1 << 62) - 1


def encode(n, edges):
    return (f"{n} {len(edges)}\n" + "".join(
        f"{u} {v} {w}\n" for u, v, w in edges
    )).encode("ascii")


def reference(n, edges):
    """Straightforward Kruskal with full compression, independent of main.py."""
    parent = list(range(n))
    rank = [0] * n

    def find(v):
        root = v
        while parent[root] != root:
            root = parent[root]
        while parent[v] != v:
            old = parent[v]
            parent[v] = root
            v = old
        return root

    total = 0
    components = n
    for u, v, w in sorted(edges, key=lambda edge: edge[2]):
        u, v = find(u), find(v)
        if u == v:
            continue
        if rank[u] < rank[v]:
            u, v = v, u
        parent[v] = u
        if rank[u] == rank[v]:
            rank[u] += 1
        total += w
        components -= 1
    return total if components == 1 else -1


def prim_reference(n, edges):
    """Quadratic Prim, also used to check the reference on random graphs."""
    adjacency = [[] for _ in range(n)]
    for u, v, w in edges:
        adjacency[u].append((v, w))
        adjacency[v].append((u, w))
    distance = [None] * n
    distance[0] = 0
    used = set()
    total = 0
    for _ in range(n):
        available = [v for v in range(n) if v not in used and distance[v] is not None]
        if not available:
            return -1
        u = min(available, key=distance.__getitem__)
        total += distance[u]
        used.add(u)
        for v, w in adjacency[u]:
            if v not in used and (distance[v] is None or w < distance[v]):
                distance[v] = w
    return total


def brute_force(n, edges):
    """Enumerate all possible trees for tiny graphs, using reachability only."""
    best = None
    for selected in itertools.combinations(edges, n - 1):
        adjacent = [[] for _ in range(n)]
        for u, v, _ in selected:
            adjacent[u].append(v)
            adjacent[v].append(u)
        seen = {0}
        stack = [0]
        while stack:
            for v in adjacent[stack.pop()]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        if len(seen) == n:
            weight = sum(edge[2] for edge in selected)
            if best is None or weight < best:
                best = weight
    return -1 if best is None else best


def run_entry(input_dir, output_dir):
    environment = os.environ.copy()
    environment["MAKEFUN_INPUT_DIR"] = str(input_dir)
    environment["MAKEFUN_OUTPUT_DIR"] = str(output_dir)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py")],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
        cwd=ROOT,
        timeout=10,
        check=True,
    )
    wall = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    assert not result.stdout, ("unexpected stdout", result.stdout)
    assert not result.stderr, ("unexpected stderr", result.stderr)
    return cpu, wall


def check_examples(kit, scratch):
    input_dir = scratch / "example-input"
    output_dir = scratch / "example-output"
    input_dir.mkdir()
    count = 0
    for source in sorted((kit / "examples/input").glob("*.in")):
        destination = input_dir / source.name
        shutil.copyfile(source, destination)
        output = output_dir / (source.stem + ".out")
        expected = (kit / "examples/reference" / output.name).read_bytes()
        timings = []
        first = None
        for _ in range(2):
            if output.exists():
                output.unlink()
            timings.append(run_entry(input_dir, output_dir))
            actual = output.read_bytes()
            assert actual == expected, (source.name, actual, expected)
            if first is not None:
                assert actual == first, ("non-deterministic", source.name)
            first = actual
        destination.unlink()
        count += 1
        print(f"PASS {source.name}: exact reference bytes, two identical runs; "
              f"CPU {statistics.median(t[0] for t in timings) * 1000:.2f} ms")
    assert count == 7, f"expected seven kit examples, found {count}"


def random_graph(rng, n, m, mode):
    edges = []
    for _ in range(m):
        if edges and rng.randrange(5) == 0:
            u, v, old_weight = rng.choice(edges)
        else:
            u, v = rng.randrange(n), rng.randrange(n)
            old_weight = 0
        if mode == 0:
            w = rng.randrange(4)
        elif mode == 1:
            w = rng.choice((0, 1, (1 << 53) - 1, 1 << 53,
                            (1 << 53) + 1, 1 << 61, MAX_WEIGHT))
        elif mode == 2:
            w = rng.randrange(MAX_WEIGHT + 1)
        elif mode == 3:
            w = 0
        else:
            w = old_weight if rng.randrange(2) else rng.randrange(20)
        edges.append((u, v, w))
    return edges


def check_random(solve, count):
    rng = random.Random(0x5A17B117)
    special = [
        (1, []),
        (1, [(0, 0, MAX_WEIGHT), (0, 0, 0)]),
        (2, []),
        (3, [(0, 0, 0), (1, 2, 0), (1, 2, 1)]),
        (4, [(0, 1, MAX_WEIGHT), (1, 2, MAX_WEIGHT), (2, 3, MAX_WEIGHT)]),
        (3, [(0, 1, 1 << 53), (0, 1, (1 << 53) + 1), (1, 2, 0)]),
    ]
    for n, edges in special:
        actual = solve(io.BytesIO(encode(n, edges)))
        assert actual == reference(n, edges), ("special", n, edges, actual)
    for index in range(count):
        n = rng.randrange(1, 31)
        m = rng.randrange(141)
        edges = random_graph(rng, n, m, index % 5)
        expected = reference(n, edges)
        assert expected == prim_reference(n, edges), ("oracle disagreement", n, edges)
        actual = solve(io.BytesIO(encode(n, edges)))
        assert actual == expected, ("random", index, n, edges, actual, expected)
    for index in range(250):
        n = rng.randrange(1, 7)
        edges = random_graph(rng, n, rng.randrange(11), index % 5)
        expected = brute_force(n, edges)
        assert reference(n, edges) == expected, ("brute/reference disagreement", n, edges)
        actual = solve(io.BytesIO(encode(n, edges)))
        assert actual == expected, ("brute", index, n, edges, actual, expected)
    print(f"PASS {count} seeded random graphs against Kruskal and independent Prim; "
          "250 additional graphs against exhaustive tree enumeration; 6 edge cases")


def synthetic_cases():
    rng = random.Random(0xB1172026)
    for name, n, m, mode in (
        ("sparse-max", 50000, 100000, "random"),
        ("dense-5000", 5000, 100000, "random"),
        ("equal-max", 50000, 100000, "equal"),
        ("disconnected-max", 50000, 100000, "disconnected"),
    ):
        edges = []
        if mode == "disconnected":
            half = n // 2
            for start, stop in ((0, half), (half, n)):
                for v in range(start + 1, stop):
                    edges.append((v, rng.randrange(start, v), rng.randrange(1 << 62)))
            while len(edges) < m:
                start = rng.choice((0, half))
                edges.append((rng.randrange(start, start + half),
                              rng.randrange(start, start + half), rng.randrange(1 << 62)))
        else:
            for v in range(1, n):
                w = 1 if mode == "equal" else rng.randrange(1 << 62)
                edges.append((v, rng.randrange(v), w))
            while len(edges) < m:
                w = 1 if mode == "equal" else rng.randrange(1 << 62)
                edges.append((rng.randrange(n), rng.randrange(n), w))
        rng.shuffle(edges)
        yield name, n, edges

    n = 390
    edges = []
    for u in range(n):
        for v in range(u + 1, n):
            w = rng.randrange(1 << 62)
            if v == n - 1:
                w = MAX_WEIGHT - rng.randrange(1 << 54)
            edges.append((u, v, w))
    for _ in range(2000):
        u, v = rng.randrange(n - 1), rng.randrange(n - 1)
        edges.append((u, v, rng.randrange(1 << 62)))
    edges.extend((u, u, 0) for u in range(10))
    rng.shuffle(edges)
    yield "dense-390-heavy-vertex", n, edges


def benchmark(kit, scratch, repeats):
    input_dir = scratch / "benchmark-input"
    output_dir = scratch / "benchmark-output"
    input_dir.mkdir()
    practice = (kit / "examples/input/p1-practice.in").read_bytes()
    practice_answer = (kit / "examples/reference/p1-practice.out").read_bytes()

    def measure(name, data, expected):
        source = input_dir / (name + ".in")
        source.write_bytes(data)
        output = output_dir / (name + ".out")
        timings = []
        first = None
        for index in range(repeats + 1):
            if output.exists():
                output.unlink()
            cpu, wall = run_entry(input_dir, output_dir)
            actual = output.read_bytes()
            assert actual == expected, (name, actual, expected)
            if first is not None:
                assert actual == first, ("non-deterministic", name)
            first = actual
            if index:
                timings.append((cpu, wall))
        source.unlink()
        cpu = statistics.median(t[0] for t in timings)
        wall = statistics.median(t[1] for t in timings)
        maximum = max(t[1] for t in timings)
        print(f"BENCH {name}: CPU median {cpu * 1000:.2f} ms; "
              f"wall median {wall * 1000:.2f} ms; wall max {maximum * 1000:.2f} ms "
              f"({repeats} fresh processes after one warm-up)")

    measure("p1-practice", practice, practice_answer)
    for name, n, edges in synthetic_cases():
        answer = reference(n, edges)
        measure(name, encode(n, edges), f"{answer}\n".encode("ascii"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True,
                        help="read-only path containing the official examples")
    parser.add_argument("--random", type=int, default=6000,
                        help="number of seeded small random graphs (default: 6000)")
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--repeat", type=int, default=7)
    args = parser.parse_args()
    assert args.random >= 0 and args.repeat >= 1
    print(f"Interpreter: {sys.version.splitlines()[0]}")
    solve = runpy.run_path(str(ROOT / "main.py"))["mst"]
    with tempfile.TemporaryDirectory(prefix="mst-blitz-", dir="/tmp") as temporary:
        scratch = Path(temporary)
        check_examples(args.kit, scratch)
        check_random(solve, args.random)
        if args.bench:
            benchmark(args.kit, scratch, args.repeat)


if __name__ == "__main__":
    main()
