"""Exact minimum spanning tree weight; file I/O for the make.fun runner."""

import os


def mst(stream):
    n, m = map(int, stream.readline().split())
    if n == 1:
        return 0
    if m < n - 1:
        return -1

    numbers = map(int, stream.read().split())
    # Vertices fit in 16 bits. Packing the weight and endpoints into a Python
    # integer keeps exact ordering while avoiding three-object sort tuples.
    edges = [(w << 32) | (u << 16) | v
             for u, v, w in zip(numbers, numbers, numbers)]
    edges.sort()
    parent = list(range(n))
    size = [1] * n
    remaining = n - 1
    total = 0

    for edge in edges:
        v = edge & 65535
        u = (edge >> 16) & 65535
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        if u == v:
            continue
        if size[u] < size[v]:
            u, v = v, u
        parent[v] = u
        size[u] += size[v]
        total += edge >> 32
        remaining -= 1
        if remaining == 0:
            return total
    return -1


def main():
    environment = os.environ
    input_dir = environment.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = environment.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = next(name for name in os.listdir(input_dir) if name.endswith(".in"))
    with open(os.path.join(input_dir, name), "rb") as stream:
        answer = mst(stream)
    os.makedirs(output_dir, exist_ok=True)
    with open(os.path.join(output_dir, name[:-3] + ".out"), "w") as stream:
        stream.write(str(answer) + "\n")


if __name__ == "__main__":
    main()
