"""3일차 실습 D — design.md 토큰의 글자/바탕 대비(WCAG 2.x) 계산.

실행: uv run python scripts/design_contrast.py
"""

COLORS = {
    "bg": "#F6F6F3",
    "surface": "#FFFFFF",
    "border": "#E3E3DE",
    "text": "#17181A",
    "muted": "#5C5E63",
    "accent": "#1F4E79",
    "grade_s": "#1B7340",
    "grade_a": "#6F6200",
    "grade_b": "#A94A0B",
    "grade_c": "#B3261E",
}


def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_: str) -> float:
    h = hex_.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(fg: str, bg: str) -> float:
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


PAIRS = [
    ("본문 글자", "text", "bg"),
    ("본문 글자", "text", "surface"),
    ("보조 글자", "muted", "bg"),
    ("보조 글자", "muted", "surface"),
    ("강조 글자", "accent", "surface"),
    ("강조 면 위 흰 글자", "surface", "accent"),
] + [
    (f"등급 {g.upper()} 라벨(흰 글자 / 등급 면)", "surface", f"grade_{g}")
    for g in "sabc"
] + [
    (f"등급 {g.upper()} 글자 / 카드 면", f"grade_{g}", "surface")
    for g in "sabc"
] + [
    (f"등급 {g.upper()} 글자 / 배경", f"grade_{g}", "bg")
    for g in "sabc"
]

if __name__ == "__main__":
    print("| 짝 | 글자 | 바탕 | 대비 | 4.5 이상 |")
    print("|---|---|---|---:|:---:|")
    for name, fg, bg in PAIRS:
        r = contrast(COLORS[fg], COLORS[bg])
        print(f"| {name} | `{fg}` {COLORS[fg]} | `{bg}` {COLORS[bg]} | {r:.2f} : 1 | {'예' if r >= 4.5 else '아니오'} |")
