import argparse
import itertools
import math
import sys
import threading
import time
from pathlib import Path

from pysat.formula import CNF, IDPool
from pysat.solvers import Solver


def read_rectangles(path):
    rectangles = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            width, height = map(int, line.split())
            rectangles.append((width, height))
    return rectangles


def shelf_packing(rectangles, side):
    order = sorted(range(len(rectangles)), key=lambda i: -min(rectangles[i]))
    layout = []
    x = y = shelf = 0
    for i in order:
        width, height = rectangles[i]
        w, h, rotated = (width, height, False) if width >= height else (height, width, True)
        if w > side:
            w, h, rotated = h, w, not rotated
        if x + w > side:
            x, y, shelf = 0, y + shelf, 0
        if w > side or y + h > side:
            return None
        layout.append((i, x, y, w, h, rotated))
        x += w
        shelf = max(shelf, h)
    return sorted(layout)


class Model:
    def __init__(self, rectangles, limit):
        self.rectangles = rectangles
        self.limit = limit
        self.pool = IDPool()
        self.cnf = CNF()
        n = len(rectangles)
        self.rotation = {i: self.pool.id(("r", i)) for i in range(n) if rectangles[i][0] != rectangles[i][1]}
        self.px = {(i, e): self.pool.id(("x", i, e)) for i in range(n) for e in range(limit - 1)}
        self.py = {(i, e): self.pool.id(("y", i, e)) for i in range(n) for e in range(limit - 1)}
        self.side = {}
        self.build()

    def at_most(self, axis, i, e):
        if e < 0:
            return False
        if e >= self.limit - 1:
            return True
        return (self.px if axis == "x" else self.py)[i, e]

    def sizes(self, i):
        width, height = self.rectangles[i]
        if i not in self.rotation:
            return [((width, height), [])]
        r = self.rotation[i]
        return [((width, height), [r]), ((height, width), [-r])]

    def add(self, literals):
        clause = []
        for lit in literals:
            if lit is True:
                return
            if lit is not False:
                clause.append(lit)
        self.cnf.append(clause)

    @staticmethod
    def neg(lit):
        return not lit if isinstance(lit, bool) else -lit

    def build(self):
        n = len(self.rectangles)
        for i in range(n):
            for axis in ("x", "y"):
                for e in range(self.limit - 2):
                    self.add([self.neg(self.at_most(axis, i, e)), self.at_most(axis, i, e + 1)])

        same = {}
        for i, (width, height) in enumerate(self.rectangles):
            same.setdefault((min(width, height), max(width, height)), []).append(i)
        twins = {pair for group in same.values() for pair in itertools.combinations(group, 2)}

        for i, j in itertools.combinations(range(n), 2):
            left = {(i, j): self.pool.id(("left", i, j)), (j, i): self.pool.id(("left", j, i))}
            below = {(i, j): self.pool.id(("below", i, j)), (j, i): self.pool.id(("below", j, i))}
            self.add([left[i, j], left[j, i], below[i, j], below[j, i]])
            if (i, j) in twins:
                self.add([-left[j, i]])
                self.add([left[i, j], -below[j, i]])
            for a, b in ((i, j), (j, i)):
                for (w, h), guard in self.sizes(a):
                    for e in range(-1, self.limit):
                        self.add([*guard, -left[a, b], self.at_most("x", a, e), self.neg(self.at_most("x", b, e + w))])
                        self.add([*guard, -below[a, b], self.at_most("y", a, e), self.neg(self.at_most("y", b, e + h))])

        paired = {i for pair in twins for i in pair}
        candidates = [i for i in range(n) if i not in paired]
        largest = max(candidates, key=lambda i: self.rectangles[i][0] * self.rectangles[i][1], default=None)
        for s in range(1, self.limit + 1):
            selector = self.pool.id(("side", s))
            self.side[s] = selector
            for i in range(n):
                for (w, h), guard in self.sizes(i):
                    last_x, last_y = s - w, s - h
                    if i == largest:
                        last_x, last_y = last_x // 2, last_y // 2
                    self.add([-selector, *guard, self.at_most("x", i, last_x)])
                    self.add([-selector, *guard, self.at_most("y", i, last_y)])

    def coordinate(self, axis, i, true):
        for e in range(self.limit):
            lit = self.at_most(axis, i, e)
            if lit is True or lit in true:
                return e
        raise ValueError("no coordinate")

    def decode(self, model):
        true = {lit for lit in model if lit > 0}
        layout = []
        for i, (width, height) in enumerate(self.rectangles):
            rotated = i in self.rotation and self.rotation[i] in true
            w, h = (height, width) if rotated else (width, height)
            layout.append((i, self.coordinate("x", i, true), self.coordinate("y", i, true), w, h, rotated))
        return layout


