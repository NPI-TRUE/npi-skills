"""One shot, one object: a tile that becomes rows, a square, ten thousand tiles, a tile."""

from explainer_kit import *

COLOURS = (INK, T_RED, T_YELLOW, T_BLUE)  # frame k always has colour k mod 4
CELL = 0.82                               # tile step while the rows are being folded
SIDE = 5.0                                # side of the square on the left
CORNER = np.array([-5.75, -2.2, 0])       # its bottom left corner
TEXT_X = 0.55                             # left edge of the text column
TERMS_Y, TOTAL_Y = 2.5, 1.45              # the sum and its result
FILL = 0.92                               # tile size over tile step


def tile(size: float, k: int) -> Square:
    return Square(size * FILL, fill_color=COLOURS[k % 4], fill_opacity=1, stroke_width=0)


class Row(VGroup):
    """2k+1 tiles that can spread out of the centre one and fold around it."""

    def __init__(self, k: int, y: float):
        super().__init__(*[tile(CELL, k) for _ in range(2 * k + 1)])
        self.k = k
        self.pose(y, 0, 0)

    def pose(self, y: float, spread: float, angle: float) -> "Row":
        self.state = (y, spread, angle)
        h, bent = CELL * FILL / 2, angle / (PI / 4)
        flat = np.array([[0, h, 0], [h, h, 0], [h, -h, 0], [-h, -h, 0], [-h, h, 0]])
        peak = np.array([[0, 1, 0], [1, 0, 0], [0, -1, 0], [0, -1, 0], [-1, 0, 0]]) * h * np.sqrt(2)
        for t, j in zip(self, range(-self.k, self.k + 1)):
            if j == 0:  # the tile on the crease bends into the top of the roof
                points = flat + (peak - flat) * bent + [0, y, 0]
            else:
                turn, reach = -np.sign(j) * angle, abs(j) * CELL * spread
                centre = np.array([np.sign(j) * reach * np.cos(angle), y - reach * np.sin(angle), 0])
                points = [centre + rotate_vector(p, turn) for p in flat[1:]]
            t.set_points_as_corners([*points, points[0]])
        return self

    def to(self, y: float, spread: float, angle: float) -> Animation:
        start, end = np.array(self.state), np.array([y, spread, angle])
        return UpdateFromAlphaFunc(self, lambda m, a: m.pose(*(start + (end - start) * a)), rate_func=smooth)


def square_of(layers: float, view: float) -> VGroup:
    """The square with `layers` frames, scaled so that `view` tiles span SIDE."""
    unit, gap = SIDE / view, (1 - FILL) / 2
    count = int(np.ceil(layers - 1e-6))
    group = VGroup()
    for k in range(count):
        a, b = k, min(k + 1, layers) - gap
        points = [(gap, b), (b, b), (b, gap), (a, gap), (a, a), (gap, a)] if k else [(gap, b), (b, b), (b, gap), (gap, gap)]
        group.add(Polygon(*[CORNER + np.array([x, y, 0]) * unit for x, y in points],
                          fill_color=COLOURS[k % 4], fill_opacity=1, stroke_width=0))
    grout = np.clip((unit - 0.1) / 0.2, 0, 1)  # joints vanish when tiles get tiny
    if grout > 0:
        for i in range(1, count):
            for start, step in ((RIGHT, UP), (UP, RIGHT)):
                p = CORNER + start * i * unit
                group.add(Line(p, p + step * layers * unit, color=PAPER, stroke_opacity=grout,
                               stroke_width=100 * unit * (1 - FILL)))
    return group


def sum_text(n: int) -> str:
    odds = [str(2 * k + 1) for k in range(n)]
    return " + ".join(odds if n <= 5 else [*odds[:2], "…", odds[-1]])


def terms_label(text: str) -> Text:
    return label(text, 42, weight=MEDIUM).move_to([TEXT_X, TERMS_Y, 0], aligned_edge=LEFT)


def total_label(text: str) -> Text:
    return label(f"= {text}", 96, weight=MEDIUM).move_to([TEXT_X, TOTAL_Y, 0], aligned_edge=LEFT)


def side_label(text: str, edge: float = SIDE) -> Text:
    return label(text, 38, weight=MEDIUM).move_to(CORNER + np.array([edge / 2, -0.75, 0]))


