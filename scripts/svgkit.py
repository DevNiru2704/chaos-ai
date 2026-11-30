"""Minimal declarative SVG builder for the Project Ananke proposal diagrams.

Used instead of mermaid-cli because the container has no Chrome/Chromium and
the Puppeteer download host is outside the allowed network. The equivalent
Mermaid sources are shipped in mermaid/ for readers who want to regenerate
the figures with mmdc.
"""
from xml.sax.saxutils import escape

INK = "#14202e"
MUTED = "#5b6b7d"
LINE = "#94a5b6"
ACCENT = "#1f5f8b"
ACCENT_BG = "#eaf1f6"
FAULT = "#b4531f"
FAULT_BG = "#fbeee6"
GOOD = "#2b7a5e"
GOOD_BG = "#e8f2ee"
NEUTRAL_BG = "#f4f6f9"
PANEL = "#ffffff"

FONT = "DejaVu Sans, Helvetica, Arial, sans-serif"
MONO = "DejaVu Sans Mono, monospace"


class Svg:
    def __init__(self, w, h, bg=None):
        self.w, self.h = w, h
        self.parts = []
        self.bg = bg

    # ---- primitives ---------------------------------------------------
    def raw(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill=PANEL, stroke=LINE, rx=6, sw=1.2, dash=None,
             opacity=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        o = f' opacity="{opacity}"' if opacity is not None else ""
        self.raw(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{o}/>')

    def text(self, x, y, s, size=13, fill=INK, weight="normal", anchor="middle",
             family=FONT, ls=None, style=None):
        a = f' letter-spacing="{ls}"' if ls else ""
        st = f' font-style="{style}"' if style else ""
        self.raw(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
                 f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"'
                 f'{a}{st}>{escape(s)}</text>')

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.4, dash=None, marker=True,
             mid=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        m = f' marker-end="url(#{mid or "arrow"})"' if marker else ""
        self.raw(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
                 f'stroke-width="{sw}" stroke-linecap="round"{d}{m}/>')

    def path(self, d, stroke=LINE, sw=1.4, fill="none", dash=None, marker=True,
             mid=None):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        m = f' marker-end="url(#{mid or "arrow"})"' if marker else ""
        self.raw(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                 f'stroke-linecap="round" stroke-linejoin="round"{da}{m}/>')

    def circle(self, cx, cy, r, fill=ACCENT, stroke="none", sw=1.0):
        self.raw(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}"/>')

    # ---- composites ---------------------------------------------------
    def node(self, x, y, w, h, title, sub=None, fill=PANEL, stroke=LINE,
             tcol=INK, scol=MUTED, size=13, rx=7, sw=1.2, dash=None, badge=None):
        """Rounded box with a title and optional one- or two-line subtitle."""
        self.rect(x, y, w, h, fill, stroke, rx=rx, sw=sw, dash=dash)
        cx = x + w / 2
        lines = [] if sub is None else (sub if isinstance(sub, list) else [sub])
        if not lines:
            self.text(cx, y + h / 2 + size * 0.36, title, size=size, fill=tcol,
                      weight="600")
        else:
            total = size + 2 + len(lines) * (size - 3)
            top = y + (h - total) / 2 + size * 0.82
            self.text(cx, top, title, size=size, fill=tcol, weight="600")
            for i, ln in enumerate(lines):
                self.text(cx, top + 13 + i * (size - 2), ln, size=size - 3,
                          fill=scol)
        if badge:
            self.rect(x + w - 20, y - 8, 18, 16, fill=badge[1], stroke="none", rx=4)
            self.text(x + w - 11, y + 3.5, badge[0], size=9, fill="#ffffff",
                      weight="700")

    def cluster(self, x, y, w, h, label, stroke=LINE, fill="none", lcol=MUTED,
                dash="5 4"):
        self.rect(x, y, w, h, fill=fill, stroke=stroke, rx=10, sw=1.1, dash=dash)
        tw = len(label) * 6.0 + 14
        self.rect(x + 12, y - 9, tw, 18, fill="#ffffff", stroke="none", rx=4)
        self.text(x + 12 + tw / 2, y + 4, label, size=10.5, fill=lcol,
                  weight="700", ls="0.6")

    def edge_label(self, x, y, s, size=10, fill=MUTED, pad=4, bg="#ffffff"):
        w = len(s) * (size * 0.55) + pad * 2
        self.rect(x - w / 2, y - size * 0.78, w, size + 4, fill=bg, stroke="none", rx=3)
        self.text(x, y + size * 0.32, s, size=size, fill=fill)

    def legend(self, x, y, items, size=10, gap=15):
        for i, (col, lab) in enumerate(items):
            yy = y + i * gap
            self.rect(x, yy - 7, 11, 11, fill=col, stroke=LINE, rx=2.5, sw=0.9)
            self.text(x + 17, yy + 2, lab, size=size, fill=MUTED, anchor="start")

    def render(self):
        defs = f'''<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"
        markerHeight="7" orient="auto-start-reverse">
  <path d="M 0 1 L 9 5 L 0 9 z" fill="{LINE}"/></marker>
<marker id="arrowA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"
        markerHeight="7" orient="auto-start-reverse">
  <path d="M 0 1 L 9 5 L 0 9 z" fill="{ACCENT}"/></marker>
<marker id="arrowF" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.5"
        markerHeight="7.5" orient="auto-start-reverse">
  <path d="M 0 1 L 9 5 L 0 9 z" fill="{FAULT}"/></marker>
<marker id="arrowG" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"
        markerHeight="7" orient="auto-start-reverse">
  <path d="M 0 1 L 9 5 L 0 9 z" fill="{GOOD}"/></marker>
</defs>'''
        bg = (f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="{self.bg}"/>'
              if self.bg else "")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} '
                f'{self.h}" width="{self.w}" height="{self.h}">{defs}{bg}'
                + "".join(self.parts) + "</svg>")

    def save(self, path):
        with open(path, "w") as fh:
            fh.write(self.render())
        return path
