"""
core/mathsolver.py
------------------
EV's math solver. Equations and expressions with ONE unknown (linear, quadratic, higher polynomials with rational roots,
plain arithmetic) are solved here, exactly, with fractions, and every answer is checked by putting it back into the
question. Everything else (geometry, trigonometry, statistics, calculus...) is explained by the AI, and is clearly
marked as not checked by the solver.

No third-party packages. The Qt panel is ui/math_dialog.py.
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from fractions import Fraction


class MathError(Exception):
    """The question cannot be read as maths (message is safe to show)."""


class Unsupported(MathError):
    """A valid question this exact solver does not handle (the AI takes it)."""


# ------------------------------------------------------------------ number / polynomial formatting
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def fnum(q: Fraction) -> str:
    q = Fraction(q)
    return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"


def _pow_txt(var: str, d: int) -> str:
    if d == 0:
        return ""
    return var if d == 1 else var + str(d).translate(_SUP)


def fpoly(p: dict[int, Fraction], var: str = "x") -> str:
    """3x² - 5x + 2  (highest power first)."""
    terms = []
    for d in sorted((d for d, c in p.items() if c != 0), reverse=True):
        c = p[d]
        mag = abs(c)
        body = _pow_txt(var, d)
        if d == 0:
            txt = fnum(mag)
        elif mag == 1:
            txt = body
        else:
            n = fnum(mag)
            txt = f"({n})" + body if "/" in n else n + body
        terms.append(("-" if c < 0 else "+", txt))
    if not terms:
        return "0"
    out = ("-" if terms[0][0] == "-" else "") + terms[0][1]
    for sign, txt in terms[1:]:
        out += f" {sign} {txt}"
    return out


# ------------------------------------------------------------------ polynomials with Fraction coefficients
Poly = dict  # degree -> Fraction


def _clean(p: Poly) -> Poly:
    return {d: c for d, c in p.items() if c != 0}


def padd(a: Poly, b: Poly, sign: int = 1) -> Poly:
    r = dict(a)
    for d, c in b.items():
        r[d] = r.get(d, Fraction(0)) + sign * c
    return _clean(r)


def pmul(a: Poly, b: Poly) -> Poly:
    r: Poly = {}
    for d1, c1 in a.items():
        for d2, c2 in b.items():
            r[d1 + d2] = r.get(d1 + d2, Fraction(0)) + c1 * c2
    return _clean(r)


def ppow(a: Poly, n: int) -> Poly:
    r: Poly = {0: Fraction(1)}
    for _ in range(n):
        r = pmul(r, a)
    return r


def pdeg(p: Poly) -> int:
    return max(p) if p else -1


def peval(p: Poly, x) -> Fraction | float:
    total = Fraction(0) if isinstance(x, Fraction) else 0.0
    for d, c in p.items():
        total += (c if isinstance(x, Fraction) else float(c)) * (x ** d)
    return total


# ------------------------------------------------------------------ reading the question
_TOKEN = re.compile(r"\s*(\d+\.\d+|\d+|[A-Za-z]|\*\*|[-+*/^()=])")


def _normalise(text: str) -> str:
    t = text.strip()
    for a, b in (("−", "-"), ("–", "-"), ("×", "*"), ("·", "*"), ("÷", "/"), ("²", "^2"), ("³", "^3"),
                 ("⁴", "^4"), ("＝", "="), ("“", ""), ("”", "")):
        t = t.replace(a, b)
    t = re.sub(r"^(solve|find|calculate|evaluate|simplify|compute|what is|find x|find the value of)\b[:\s]*", "", t,
               flags=re.I)
    return t.strip().rstrip("?.")


def _tokens(text: str) -> list[str]:
    pos, out = 0, []
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise MathError(f"I can't read '{text[pos:].strip()[:12]}' as maths.")
        tok = m.group(1)
        out.append("^" if tok == "**" else tok)
        pos = m.end()
    # implicit multiplication: 3x, 2(x+1), (x+1)(x-1), x(x+1)
    res: list[str] = []
    for tok in out:
        if res:
            prev = res[-1]
            prev_val = prev == ")" or prev[0].isdigit() or prev.isalpha()
            cur_val = tok == "(" or tok[0].isdigit() or tok.isalpha()
            if prev_val and cur_val and not (prev[0].isdigit() and tok[0].isdigit()):
                res.append("*")
        res.append(tok)
    return res


class _Parser:
    def __init__(self, toks: list[str], var: str):
        self.t, self.i, self.var = toks, 0, var

    def _peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def _next(self):
        tok = self._peek()
        self.i += 1
        return tok

    def parse(self) -> Poly:
        p = self._expr()
        if self._peek() is not None:
            raise MathError("There is something left over at the end of the question.")
        return p

    def _expr(self) -> Poly:
        p = self._term()
        while self._peek() in ("+", "-"):
            op = self._next()
            q = self._term()
            p = padd(p, q, 1 if op == "+" else -1)
        return p

    def _term(self) -> Poly:
        p = self._unary()
        while self._peek() in ("*", "/"):
            op = self._next()
            q = self._unary()
            if op == "*":
                p = pmul(p, q)
            else:
                if pdeg(q) != 0:
                    if not q:
                        raise MathError("Division by zero.")
                    raise Unsupported("Dividing by something with the unknown in it.")
                inv = Fraction(1) / q[0]
                p = _clean({d: c * inv for d, c in p.items()})
        return p

    def _unary(self) -> Poly:
        if self._peek() == "-":
            self._next()
            return {d: -c for d, c in self._unary().items()}
        if self._peek() == "+":
            self._next()
            return self._unary()
        return self._power()

    def _power(self) -> Poly:
        base = self._atom()
        if self._peek() == "^":
            self._next()
            e = self._unary()
            if pdeg(e) > 0 or (e and e.get(0, Fraction(0)).denominator != 1) or (e and e[0] < 0):
                raise Unsupported("Only whole-number powers are handled here.")
            n = int(e.get(0, Fraction(0)))
            if n > 12:
                raise Unsupported("That power is too large for the step-by-step solver.")
            return ppow(base, n)
        return base

    def _atom(self) -> Poly:
        tok = self._next()
        if tok is None:
            raise MathError("The question ends too early.")
        if tok == "(":
            p = self._expr()
            if self._next() != ")":
                raise MathError("A bracket is not closed.")
            return p
        if tok[0].isdigit():
            return {0: Fraction(tok)} if Fraction(tok) != 0 else {}
        if tok.isalpha():
            if tok != self.var:
                raise Unsupported("More than one unknown.")
            return {1: Fraction(1)}
        raise MathError(f"Unexpected '{tok}'.")


def _find_var(toks: list[str]) -> str:
    letters = {t for t in toks if t.isalpha()}
    if len(letters) > 1:
        raise Unsupported("More than one unknown.")
    return next(iter(letters)) if letters else "x"


# ------------------------------------------------------------------ the solution object
@dataclass
class Step:
    title: str
    math: str
    why: str = ""
    kind: str = "work"        # identify / formula / substitute / work / simplify / answer


@dataclass
class Solution:
    question: str
    topic: str
    steps: list[Step] = field(default_factory=list)
    answer: str = ""
    roots: list[float] = field(default_factory=list)      # numeric solutions (equations)
    verified: bool = False
    verify_note: str = ""
    method: str = "solver"                                # "solver" or "ai"
    var: str = "x"
    equation: tuple[Poly, Poly] | None = None
    concept: str = ""


# ------------------------------------------------------------------ topic recognition
_TOPICS = (
    ("Calculus", r"derivative|integral|integrate|differentiate|limit|d/dx|dy/dx"),
    ("Trigonometry", r"\b(sin|cos|tan|cot|sec|cosec|csc)\b|trigonometr"),
    ("Statistics", r"\b(mean|median|mode|variance|standard deviation|frequency|quartile)\b"),
    ("Probability", r"probabilit|\bdice\b|\bcoin\b|\bcards?\b|chance"),
    ("Surface areas and volumes", r"surface area|volume|cylinder|\bcone\b|sphere|hemisphere|cuboid|\bcube\b"),
    ("Coordinate geometry", r"coordinate|distance between|slope|midpoint|section formula|points? \("),
    ("Mensuration", r"perimeter|\barea\b|circumference|sector"),
    ("Geometry", r"triangle|circle|angle|parallel|polygon|quadrilateral|theorem|similar|congruent"),
    ("Number systems", r"\b(prime|lcm|hcf|gcd|rational|irrational|factor|divisible)\b"),
    ("Mathematical reasoning", r"\b(prove|show that|reason|explain why)\b"),
)


def identify_topic(question: str, degree: int | None = None, has_equation: bool = False,
                   has_var: bool = False) -> str:
    q = question.lower()
    if degree is not None and has_equation:
        if degree == 1:
            return "Linear equations"
        if degree == 2:
            return "Quadratic equations"
        if degree >= 3:
            return "Polynomials"
        return "Algebra"
    for name, pat in _TOPICS:
        if re.search(pat, q):
            return name
    if has_var:
        return "Algebra"
    if re.fullmatch(r"[\d\s.+\-*/()^%]+", q):
        return "Arithmetic"
    return "General mathematics"


# ------------------------------------------------------------------ the exact solver
_CONCEPTS = {
    "Linear equations": "A linear equation has the unknown only to the first power. To solve it, get the unknown alone: "
                        "whatever you do to one side you must do to the other.",
    "Quadratic equations": "A quadratic equation has the unknown squared. Written as ax² + bx + c = 0, its solutions come "
                           "from the quadratic formula, and the discriminant b² - 4ac tells how many real solutions there are.",
    "Polynomials": "A polynomial equation of higher degree can often be broken into simpler parts by finding roots: a "
                   "rational root p/q has p dividing the last number and q dividing the first.",
    "Arithmetic": "Arithmetic follows the order of operations: brackets, powers, multiplication and division, then "
                  "addition and subtraction.",
    "Algebra": "Simplifying an expression means expanding the brackets and combining the like terms.",
}


def _sqrt_exact(q: Fraction) -> Fraction | None:
    if q < 0:
        return None
    n, d = q.numerator, q.denominator
    rn, rd = math.isqrt(n), math.isqrt(d)
    return Fraction(rn, rd) if rn * rn == n and rd * rd == d else None


def _surd(n: int) -> tuple[int, int]:
    """sqrt(n) = k*sqrt(m) with m square-free; returns (k, m)."""
    k, m, f = 1, n, 2
    while f * f <= m:
        while m % (f * f) == 0:
            m //= f * f
            k *= f
        f += 1
    return k, m


def _roots_text(var: str, vals: list[Fraction]) -> str:
    return ",  ".join(f"{var} = {fnum(v)}" for v in vals)


def _rational_roots(p: Poly) -> list[Fraction]:
    """All rational roots of a polynomial with rational coefficients (rational-root theorem)."""
    if not p:
        return []
    lcm = 1
    for c in p.values():
        lcm = lcm * c.denominator // math.gcd(lcm, c.denominator)
    ints = {d: int(c * lcm) for d, c in p.items()}
    lowest = min(ints)
    ints = {d - lowest: c for d, c in ints.items()}                 # divide by x^k: zero is a root separately
    roots: list[Fraction] = [Fraction(0)] if lowest > 0 else []
    a0, an = abs(ints.get(0, 0)), abs(ints[max(ints)])
    if a0 == 0 or an == 0:
        return roots

    def divisors(n: int) -> list[int]:
        return [i for i in range(1, int(math.isqrt(n)) + 1) if n % i == 0 for i in {i, n // i}]

    cand = set()
    for pnum in divisors(a0):
        for qden in divisors(an):
            cand.add(Fraction(pnum, qden))
            cand.add(Fraction(-pnum, qden))
    poly = {d: Fraction(c) for d, c in ints.items()}
    for r in sorted(cand):
        if peval(poly, r) == 0:
            roots.append(r)
    return sorted(set(roots))


def _verify_roots(lhs: Poly, rhs: Poly, roots: list[float]) -> bool:
    for r in roots:
        a, b = peval(lhs, float(r)), peval(rhs, float(r))
        if abs(a - b) > 1e-7 * max(1.0, abs(a), abs(b)):
            return False
    return True


def _solve_equation(question: str, lhs_t: list[str], rhs_t: list[str], var: str) -> Solution:
    lhs = _Parser(lhs_t, var).parse()
    rhs = _Parser(rhs_t, var).parse()
    diff = padd(lhs, rhs, -1)
    deg = pdeg(diff)
    topic = identify_topic(question, deg if deg > 0 else 0, True, True)
    sol = Solution(question=question, topic=topic, var=var, equation=(lhs, rhs), concept=_CONCEPTS.get(topic, ""))
    shown = f"{fpoly(lhs, var)} = {fpoly(rhs, var)}"
    sol.steps.append(Step("Identify the equation", question.strip(), f"This is a {topic.lower().rstrip('s')} in {var}. "
                          f"We need the value(s) of {var} that make both sides equal.", "identify"))
    if fpoly(lhs, var) + " = " + fpoly(rhs, var) != re.sub(r"\s+", " ", question.strip().replace("*", "")):
        sol.steps.append(Step("Expand and simplify each side", shown,
                              "Remove brackets and combine like terms on each side first.", "simplify"))

    if deg <= 0:                                                    # no unknown left
        if not diff:
            sol.answer = f"Every value of {var} works (the two sides are always equal)."
            sol.verified = True
            sol.verify_note = "Both sides simplify to the same expression."
        else:
            sol.answer = "No solution (the two sides can never be equal)."
            sol.verified = True
            sol.verify_note = f"The sides differ by the constant {fnum(diff[0])} whatever {var} is."
        sol.steps.append(Step("Compare the sides", f"{fpoly(lhs, var)} - ({fpoly(rhs, var)}) = {fpoly(diff, var)}",
                              "After moving everything to one side the unknown cancels.", "work"))
        sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
        return sol

    if deg == 1:
        a, b = lhs.get(1, Fraction(0)), lhs.get(0, Fraction(0))
        c, d = rhs.get(1, Fraction(0)), rhs.get(0, Fraction(0))
        if c != 0:
            moved = f"{fpoly({1: a - c, 0: b}, var)} = {fnum(d)}"
            sol.steps.append(Step(f"Move the {var} terms to the left", moved,
                                  f"Subtract {fpoly({1: c}, var)} from both sides so {var} appears on one side only.", "work"))
            a = a - c
        if b != 0:
            sol.steps.append(Step("Move the constant to the right", f"{fpoly({1: a}, var)} = {fnum(d)} - ({fnum(b)})"
                                  if b < 0 or d < 0 else f"{fpoly({1: a}, var)} = {fnum(d)} - {fnum(b)}",
                                  f"Subtract {fnum(b)} from both sides." if b > 0 else
                                  f"Add {fnum(-b)} to both sides.", "work"))
            d = d - b
            sol.steps.append(Step("Simplify", f"{fpoly({1: a}, var)} = {fnum(d)}",
                                  "Do the subtraction on the right-hand side.", "simplify"))
        if a == 1:
            val = d
        else:
            sol.steps.append(Step(f"Divide by {fnum(a)}", f"{var} = {fnum(d)}/{fnum(a)}" if a > 0 else
                                  f"{var} = {fnum(d)}/({fnum(a)})",
                                  f"Divide both sides by the coefficient of {var}, which is {fnum(a)}.", "formula"))
            val = d / a
            sol.steps.append(Step("Simplify", f"{var} = {fnum(val)}", "Reduce the fraction.", "simplify"))
        sol.roots = [float(val)]
        sol.answer = f"{var} = {fnum(val)}"
        left, right = peval(lhs, val), peval(rhs, val)
        sol.verified = left == right
        sol.verify_note = (f"Check: put {var} = {fnum(val)} back in. Left side = {fnum(left)}, right side = {fnum(right)}"
                           + (" ✓" if sol.verified else " ✗"))
        sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
        sol.steps.append(Step("Verify", sol.verify_note, "Substituting the answer must make both sides equal.", "work"))
        return sol

    # degree >= 2: everything to the left
    std = diff
    sol.steps.append(Step("Move everything to one side", f"{fpoly(std, var)} = 0",
                          "Subtract the right-hand side from both sides so the other side is 0.", "work"))
    if deg == 2:
        a, b, c = std.get(2, Fraction(0)), std.get(1, Fraction(0)), std.get(0, Fraction(0))
        sol.steps.append(Step("Read a, b and c", f"a = {fnum(a)},  b = {fnum(b)},  c = {fnum(c)}",
                              f"Compare with the standard form a{var}² + b{var} + c = 0.", "identify"))
        sol.steps.append(Step("Write the formula", f"{var} = (-b ± √(b² - 4ac)) / 2a",
                              "This formula gives every solution of a quadratic equation.", "formula"))
        disc = b * b - 4 * a * c
        sol.steps.append(Step("Find the discriminant",
                              f"D = b² - 4ac = ({fnum(b)})² - 4({fnum(a)})({fnum(c)}) = {fnum(disc)}",
                              "D > 0: two real solutions; D = 0: one repeated solution; D < 0: no real solution.",
                              "substitute"))
        if disc < 0:
            sol.answer = "No real solutions (D is negative)."
            sol.verified = True
            sol.verify_note = "D < 0, so the curve never reaches 0: there is no real value of the unknown."
            sol.steps.append(Step("Conclude", sol.answer, "The square root of a negative number is not real.", "answer"))
            return sol
        sq = _sqrt_exact(disc)
        if sq is not None:
            r1, r2 = (-b + sq) / (2 * a), (-b - sq) / (2 * a)
            vals = sorted({r1, r2})
            sol.steps.append(Step("Substitute into the formula",
                                  f"{var} = ({fnum(-b)} ± √{fnum(disc)}) / {fnum(2 * a)} = ({fnum(-b)} ± {fnum(sq)}) / {fnum(2 * a)}",
                                  "Put a, b and the discriminant in.", "substitute"))
            sol.steps.append(Step("Work out both solutions",
                                  "   ".join(f"{var} = ({fnum(-b)} {s} {fnum(sq)}) / {fnum(2 * a)} = {fnum(v)}"
                                            for s, v in (("+", r1), ("-", r2))) if len(vals) == 2
                                  else f"{var} = {fnum(-b)} / {fnum(2 * a)} = {fnum(vals[0])}",
                                  "Use + for one solution and - for the other." if len(vals) == 2 else
                                  "D = 0, so both signs give the same value.", "work"))
            sol.roots = [float(v) for v in vals]
            sol.answer = _roots_text(var, vals)
            sol.verified = all(peval(lhs, v) == peval(rhs, v) for v in vals)
            sol.verify_note = "Check: " + "; ".join(
                f"{var} = {fnum(v)}: left {fnum(peval(lhs, v))}, right {fnum(peval(rhs, v))}" for v in vals) + (
                " ✓" if sol.verified else " ✗")
        else:
            num, den = disc.numerator, disc.denominator
            k, m = _surd(num * den)                         # √(num/den) = √(num·den)/den = k√m/den
            root = math.sqrt(float(disc))
            r1, r2 = (-float(b) + root) / (2 * float(a)), (-float(b) - root) / (2 * float(a))
            sol.steps.append(Step("Substitute into the formula",
                                  f"{var} = ({fnum(-b)} ± √{fnum(disc)}) / {fnum(2 * a)}",
                                  "Put a, b and the discriminant in. The root is not a whole number, so it stays as a surd.",
                                  "substitute"))
            centre = -b / (2 * a)
            q = abs(Fraction(k, den) / (2 * a))
            qtxt = "" if q == 1 else (fnum(q) if q.denominator == 1 else f"({fnum(q)})")
            exact = (f"{fnum(centre)} ± " if centre != 0 else "± ") + f"{qtxt}√{m}"
            sol.steps.append(Step("Simplify the root", f"{var} = {exact}",
                                  "Pull any square factors out of the square root.", "simplify"))
            sol.steps.append(Step("Work out both solutions",
                                  f"{var} ≈ {r1:.4f}   and   {var} ≈ {r2:.4f}",
                                  "Use + for one solution and - for the other, then round to 4 decimals.", "work"))
            sol.roots = sorted([r1, r2])
            sol.answer = f"{var} = {exact}  ≈ {r1:.4f}, {r2:.4f}"
            sol.verified = _verify_roots(lhs, rhs, sol.roots)
            sol.verify_note = "Check: both values put back into the equation give equal sides (to 7 digits)" + (
                " ✓" if sol.verified else " ✗")
        sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
        sol.steps.append(Step("Verify", sol.verify_note, "Substituting the answers must make both sides equal.", "work"))
        return sol

    # degree >= 3: rational roots
    rr = _rational_roots(std)
    if not rr:
        raise Unsupported("No simple rational roots.")
    sol.steps.append(Step("Look for rational roots", "Try p/q with p dividing the last number and q the first",
                          "The rational-root theorem lists every possible fraction that could be a root.", "formula"))
    sol.steps.append(Step("Test the candidates", ",  ".join(f"{var} = {fnum(r)}" for r in rr),
                          "Each of these makes the polynomial equal to 0.", "work"))
    sol.roots = [float(r) for r in rr]
    sol.answer = _roots_text(var, rr) + (f"  (other solutions, if any, are not rational)" if len(rr) < deg else "")
    sol.verified = all(peval(lhs, r) == peval(rhs, r) for r in rr)
    sol.verify_note = "Check: each root put back gives equal sides" + (" ✓" if sol.verified else " ✗")
    sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
    sol.steps.append(Step("Verify", sol.verify_note, "Substituting the answers must make both sides equal.", "work"))
    return sol


def _solve_expression(question: str, toks: list[str], var: str, has_var: bool) -> Solution:
    p = _Parser(toks, var).parse()
    if has_var:
        sol = Solution(question=question, topic="Algebra", var=var, concept=_CONCEPTS["Algebra"])
        sol.steps.append(Step("Identify the expression", question.strip(), "We simplify it: expand brackets, combine like terms.", "identify"))
        sol.steps.append(Step("Expand and combine like terms", fpoly(p, var), "", "work"))
        sol.answer = fpoly(p, var)
        sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
        sol.verified = True
        sol.verify_note = "Simplified exactly (no rounding)."
        return sol
    val = p.get(0, Fraction(0))
    sol = Solution(question=question, topic="Arithmetic", var=var, concept=_CONCEPTS["Arithmetic"])
    sol.steps.append(Step("Identify the calculation", question.strip(), "Work in the order: brackets, powers, ×÷, then +-.", "identify"))
    shown = fnum(val) + (f"  (≈ {float(val):.6g})" if val.denominator != 1 else "")
    sol.steps.append(Step("Evaluate", f"= {shown}", "Calculated exactly with fractions, so there is no rounding error.", "work"))
    sol.answer = shown
    sol.roots = [float(val)]
    sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
    sol.verified = True
    sol.verify_note = "Calculated exactly with fractions."
    return sol


def solve_exact(question: str) -> Solution:
    """Solve with the exact solver. Raises MathError (unreadable) or Unsupported (the AI should take it)."""
    q = _normalise(question)
    if not q:
        raise MathError("Type a question first.")
    if re.search(r"[A-Za-z]{2,}", q):
        raise Unsupported("It has words in it.")
    toks = _tokens(q)
    var = _find_var(toks)
    has_var = any(t.isalpha() for t in toks)
    if toks.count("=") > 1:
        raise MathError("There is more than one '=' in the question.")
    if "=" in toks:
        i = toks.index("=")
        if not toks[:i] or not toks[i + 1:]:
            raise MathError("One side of the equation is empty.")
        if not has_var:
            a, b = _Parser(toks[:i], var).parse(), _Parser(toks[i + 1:], var).parse()
            sol = Solution(question=question, topic="Arithmetic", var=var)
            sol.steps.append(Step("Compare both sides", f"{fnum(a.get(0, Fraction(0)))} and {fnum(b.get(0, Fraction(0)))}", "", "work"))
            same = a == b
            sol.answer = "True: both sides are equal." if same else "False: the sides are not equal."
            sol.verified = True
            sol.steps.append(Step("Final answer", sol.answer, "", "answer"))
            return sol
        return _solve_equation(question, toks[:i], toks[i + 1:], var)
    return _solve_expression(question, toks, var, has_var)


# ------------------------------------------------------------------ answer checking
_NUM = re.compile(r"-?\d+(?:\.\d+)?(?:/\d+)?")


def _to_float(s: str) -> float:
    return float(Fraction(s)) if "/" in s else float(s)


def check_answer(sol: Solution, user_answer: str) -> tuple[bool, str]:
    """Compare a person's own answer with the solver's. Returns (all correct, message)."""
    if not sol.roots or sol.method != "solver":
        return False, "I can only check answers to equations and calculations the solver handled itself."
    text = _normalise(user_answer).replace("−", "-")
    given = []
    for m in _NUM.finditer(text):
        try:
            given.append(_to_float(m.group()))
        except (ValueError, ZeroDivisionError):
            continue
    if not given:
        return False, "I couldn't find a number in your answer. Write it like  x = 5  or  x = 2, 3."
    want = sol.roots
    bad = [g for g in given if not any(abs(g - w) <= 1e-6 * max(1, abs(w)) for w in want)]
    miss = [w for w in want if not any(abs(g - w) <= 1e-6 * max(1, abs(w)) for g in given)]
    if not bad and not miss:
        return True, "Correct! " + sol.answer
    lines = []
    if bad and sol.equation is not None:
        lhs, rhs = sol.equation
        for g in bad:
            a, b = peval(lhs, g), peval(rhs, g)
            lines.append(f"{sol.var} = {g:g} does not work: the left side is {a:g} but the right side is {b:g}.")
    elif bad:
        lines.append(f"{', '.join(f'{g:g}' for g in bad)} is not right.")
    if miss and not bad:
        lines.append("You are missing a solution: " + ", ".join(f"{sol.var} = {w:g}" for w in miss) + ".")
    lines.append("The correct answer is  " + sol.answer)
    return False, "Not quite. " + " ".join(lines)


# ------------------------------------------------------------------ alternatives & practice
def alternatives(sol: Solution) -> list[str]:
    out: list[str] = []
    if sol.equation is None or sol.method != "solver":
        return out
    lhs, rhs = sol.equation
    diff = padd(lhs, rhs, -1)
    var = sol.var
    if pdeg(diff) == 2:
        a, b, c = diff.get(2, Fraction(0)), diff.get(1, Fraction(0)), diff.get(0, Fraction(0))
        rr = _rational_roots(diff)
        if len(rr) == 2 or (len(rr) == 1 and (b * b - 4 * a * c) == 0):
            f = "".join(f"({var} {'-' if r >= 0 else '+'} {fnum(abs(r))})" for r in rr)
            if len(rr) == 1:
                f += f + ""
            out.append(f"Factorising: {fnum(a) + ' ' if a != 1 else ''}{f if len(rr) == 2 else f'({var} {chr(45) if rr[0] >= 0 else chr(43)} {fnum(abs(rr[0]))})²'} = 0, "
                       f"so each bracket can be 0.")
        h = -b / (2 * a)
        k = c - b * b / (4 * a)
        sq = f"({var})" if abs(h) < 1e-12 else f"({var} {'-' if h >= 0 else '+'} {fnum(abs(h))})"
        tail = "" if abs(k) < 1e-12 else f" {'+' if k >= 0 else '-'} {fnum(abs(k))}"
        out.append(f"Completing the square: {'' if a == 1 else fnum(a)}{sq}²{tail} = 0, then take square roots.")
        out.append("Graph: the solutions are where the curve y = " + fpoly(diff, var).replace(var, "x") + " crosses the x-axis.")
    elif pdeg(diff) == 1:
        out.append("Trial and check: guess a value, put it in both sides, and adjust until they match.")
        out.append("Graph: draw both sides as lines; the solution is where they cross.")
    return out


def practice_question(sol: Solution | None = None, rng: random.Random | None = None) -> str:
    """A new question of the same kind, with a whole-number answer (made and checked by the solver)."""
    r = rng or random.Random()
    topic = sol.topic if sol else "Linear equations"
    if topic == "Quadratic equations":
        r1, r2 = r.randint(-6, 6), r.randint(-6, 6)
        a = r.choice([1, 1, 2, 3])
        poly = pmul({0: Fraction(a)}, pmul({1: Fraction(1), 0: Fraction(-r1)}, {1: Fraction(1), 0: Fraction(-r2)}))
        q = f"{fpoly(poly)} = 0"
    else:
        x = r.randint(-9, 12)
        a = r.choice([2, 3, 4, 5, 6, 7])
        b = r.randint(-12, 12)
        c = a * x + b
        q = f"{a}x {'+' if b >= 0 else '-'} {abs(b)} = {c}"
    return q.replace("²", "^2")


# ------------------------------------------------------------------ showing a solution
_SELF_NAME = {"learn": "Learn", "steps": "Step-by-step", "quick": "Quick", "formula": "Formula"}
MODES = (("steps", "Step-by-step"), ("learn", "Learn"), ("quick", "Quick"), ("formula", "Formula"))


def _pretty(t: str) -> str:
    return t.replace(" - ", " − ").replace("(-", "(−").replace("= -", "= −").replace("-b", "−b")


def as_text(sol: Solution, mode: str = "steps") -> str:
    lines = [f"Question: {sol.question.strip()}", f"Topic: {sol.topic}" + ("" if sol.method == "solver" else "   (AI solution, not checked by the solver)"), ""]
    if mode == "learn" and sol.concept:
        lines += [sol.concept, ""]
    n = 0
    for s in sol.steps:
        if s.kind == "answer":
            continue
        if mode == "quick" and s.kind in ("identify",):
            continue
        if mode == "formula" and s.kind not in ("formula", "substitute", "identify"):
            continue
        n += 1
        if mode == "quick":
            lines.append(_pretty(s.math))
            continue
        lines.append(f"Step {n} — {s.title}")
        lines.append("    " + _pretty(s.math))
        if s.why and mode in ("steps", "learn"):
            lines.append("    " + s.why)
        lines.append("")
    lines.append(f"Final answer: {_pretty(sol.answer)}")
    if sol.verify_note and mode != "quick":
        lines.append(sol.verify_note)
    return "\n".join(lines).strip()


def as_html(sol: Solution, mode: str = "steps") -> str:
    import html as _h

    def e(t: str) -> str:
        return _h.escape(_pretty(t))

    out = [f"<p style='color:#8fb8c8'><b>Question:</b> {e(sol.question.strip())}<br>"
           f"<b>Topic:</b> {e(sol.topic)}"
           + ("" if sol.method == "solver" else " &nbsp;<span style='color:#ffb020'>AI solution, not checked by the solver</span>")
           + "</p>"]
    if mode == "learn" and sol.concept:
        out.append(f"<p style='color:#bfe6ff'><i>{e(sol.concept)}</i></p>")
    n = 0
    for s in sol.steps:
        if s.kind == "answer":
            continue
        if mode == "quick" and s.kind == "identify":
            continue
        if mode == "formula" and s.kind not in ("formula", "substitute", "identify"):
            continue
        n += 1
        if mode == "quick":
            out.append(f"<p style='font-size:15px;margin:2px 0'>{e(s.math)}</p>")
            continue
        out.append(f"<p style='margin:10px 0 0 0'><b style='color:#4DA3FF'>Step {n} — {e(s.title)}</b></p>"
                   f"<p style='font-size:16px;margin:2px 0 0 14px;font-family:Cambria Math,Consolas,serif'>{e(s.math)}</p>")
        if s.why and mode in ("steps", "learn"):
            out.append(f"<p style='color:#8fb8c8;margin:0 0 0 14px'>{e(s.why)}</p>")
    out.append(f"<p style='margin-top:14px'><b style='color:#43D17A'>Final answer</b></p>"
               f"<p style='font-size:19px;color:#43D17A;margin:2px 0 0 14px;font-family:Cambria Math,Consolas,serif'><b>{e(sol.answer)}</b></p>")
    if sol.verify_note and mode != "quick":
        out.append(f"<p style='color:#8fb8c8'>{e(sol.verify_note)}</p>")
    return "".join(out)


# ------------------------------------------------------------------ the AI for everything else
_AI_PROMPT = (
    "You are EV's maths tutor. Solve the question below for a school student. Topic: {topic}.\n"
    "Reply ONLY in this exact line format, nothing else, no markdown:\n"
    "STEP: <short title> || <the calculation or formula for this step, plain text> || <one sentence on why>\n"
    "(one STEP line per important step: what is given, what to find, the formula, the substitution, each calculation, the "
    "simplification, then a check of the answer when possible)\n"
    "ANSWER: <the final answer with units if any>\n"
    "{extra}\nQUESTION:\n{question}"
)


def parse_ai_reply(question: str, topic: str, reply: str) -> Solution:
    sol = Solution(question=question, topic=topic, method="ai")
    for ln in str(reply).splitlines():
        ln = ln.strip()
        if ln.upper().startswith("STEP:"):
            parts = [p.strip() for p in ln[5:].split("||")]
            while len(parts) < 3:
                parts.append("")
            kind = "formula" if re.search(r"formula", parts[0], re.I) else (
                "substitute" if re.search(r"substitut", parts[0], re.I) else (
                    "identify" if re.search(r"given|identify|find", parts[0], re.I) else "work"))
            sol.steps.append(Step(parts[0] or "Step", parts[1], parts[2], kind))
        elif ln.upper().startswith("ANSWER:"):
            sol.answer = ln[7:].strip()
    if not sol.steps:
        sol.steps.append(Step("Solution", str(reply).strip()[:3000], "", "work"))
    if not sol.answer:
        sol.answer = sol.steps[-1].math
    sol.verify_note = "Worked out by the AI. The solver could not check it independently, so double-check the arithmetic."
    return sol


def solve(question: str, ask_ai=None, mode: str = "steps") -> Solution:
    """The exact solver first; the AI (ask_ai(prompt) -> text) for everything else."""
    try:
        return solve_exact(question)
    except Unsupported:
        pass
    except MathError as e:
        if ask_ai is None:
            raise
        # not readable as an equation: maybe it is a word problem, so let the AI try
        if "Type a question" in str(e):
            raise
    if ask_ai is None:
        raise MathError("This kind of question needs the AI, and it is not available right now.")
    topic = identify_topic(question)
    extra = {"learn": "Explain the idea behind each step in more detail.", "quick": "Keep it to the essential steps.",
             "formula": "Show the formulas and the substitutions clearly."}.get(mode, "")
    reply = ask_ai(_AI_PROMPT.format(topic=topic, question=question.strip()[:3000], extra=extra))
    return parse_ai_reply(question, topic, reply)
