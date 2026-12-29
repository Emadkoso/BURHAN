## Unreleased — Live HTTPS checkpoint integration test

- Add a real local TLS integration test that exercises the HTTPS client against the SQLite checkpoint service over a socket, including publish, load, idempotent retry, CAS conflict, and hostname verification.
- Use an ephemeral test certificate trusted only by the test process; retain normal client certificate-chain and hostname validation.
