[![Minimum Spanning Tree Blitz: Fastest Solver Wins on make.fun](https://make.fun/badge/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa.svg)](https://make.fun/bounty/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa)
[![Rank](https://make.fun/badge/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa/yxy-hxb/mst-blitz-solver/rank.svg)](https://make.fun/bounty/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa)
[![Reward](https://make.fun/badge/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa/yxy-hxb/mst-blitz-solver/reward.svg)](https://make.fun/bounty/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa)

# MST Blitz solver

`main.py` reads the single `.in` file in `/input` and writes the exact minimum
spanning-tree weight, or `-1` for a disconnected graph, to the matching `.out`
file in `/output`. It uses only the Python standard library and exact Python
integers.

## Algorithm

The solver applies Kruskal's algorithm with union-find, path halving, and
union-by-size. It stops as soon as it accepts `n - 1` edges; a graph with fewer
than `n - 1` edges is immediately disconnected. Self-loops are harmless and
rejected by union-find. Each edge is encoded as one integer
`(weight << 32) | (u << 16) | v`. Both endpoints fit in 16 bits under the
50,000-vertex limit, and Python integers preserve all 62 weight bits and the
full total. Sorting the packed keys in C avoids allocating and comparing
three-element Python tuples.

I also timed adjacency-based Prim on the same generated cases. Kruskal took
157 ms CPU on the dense 390-vertex graph, versus 197 ms for Prim; on 5,000
vertices and 100,000 edges, it took 225 ms versus 503 ms. On a
practice-shaped 17,600-vertex, 50,600-edge graph, it took 137 ms versus
366 ms. These are medians of three in-process runs: Kruskal includes parsing
the input bytes, while Prim starts from already-decoded edges and includes
adjacency construction. Prim was slower even with parsing excluded, so keeping
the simpler `O(m + n)` edge-list storage also avoids adjacency-list overhead.

## Why this design

Kruskal fits sparse graphs without building adjacency lists and handles
parallel edges, repeated weights, disconnected graphs, and giant weights
directly. A local end-to-end comparison on 100,000 random edges took a median
of 538 ms CPU with tuple sorting and 336 ms with packed keys (three runs,
Python 3.12.3); parsing, sorting, and union-find were included. On a separate
set, packed key creation and sorting took 213 ms CPU versus 372 ms for tuple
creation and sorting. Packing each key with its input index took 228 ms, so
storing endpoints directly was simpler and faster in that comparison.

The complete verification run measured these median CPU times in fresh local
Python processes (Python 3.12.3):

| Case | CPU time |
| --- | ---: |
| Public practice, 17,600 vertices / 50,600 edges | 195 ms |
| Synthetic sparse maximum, 50,000 / 100,000 | 351 ms |
| Synthetic dense, 5,000 / 100,000 | 325 ms |
| Synthetic equal-weight maximum, 50,000 / 100,000 | 342 ms |
| Synthetic disconnected maximum, 50,000 / 100,000 | 364 ms |
| Dense 390-vertex graph with one very heavy vertex | 265 ms |

These are local CPU measurements, not Python 3.13 grader results. On this
shared host, local wall medians ranged from about 1.3 to 2.6 seconds while the
corresponding CPU medians were about 0.2 to 0.4 seconds. Wall time was too
noisy here to claim the grader's per-case wall cap; the target runtime is
Python 3.13, which was not installed in this workspace.

Sorting costs `O(m log m)` time and `O(m + n)` space; union-find operations
take `O(m α(n))` time in total. The program uses `O(m + n)` space.

## I/O and local verification

The graded path uses `/input` and `/output`. For local runs, set
`MAKEFUN_INPUT_DIR` and `MAKEFUN_OUTPUT_DIR` to directories containing one
input file and the desired output directory.

Run the official examples, 6,000 seeded random graphs against independent
Kruskal and Prim implementations, 250 more tiny graphs against exhaustive
tree enumeration, and benchmark the practice and synthetic cases with:

```sh
python3 -B verify.py \
  --kit /path/to/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa-kit \
  --bench --repeat 7
```

Run correctness checks without benchmarks using:

```sh
python3 -B verify.py --kit /path/to/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa-kit
```
