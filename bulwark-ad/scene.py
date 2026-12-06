"""
Bulwark — no-voice marketing ad (Manim scenes).
Render preview:  manim -pql scene.py Hook
Render final:    manim -pqh scene.py Hook ShieldReveal
"""

from manim import *
import json
import numpy as np
from pathlib import Path

# ---------------------------------------------------------------------------
# Brand tokens — keep in sync with the site CSS (very dark, deep green)
# ---------------------------------------------------------------------------
BG        = "#05080c"   # very dark terminal background
FG        = "#d0e0e8"   # primary text
ACCENT    = "#00b87a"   # deep bulwark green (shield / success)
DANGER    = "#e83d4e"   # critical threat red
WARN      = "#e8a018"   # medium severity
MUTED     = "#4a5a68"   # secondary text

config.background_color = BG
config.pixel_width = 854
config.pixel_height = 480
config.frame_rate = 15


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
TERM_W = 12.0
TERM_H = 6.4
SAFE_X = TERM_W / 2 - 0.6
SAFE_Y = TERM_H / 2 - 0.5

def terminal_frame():
    """A subtle rounded rectangle that reads as a terminal window."""
    box = RoundedRectangle(
        corner_radius=0.12,
        width=TERM_W,
        height=TERM_H,
        stroke_color=MUTED,
        stroke_width=1.5,
        fill_color="#080d12",
        fill_opacity=0.8,
    )
    bar = Line(LEFT * (TERM_W/2), RIGHT * (TERM_W/2), stroke_color=MUTED, stroke_width=1)
    bar.move_to(box.get_top() + DOWN * 0.32)
    return VGroup(box, bar)


def watermark():
    """Copyright watermark."""
    return mono("(c) Manyasa", font_size=12, color=MUTED).to_corner(DR, buff=0.3)


def mono(text, **kw):
    kw.setdefault("font", "Consolas")
    return Text(text, **kw)


def head(text, **kw):
    kw.setdefault("font", "Segoe UI")
    kw.setdefault("weight", BOLD)
    return Text(text, **kw)


class MonoText(Text):
    def __init__(self, text, **kw):
        kw.setdefault("font", "Consolas")
        super().__init__(text, **kw)


def shield_shape():
    pts = [
        (0, 2.2, 0), (1.6, 1.7, 0), (1.6, 0.2, 0),
        (1.4, -1.2, 0), (0, -2.2, 0),
        (-1.4, -1.2, 0), (-1.6, 0.2, 0), (-1.6, 1.7, 0),
        (0, 2.2, 0),
    ]
    path = VMobject()
    path.set_points_smoothly([np.array(p) for p in pts])
    path.set_stroke(ACCENT, 4)
    path.set_fill(ACCENT, opacity=0.08)
    return path


def simplify_points(points, tolerance):
    if len(points) <= 2:
        return points
    start, end = points[0], points[-1]
    segment = end - start
    length = np.linalg.norm(segment)
    if length == 0:
        distances = np.linalg.norm(points - start, axis=1)
    else:
        distances = np.abs(
            segment[0] * (points[:, 1] - start[1])
            - segment[1] * (points[:, 0] - start[0])
        ) / length
    index = int(np.argmax(distances))
    if distances[index] > tolerance:
        left = simplify_points(points[:index + 1], tolerance)[:-1]
        right = simplify_points(points[index:], tolerance)
        return [*left, *right]
    return [start, end]


