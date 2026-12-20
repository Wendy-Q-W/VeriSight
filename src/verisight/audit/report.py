"""Standalone escaped HTML; server report links resolve to scoped local evidence."""

from html import escape
import json


def html_report(result: dict) -> str:
    def e(value):
        return escape(str(value), quote=True)

    rows = []
    evidence = {x["evidence_id"]: x for x in result.get("evidence", [])}
    for check in result["checks"]:
        refs = []
        for eid in check["evidence_ids"]:
            item = evidence[eid]
            refs.append(
                f"<details><summary>{e(eid)} · page {item['page_index'] + 1}</summary>"
                f"<p>{e(item['raw_text'])}</p><p>bbox: {e(item['bbox_xyxy_normalized'])}</p>"
                f"<a href='/evidence/{e(eid)}?task_id={e(result['task_id'])}'>Open source evidence</a></details>"
            )
        rows.append(
            f"<tr><td>{e(check['check_id'])}<p>{e(check.get('description', ''))}</p></td><td>{e(check['applicability'])}</td>"
            f"<td>{e(check['truth_value'])}</td><td>{e(check['reason_code'])}{''.join(refs)}</td></tr>"
        )
    return (
        "<!doctype html><html lang='en'><meta charset='utf-8'><title>VeriSight audit</title>"
        "<style>body{font:16px system-ui;max-width:1100px;margin:48px auto;padding:20px;color:#142a3b}"
        "table{border-collapse:collapse;width:100%}td,th{padding:14px;border:1px solid #ccd6dd}"
        "pre{white-space:pre-wrap;word-break:break-all}a{color:#006f66}</style><h1>VeriSight audit</h1>"
        f"<p>{e(result['task_id'])} · {e(result['execution_status'])} · <strong>{e(result['label'])}</strong></p>"
        f"<p>Policy {e(result['rule_set_id'])} / {e(result['version'])}</p>"
        f"<p>Artifact SHA256 {e(result['rule_artifact_sha256'])}</p><p>Trace {e(result['trace_id'])}</p>"
        f"<p>Error: {e(result['error_code'])}</p><table><tr><th>Check</th><th>Scope</th><th>Truth</th><th>Evidence</th></tr>"
        + "".join(rows)
        + "</table><h2>Complete record</h2><pre>"
        + e(json.dumps(result, indent=2))
        + "</pre></html>"
    )
