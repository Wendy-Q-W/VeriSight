# API reference / 接口

Start verisight serve --data .local/workspace --port 8765. Open /docs or [bundled OpenAPI](openapi.json). This is unauthenticated loopback software. Mutations require X-VeriSight: local; cross-origin access is not enabled.

| Method / route | Purpose |
|---|---|
| GET /health | Engine/storage status |
| GET, POST /rulesets | List; raw YAML/JSON validate/build |
| GET /rulesets/{rid}/versions | Immutable records |
| GET /rulesets/{rid}/diff?old=1.0.0&new=1.1.0 | IR text diff |
| POST /rulesets/{rid}/versions/{version}/regress | cases [{task,expected}], threshold, optional baseline_version |
| POST /rulesets/{rid}/versions/{version}/activate | Exact-artifact gated activation |
| POST /rulesets/{rid}/rollback | Prior passing version |
| POST /materials?name=label.png | Raw PNG/JPEG/PDF body; path/hash/MIME/name response |
| GET, POST /audits | List; queue AuditTask |
| GET, DELETE /audits/{tid} | State/result; remove terminal task |
| POST /audits/{tid}/cancel, /retry | Generation-safe cancellation/retry |
| GET /audits/{tid}/events | Transition history |
| GET /audits/{tid}/report?format=json | JSON download; html default |
| GET /evidence/{eid}?task_id={tid} | Evidence, source/page URLs |
| GET /audits/{tid}/materials/{mid} | Hash-verified source |
| GET /audits/{tid}/materials/{mid}/pages/{index} | Original image/rendered PDF page |
| GET, POST /audits/{tid}/feedback | classification and optional note |
| POST /audits/{tid}/evaluate | expected label optional |
| POST /retention | days; delete old terminal tasks and unreferenced sources |

Example Python client, with the server running:

```python
import json
from pathlib import Path
import urllib.request
base = 'http://127.0.0.1:8765'
def post(path, body, mime='application/json'):
    req = urllib.request.Request(base+path, data=body, method='POST',
        headers={'X-VeriSight':'local','Content-Type':mime})
    with urllib.request.urlopen(req) as response:
        return json.load(response)
example = Path('examples/product-label-review')
artifact = post('/rulesets', (example/'rules/rules.yaml').read_bytes(), 'text/yaml')
record = post('/audits', (example/'task.json').read_bytes())
```

Poll /audits/{task_id} until completed/error. A tool fault persists result.execution_status=error and label=null. HTTP statuses: 422 malformed contract, 404 absent resource, 409 conflict/unsafe path, 413 size limit, 403 missing mutation header. Upload extension/signature/native decoding must agree. Submission and source retrieval recheck hashes. Request bodies are limited to 26 MB.

中文：POST /rulesets 同时验证并构建。材料上传返回的相对路径需要放入任务，不能提交任意本机路径。HTTP 输入错误与任务执行错误分开处理。
