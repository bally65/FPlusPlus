"""Build the 1.4 header from the first interior SGEMM sample in the Apple M5 wide trace."""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACE = HERE.parent / "benchmarks/results/ai/heterogeneous/wide/trace"


def rows(name):
    with (TRACE / name).open() as stream:
        yield from csv.DictReader(stream)


def make():
    sample = next(
        x
        for x in rows("cpu_samples.csv")
        if x["mode"] == "concurrent" and x["interior"] == x["sgemm"] == "1"
    )
    row = next(
        x
        for x in rows("intervals.csv")
        if all(x[k] == sample[k] for k in ("run", "mode", "frame"))
    )
    spans = [(int(row["cpu_start"]), int(row["cpu_end"]))]
    for device in ("gpu", "ane"):
        a, b = map(int, row[device + "_intervals"].split("-"))
        spans.append((a, b))
    origin = spans[0][0]
    at = int(sample["relative_ns"])
    if not all(a + 5000 <= at <= b - 5000 for a, b in spans):
        raise ValueError("Missing three-way overlap")

    def x(t):
        return 660 + ((t - origin) / 1e6) * 135

    svg = [
        f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="300" viewBox="0 0 1200 300" role="img" aria-labelledby="heading detail">
<title id="heading">F++ 1.4 preview · Numerical computing in Fortran</title>
<desc id="detail">Apple M5 trace, run {row["run"]}, batch {row["frame"]}. A CPU sample falls within GPU and ANE hardware execution. This is one batch.</desc>
<defs>
<linearGradient id="night" x1="0" x2="1" y1="0" y2=".25">
<stop stop-color="#081324"/><stop offset=".64" stop-color="#0e223b"/><stop offset="1" stop-color="#102842"/>
</linearGradient>
</defs>
<rect width="1200" height="300" rx="20" fill="url(#night)"/>
<g font-family="-apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif" fill="#f5fbff">
<path d="M53 141V46H127V66H77V86H119V106H77V141Z"/>
<path d="M140 96H205M172.5 63.5V128.5M222 96H287M254.5 63.5V128.5" stroke="#5aebc7" stroke-width="18"/>
<text x="318" y="92" font-size="30" font-weight="700">1.4</text>
<text x="318" y="118" font-size="15" fill="#7deacf" letter-spacing="2.3" font-weight="600">PREVIEW</text>
<text x="52" y="207" font-size="35" font-weight="650">Numerical computing</text>
<text x="52" y="251" font-size="33" fill="#b1ccdf">built with Fortran</text>
<path d="M489 43V257" stroke="#2e4762"/>
<text x="535" y="54" font-size="21" font-weight="600">Apple M5</text>
<text x="1148" y="54" text-anchor="end" font-size="18" fill="#a8c8e2">Run {row["run"]}  /  Batch {row["frame"]}  ·  ms</text>"""
    ]
    for t in range(4):
        pos = x(origin + t * 1000000)
        svg.append(
            f'<path d="M{pos:.1f} 79V225" stroke="#46617b" stroke-dasharray="3 5"/><text x="{pos:.1f}" y="253" fill="#a8c8e2" text-anchor="middle" font-size="17">{t}</text>'
        )
    for (start, end), color, name, y in zip(
        spans,
        ("#57e5c1", "#6fbaff", "#c1abff"),
        ("CPU task", "GPU", "ANE"),
        (99, 152, 205),
        strict=True,
    ):
        svg.append(
            f'<text x="536" y="{y + 7}" font-size="21" fill="{color}" font-weight="600">{name}</text><rect x="{x(start):.2f}" y="{y - 12}" width="{x(end) - x(start):.2f}" height="24" rx="6" fill="{color}"/>'
        )
    pos = x(at)
    svg.append(f'''<path d="M{pos:.2f} 78V226" stroke="#fff" stroke-dasharray="5 4" stroke-width="2.3"/>
<circle cx="{pos:.2f}" cy="99" r="7.5" stroke="#0c1d35" stroke-width="3" fill="#fff"/>
<text x="{pos + 56:.2f}" y="105" fill="#fff" font-size="17">SGEMM sample</text>
</g>
</svg>''')
    (HERE / "preview14.svg").write_text("\n".join(svg) + "\n")


if __name__ == "__main__":
    make()
