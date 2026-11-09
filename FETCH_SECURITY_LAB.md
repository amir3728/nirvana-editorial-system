# Research-fetch DNS safety

## Finding and scope
The earlier `fetch_public` validated DNS and then let urllib independently resolve the hostname again. A simulated resolver and transport reproduced a check/connect gap, but no real-world exploit or internal-service access was demonstrated. TLS, proxy configuration and network reachability affect exploitability.

## Local mitigation under test
The current working-tree candidate routes `editorial.fetch_public` through `safe_fetch.py`. For each HTTPS hop it resolves the original host, rejects the entire set if any result is non-global, multicast, reserved, IPv4-mapped or otherwise invalid, connects a socket to a vetted numeric address, and validates TLS certificates and SNI against the original hostname. It revalidates each redirect, rejects credentials and non-HTTPS/non-443 destinations, limits redirects and response bytes, and never forwards API credentials. It uses direct connections rather than proxy environment variables and currently chooses the first vetted DNS address. This can reduce compatibility in proxy-dependent or IPv6-unavailable environments; failures stop instead of silently falling back to an unvetted destination.

The regression tests simulate DNS rebinding, mixed addresses, rejected redirects and connection pinning without external connections. A separate temporary loopback TLS lab tests a trusted matching certificate, a mismatched hostname and an untrusted certificate, plus the Host header. Three read-only smoke GETs reached the Nirvana blog, CTASC (including a redirect), and DuckDuckGo Lite in the local environment. These are partial tests, not an independent security audit, a complete SSRF guarantee, or a GitHub Actions/end-to-end test. The socket timeout is per operation, not a guaranteed whole-request deadline; the runner's job timeout remains necessary. DNS resolution timing, broader redirect/IDNA edge cases, proxy behavior, dual-stack fallback and live target-runner compatibility need further review and testing before production use. No production scheduling or publication was enabled.

The publication race and Rank Math fields remain unresolved and are independent of this network fix; see `SEO_BRIDGE_LAB.md`. Do not infer that the publication path is safe because the fetch tests pass.

Reference: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
