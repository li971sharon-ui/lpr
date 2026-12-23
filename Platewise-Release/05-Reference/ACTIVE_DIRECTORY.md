# Platewise · Company Active Directory

Use one profile per installation. Windows and Linux reviewers use the private HTTPS address. A shared installation uses one data volume. For independent storage with company sign-in, run a separate Compose deployment on each approved host with its own private DNS name, callback, certificates, client credentials and volume. Linux containers on Windows require site validation. Directory connectivity is required. The native loopback launcher uses the OS session alone and must remain restricted to development where application-level company sign-in is mandatory.

## Prepare a site

Work on the target machine. Copy deploy/directory.example.json to deploy/directory.json. Replace the example IP with the private interface, host with the application DNS name, and admins with comma-separated company email addresses. Set email_domain and reviewer_group. Every administrator must also belong to the reviewer group. Use centrally managed, unique mail attributes. Protect the deployment folder and never send secrets through chat.

| Mode | IT configuration | Additional files under deploy |
|---|---|---|
| entra | Register a single-tenant confidential web client. Enter the tenant GUID, application client_id and reviewer group object ID. Enable group and email claims in the ID token. | client.secret |
| adfs | Use AD FS with OpenID Connect discovery. Supply the exact HTTPS issuer, client_id, scope, groups_claim and permitted group value. Map a verified corporate email and a group array. Check discovery metadata matches the issuer exactly. | client.secret and optionally adfs-ca.crt |
| ldaps | Set bridge_host to a second DNS name on the gateway, dc to the domain controller FQDN, users_dn, groups_dn, bind_dn and a unique group CN. Use a read-only search account. Sign in with UPN. | bind.secret, directory-ca.crt, bridge.crt, bridge-key.secret, bridge-ca.crt |

For both federated profiles register https://YOUR-APP-HOST/oauth2/callback exactly. Require MFA through company policy. Test high group counts with Entra and approve delegated Graph access only if required by IT. AD FS installations with incompatible issuer metadata or missing claims require identity administrator changes. The configuration retains certificate and issuer verification.

The LDAPS profile uses Dex with no local password database. The browser sends credentials to the TLS login host. Dex searches AD over verified TLS on port 636, excludes disabled accounts at lookup and checks direct group membership. Nested memberships and federation MFA are outside this profile. Limit group search to an OU with unique CNs. Both the browser and proxy must resolve the bridge hostname. Supply a PEM full chain and matching key for that name, and PEM trust roots for the bridge and the domain controller.

## Configure and validate

Use Python 3.12 on a restricted host. Write each password or client secret as one line without trailing newline. The generator creates private files exclusively. Back up existing configuration securely before intentional rotation.

    python deploy/active_directory.py deploy/directory.json

This produces deploy/.env and creates cookie.secret if absent. LDAPS also generates a client secret if absent and dex.secret containing the private client configuration. The bind password is read separately at container startup. On Linux with standard Docker UID mapping use scoped read permissions. Adjust for rootless or remapped containers.

    setfacl -m u:65532:r deploy/client.secret deploy/cookie.secret

For LDAPS also run

    setfacl -m u:1001:r deploy/dex.secret deploy/bind.secret deploy/directory-ca.crt
    setfacl -m u:65532:r deploy/bridge-ca.crt

For private AD FS CA trust give UID 65532 read access to adfs-ca.crt. Protect the gateway private key. Keep all secrets outside version control. Distribute the Caddy application CA to managed clients or use the company's application TLS certificate as described in DEPLOYMENT.md.

From the package root select one command prefix. Replace CHECK below with config --quiet, then up -d --build, then ps.

    docker compose --env-file deploy/.env -f deploy/compose.yml CHECK
    docker compose --env-file deploy/.env -f deploy/compose.yml -f deploy/adfs-ca.yml CHECK
    docker compose --env-file deploy/.env -f deploy/compose.yml -f deploy/ldaps.yml CHECK

Use the first for Entra or publicly trusted AD FS, the second for private CA AD FS and the third for LDAPS. Only HTTPS should be reachable externally. Proxy cookies expire after one hour in this configuration. Account disablement can leave existing sessions valid until expiry. Confirm the approved session lifetime and revocation procedure before rollout.

## Acceptance checks

- An isolated Linux container test with synthetic certificates completed Dex discovery. The proxy returned 403 for an unauthenticated API call carrying a forged administrator address and 302 with an S256 challenge on login start. No live AD account was used.
- IT must test all roles with real accounts, wrong groups, disabled accounts, missing mail, external tenants, expired sessions, certificate failure and directory outage. Verify desktop alerts on each managed browser. Test restoration of the encrypted data and directory volumes.
- Validate group restrictions and administration after upgrades. Never fall back to local mode during an outage.

References include [Entra provider settings](https://oauth2-proxy.github.io/oauth2-proxy/configuration/providers/ms_entra_id/), [AD FS OpenID Connect](https://learn.microsoft.com/en-us/windows-server/identity/ad-fs/development/ad-fs-openid-connect-oauth-concepts), [Dex LDAP](https://dexidp.io/docs/connectors/ldap/) and [OAuth2 Proxy release](https://github.com/oauth2-proxy/oauth2-proxy/releases/tag/v7.15.6).
