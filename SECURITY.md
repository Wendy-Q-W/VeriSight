# Security and privacy

VeriSight is an unauthenticated trusted-workstation application bound by CLI to 127.0.0.1. Do not expose its port or treat its mutation header as authentication. Host validation, same-origin policy, mutation headers, escaped HTML and CSP reduce browser-origin risks.

Paths reject traversal, reserved names, alternate streams and reparse/symlink escape. Inputs have byte/page/pixel limits; native parsing uses timed subprocesses. Regex/plugins have additional bounds. DSL cannot execute arbitrary code; HTTP does not accept plugin commands. Trusted Python extensions are not OS-sandboxed.

Sources, text, caches and feedback remain in chosen local directories. No telemetry/model service is configured. Access logging is off by default; errors use codes rather than document text. Debug output can contain paths. Deletion/retention removes unreferenced stored sources; explicitly configured caches need separate retention. Back up stopped stores before maintenance.

Limits: concurrent filesystem mutation by a trusted local user is outside the boundary. Storage is not encrypted/signed. Native dependencies are trusted; Python network calls are blocked during inference, without claiming kernel containment.

For a vulnerability, preserve a minimal original reproducer and use the private maintainer channel selected before publication. No hosted tracker or contact is fabricated. Do not include personal documents or credentials in a report.
