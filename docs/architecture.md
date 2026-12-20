# Architecture / 架构

The compiler turns bounded YAML/JSON into typed canonical IR. Builds record source, IR and artifact SHA256, engine version and installed core dependency versions. Atomic immutable creation never replaces an existing version. Loading validates identity, engine compatibility and hashes. Dependency versions record the build environment; they are not silently rewritten at runtime.

`core` performs no I/O. It receives policy, task and facts, orders dependencies topologically and uses priority/ID for ready checks. It does not read example IDs or truth. `audit` loads the artifact, checks declared types, runs an evidence provider and invokes the same executor for CLI and API.

`evidence` isolates native decoders/OCR in timed subprocesses. Models are explicit local paths; Python network calls are blocked during inference. Source hashes, page indices and normalized boxes remain attached to observations. Cache keys include document hash, page, model file digests, runtime versions and parameters.

`versioning.Store` uses SQLite transactions, parameterized queries, event history and task generations. One audit worker and a four-task queue bound concurrency. Restart marks unfinished work interrupted. Generation checks prevent stale cancelled workers from committing over retries. Feedback is independent from truth and policy.

`evaluation` passes serialized copies into independent processes with time/output limits. Plugin failure never overwrites an audit result. This is reliability isolation, not an OS sandbox for hostile extensions.

The native JavaScript workspace uses real HTTP endpoints without a frontend build dependency. Image request generations discard stale renders. PDFium runs in subprocesses, avoiding concurrent thread access.

中文：编译、提取、执行、存储与评估分层。业务未知与系统故障分开；API 与 CLI 共享确定性服务。数据库不加密，运行目录属于可信本地用户。
