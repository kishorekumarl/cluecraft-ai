# Security Policy

## Supported Versions

Only the latest version deployed on the `main` branch is actively supported with security updates.

| Version / Branch | Supported |
| :--- | :--- |
| `main` (Latest) | :white_check_mark: |
| Older commits / forks | :x: |

---

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub Issues.**

If you discover a security vulnerability in **ClueCraft AI**—such as authentication bypass, SQL injection, cross-site scripting (XSS), exposed credentials, or prompt-injection flaws that bypass exam lockouts—please report it privately:

1. **GitHub Private Vulnerability Reporting:** Use the **Security** tab -> **Advisories** -> **Report a vulnerability** on the [`kishorekumarl/cluecraft-ai`](https://github.com) repository.
2. **What to Include:**
   * A clear description of the vulnerability and potential impact.
   * Step-by-step instructions or a minimal proof-of-concept to reproduce the issue.
   * Affected endpoint(s) or component(s) (e.g., `/api/tutor/chat`, `/api/auth/login`, or Next.js frontend).

### Response Timeline

* **Acknowledgment:** Within **48 hours** of report receipt.
* **Assessment & Fix:** Confirmed vulnerabilities are prioritized and patched on `main` as quickly as possible, with credit given to the reporter upon disclosure if desired.

---

## Security Architecture & Built-In Safeguards

* **Exam Integrity Lockouts:** AI tutoring (`/api/tutor/chat`) is strictly disabled at the API layer (`HTTP 403`) during `ASSESSMENT` mode and active `AMC8_MOCK` sessions.
* **Answer Guardrails & Symbolic Verification:** Ground-truth answers are stripped from active question payloads (`QuestionResponse`) and validated server-side using SymPy and parameterized SQLAlchemy queries.
* **Authentication & Rate Limiting:** Student passwords are hashed with `bcrypt`, sessions use signed JWTs, and public registration and LLM chat endpoints are rate-limited via `slowapi`.
* **Secrets Management:** All database credentials, JWT secrets, and LLM API keys are loaded strictly via environment variables and excluded from version control.
