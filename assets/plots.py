"""Regenerate the two GitHub figures after research/spectra/run.sh."""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "research/spectra/build/results"


def rows(name):
    with (DATA / name).open() as f:
        return list(csv.DictReader(f))


def frame(title, height):
    return [
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {height}" width="1200" height="{height}" role="img">
<title>{title}</title>
<defs>
<linearGradient id="base" x2="1" y2="0.65">
<stop stop-color="#091323"/><stop offset="1" stop-color="#112941"/>
</linearGradient>
<linearGradient id="ink"><stop stop-color="#57e2b6"/><stop offset=".48" stop-color="#67d9ff"/><stop offset="1" stop-color="#b599ff"/></linearGradient>
</defs>
<rect width="1200" height="{height}" rx="18" fill="url(#base)"/>
<g fill="#f4f9ff" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">'''
    ]


def label(x, y, size, text, color="#f4f9ff", attrs=""):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" {attrs}>{text}</text>'
    )


def path(points, color, width, attrs=""):
    data = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polyline points="{data}" stroke="{color}" fill="none" stroke-linejoin="round" stroke-width="{width}" {attrs}/>'


def save(name, parts):
    (HERE / name).write_text("\n".join(parts + ["</g></svg>", ""]))


def banner():
    fig = frame("F++ 1.3 · Fourteen simulated Th I levels as the field varies", 304)
    fig.extend(
        [
            '<path d="M54 139 V43 H130 V63 H78 V83 H122 V102 H78 V139 Z" fill="#f4f9ff"/>',
            '<path d="M143 94 H210 M176.5 60.5 V127.5 M226 94 H293 M259.5 60.5 V127.5" stroke="#54e8c1" stroke-width="19"/>',
            '<rect x="328" y="73" width="86" height="41" rx="20" fill="#15344a" stroke="#42647a"/>',
            label(
                371,
                101,
                22,
                "v1.3",
                "#9cefdc",
                'text-anchor="middle" font-weight="bold"',
            ),
            label(52, 202, 34, "Numerical computing", attrs='font-weight="600"'),
            label(52, 247, 34, "for Apple Silicon", "#acf3e3"),
            label(
                543,
                44,
                18,
                "THORIUM   /   SIMULATED ENERGY LEVELS",
                "#b2cbdf",
                'letter-spacing="2"',
            ),
        ]
    )
    for i in range(5):
        x = 543 + 150 * i
        fig.append(path([(x, 62), (x, 242)], "#345069", 1))
        fig.append(
            label(
                x,
                274,
                17,
                str(i * 450) + (" T" if i == 4 else ""),
                "#b2cbdf",
                'text-anchor="middle"',
            )
        )
    data = rows("trajectory.csv")
    for n in range(114, 128):
        points = [
            (543 + float(r["B"]) / 3, 240 - (float(r["energy"]) - 28800) * 0.195)
            for r in data
            if r["atom"] == "Th" and float(r["tilt"]) == 20 and int(r["rank"]) == n
        ]
        assert len(points) == 121
        fig.append(path(points, "url(#ink)", 2.5))
    save("fplusplus.svg", fig)


def distributions():
    fig = frame(
        "Difference in cumulative spacing-ratio distributions from the Riemann zeros",
        365,
    )
    fig.append(
        label(
            50,
            48,
            26,
            "Spacing ratios  /  cumulative fraction minus the zero sample",
            attrs='font-weight="600"',
        )
    )
    data = rows("cdfs.csv")

    def cdf(atom, case):
        values = {
            float(r["x"]): float(r["r1_cdf"])
            for r in data
            if r["atom"] == atom and r["case"] == case and int(r["size"]) in (0, 48)
        }
        assert len(values) == 101
        return values

    target = cdf("zeta", "22")
    for y in (-0.02, 0, 0.04, 0.08, 0.12):
        h = 264 - y * 1160
        fig.append(path([(112, h), (1134, h)], "#90a9bc" if y == 0 else "#345069", 1.5))
        fig.append(label(94, h + 6, 17, f"{y:+.2f}", "#bdcede", 'text-anchor="end"'))
    for i in range(6):
        x = 112 + 1022 * i / 5
        fig.append(label(x, 326, 18, f"{i / 5:.1f}", "#bdcede", 'text-anchor="middle"'))
    fig.append(
        label(624, 352, 18, "Adjacent-gap ratio r", "#bdcede", 'text-anchor="middle"')
    )
    for i, (atom, angle, color) in enumerate(
        [
            ("Ce", 0, "#ffc66c"),
            ("Th", 0, "#ee8ba3"),
            ("Ce", 20, "#55eabf"),
            ("Th", 20, "#76bfff"),
        ]
    ):
        x = 127 + 250 * i
        fig.append(path([(x, 84), (x + 42, 84)], color, 4))
        fig.append(label(x + 55, 90, 21, f"{atom} I   /   {angle}°", color))
        values = cdf(atom, "best" if angle else "same_plane")
        points = [
            (112 + r * 1022, 264 - (values[r] - target[r]) * 1160)
            for r in sorted(values)
        ]
        assert min(y for _, y in points) > 95 and max(y for _, y in points) < 300
        fig.append(path(points, color, 3))
    save("gap-ratios.svg", fig)


if __name__ == "__main__":
    banner()
    distributions()