def check(layout, side):
    for _, x, y, w, h, _ in layout:
        if x < 0 or y < 0 or x + w > side or y + h > side:
            return False
    for (_, x1, y1, w1, h1, _), (_, x2, y2, w2, h2, _) in itertools.combinations(layout, 2):
        if x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1:
            return False
    return True


def draw(layout, side):
    grid = [["." for _ in range(side)] for _ in range(side)]
    for i, x, y, w, h, _ in layout:
        for cx in range(x, x + w):
            for cy in range(y, y + h):
                grid[cy][cx] = str(i + 1)
    return "\n".join(" ".join(row) for row in reversed(grid))


def main():
    parser = argparse.ArgumentParser(description="Smallest square that fits the rectangles, SAT with order encoding")
    parser.add_argument("rectangles", help="file with one 'width height' pair per line")
    parser.add_argument("--cnf", help="also save the formula for the optimal side in DIMACS CNF format")
    parser.add_argument("--limit", type=float, help="time limit in seconds for a single SAT call")
    args = parser.parse_args()

    rectangles = read_rectangles(args.rectangles)
    area = sum(w * h for w, h in rectangles)
    longest = max(max(w, h) for w, h in rectangles)
    low = max(math.isqrt(area - 1) + 1, longest)
    print("Prostokąty: " + ", ".join(f"{w}x{h}" for w, h in rectangles))
    print(f"Suma pól: {area}, najdłuższy bok: {longest}, dolne ograniczenie boku: {low}")

    total = time.perf_counter()
    high = low
    best = shelf_packing(rectangles, high)
    while best is None:
        high += 1
        best = shelf_packing(rectangles, high)
    print(f"Heurystyka półkowa: bok {high} (górne ograniczenie)")

    start = time.perf_counter()
    model = Model(rectangles, high)
    print(f"Formuła: zmienne {model.cnf.nv}, klauzule {len(model.cnf.clauses)} "
          f"({(time.perf_counter() - start) * 1000:.1f} ms)")

    proven = True
    top = high - 1
    while low <= top:
        side = (low + top) // 2
        start = time.perf_counter()
        with Solver(name="glucose4", bootstrap_with=model.cnf.clauses) as solver:
            timer = threading.Timer(args.limit, solver.interrupt) if args.limit else None
            if timer:
                timer.start()
            result = solver.solve_limited(assumptions=[model.side[side]], expect_interrupt=bool(timer))
            if timer:
                timer.cancel()
            layout = model.decode(solver.get_model()) if result else None
        elapsed = (time.perf_counter() - start) * 1000
        state = {True: "SAT", False: "UNSAT", None: "przerwano"}[result]
        print(f"a = {side}: {state} ({elapsed:.1f} ms)")
        if result:
            high, best = side, layout
            top = side - 1
        else:
            if result is None:
                proven = False
            low = side + 1
    total = time.perf_counter() - total

    if not check(best, high):
        print("Błąd: znalezione ułożenie nie jest poprawne")
        return 1
    if args.cnf:
        cnf = model.cnf.copy()
        cnf.append([model.side[high]])
        cnf.to_file(args.cnf)

    if proven:
        print(f"\nNajmniejszy bok kwadratu: a = {high} (pole {high * high}, wolne {high * high - area})")
    else:
        print(f"\nNajlepszy znaleziony bok: a = {high}; mniejszych nie rozstrzygnięto w limicie czasu")
    print(f"{'Nr':<4}{'wymiary':<9}{'róg (x, y)':<12}{'x':<12}{'y':<12}orientacja")
    for i, x, y, w, h, rotated in best:
        width, height = rectangles[i]
        state = "obrócony o 90°" if rotated else "bez obrotu"
        print(f"{i + 1:<4}{f'{width}x{height}':<9}{f'({x}, {y})':<12}{f'[{x}, {x + w}]':<12}"
              f"{f'[{y}, {y + h}]':<12}{w}x{h}, {state}")
    if high <= 40:
        print()
        print(draw(best, high))
    print(f"\nCzas wykonania: {total * 1000:.1f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
