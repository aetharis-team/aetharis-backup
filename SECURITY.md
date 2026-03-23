# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | Yes       |
| < 1.0   | No        |

## Reporting a Vulnerability

If you discover a security vulnerability in Aetharis, please report it
responsibly.

**Do not open a public GitHub issue for security vulnerabilities.**

Instead, report vulnerabilities via GitHub's private vulnerability reporting:

1. Go to https://github.com/aetharis-team/aetharis/security/advisories
2. Click "New draft security advisory"
3. Fill in the details of the vulnerability

### What to Include

- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

### Response Timeline

- **Acknowledgment**: within 48 hours
- **Initial assessment**: within 7 days
- **Fix or mitigation**: best effort, typically within 30 days

### Scope

The following are in scope:

- Authentication and authorization bypasses
- SQL injection, XSS, CSRF
- Sensitive data exposure
- Server-side request forgery (SSRF)
- Remote code execution

The following are out of scope:

- Denial of service (DoS) attacks
- Social engineering
- Vulnerabilities in third-party dependencies (report upstream)
- Issues in development/test configurations
