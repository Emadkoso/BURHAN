# BURHAN Policy Gate on Waifly (free Python plan)

This is a deployment adapter for the **existing Python service**. It does not port, reimplement, or replace Warrant, EBI, GATE, UDT, or the Policy Gate engine.

## Compatibility assessment

The current Policy Gate server uses Python's standard library, the repository's native Python engines, and SQLite. The Waifly Python runtime is therefore a plausible host for the current implementation without a JavaScript rewrite.

This is not yet a production certification. Waifly's free plan advertises 300 MB RAM, a 30% CPU cap, and 1 GB storage. Actual memory, latency, persistence, and availability must be measured on the created server before the deployment is called successful.

## Waifly free-plan caveats

- The free plan is advertised as €0 with no credit card, 300 MB RAM, 1 GB disk, one server, and one MySQL database.
- The service process has no sleep quota, but a server that remains offline for three consecutive days is suspended.
- The provider's rules prohibit VPNs, proxies, tunnels, and obfuscated code on the free plan.
- No root or SSH shell is provided; use the provider's panel console/file manager or SFTP.
- Do not use this host for sensitive production evidence or personal data until its security, privacy, backup, and operational controls have been independently assessed.

Check the provider's current terms before creating the service:
- https://waifly.com/free
- https://waifly.com/faq
- https://waifly.com/guides/free-python-hosting
- https://docs.waifly.com/regles

## Deployment steps (account owner action required)

1. Create a Waifly account at https://dash.waifly.com/ and create one **Python** server on the free plan.
2. Upload the complete BURHAN repository contents to the server using SFTP or the panel file manager. Keep the repository layout intact, including `burhan_policy_gate/`, `burhan_warrant/`, `ebi_v01/`, `gate_v01/`, and `udt_v01/`.
3. Set the panel startup command to:

   ```sh
   bash deploy/waifly/start.sh
   ```

4. In the panel's environment/startup configuration, set:
   - `BURHAN_POLICY_GATE_PORT`: the exact public allocation port assigned to this server.
   - `BURHAN_ATTESTATION_SECRET`: a randomly generated secret of at least 32 UTF-8 bytes. Keep it private and stable across restarts.
   - `BURHAN_EVIDENCE_ISSUER_KEYS_JSON`: a JSON object of trusted issuer IDs and their secret keys. Use newly generated deployment-only keys; never reuse example/demo values.
   - Optionally `BURHAN_POLICY_GATE_DB`: persistent writable path for the SQLite database. Default: `<repository>/data/burhan-policy-gate.sqlite3`.

   Never commit these values to Git or paste them into public issues/PRs.
5. Enable the panel's automatic restart option. Start the server and inspect its console output.
6. Open the public server address and verify:
   - `GET /health` returns HTTP 200 and `receipt_key_ephemeral: false`.
   - `GET /domains` lists all four policy packs.
   - `POST /demo/run` works for each supported domain and scenario.
   - A returned receipt can be retrieved from `GET /receipt/{receipt_id}` after a process restart.
7. Run the repository's complete Policy Gate test suite in CI/local development. Then perform load, restart, storage-persistence, and resource-limit tests on the hosted instance.

## Important storage boundary

The service currently uses SQLite WAL with append-only triggers. The included MySQL database is **not** automatically used by this deployment. Keep the SQLite file on Waifly's persistent server filesystem and verify that it survives stop/start and container restart. Do not switch the store to MySQL as part of deployment; that would require a separately reviewed storage adapter and equivalence tests.

## Rollback

Stop the Waifly server. The existing `main` branch and its runtime remain unchanged. This deployment branch only adds this startup script and deployment guide.

## Current status

Prepared for manual account-side deployment. No Waifly account was created, no server was provisioned, no credentials were configured, and no public endpoint has been verified by this repository change.
