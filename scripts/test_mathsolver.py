"""Checks of core/mathsolver.py: the exact solver is compared with answers that are known beforehand."""
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import mathsolver as M

n = 0


def ok(cond, msg):
    global n
    n += 1
    assert cond, msg


# fixed cases
cases = {
    "3x + 7 = 22": [5], "Solve: 2(x+1) = 3x - 4": [6], "3x/4 = 9": [12], "x^2 - 5x + 6 = 0": [2, 3],
    "2x^2 - 3x - 2 = 0": [-0.5, 2], "x^3 - 6x^2 + 11x - 6 = 0": [1, 2, 3], "x² = 9": [-3, 3],
    "12/4 + 3*(2+5)": [24], "x^2 - 2 = 0": [-(2 ** 0.5), 2 ** 0.5], "0.5x + 1 = 3": [4], "5 - x = 2x - 4": [3],
}
for q, want in cases.items():
    s = M.solve_exact(q)
    ok(s.verified, q)
    got = sorted(s.roots)
    ok(len(got) == len(want) and all(abs(a - b) < 1e-9 for a, b in zip(got, sorted(want))), (q, got, want))
    ok(s.answer and s.steps and s.steps[-1].title in ("Final answer", "Verify"), q)

# no / every solution, no real roots, simplifying
ok("No solution" in M.solve_exact("5x = 5x + 1").answer, "no solution")
ok("Every value" in M.solve_exact("x + 1 = x + 1").answer, "identity")
ok("No real" in M.solve_exact("x^2 + x + 1 = 0").answer, "negative discriminant")
ok(M.solve_exact("(x+1)(x-1)").answer == "x² - 1", "expand")
ok(M.solve_exact("2/3 + 1/6").answer.startswith("5/6"), "fractions")

# random equations built from a known answer, checked without using the solver's own steps
rng = random.Random(7)
for _ in range(300):
    x = rng.randint(-15, 15)
    a = rng.choice([v for v in range(-9, 10) if v != 0])
    b = rng.randint(-20, 20)
    c = rng.choice([v for v in range(-9, 10) if v != a])
    d = a * x + b - c * x
    q = f"{a}x {'+' if b >= 0 else '-'} {abs(b)} = {c}x {'+' if d >= 0 else '-'} {abs(d)}"
    s = M.solve_exact(q)
    ok(s.verified and abs(s.roots[0] - x) < 1e-9, (q, x, s.roots))
for _ in range(300):
    r1, r2, a = rng.randint(-9, 9), rng.randint(-9, 9), rng.choice([1, 2, 3, -1, -2])
    b, c = -a * (r1 + r2), a * r1 * r2
    q = f"{a}x^2 {'+' if b >= 0 else '-'} {abs(b)}x {'+' if c >= 0 else '-'} {abs(c)} = 0"
    s = M.solve_exact(q)
    ok(s.verified and sorted(s.roots) == sorted({float(r1), float(r2)}), (q, r1, r2, s.roots))
for _ in range(200):                                       # irrational roots are still verified
    a, b, c = rng.randint(1, 5), rng.randint(-9, 9), rng.randint(-9, 0)
    q = f"{a}x^2 + {b}x + {c} = 0".replace("+ -", "- ")
    s = M.solve_exact(q)
    ok(s.verified, q)

# unreadable / unsupported
for bad in ("", "3x + = 5", "3x + 7 = 22 = 4", "(x+1"):
    try:
        M.solve_exact(bad)
        ok(False, f"should fail: {bad!r}")
    except M.MathError:
        ok(True, "")
for word in ("area of a circle with radius 7", "x + y = 5", "1/x = 2"):
    try:
        M.solve_exact(word)
        ok(False, f"should be unsupported: {word!r}")
    except M.Unsupported:
        ok(True, "")
try:
    M.solve_exact("1/0")
    ok(False, "division by zero")
except M.MathError:
    ok(True, "")

# checking a person's answer
s = M.solve_exact("x^2 - 5x + 6 = 0")
ok(M.check_answer(s, "x = 2, x = 3")[0], "both roots")
ok(M.check_answer(s, "2 and 3")[0], "plain numbers")
good, msg = M.check_answer(s, "x = 2")
ok(not good and "missing" in msg.lower(), msg)
good, msg = M.check_answer(s, "x = 4")
ok(not good and "does not work" in msg, msg)
ok(M.check_answer(M.solve_exact("3x + 7 = 22"), "x = 15/3")[0], "fraction answer")
ok(not M.check_answer(M.solve_exact("3x + 7 = 22"), "x = 4")[0], "wrong")

# showing in every mode
s = M.solve_exact("3x + 7 = 22")
for mode, _ in M.MODES:
    t, h = M.as_text(s, mode), M.as_html(s, mode)
    ok("x = 5" in t and "x = 5" in h, mode)
ok("Step 2" in M.as_text(s, "steps") and "Step 2" not in M.as_text(s, "quick"), "quick has no step titles")
ok("linear equation has" in M.as_text(s, "learn"), "learn adds the idea")
ok(M.alternatives(M.solve_exact("x^2 - 5x + 6 = 0")), "alternatives")

# practice questions are solvable with whole-number answers
for topic_q in ("3x + 7 = 22", "x^2 - 5x + 6 = 0"):
    base = M.solve_exact(topic_q)
    for _ in range(50):
        pq = M.practice_question(base, rng)
        ps = M.solve_exact(pq)
        ok(ps.verified and all(abs(r - round(r)) < 1e-9 for r in ps.roots), pq)

# the AI path: other questions go to the AI and its STEP lines are parsed
asked = []


def fake_ai(prompt):
    asked.append(prompt)
    return ("STEP: Given || radius r = 7 cm || The only measurement we are given.\n"
            "STEP: Formula || A = πr² || Area of a circle.\n"
            "STEP: Substitute || A = 3.14 × 7² = 153.86 || Put r in.\nANSWER: 153.86 cm²")


s = M.solve("Find the area of a circle with radius 7 cm", ask_ai=fake_ai)
ok(s.method == "ai" and s.topic in ("Mensuration", "Geometry") and s.answer == "153.86 cm²" and len(s.steps) == 3, s.topic)
ok("not checked" in M.as_html(s).lower(), "AI answers are marked")
ok(len(asked) == 1 and "QUESTION" in asked[0], "prompt")
s = M.solve("3x + 7 = 22", ask_ai=fake_ai)
ok(s.method == "solver" and len(asked) == 1, "the solver does not call the AI")
try:
    M.solve("area of a circle")
    ok(False, "needs the AI")
except M.MathError:
    ok(True, "")
ok(M.identify_topic("sin 30 + cos 60") == "Trigonometry", "topic")
ok(M.identify_topic("find the mean of 4, 6, 8") == "Statistics", "topic")
ok(M.identify_topic("probability of a head") == "Probability", "topic")
ok(M.identify_topic("volume of a cone") == "Surface areas and volumes", "topic")
def _sq(q):
    return [x for x in M.alternatives(M.solve(q)) if "square" in x][0]
ok("(x - 2)² - 1 = 0" in _sq("x^2-4x+3=0"), "completing the square sign")
ok("2(x + 1)² - 1 = 0" in _sq("2x^2+4x+1=0"), "completing the square with a")
ok("(x + 1)² + 4 = 0" in _sq("x^2+2x+5=0"), "completing the square, positive constant")
print(f"math solver OK ({n} checks)")
