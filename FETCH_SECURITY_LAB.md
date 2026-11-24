# Research-fetch DNS safety: investigation only

**Current code:** `editorial.fetch_public` delegates to `safe_fetch.fetch`, which
validates DNS results and connects directly to a validated IP on each redirect,
while preserving TLS hostname verification and SNI. Regression and loopback TLS
tests cover the former check/connect gap. This is not a complete independent
security audit or proof against every SSRF scenario. The historical investigation
below describes the earlier urllib implementation, not the current fetch path.

## Historical finding
`editorial.public_url` checks that all DNS results for a requested HTTPS host are global. `fetch_public` then passes the original hostname to an independently resolving `urllib` transport; it checks the URL again after a response. Therefore the check and the actual network destination are not bound together. If a hostname resolves to a public address during validation but to a private address when a transport or proxy resolves it, a request may be sent to an unvalidated address before the final check. Redirects have the same check/connect separation. HTTPS certificate validation, actual network reachability, proxy configuration and the internal service's TLS behavior affect exploitability; this simulation does not establish a real-world exploit or data exposure.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -q test_fetch_security_gap.py` uses fake `getaddrinfo` responses and a fake opener; no socket is opened. The test passing means it reproduced the current gap, not that the code is safe. Existing business/safety tests can be run separately with `python3 -m unittest -q test_editorial.py test_publication_gap.py`.

## Mitigation requirements before enabling production research
- Use a security-reviewed fetcher or a verified egress proxy/firewall that enforces the destination at connection time, not just before/after a request. Evaluate the actual GitHub Actions network and proxy behavior.
- If pinning resolved IPs directly, connect only to the validated address and preserve normal TLS certificate and hostname verification and SNI for the original hostname. Reject non-global IPv4/IPv6 including mapped or special-use addresses; consider all DNS answers and fail closed on DNS errors.
- Revalidate and pin **each redirect**; bound redirects, response size, request duration and allowed schemes/ports. Do not forward credentials to research sources; avoid logging sensitive network or response data.
- Build deterministic tests for rebinding, mixed public/private answers, IPv4/IPv6, redirect chains, private redirections, TLS hostname mismatch, malformed URLs, timeouts and proxy behavior. Test connectivity against representative legitimate sources and a controlled isolated test server before replacing the existing transport; never weaken TLS checks to make tests pass.
- Preserve research functionality and all other editorial quality gates. Until a mitigation is designed and tested, this is an explicitly open risk, not a claim of complete SSRF protection.

Reference: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

The historical `public_url` check alone rejected multicast and reserved
addresses and mixed public/non-public answers, but did not bind validation to
the connection. The current pinned fetch path described above addresses that
specific check/connect separation.
