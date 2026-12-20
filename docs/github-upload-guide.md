# Upload VeriSight to GitHub / 上传到 GitHub

Author and maintainer: **Wendy-Q-W**. This local project is ready for the owner to upload. No remote repository, upload or Release has been created by the preparation process.

## Recommended: upload the existing local Git repository

1. Sign in to your own GitHub account and create an empty repository named `VeriSight` (suggested name). Choose Public if you intend to open source it. Do not add another README, license or .gitignore.
2. Open a terminal inside `verisight-portfolio`. Review `git status` and `git log --oneline`. The project author is Wendy-Q-W; earlier engineering commits retain their contributor identity. No existing history has been rewritten.
3. Copy the HTTPS or SSH URL from the repository you created. Manually execute:

```bash
git remote add origin YOUR_REPOSITORY_URL
git push -u origin main
```

These are instructions only. Use your credential manager or own SSH key. Do not paste credentials into source files. Git commit email is separate from project authorship: set your preferred GitHub-provided private commit email before future commits if account attribution is desired.

## Website upload from the source ZIP

Extract `VeriSight-v0.1.0-GitHub.zip`. Open the inner `VeriSight` folder and upload its contents, including `.github`, `.gitignore` and `.gitattributes`. The source ZIP excludes internal Git data, environments, caches and installation binaries. Browser upload limits can require batches; the existing-repository method above preserves full history and handles the whole project reliably.

Never upload the parent workspace or private audit directory. Wheel/sdist files are supplied separately; they are not needed in the source repository. Publish a Release only if you separately choose to do so and verify its hashes first.

## Repository About text

English: Local-first, evidence-driven product and document review with typed rules, OCR/PDF provenance, CLI, API and a web workspace.

中文：本地优先的规则驱动商品与文档审核平台，支持 OCR/PDF 证据追溯、CLI、API、Web 工作台和版本回归。

Suggested topics: `python`, `ocr`, `pdf`, `rule-engine`, `document-processing`, `fastapi`, `local-first`, `explainability`.

After upload, inspect files and complete history, review the actual CI logs, and enable the contact/security reporting options you want. No hosted CI success, live URL, package-index publication or Release is claimed by this local project. See maintainer-checklist.md and release-notes-v0.1.0.md.
