# GitHub upload ready / 可直接上传

**Project:** VeriSight  
**Author and maintainer:** Wendy-Q-W  
**License:** Apache-2.0  
**Suggested repository name:** VeriSight

## 网站上传

1. 用你自己的 GitHub 账号创建空仓库，名称建议为 VeriSight。决定开源时选择 Public，不要再自动添加 README 或许可证。
2. 解压随附 VeriSight-v0.1.0-GitHub.zip，进入 VeriSight 文件夹，将其中内容上传。确保 .github、.gitignore、.gitattributes 也被保留。文件较多时可分批；需要保留完整提交历史时使用下方 Git 方式。
3. 仓库 About 可填写：Local-first, evidence-driven product and document review with typed rules, OCR/PDF provenance, CLI, API and a web workspace.
4. 上传后查看实际 Actions 日志；本地测试通过不代表托管 CI 已运行。安装包是单独文件，只有你另行决定时才手动发布 Release。

## Existing local Git history

The local verisight-portfolio repository contains the full reviewed engineering history plus Wendy-Q-W authorship changes. See [the upload guide](docs/github-upload-guide.md) for manual remote setup and push. The source ZIP is a clean working-tree export and intentionally excludes internal Git data and local installation binaries.

No remote repository, token, publication or upload is required to run this project locally. No remote action has been performed by this preparation. Original runtime acceptance remains recorded in DELIVERY_REPORT.md; the author edition additionally verifies package metadata and fresh wheel/sdist installations without implying a repeated cross-platform matrix.