def kenya_map():
    data_path = Path(__file__).resolve().parent.parent / "data" / "kenya_counties.geojson"
    payload = json.loads(data_path.read_text(encoding="utf-8"))

    def rings_for(geometry):
        if geometry["type"] == "Polygon":
            return geometry["coordinates"]
        return [
            ring
            for polygon in geometry["coordinates"]
            for ring in polygon
        ]

    coords = [
        point
        for feature in payload["features"]
        for ring in rings_for(feature["geometry"])
        for point in ring
    ]
    lons = [point[0] for point in coords]
    lats = [point[1] for point in coords]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    scale = 4.8 / (max_lat - min_lat)
    center_lon = (min_lon + max_lon) / 2
    center_lat = (min_lat + max_lat) / 2

    def to_frame(point):
        return np.array([
            (point[0] - center_lon) * scale,
            (point[1] - center_lat) * scale,
            0.0,
        ])

    outlines = VGroup()
    centers = []
    for feature in payload["features"]:
        geometry = feature["geometry"]
        for ring in rings_for(geometry):
            frame_points = np.array([to_frame(point) for point in ring])
            simplified = simplify_points(frame_points, 0.025)
            outline = VMobject()
            outline.set_points_smoothly(simplified)
            outline.set_stroke(MUTED, width=0.6, opacity=0.6)
            outline.set_fill(ACCENT, opacity=0.03)
            outlines.add(outline)
            centers.append(frame_points.mean(axis=0))
    return outlines, centers


# ===========================================================================
# SCENE 0 — Pre-loader: "BULWARK" letter-by-letter
# ===========================================================================
class Preloader(Scene):
    """
    Beat 0-4s: "BULWARK" draws letter by letter, holds, then fades.
    """

    def construct(self):
        letters = "BULWARK"
        letter_mobs = VGroup(*[
            head(ch, font_size=72, color=ACCENT if ch != " " else FG)
            for ch in letters
        ])
        letter_mobs.arrange(RIGHT, buff=0.12).move_to(ORIGIN)

        self.play(
            LaggedStart(*[
                FadeIn(l, shift=UP * 0.3, scale=0.5, run_time=0.25)
                for l in letter_mobs
            ], lag_ratio=0.12, run_time=2.0),
        )
        self.wait(1.5)
        self.play(
            FadeOut(letter_mobs, shift=DOWN * 0.2, run_time=1.0),
        )
        self.wait(0.3)
class Hook(Scene):
    """
    Beat 0-3s: a lock draws itself, then cracks and dissolves into particles.
    Beat 3-6s: particles converge into a pulsing shield + tagline.
    """

    def construct(self):
        # ---- 0.0s : terminal fades in ----
        term = terminal_frame()
        wm = watermark()
        self.play(FadeIn(term, run_time=0.5), FadeIn(wm, run_time=0.5))

        # ---- 0.3s : the lock ----
        shackle = Arc(radius=0.55, start_angle=0, angle=PI,
                      stroke_color=FG, stroke_width=5)
        shackle.next_to(ORIGIN, UP, buff=0.45)

        body = RoundedRectangle(
            width=1.5, height=1.15, corner_radius=0.12,
            stroke_color=FG, stroke_width=5, fill_color=BG, fill_opacity=0,
        ).next_to(shackle, DOWN, buff=0.0)

        keyhole = Dot(radius=0.09, color=FG).move_to(body.get_center())

        lock = VGroup(shackle, body, keyhole)
        lock.move_to(ORIGIN)

        self.play(Create(shackle, run_time=0.8))
        self.play(Create(body, run_time=0.6), FadeIn(keyhole, run_time=0.3))

        caption = head("Attacker expects a lock.", font_size=40, color=FG)
        caption.next_to(lock, DOWN, buff=0.8)
        self.play(FadeIn(caption, shift=UP * 0.15, run_time=0.6))
        self.wait(0.4)

        # ---- crack: split lock into shards ----
        crack = VGroup(
            Line(body.get_corner(UL), body.get_corner(DR),
                 stroke_color=DANGER, stroke_width=3),
            Line(body.get_corner(UR), body.get_corner(DL),
                 stroke_color=DANGER, stroke_width=3),
        )
        self.play(Create(crack, run_time=0.25))
        self.play(
            Flash(lock, color=DANGER, line_length=0.3, num_lines=10, run_time=0.4),
            lock.animate.set_opacity(0).scale(1.15),
            FadeOut(caption, shift=DOWN * 0.15),
            run_time=0.5,
        )
        self.remove(lock, crack)

        # ---- 3s : particles converge into a shield ----
        shield = self._shield_shape()
        shield.move_to(ORIGIN)

        particles = VGroup(*[
            Dot(radius=0.03, color=ACCENT).move_to(
                np.array([
                    np.random.uniform(-SAFE_X, SAFE_X),
                    np.random.uniform(-SAFE_Y, SAFE_Y),
                    0,
                ])
            )
            for _ in range(80)
        ])

        self.play(FadeIn(particles, run_time=0.3))

        # animate each particle to a point along the shield outline
        outline_pts = shield.get_anchors_and_handles()[0]
        targets = [
            outline_pts[i % len(outline_pts)]
            for i in range(len(particles))
        ]
        self.play(
            *[
                p.animate.move_to(t).set_opacity(0)
                for p, t in zip(particles, targets)
            ],
            Create(shield, run_time=1.6),
            run_time=1.6,
        )
        self.remove(particles)

        # pulse ring around the shield
        ring = Circle(radius=1.8, color=ACCENT, stroke_width=2).move_to(ORIGIN)
        self.play(
            ring.animate.scale(1.5).set_opacity(0),
            rate_func=rush_from,
            run_time=0.9,
        )

        tagline = head("Meet a bulwark.", font_size=48, color=ACCENT)
        tagline.next_to(shield, DOWN, buff=0.6)
        self.play(FadeIn(tagline, shift=UP * 0.2, run_time=0.6))

        live = mono("active defence · live telemetry", font_size=20, color=MUTED)
        live.next_to(tagline, DOWN, buff=0.3)
        self.play(FadeIn(live, run_time=0.4))

        self.wait(0.6)
        self.play(FadeOut(VGroup(term, wm, shield, tagline, live, ring), run_time=0.6))

    # ------------------------------------------------------------------
    def _shield_shape(self) -> VMobject:
        """A stylised shield built from a bezier path."""
        pts = [
            (0, 2.2, 0), (1.6, 1.7, 0), (1.6, 0.2, 0),
            (1.4, -1.2, 0), (0, -2.2, 0),
            (-1.4, -1.2, 0), (-1.6, 0.2, 0), (-1.6, 1.7, 0),
            (0, 2.2, 0),
        ]
        path = VMobject()
        path.set_points_smoothly([np.array(p) for p in pts])
        path.set_stroke(ACCENT, 4)
        path.set_fill(ACCENT, opacity=0.08)
        return path


