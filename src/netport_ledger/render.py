"""Portable HTML-escaped report generation, with no remote assets or scripts."""
from __future__ import annotations

import csv
import io
from html import escape
from typing import Any


def inventory_csv(report: dict[str, Any]) -> str:
    """Export inventory with formula-like cells escaped for spreadsheet import.

    JSON remains the lossless structured format. CSV cells beginning with a
    formula prefix (after leading whitespace) are prefixed with an apostrophe.
    """
    fields = ("port", "name", "status", "vlan", "duplex", "speed", "media_type")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(fields)
    for row in report["inventory"]:
        values = []
        for field in fields:
            value = str(row[field])
            if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
                value = "'" + value
            values.append(value)
        writer.writerow(values)
    return output.getvalue()


def html_report(report: dict[str, Any]) -> str:
    summary = report["summary"]
    def e(item: Any) -> str:
        return escape(str(item), quote=True)

    changes = "\n".join(
        f'<tr><td><code>{e(c["port"])}</code></td><td>{e(c["field"])}</td>'
        f'<td>{e(c["before"])}</td><td>{e(c["after"])}</td>'
        f'<td><span class="sev {e(c["severity"])}">{e(c["severity"])}</span></td></tr>'
        for c in report["changes"]
    ) or '<tr><td colspan="5" class="empty">No changes detected.</td></tr>'
    inventory = "\n".join(
        "<tr>" + "".join(f"<td>{e(p[field])}</td>" for field in
        ("port", "name", "status", "vlan", "duplex", "speed", "media_type")) + "</tr>"
        for p in report["inventory_after"]
    )
    redaction = (
        '<p class="notice">Interface descriptions are hidden. Port identifiers, '
        'VLANs, source filenames and hashes remain visible.</p>'
        if report.get("redacted_descriptions") else ""
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NetPort Ledger — Network Change Audit</title>
<style>
:root{{--bg:#f0f2fa;--ink:#14213e;--muted:#58627c;--border:#c9d0e5;--purple:#6a45c4;--blue:#2563eb}}
*{{box-sizing:border-box}}body{{background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,Segoe UI,sans-serif;margin:0}}
main{{max-width:1100px;margin:auto;padding:42px 22px}}h1{{font-size:33px;letter-spacing:-1px;margin:0 0 4px}}
p{{color:var(--muted)}}.brand{{font-size:12px;color:var(--purple);font-weight:800;letter-spacing:2px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:28px 0}}
.stat,.panel{{border:1px solid var(--border);border-radius:14px;background:#fff;padding:19px}}
.stat strong{{display:block;font-size:30px}}.stat small{{color:var(--muted)}}h2{{font-size:19px;margin:0 0 15px}}
.tablewrap{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{padding:10px 12px;text-align:left;border-bottom:1px solid #e0e5f1;vertical-align:top}}
th{{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#58627c}}.panel{{margin:19px 0}}.sev{{font-weight:700;text-transform:uppercase;font-size:11px}}
.high{{color:#c42b39}}.medium{{color:#a76500}}.low{{color:#475cc4}}.empty{{text-align:center;color:var(--muted)}}
code{{white-space:nowrap}}.meta{{font-size:12px;overflow-wrap:anywhere}}footer{{font-size:12px;margin-top:28px;color:var(--muted)}}
</style></head><body><main>
<div class="brand">NETPORT LEDGER / OPEN SOURCE</div><h1>Switchport change audit</h1>
<p>Offline assessment • {e(report['generated_at'])}</p>{redaction}
<div class="stats"><div class="stat"><strong>{e(summary['ports_after'])}</strong><small>Ports (after)</small></div>
<div class="stat"><strong>{e(summary['changed_ports'])}</strong><small>Changed ports</small></div>
<div class="stat"><strong>{e(summary['high'])}</strong><small>High-severity changes</small></div>
<div class="stat"><strong>{e(summary['changes'])}</strong><small>Total field changes</small></div></div>
<section class="panel"><h2>Detected changes</h2><div class="tablewrap"><table>
<thead><tr><th>Port</th><th>Field</th><th>Before</th><th>After</th><th>Severity</th></tr></thead><tbody>{changes}</tbody></table></div></section>
<section class="panel"><h2>Current port inventory</h2><div class="tablewrap"><table>
<thead><tr><th>Port</th><th>Description</th><th>Status</th><th>VLAN</th><th>Duplex</th><th>Speed</th><th>Type</th></tr></thead>
<tbody>{inventory}</tbody></table></div></section>
<section class="panel meta"><h2>Evidence integrity</h2>
<div>Previous snapshot: {e(report['source']['before']['file'])} — SHA-256: {e(report['source']['before']['sha256'])}</div>
<div>Current snapshot: {e(report['source']['after']['file'])} — SHA-256: {e(report['source']['after']['sha256'])}</div>
</section><footer>Report is based only on supplied text snapshots; it does not validate device identity or configurations. Treat reports as potentially sensitive.</footer>
</main></body></html>"""
