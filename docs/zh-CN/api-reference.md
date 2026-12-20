# API

运行 verisight serve --data .local/workspace --port 8765，打开 /docs 或 [OpenAPI](../openapi.json)。默认仅回环，无账户认证；写请求必须提供 X-VeriSight: local，不启用跨域。

| 接口 | 用途 |
|---|---|
| GET /health | 引擎与存储状态 |
| GET、POST /rulesets | 列表；原始 YAML/JSON 验证并构建 |
| GET /rulesets/{rid}/versions | 版本产物 |
| GET /rulesets/{rid}/diff?old=1.0.0&new=1.1.0 | IR 差异 |
| POST /rulesets/{rid}/versions/{version}/regress | cases、threshold、可选 baseline_version |
| POST /rulesets/{rid}/versions/{version}/activate | 激活精确产物 |
| POST /rulesets/{rid}/rollback | 回滚 |
| POST /materials?name=label.png | 原始文件正文，返回注册路径、哈希及类型 |
| GET、POST /audits | 列表；提交任务 |
| GET、DELETE /audits/{tid} | 查询；删除终态任务 |
| POST /audits/{tid}/cancel、/retry | 取消与重试 |
| GET /audits/{tid}/events | 状态事件 |
| GET /audits/{tid}/report?format=json | JSON 下载，默认 HTML |
| GET /evidence/{eid}?task_id={tid} | 证据及原文/页 URL |
| GET /audits/{tid}/materials/{mid} | 哈希复核的原始材料 |
| GET /audits/{tid}/materials/{mid}/pages/{index} | 图片或 PDF 指定页 |
| GET、POST /audits/{tid}/feedback | accepted/rejected/needs_clarification 与备注 |
| POST /audits/{tid}/evaluate | 可选 expected 真值 |
| POST /retention | days，清理过期终态任务与无引用材料 |

POST /audits 后轮询直至 completed 或 error。输入错误 422，缺失资源 404，冲突/不安全路径 409，大小超限 413，缺少写入请求头 403。任务执行故障保存为 error/null，不冒充 ambiguous。

上传必须满足扩展名、签名、实际解码及大小限制；任务使用上传返回的相对路径，禁止任意本机路径。提交与原文下载再次验证哈希。请求总量最多 26 MB。可直接复用[英文 API 文档](../api-reference.md)中经过测试的 Python 客户端格式。