# ===========================================================================
# SCENE 2 — "33,140 IPs. Correlated. Risk-scored."
# ===========================================================================
class ShieldReveal(Scene):
    """
    Beat 6-11s: animated threat-feed table + counters, terminal styling.
    Uses numbers shown on bulwark-ecru.vercel.app.
    """

    def construct(self):
        term = terminal_frame()
        wm = watermark()
        self.play(FadeIn(term, run_time=0.4), FadeIn(wm, run_time=0.4))

        # ---- counters ----
        header = mono("BULWARK // LIVE TELEMETRY", font_size=22, color=ACCENT)
        header.to_corner(UL).shift(RIGHT * 0.8 + DOWN * 0.6)

        # Left column: Total IPs
        total_label = mono("Total IPs", font_size=18, color=MUTED)
        total_label.next_to(header, DOWN, buff=0.5, aligned_edge=LEFT)

        total_val = DecimalNumber(
            0,
            num_decimal_places=0,
            mob_class=MonoText,
            font_size=48,
            color=FG,
        )
        total_val.next_to(total_label, DOWN, buff=0.08, aligned_edge=LEFT)

        # Right column: Uptime target (positioned relative to frame right edge)
        uptime_label = mono("Uptime target", font_size=18, color=MUTED)
        uptime_label.to_corner(UR).shift(LEFT * 1.8 + DOWN * 1.2)

        uptime_val = DecimalNumber(
            0,
            num_decimal_places=1,
            mob_class=MonoText,
            font_size=48,
            color=ACCENT,
        )
        uptime_val.next_to(uptime_label, DOWN, buff=0.08, aligned_edge=LEFT)

        self.play(FadeIn(header, total_label, uptime_label, run_time=0.4))
        self.play(
            total_val.animate.set_value(33140),
            uptime_val.animate.set_value(99.9),
            run_time=1.6,
            rate_func=smooth,
        )
        percent = mono("%", font_size=48, color=ACCENT)
        percent.next_to(uptime_val, RIGHT, buff=0.05)
        self.play(FadeIn(percent, run_time=0.2))

        # ---- feed table ----
        rows = [
            ("firehol_level1",  "4,599",  WARN,   "aggressive attackers"),
            ("firehol_level2",  "14,235", WARN,   "known abusive"),
            ("firehol_level3",  "13,244", ACCENT, "potential risk"),
            ("dshield_top10",   "13",     DANGER, "top attacking IPs"),
            ("dshield_block",   "20",     WARN,   "recommended block"),
            ("feodo_tracker",   "1",      DANGER, "C2 IPs"),
            ("spamhaus_drop",   "1,726",  ACCENT, "drop list"),
            ("tor_exit_nodes",  "1,257",  ACCENT, "tor exits"),
        ]

        table = VGroup()
        for name, count, color, desc in rows:
            row = VGroup(
                mono(name,  font_size=17, color=FG),
                mono(count, font_size=17, color=color),
                mono(desc,  font_size=15, color=MUTED),
            )
            row.arrange(RIGHT, buff=0.3, aligned_edge=LEFT)
            table.add(row)

        table.arrange(DOWN, aligned_edge=LEFT, buff=0.15)
        table.next_to(total_val, DOWN, buff=0.5, aligned_edge=LEFT).shift(LEFT * 0.1)

        for i, row in enumerate(table):
            self.play(
                FadeIn(row, shift=RIGHT * 0.1),
                run_time=0.08,
            )
            if i == 3:
                self.wait(0.1)

        # ---- closing strip ----
        strip = mono(
            "Updated every 6h · GitHub Actions · no external API keys",
            font_size=14, color=MUTED,
        )
        strip.next_to(table, DOWN, buff=0.35)
        self.play(FadeIn(strip, run_time=0.4))

        self.wait(0.9)
        self.play(FadeOut(VGroup(term, wm, header, total_label, total_val,
                                  uptime_label, uptime_val, percent, table, strip),
                         run_time=0.6))


