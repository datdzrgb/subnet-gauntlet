"""Standalone HTML and machine-readable scenario results."""

import json
from html import escape
from pathlib import Path

COLORS = ("#56e8bf", "#ff9c7a", "#a6b7ff", "#f4d478", "#cd9fff", "#78dbff")


def scenario_html(report: dict) -> str:
    name = escape(report["name"])
    epochs = report["epochs"]
    groups = report["groups"]
    checks = report["checks"]
    failed = sum(not check["passed"] for check in checks)
    status = ("NO CHECKS", "neutral") if not checks else (
        ("FAIL", "fail") if failed else ("PASS", "pass")
    )
    total = len(epochs)
    chart = []
    for tick in range(5):
        y = 202 - tick * 44
        chart.append(f'<path d="M 55 {y} H 742" stroke="#293754"/>'
                     f'<text x="47" y="{y+4}" text-anchor="end">{tick*25}%</text>')
    chart.append(f'<text x="55" y="228">Epoch 1</text>'
                 f'<text x="742" y="228" text-anchor="end">Epoch {total}</text>')
    rows = []
    for i, group in enumerate(groups):
        group_name = group["name"]
        color = COLORS[i % len(COLORS)]
        points = [(55 + 687 * j / max(total - 1, 1), 202 - epoch["shares"][group_name] * 176)
                  for j, epoch in enumerate(epochs)]
        if total == 1:
            x, y = points[0]
            chart.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{color}"/>')
        else:
            coordinates = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
            chart.append(f'<polyline points="{coordinates}" stroke="{color}" '
                         'stroke-width="2.5" fill="none"/>')
        rows.append(
            f'<tr><th scope="row"><span class="dot" style="background:{color}"></span>'
            f'{escape(group_name)}</th><td>{escape(group["role"])} · '
            f'{escape(group["strategy"])} × {group["count"]}</td>'
            f'<td>{report["mean_shares"][group_name]:.1%}</td></tr>'
        )
    check_rows = []
    for check in checks:
        verdict, css = ("PASS", "pass") if check["passed"] else ("FAIL", "fail")
        ratio = "No baseline emission" if check["ratio"] is None else f'{check["ratio"]:.1%}'
        check_rows.append(
            f'<tr><th scope="row">{escape(check["name"])}</th>'
            f'<td>{escape(check["subject"])} ÷ {escape(check["baseline"])}</td>'
            f'<td><strong>{ratio}</strong> / max {check["max_ratio"]:.1%}</td>'
            f'<td class="{css}">{verdict}</td></tr>'
        )
    check_content = ('<div class="table"><table><thead><tr><th>Check</th><th>Comparison</th>'
                     '<th>Observed / limit</th><th>Result</th></tr></thead><tbody>'
                     + "".join(check_rows) + '</tbody></table></div>') if checks else (
                         '<p>No incentive gates were configured.</p>')
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{name} | Subnet Gauntlet</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#0b1222;color:#ecf2ff;font:16px system-ui}}
main{{max-width:960px;margin:auto;padding:36px 24px}} header{{margin-bottom:24px}}
.eyebrow{{color:#56e8bf;font-size:.8rem;font-weight:700;letter-spacing:.16em}}
h1{{font-size:clamp(1.7rem,4vw,2.9rem);margin:12px 0 8px;line-height:1.07}} h2{{margin-top:0}}
p,td{{color:#b2c1de}} strong{{color:#ecf2ff}}
section{{padding:22px;margin-bottom:18px;background:#121e35;border:1px solid #293754;
border-radius:15px}} .badge{{font-weight:700;margin-right:8px}}
.pass{{color:#56e8bf}} .fail{{color:#ff9c7a}} .neutral{{color:#a6b7ff}}
.table{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;text-align:left}}
th,td{{border-bottom:1px solid #293754;padding:8px 10px}}
thead{{font-size:.75rem;color:#b2c1de;text-transform:uppercase;letter-spacing:.06em}}
.dot{{display:inline-block;width:10px;height:10px;margin-right:8px;border-radius:50%}}
svg{{display:block;width:100%;margin-bottom:8px}} svg text{{fill:#b2c1de;font:12px system-ui}}
footer{{color:#a6b7cf;font-size:.85rem}}
</style>
<main>
<header><div class="eyebrow">SUBNET GAUNTLET · LOCAL INCENTIVE LAB</div>
<h1>{name}</h1><p><span class="badge {status[1]}">{status[0]}</span> · {total} epochs ·
seed {escape(str(report["seed"]))} · {len(groups)} strategy groups</p></header>
<section><h2>Incentive gates</h2>{check_content}</section>
<section><h2>Emission share by strategy</h2>
<svg viewBox="0 0 765 239" role="img" aria-label="Group shares of combined emission by epoch">
{"".join(chart)}</svg>
<div class="table"><table><thead><tr><th>Group</th><th>Strategy</th><th>Mean share</th></tr>
</thead><tbody>{"".join(rows)}</tbody></table></div></section>
<footer>Floating-point simulation, not a chain payout prediction. Shares are group totals.</footer>
</main></html>
"""


def write_scenario(report: dict, output: Path) -> tuple[Path, Path]:
    output.mkdir(parents=True, exist_ok=True)
    html_file, json_file = output / "report.html", output / "report.json"
    html_file.write_text(scenario_html(report), encoding="utf-8")
    json_file.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return html_file, json_file
