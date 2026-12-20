# 安装与部署

使用 Windows 11 或 Ubuntu 24.04 的独立虚拟环境，验收 Python 3.11/3.13。声明范围包含 3.12，但未列入本轮矩阵。核心安装 python -m pip install .；工作台安装 python -m pip install ".[web,pdf]"。依赖由 pip 下载，离线部署需另备兼容 wheelhouse；不需全局系统安装。

本地安装包可以执行：

```bash
python -m pip install "dist/verisight-0.1.0-py3-none-any.whl[web,pdf]"
python -m pip check
```

另建环境安装 dist/verisight-0.1.0.tar.gz[web,pdf]。源码包包含原创材料、文档及测试。requirements 中约束固定测试依赖版本，不包含跨平台 wheel 哈希。

OCR 安装 python -m pip install ".[web,ocr]"，或放在独立环境并设置 VERISIGHT_OCR_PYTHON。该环境也必须能导入 VeriSight。实测 PaddleOCR 3.8.0、PaddlePaddle 3.3.1，PaddleX 要求 PyYAML 6.0.2，因此使用单独 OCR 约束。

模型由用户自行审阅并获取：[检测](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det)、[识别](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_rec)。两份模型卡在审查时声明 Apache-2.0；仓库不包含权重或自动下载命令。[实测摘要](../ocr-models.json)仅包含文件名和哈希。

将 VERISIGHT_OCR_DET_DIR、VERISIGHT_OCR_REC_DIR 指向已有目录；PowerShell 使用 $env:NAME='本地值'，bash 使用 export NAME='本地值'。可选 VERISIGHT_OCR_CACHE_DIR 指向私有缓存。构建规则后运行 README 的 audit run，将任务改为 task-ocr.json。

Windows CPU OCR 已实测，Ubuntu OCR 未运行；核心、PDF 与工作台不依赖 OCR。模型缺失或错误会返回执行错误。子进程禁用 Python 网络，不声称对恶意原生依赖提供内核级沙箱。

运行目录包含数据库、材料、正文与反馈。停止服务后备份。任务删除/保留期接口清理无引用源文件；显式 OCR 缓存独立管理。不应把无认证服务暴露到公网。