class CanaryTrap(Scene):
    """Beat 11-16s: a credential canary is used and becomes an intel dossier."""

    def construct(self):
        term = terminal_frame()
        wm = watermark()
        self.play(FadeIn(term, run_time=0.4), FadeIn(wm, run_time=0.4))

        heading = mono("BULWARK // DECEPTION", font_size=22, color=ACCENT)
        heading.to_corner(UL).shift(RIGHT * 0.8 + DOWN * 0.6)
        self.play(FadeIn(heading, run_time=0.3))

        bait_box = RoundedRectangle(
            width=4.2,
            height=1.2,
            corner_radius=0.12,
            stroke_color=ACCENT,
            stroke_width=2,
            fill_color=BG,
            fill_opacity=0.85,
        )
        bait_value = mono("finance\\jenny_backup", font_size=22, color=FG)
        bait_value.move_to(bait_box.get_center())
        bait_hint = mono("fake credential · armed", font_size=14, color=MUTED)
        bait_hint.next_to(bait_box, DOWN, buff=0.2)
        bait = VGroup(bait_box, bait_value, bait_hint).shift(LEFT * 2.5 + DOWN * 0.1)

        attacker_box = RoundedRectangle(
            width=3.2,
            height=1.5,
            corner_radius=0.12,
            stroke_color=DANGER,
            stroke_width=2,
            fill_color=BG,
            fill_opacity=0.85,
        )
        attacker_title = mono("ATTACKER", font_size=20, color=DANGER)
        attacker_title.move_to(attacker_box.get_center() + UP * 0.3)
        attacker_hint = mono("credential used", font_size=14, color=MUTED)
        attacker_hint.move_to(attacker_box.get_center() + DOWN * 0.3)
        attacker = VGroup(attacker_box, attacker_title, attacker_hint).shift(
            RIGHT * 2.5 + DOWN * 0.1
        )

        self.play(
            FadeIn(bait, shift=UP * 0.1, run_time=0.5),
            FadeIn(attacker, shift=LEFT * 0.1, run_time=0.5),
        )

        bite = Arrow(
            attacker.get_left(),
            bait.get_right(),
            buff=0.2,
            color=DANGER,
            stroke_width=3,
        )
        self.play(GrowArrow(bite, run_time=0.35))
        self.play(
            Flash(bait, color=DANGER, line_length=0.3, num_lines=8, run_time=0.35),
            bait_box.animate.set_stroke(DANGER),
            run_time=0.35,
        )

        dossier_box = RoundedRectangle(
            width=5.8,
            height=3.5,
            corner_radius=0.14,
            stroke_color=ACCENT,
            stroke_width=2,
            fill_color=BG,
            fill_opacity=0.92,
        )
        dossier_head = mono("INTEL DOSSIER", font_size=20, color=ACCENT)
        dossier_head.move_to(dossier_box.get_center() + UP * 1.3)
        dossier_lines = VGroup(
            mono("source IP · recorded", font_size=16, color=FG),
            mono("host + time · logged", font_size=16, color=FG),
            mono("weighted alert · raised", font_size=16, color=WARN),
            mono("OSINT enrichment · ready", font_size=16, color=ACCENT),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.22)
        dossier_lines.move_to(dossier_box.get_center() + DOWN * 0.35)
        dossier = VGroup(dossier_box, dossier_head, dossier_lines)

        # Start just off-screen right, slide in
        dossier.move_to(RIGHT * (SAFE_X + 3.2))

        self.play(
            dossier.animate.move_to(RIGHT * 2.2),
            FadeOut(attacker, bite),
            run_time=0.7,
        )
        self.wait(0.5)
        self.play(FadeOut(VGroup(term, wm, heading, bait, dossier), run_time=0.5))


