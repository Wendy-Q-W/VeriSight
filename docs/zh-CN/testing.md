# 测试

安装开发依赖后运行：

```bash
python -m pytest tests -m "not ocr" -q
python -m ruff check src tests scripts --no-cache
python -m mypy src
```

配置部署文档中的三个 OCR 环境变量，再运行 python -m pytest tests -q 才包含实际识别。模型未配置则明确跳过，不能算识别成功。POSIX 符号链接与 Windows NTFS junction 测试各自依赖平台。

scripts/platform_acceptance.py --out .local/acceptance 会完成核心/API/安全测试、lint、类型、wheel/sdist 构建，在各自全新环境安装并执行 CLI/真实 HTTP 烟雾测试。四个单元为 Windows 11/Ubuntu 24.04 × Python 3.11/3.13，Ubuntu 使用真实本地 QEMU 客户系统。详见 [matrix.json](../acceptance/matrix.json) 和 [验收报告](../../DELIVERY_REPORT.md)。托管 CI 未运行。

scripts/browser_e2e.py --out .local/browser --ocr 会启动全新本地服务，真实导入、上传、识别、等待选定页渲染、导出、反馈、质量和版本门禁/回滚。--executable 可指定已安装的兼容浏览器；不加 --ocr 明确使用人工标注。

scripts/benchmark.py --out .local/performance --ocr 实测 100 次结构化审核、冷/缓存 OCR 次数与时延，并以 50 ms 间隔采样进程树 RSS。共享内存可能重复统计，不是严格隔离的性能上限或吞吐承诺。

安全测试覆盖路径穿越、符号链接、junction、损坏/超限文件、YAML/JSON、正则资源限制、恶意归档、插件失败和 HTTP 保护。原始日志可能含路径，应留在私有目录；公开摘要不泄漏这些信息。