def measure(edge: float) -> VGroup:
    a = CORNER + DOWN * 0.32
    b, tick = a + RIGHT * edge, UP * 0.1
    return VGroup(Line(a, b), Line(a - tick, a + tick), Line(b - tick, b + tick)).set_stroke(INK, 3)


class SommaDispari(NarratedScene):
    def story(self):
        self.unroll()
        self.fold()
        self.next_frame()
        self.grow()
        self.rule()

    def unroll(self):
        """Every row is born from the one below it."""
        ys = [-1.9 + 1.25 * k for k in range(4)]
        self.rows = [Row(k, ys[max(0, k - 1)]) for k in range(4)]
        self.digits = [label(str(2 * k + 1), 60, weight=MEDIUM).move_to([4.6, y, 0]) for k, y in enumerate(ys)]
        cues = ("Uno", "Tre", "Cinque", "Sette", "Sono i primi")
        for k, (cue, following) in enumerate(zip(cues, cues[1:])):
            self.until(cue)
            move = GrowFromCenter(self.rows[0]) if k == 0 else self.rows[k].to(ys[k], 1, 0)
            self.play(move, FadeIn(self.digits[k]), run_time=self.fit(0.75, before=following))

    def fold(self):
        """Rows fold around each other, then the figure turns and the digits line up."""
        step = CELL * np.sqrt(2)
        ys = [-1.55 + step * k for k in range(4)]
        self.play_until("Il tre", self.rows[0].to(ys[0], 1, PI / 4), *[r.to(r.state[0] + 0.12, 1, 0.12) for r in self.rows[1:]])
        for k, cue in enumerate(("Il tre", "il cinque", "il sette"), start=1):
            self.until(cue)
            self.play(self.rows[k].to(ys[k], 1, PI / 4), run_time=1.15)

        self.until("Giriamo")
        diamond = VGroup(*self.rows)
        start = diamond.copy()
        centre = np.array([0, ys[0] + 1.5 * step, 0])
        travel = CORNER + np.array([SIDE / 2, SIDE / 2, 0]) - centre
        ratio = SIDE / 4 / CELL

        def turn(mob, a):
            mob.become(start)
            mob.rotate(-PI / 4 * a, about_point=centre).scale(1 + (ratio - 1) * a, about_point=centre).shift(travel * a)

        self.terms = terms_label(sum_text(4))
        plus = [self.terms[i] for i in (1, 3, 5)]
        self.play(
            UpdateFromAlphaFunc(diamond, turn),
            *[Transform(d, self.terms[2 * i].copy()) for i, d in enumerate(self.digits)],
            *[FadeIn(p, rate_func=squish_rate_func(smooth, 0.6, 1)) for p in plus],
            run_time=max(1.4, self.time_to("quattro") - 0.4),
        )
        self.remove(diamond, *self.rows, *self.digits, *plus)

        # From here on the picture depends on four numbers only.
        self.layers = ValueTracker(4)  # frames drawn
        self.view = ValueTracker(4)    # tiles that fit in SIDE
        self.edge = ValueTracker(4)    # tiles measured by the line below
        self.sum = ValueTracker(16)
        self.square = live(lambda: square_of(self.layers.get_value(), self.view.get_value()), parts=400)
        self.add(self.square, self.terms)

        def width():
            return SIDE * self.edge.get_value() / self.view.get_value()

        self.until("quattro")
        line, side = measure(width()), side_label("4")
        self.play(Create(line), FadeIn(side), run_time=0.7)
        self.remove(line, side)
        self.ruler = live(lambda: VGroup(measure(width()), side_label(str(round(self.edge.get_value())), width())))
        self.add(self.ruler)
        self.until("sedici")
        total = total_label("16")
        self.play(FadeIn(total), run_time=0.5)
        self.remove(total)
        self.total = live(lambda: total_label(f"{round(self.sum.get_value()):,}".replace(",", " ")))
        self.add(self.total)

    def next_frame(self):
        """The edge is copied twice and one corner stays open: 4 + 4 + 1."""
        self.until("il prossimo")
        self.play(self.view.animate.set_value(5), run_time=0.9)
        unit = SIDE / 5

        def edge(cells):
            return VGroup(*[tile(unit, max(c)).move_to(CORNER + np.array([c[0] + 0.5, c[1] + 0.5, 0]) * unit) for c in cells])

        top, right, corner = edge([(i, 3) for i in range(4)]), edge([(3, i) for i in range(4)]), edge([(4, 4)])
        self.until("Copiamo il lato in alto")
        self.play(top.animate.shift(UP * unit).set_fill(INK), run_time=1.0)
        self.until("copiamo il lato a destra")
        self.play(right.animate.shift(RIGHT * unit).set_fill(INK), run_time=1.0)
        self.until("l'angolo")
        self.play(GrowFromCenter(corner), run_time=0.7)

        parts = label("4 + 4 + 1 = 9", 42, weight=MEDIUM).move_to([TEXT_X, -1.7, 0], aligned_edge=LEFT)
        digits = [label(d, 46, PAPER, MEDIUM).move_to(t) for t, d in ((top[1], "4"), (right[2], "4"), (corner[0], "1"))]
        for digit, cue in zip(digits, ("Quattro", "quattro", "uno")):
            self.until(cue)
            self.play(FadeIn(digit, scale=0.6), run_time=0.45)
        self.play(
            *[Transform(digit, parts[i]) for digit, i in zip(digits, (0, 2, 4))],
            FadeIn(parts[1], parts[3], rate_func=squish_rate_func(smooth, 0.6, 1)), run_time=self.fit(0.8, before="nove"),
        )
        self.remove(*digits)
        self.add(*parts[:5])
        self.play(FadeIn(parts[5:]), run_time=self.fit(0.4, before="Proprio"))

        self.until("Proprio")
        terms = terms_label(sum_text(5))
        self.remove(*parts, self.terms)
        self.add(*parts, terms[:7])
        self.play(
            FadeIn(terms[7]), ReplacementTransform(parts[6], terms[8]),
            *[FadeOut(p, target_position=corner) for p in parts[:6]],
            self.edge.animate.set_value(5), self.sum.animate.set_value(25), run_time=1.3,
        )
        self.remove(*top, *right, *corner, top, right, corner, terms[:7], *terms)
        self.layers.set_value(5)

    def grow(self):
        """No cuts: the square and its numbers run together, 5 to 10 to 100."""
        count = self.layers
        self.view.add_updater(lambda v: v.set_value(count.get_value()))
        self.edge.add_updater(lambda v: v.set_value(count.get_value()))
        self.sum.add_updater(lambda v: v.set_value(round(count.get_value()) ** 2))
        self.terms = live(lambda: terms_label(sum_text(round(count.get_value()))))
        # Trackers first, or what is drawn from them lags one frame behind.
        self.add(self.view, self.edge, self.sum)
        self.remove(self.square, self.ruler, self.total)
        self.add(self.square, self.ruler, self.total, self.terms)

        self.play_until("ogni dispari", count.animate.set_value(6))
        self.play_until("cento", count.animate.set_value(10), rate_func=linear)
        self.until("cento")
        self.wait(0.3)
        self.play_until("diecimila", UpdateFromAlphaFunc(count, lambda c, a: c.set_value(10 ** (1 + a))), rate_func=smooth)
        self.until("diecimila")

    def rule(self):
        """Numbers become letters, then everything winds back into the first tile."""
        letters = [terms_label("1 + 3 + … + (2n − 1)"), VGroup(measure(SIDE), side_label("n")), total_label("n²")]
        for cue, old, new in (("la somma", self.terms, letters[0]), ("numeri dispari", self.ruler, letters[1]),
                              ("enne al quadrato", self.total, letters[2])):
            self.until(cue)
            old.clear_updaters()
            self.play(FadeOut(old, run_time=0.25), FadeIn(new, run_time=0.6))

        self.until("E tutto")
        count, first = self.layers, self.layers.get_value()
        self.play(
            UpdateFromAlphaFunc(count, lambda c, a: c.set_value(first ** (1 - a))),
            *[FadeOut(m, rate_func=squish_rate_func(smooth, 0, 0.4)) for m in letters],
            run_time=max(2.0, self.time_to("quadratino") - 0.1),
        )
        self.square.clear_updaters()
        self.play(self.square.animate.scale(CELL / SIDE).move_to([0, -1.9, 0]), run_time=1.1)
