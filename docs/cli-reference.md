# CLI reference / 命令行

Use verisight --help and nested --help. JSON output is default; --json is also accepted.

| Command | Parameters |
|---|---|
| rules validate SOURCE | YAML/JSON file |
| rules build SOURCE --out DIR | Immutable artifact root |
| audit run --task FILE --artifacts DIR --out FILE | Optional --material-root DIR, --product JSON, --facts JSON |
| audit explain --result FILE --out FILE | --format html (default) or json |
| version list --data DIR --ruleset ID | Store artifact root is DIR/artifacts |
| version regress --data DIR --ruleset ID --version VER --suite FILE | --threshold default 1.0; --baseline-version optional |
| version activate --data DIR --ruleset ID --version VER | Requires exact-artifact passing proof |
| version rollback --data DIR --ruleset ID | Previous validated version |
| evaluate --result FILE --out FILE | Optional --truth FILE mapping task ID to label |
| serve --data DIR --port 8765 | Always binds 127.0.0.1 |

Audit exit codes: 0 pass, 1 reject, 2 ambiguous, 3 execution error. Validate/build/export/evaluate use 0 success or 3 error. Regression uses 0 passing gate or 1 failing gate. Input faults never produce a business label.

CLI artifacts can be independent from web storage. For version commands, build into .local/workspace/artifacts and use --data .local/workspace. Source-backed suite paths are relative to the Store root; web suites must use registered uploaded paths. A pure structured suite needs no materials.

中文：规则输入为文件，不是目录。导出命令为 audit explain；服务没有公网 host 参数。脚本应分别处理业务拒绝、证据不足和系统故障。