class Capabilities(Scene):
    """Beat 16-21s: three capability cards — canaries, EDR, fight-back."""

    def construct(self):
        term = terminal_frame()
        wm = watermark()
        self.play(FadeIn(term, run_time=0.35), FadeIn(wm, run_time=0.35))

        heading = head("Deception. Telemetry. Response.", font_size=36, color=FG)
        heading.to_corner(UL).shift(RIGHT * 0.8 + DOWN * 0.6)
        self.play(FadeIn(heading, shift=UP * 0.1, run_time=0.4))

        data = [
            ("01", "Deceptive canaries", ["bait that bites", "attacker → intel"], ACCENT),
            ("02", "Deep EDR", ["ETW evasion watch", "kernel-level"], FG),
            ("03", "Fight-back controls", ["isolate · block", "kill · sweep"], DANGER),
        ]
        cards = VGroup()
        for number, label, detail, color in data:
            box = RoundedRectangle(
                width=3.4,
                height=3.5,
                corner_radius=0.16,
                stroke_color=color,
                stroke_width=2,
                fill_color=BG,
                fill_opacity=0.9,
            )
            badge = mono(number, font_size=20, color=color)
            badge.move_to(box.get_center() + UP * 1.2)
            title = head(label, font_size=22, color=FG)
            title.move_to(box.get_center() + UP * 0.4)
            lines = VGroup(*[
                mono(line, font_size=15, color=MUTED) for line in detail
            ]).arrange(DOWN, buff=0.15)
            lines.move_to(box.get_center() + DOWN * 0.6)
            cards.add(VGroup(box, badge, title, lines))

        cards.arrange(RIGHT, buff=0.35).move_to(DOWN * 0.2)
        self.play(
            LaggedStart(
                *[FadeIn(card, shift=UP * 0.4) for card in cards],
                lag_ratio=0.2,
                run_time=1.4,
            )
        )

        for card, color in zip(cards, [ACCENT, FG, DANGER]):
            underline = Line(
                card.get_left() + DOWN * 1.45,
                card.get_right() + DOWN * 1.45,
                color=color,
                stroke_width=3,
            )
            self.play(Create(underline, run_time=0.25))
            card.add(underline)

        self.wait(0.6)
        self.play(FadeOut(VGroup(term, wm, heading, cards), run_time=0.5))


