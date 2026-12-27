# OAuth flow

This project signs in to the Blackbaud SKY API with the authorization-code flow plus PKCE. The implementation lives in `src/sources/blackbaud/auth.py`. Local settings come from `.env`, using `.env.example` as the placeholder template.

The goal is to obtain a short-lived access token, confirm that the token belongs to the personal Financial Edge NXT developer sandbox, and then make read-only API calls. The access token is kept in memory for the current run. It is not written to disk.

## Why this flow exists

A browser login and a Python API client are different channels.

- The user signs in on Blackbaud's site. The Python process never sees the password.
- Blackbaud returns a one-time authorization code to the registered redirect URI.
- The Python process exchanges that code for an access token.
- Later GET requests send the access token and the subscription key.

This is the same pattern as a web app that uses "Sign in with ..." and then calls an API. The difference is that the callback server here is a temporary local listener on `127.0.0.1:8000`.

## Values used by the flow

| Name | Where it lives | Role |
| --- | --- | --- |
| `BLACKBAUD_CLIENT_ID` | `.env` | Identifies the registered SKY application. Sent in the browser login URL. |
| `BLACKBAUD_CLIENT_SECRET` | `.env` | Proves the application's identity during the token exchange. Never sent through the browser. |
| `BLACKBAUD_REDIRECT_URI` | `.env` | Must exactly match the URI registered in the Developer Portal. Current local value: `http://localhost:8000/callback`. |
| `BLACKBAUD_SUBSCRIPTION_KEY` | `.env` | Identifies the API subscription on each data request. Not part of the login redirect. |
| `BLACKBAUD_ENVIRONMENT` | `.env` | Local safety label. Login refuses to start unless this is `sandbox`. |
| `state` | Generated in memory | Random value sent to the login page and compared when the browser returns. Protects against a forged callback. |
| `code_verifier` | Generated in memory | PKCE secret. Kept by the Python process and sent only during the token exchange. |
| `code_challenge` | Derived from the verifier | SHA-256 hash of the verifier, sent to the login page. |
| Authorization code | Issued by Blackbaud | One-time code returned to `/callback`. |
| Access token | Issued by Blackbaud | Bearer token used on later SKY API GET requests. |

Use placeholder values in examples. Do not print, log, or commit secrets, authorization codes, or tokens.

## Step by step

```mermaid
sequenceDiagram
    participant User
    participant Browser
    participant LocalApp as Local Python app
    participant Blackbaud as Blackbaud OAuth

    LocalApp->>LocalApp: Check BLACKBAUD_ENVIRONMENT is sandbox
    LocalApp->>LocalApp: Create state and PKCE verifier
    LocalApp->>Browser: Open authorize URL
    Browser->>Blackbaud: Login and consent
    Blackbaud->>LocalApp: Redirect to /callback with code and state
    LocalApp->>LocalApp: Check state
    LocalApp->>Blackbaud: POST code, verifier, client secret
    Blackbaud->>LocalApp: Access token and environment claims
    LocalApp->>LocalApp: Refuse non-sandbox or missing read scope
    LocalApp->>Blackbaud: GET with Bearer token and subscription key
```

### 1. Local safety check

`login()` loads `.env` and requires `BLACKBAUD_ENVIRONMENT=sandbox`. This check happens before the browser opens. It does not by itself prove which Blackbaud environment will be authorized. The later token claims do that.

### 2. PKCE and state

The app creates two random values:

- `state`, sent to Blackbaud and expected back unchanged
- `code_verifier`, kept in memory

It then computes:

```text
code_challenge = BASE64URL(SHA256(code_verifier))
```

PKCE means that intercepting the authorization code is not enough to obtain a token. The token request must also present the original verifier.

### 3. Browser authorization

The app opens Chrome to:

```text
https://app.blackbaud.com/oauth/authorize
```

with these query parameters:

- `client_id`
- `response_type=code`
- `redirect_uri`
- `state`
- `code_challenge`
- `code_challenge_method=S256`

The user signs in and chooses the sandbox environment. The registered redirect URI must match `BLACKBAUD_REDIRECT_URI` exactly, including host, port, and path.

### 4. Local callback

While Chrome is open, the app listens on `127.0.0.1:8000` for up to 180 seconds.

Blackbaud redirects the browser to:

```text
http://localhost:8000/callback?code=...&state=...
```

The handler accepts only `/callback`. It records `code`, `state`, and any `error`. A successful page tells the user that authorization was received.

The app then checks:

- the callback did not contain `error`
- a code arrived before the timeout
- the returned `state` matches the value created in step 2

### 5. Token exchange

The app POSTs to:

```text
https://oauth2.sky.blackbaud.com/token
```

The body uses `application/x-www-form-urlencoded`:

- `grant_type=authorization_code`
- `code`
- `redirect_uri`
- `code_verifier`

The request authenticates the application with HTTP Basic, using the client ID and client secret. This POST is the first time the client secret is used. It stays on the server-side Python process.

If Blackbaud rejects the exchange, the app raises an error that includes the HTTP status and response body. That body should still be treated as sensitive operational output.

### 6. Sandbox and scope checks

After a token is issued, the app inspects the token response:

- `environment_name` or `legal_entity_name` must contain `sandbox` or `developer cohort`
- the token must allow Financial Edge reads, either through `mode=full` or scope `fnxt.r`

If either check fails, the app refuses to continue. It does not fall back to a production environment.

`login()` returns only:

- `access_token`
- `environment_name`
- `legal_entity_name`

### 7. Read-only API calls

`run_import.py` uses the access token and `BLACKBAUD_SUBSCRIPTION_KEY` for GET requests such as:

```text
GET https://api.sky.blackbaud.com/generalledger/v1/accounts
GET https://api.sky.blackbaud.com/generalledger/v1/journalentrybatches
GET https://api.sky.blackbaud.com/generalledger/v1/journalentrybatches/{batch_id}/journalentries
```

Each request sends:

- `Authorization: Bearer <access_token>`
- `Bb-Api-Subscription-Key: <subscription key>`

The subscription key identifies the API subscription and its call quota. The access token identifies the signed-in sandbox user and environment.

## What this flow does not do

- It does not store refresh tokens or access tokens on disk.
- It does not write credentials into source files.
- It does not call write endpoints.
- It does not continue if the authorized environment is not the developer sandbox.

## How to run a login check

From the project root:

```bash
.venv/bin/python src/sources/blackbaud/auth.py
```

Chrome opens the Blackbaud login page. After a successful sandbox sign-in, the script prints the legal entity name and environment name. Those two lines are safe to inspect. Do not print the access token.
