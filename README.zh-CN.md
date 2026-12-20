# VeriSight

**证据驱动、规则明确、结果可追溯。**

**作者与维护者：Wendy-Q-W** · Apache-2.0 · Python 3.11–3.13 · [直接上传说明](GITHUB_UPLOAD_READY.md)

VeriSight 是本地优先的商品与文档审核平台。用显式业务规则定义检查，通过 CLI、API 或 Web 执行，并从结论定位到图片或 PDF 页上的原始证据。

[English](README.md) · [快速开始](docs/getting-started.md) · [本地验收](DELIVERY_REPORT.md)

![原创示例：PDF 页与证据坐标](docs/images/evidence.png)

30 秒预览：导入规则，上传三份原创材料，运行审核，查看证据，再比较候选版本。截图来自真实本地运行；[原创演示脚本](docs/demo-script.md)可以复现完整流程。

## 当前能力

- 声明字段类型的 YAML/JSON DSL：逻辑、必填、精确及标准化文本比较、受限正则、日期、数字单位与容差。
- 不可变产物、源码/IR SHA256、三值判定、独立执行错误、规则版本和 trace。
- 可选离线 PaddleOCR、PNG/JPEG、多页 PDF，保留哈希、页码、坐标、冲突观察及逐页缓存。
- CLI、本机回环 FastAPI/OpenAPI、五个连接真实后端的 Web 页面、JSON/HTML 导出及人工反馈。
- 候选与基线回归、激活门禁、精确回滚，以及独立进程运行的质量与证据插件。

无需托管模型或账户。核心安装不依赖 OCR 和模型权重。规则表达自定义业务要求，示例不构成法律认证。

```mermaid
flowchart LR
  A[显式规则] --> B[校验并冻结 IR]
  C[商品信息与材料] --> D[本地证据提取]
  B --> E[三值执行器]
  D --> E
  E --> F[结论与证据链]
  F --> G[CLI / API / Web]
  F --> H[独立评估]
```

## 安装运行

使用 Python 3.11 或 3.13，在此本地目录创建虚拟环境：

```bash
python -m venv .venv
```

PowerShell 执行 `.venv\Scripts\Activate.ps1`；Ubuntu 执行 `source .venv/bin/activate`，然后：

```bash
python -m pip install ".[web,pdf]"
verisight --help
verisight rules validate examples/product-label-review/rules/rules.yaml
verisight rules build examples/product-label-review/rules/rules.yaml --out .local/artifacts
verisight audit run --task examples/product-label-review/task.json --artifacts .local/artifacts --out .local/result.json
verisight audit explain --result .local/result.json --format html --out .local/report.html
verisight evaluate --result .local/result.json --truth examples/product-label-review/expected/structured-truth.json --out .local/quality.json
verisight serve --data .local/workspace --port 8765
```

打开[本地工作台](http://127.0.0.1:8765)和 [OpenAPI](http://127.0.0.1:8765/docs)，Ctrl+C 停止服务。安装包烟雾测试执行以上业务命令。Web 初始为空，CLI 产物和结果单独保存。

示例使用虚构型号 `VENTA-256`、标签与说明书均为 `12 V`，审核日期 `2027-04-15`。输出包含：

```json
{"execution_status":"completed","label":"pass","rule_set_id":"label-document-review","version":"1.0.0"}
```

`task.json` 是用户结构化断言，`task-evidence.json` 为明确标记的人工标注，只有 `task-ocr.json` 使用真实 OCR。前两者不会冒充图像识别。OCR 必须先按[部署文档](docs/deployment.md)配置用户已有模型。

## 安装模式

| 模式 | 本地命令 |
|---|---|
| 核心规则、CLI、评估 | `python -m pip install .` |
| Web 与图片/PDF | `python -m pip install ".[web,pdf]"` |
| 额外 CPU OCR | `python -m pip install ".[web,ocr]"` |
| 开发 | `python -m pip install -e ".[web,pdf,dev]"` |

本地 wheel/sdist 位于 `dist/`，安装方法见[部署文档](docs/deployment.md)。不提供未经发布的包索引安装命令。

## 实测范围与边界

本地验收覆盖 Windows 11、Ubuntu 24.04、Python 3.11/3.13、wheel/sdist、API/CLI、安全和真实 Edge E2E。Windows CPU OCR 单独实测。Ubuntu OCR 和托管 CI **未运行**。准确版本、数量、哈希与时延见[验收报告](DELIVERY_REPORT.md)及[测试文档](docs/testing.md)，不展示未经触发的绿色 CI 标记。

适用可信本地工作站，API 没有账户认证。OCR 按配置的行前缀提取字段，不支持任意版式、表格、手写或通用语义理解。证据插件只验证结构与可选框重叠，语义支持始终标为未验证。

## 文档与参与

[架构](docs/architecture.md) · [规则语言](docs/rule-language.md) · [证据](docs/evidence-model.md) · [API](docs/api-reference.md) · [CLI](docs/cli-reference.md) · [版本](docs/versioning.md) · [评估](docs/evaluation.md) · [部署](docs/deployment.md) · [测试](docs/testing.md) · [排错](docs/troubleshooting.md) · [设计决策](docs/design-decisions.md) · [案例](docs/portfolio-case-study.md) · [路线图](docs/roadmap.md)

参与开发前阅读 [CONTRIBUTING](CONTRIBUTING.md)。[安全文档](SECURITY.md)说明信任边界，[第三方说明](THIRD_PARTY_NOTICES.md)列出依赖许可，项目采用 [Apache-2.0](LICENSE)。公开前请完成[维护清单](docs/maintainer-checklist.md)。

完整中文技术文档：[架构](docs/zh-CN/architecture.md) · [DSL](docs/zh-CN/rule-language.md) · [API](docs/zh-CN/api-reference.md) · [安装](docs/zh-CN/deployment.md) · [测试](docs/zh-CN/testing.md) · [开发与维护安全](docs/zh-CN/maintenance.md)