class KenyaMap(Scene):
    """Beat 21-25s: Kenya county outline with public OSINT pulses."""

    def construct(self):
        term = terminal_frame()
        wm = watermark()
        self.play(FadeIn(term, run_time=0.35), FadeIn(wm, run_time=0.35))

        heading = mono("BULWARK // KENYA OSINT", font_size=22, color=ACCENT)
        heading.to_corner(UL).shift(RIGHT * 0.8 + DOWN * 0.6)
        self.play(FadeIn(heading, run_time=0.3))

        outlines, centers = kenya_map()
        outlines.scale(0.75).move_to(LEFT * 2.5)

        headline = head("Built in Kenya.", font_size=36, color=ACCENT)
        headline.move_to(RIGHT * 2.8 + UP * 1.0)
        note = mono("public OSINT · source-linked", font_size=16, color=MUTED)
        note.next_to(headline, DOWN, buff=0.3)
        fact = mono("100% built & kept in Kenya", font_size=16, color=FG)
        fact.next_to(note, DOWN, buff=0.45)
        footer = mono("public reports · not endpoint telemetry", font_size=14, color=MUTED)
        footer.next_to(fact, DOWN, buff=0.6)

        self.play(
            Create(outlines, run_time=1.1),
            FadeIn(headline, shift=UP * 0.1, run_time=0.4),
            FadeIn(note, run_time=0.35),
            FadeIn(fact, run_time=0.35),
        )

        stride = max(1, len(centers) // 9)
        dots = VGroup(*[
            Dot(radius=0.055, color=ACCENT).move_to(center * 0.75 + LEFT * 2.5)
            for center in centers[::stride][:9]
        ])
        self.play(
            LaggedStart(
                *[FadeIn(dot, scale=0.3) for dot in dots],
                lag_ratio=0.08,
                run_time=0.9,
            )
        )
        self.play(*[
            Flash(dot, color=ACCENT, line_length=0.14, num_lines=6, run_time=0.3)
            for dot in dots
        ])
        self.play(FadeIn(footer, run_time=0.3))
        self.wait(0.4)
        self.play(FadeOut(VGroup(term, wm, heading, outlines, headline, note,
                                 fact, footer, dots), run_time=0.5))


class Outro(Scene):
    """Beat 25-30s: logo lockup, tagline, URL and free-check CTA."""

    def construct(self):
        term = terminal_frame()
        wm = watermark()
        self.play(FadeIn(term, run_time=0.35), FadeIn(wm, run_time=0.35))

        shield = shield_shape().scale(0.6).move_to(UP * 1.4)
        letter = head("B", font_size=48, color=BG).move_to(shield.get_center())
        word = head("BULWARK", font_size=50, color=FG)
        word.next_to(shield, DOWN, buff=0.2)

        self.play(
            Create(shield, run_time=0.6),
            FadeIn(letter, run_time=0.3),
            FadeIn(word, shift=UP * 0.1, run_time=0.4),
        )

        tagline = mono(
            "Attacker expects a lock. Meet a bulwark.",
            font_size=18,
            color=ACCENT,
        ).next_to(word, DOWN, buff=0.35)
        self.play(FadeIn(tagline, run_time=0.35))

        cta_box = RoundedRectangle(
            width=5.0,
            height=0.7,
            corner_radius=0.12,
            stroke_color=ACCENT,
            stroke_width=2,
            fill_color=ACCENT,
            fill_opacity=0.15,
        )
        cta_text = mono("TRY BULWARK CHECK · FREE", font_size=18, color=ACCENT)
        cta_text.move_to(cta_box.get_center())
        cta = VGroup(cta_box, cta_text).next_to(tagline, DOWN, buff=0.3)
        self.play(FadeIn(cta, shift=UP * 0.1, run_time=0.4))

        url = mono("bulwark-ecru.vercel.app", font_size=16, color=FG)
        url.next_to(cta, DOWN, buff=0.25)
        closing = head(
            "Your servers. Your sites. Your bulwark.",
            font_size=20,
            color=MUTED,
        ).next_to(url, DOWN, buff=0.2)
        self.play(FadeIn(url, run_time=0.3), FadeIn(closing, run_time=0.35))
        self.play(
            Flash(shield, color=ACCENT, line_length=0.25, num_lines=8, run_time=0.35)
        )
        self.wait(0.6)
        self.play(FadeOut(VGroup(term, wm, shield, letter, word, tagline, cta, url, closing), run_time=0.6))