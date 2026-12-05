import argparse
import itertools
import re
import sys
from pathlib import Path

from pysat.card import CardEnc, EncType
from pysat.examples.rc2 import RC2
from pysat.formula import IDPool, WCNF


def read_graph(path):
    text = Path(path).read_text(encoding="utf-8")
    nodes = set()
    for first, last in re.findall(r"node\(\s*(\d+)\s*\.\.\s*(\d+)\s*\)", text):
        nodes.update(range(int(first), int(last) + 1))
    for (node,) in re.findall(r"node\(\s*(\d+)\s*\)", text):
        nodes.add(int(node))
    edges = []
    for a, b in re.findall(r"edge\(\s*(\d+)\s*,\s*(\d+)\s*\)", text):
        a, b = int(a), int(b)
        if a not in nodes or b not in nodes:
            raise ValueError(f"edge({a}, {b}) uses an undefined node")
        edge = (min(a, b), max(a, b))
        if a != b and edge not in edges:
            edges.append(edge)
    return sorted(nodes), edges


def build_wcnf(nodes, edges):
    pool = IDPool()
    wcnf = WCNF()
    n = len(nodes)
    root = nodes[0]

    x = {e: pool.id(("x", e)) for e in edges}
    leaf = {v: pool.id(("leaf", v)) for v in nodes}
    reach = {(v, k): pool.id(("reach", v, k)) for v in nodes for k in range(n)}

    neighbours = {v: [] for v in nodes}
    for a, b in edges:
        neighbours[a].append((b, (a, b)))
        neighbours[b].append((a, (a, b)))

    if n - 1 == 0:
        wcnf.extend([[-lit] for lit in x.values()])
    else:
        cardinality = CardEnc.equals(lits=list(x.values()), bound=n - 1, vpool=pool,
                                     encoding=EncType.seqcounter)
        wcnf.extend(cardinality.clauses)

    wcnf.append([reach[root, 0]])
    for v in nodes:
        if v != root:
            wcnf.append([-reach[v, 0]])

    for k in range(1, n):
        for v in nodes:
            causes = [reach[v, k - 1]]
            for u, e in neighbours[v]:
                step = pool.id(("step", u, v, k))
                wcnf.append([-step, reach[u, k - 1]])
                wcnf.append([-step, x[e]])
                wcnf.append([step, -reach[u, k - 1], -x[e]])
                causes.append(step)
            wcnf.append([-reach[v, k]] + causes)
            for cause in causes:
                wcnf.append([-cause, reach[v, k]])

    for v in nodes:
        wcnf.append([reach[v, n - 1]])

    for v in nodes:
        incident = [x[e] for _, e in neighbours[v]]
        wcnf.append([-leaf[v]] + incident)
        for first, second in itertools.combinations(incident, 2):
            wcnf.append([-leaf[v], -first, -second])

    for v in nodes:
        wcnf.append([leaf[v]], weight=1)

    return wcnf, x, leaf


def solve(nodes, edges):
    wcnf, x, leaf = build_wcnf(nodes, edges)
    with RC2(wcnf) as rc2:
        model = rc2.compute()
        if model is None:
            return wcnf, None, None, None
        true = {lit for lit in model if lit > 0}
        tree = [e for e in edges if x[e] in true]
        leaves = [v for v in nodes if leaf[v] in true]
        return wcnf, tree, leaves, rc2.cost


def main():
    parser = argparse.ArgumentParser(description="Maximum leaf spanning tree as weighted partial MaxSAT")
    parser.add_argument("graph", help="graph file with node/1 and edge/2 facts")
    parser.add_argument("--wcnf", help="also save the formula in DIMACS WCNF format")
    args = parser.parse_args()

    nodes, edges = read_graph(args.graph)
    wcnf, tree, leaves, cost = solve(nodes, edges)
    if args.wcnf:
        wcnf.to_file(args.wcnf)

    print(f"Graf: wierzchołki: {len(nodes)}, krawędzie: {len(edges)}")
    print(f"Formuła: zmienne: {wcnf.nv}, klauzule twarde: {len(wcnf.hard)}, "
          f"klauzule miękkie: {len(wcnf.soft)}")
    if tree is None:
        print("UNSATISFIABLE: graf nie jest spójny, więc nie ma drzewa rozpinającego")
        return 1
    print(f"Krawędzie drzewa ({len(tree)}): " + " ".join(f"{a}-{b}" for a, b in tree))
    print(f"Liście ({len(leaves)}): " + " ".join(map(str, leaves)))
    print(f"Koszt MaxSAT (niespełnione klauzule miękkie): {cost}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
