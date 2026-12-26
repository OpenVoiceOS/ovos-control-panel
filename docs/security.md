# Security

<!-- agent-hint
covers: sign-in, the access token, open routes, request checks, limits, and what the panel writes and reaches
source: ovos_webui/auth.py, ovos_webui/sessions.py, ovos_webui/service.py, ovos_webui/fsutils.py, ovos_webui/backupio.py
generated: no
verify: grep -q "MIN_TOKEN_LENGTH = 8" ovos_webui/auth.py ovos_webui/fsutils.py && grep -q "LOCAL_HOSTS = (\"127.0.0.1\", \"::1\", \"localhost\")" ovos_webui/auth.py ovos_webui/fsutils.py && grep -q "MAX_UPLOAD_BYTES = 16 \* 1024 \* 1024" ovos_webui/auth.py ovos_webui/fsutils.py && grep -q "MAX_PAYLOAD_BYTES = 1024 \* 1024" ovos_webui/auth.py ovos_webui/fsutils.py
see: getting-started.md, for-other-uis.md
-->

Anyone who can open the panel can change how the device listens and what it
says. This page explains how to protect it.

![The sign in page](img/login-wide.png)

![The same page on a phone](img/login-mobile.png)

## Open the page from another computer

The panel listens on `127.0.0.1:8500` by default, so only the device reaches it.
To open it from a different computer or a phone, set a token and start the
panel with `--host 0.0.0.0`.

A network address without a token shows a warning banner on each page.

## The token

The token has at least 8 characters. The panel refuses to start with a shorter
one. Make it long and random:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Set it in one of these ways:

- the `webui.access_token` key in `mycroft.conf`:
  `{"webui": {"access_token": "a long random string"}}`;
- the `--token` option, or the `OVOS_WEBUI_TOKEN` environment variable;
- the **Control panel** page, or step 1 of **Setup**.

To change a token, use the **Control panel** page. It asks for the current one.

## What a token protects

With a token set, the pages and the API need a sign in. These answer without
one:

- `GET /api/status`, which says only that a token is needed;
- `POST /api/login` and `POST /api/logout`;
- `GET /login`, the sign in page;
- `GET /healthz`, which answers `ok` for a service monitor;
- the style sheets, the brand files, the web app manifest and the two app icons.

Without a token, the panel is open to read and change settings. The routes that
act on the device refuse with `403` until a token exists. Examples are installs,
removals, restarts, spoken commands and the live activity feed.

## Sessions

The sign in sends the token in the body of a POST. The reply sets an `HttpOnly`,
`SameSite=Strict` cookie named `ovos_webui_session`. The cookie holds a random
session id, not the token. The panel keeps a hash of it in
`.ovos-webui-sessions.json` beside `mycroft.conf`.

- `POST /api/logout` ends the session on the device. The pages have no button
  for it.
- A change of the token ends every other session.
- A session ends after 30 days. It survives a restart of the panel.

A program can send the token in an `Authorization: Bearer` header instead. The
panel never reads it from the address.

The answer to each wrong token in a row takes longer, up to 5 seconds. A right
token does not wait. The panel writes each refused sign in to its log.

## Requests from other sites

A request that changes something must show where it comes from. The browser
header `Sec-Fetch-Site` must say `same-origin`, or `Origin` or `Referer` must
match the host. A request with none of these needs the `Authorization: Bearer`
header.

Answers carry `Referrer-Policy`, `X-Content-Type-Options`,
`X-Frame-Options: DENY` and a content security policy that allows only this
origin. `webui.frame_ancestors` lets a page of yours frame the panel. See
[Pages](pages.md#what-the-device-leaves-out-and-who-may-frame-the-panel).

## The Host header

The panel accepts a numeric IP address and the names `localhost`, `127.0.0.1`
and `::1`. It refuses another host name with `400`. To use a name such as
`ovos.local`, or a reverse proxy, add it:

```bash
ovos-control-panel --hostname ovos.local
```

or set `{"webui": {"hostnames": ["ovos.local"]}}`. The configuration key applies
when the token comes from `mycroft.conf`, or when there is no token. With
`--token` or `OVOS_WEBUI_TOKEN`, use `--hostname`.

## What the panel writes and reaches

The panel writes your layer of `mycroft.conf`, skill settings, personas,
translation override files, restored files, backups, its sessions file, its
caches and the pages that it mirrors.

The panel loads no asset from a CDN. It reaches the internet for the package
list and the update check, the release constraints, skill details, the stores
that you configure and package installs on the device.

The panel runs `pip check`, the install dry run, the page mirror and the voice
list of a text-to-speech plugin as separate processes, not through a shell. It
checks each package name before it gives the name to pip. Installs on the device
go over the message bus. See [Plugins](plugins.md#where-installs-run).

## Limits

- A request body over 1 MB is refused. A backup upload may hold 16 MB. An upload
  on another page may hold up to 64 MB, as that page declares.
- A backup that unpacks to over 64 MB, holds over 5000 files, or holds a file
  over 1 MB is refused.
- The panel refuses YAML aliases.

## What this does not protect against

- **There is no TLS.** Anyone who watches the traffic can read the token. Do not
  put the panel on the public internet. Use a reverse proxy with TLS, or a VPN.
- There is no user account and no audit log. One token gives full access.
- A token does not stop someone who has a shell on the device.
- A restore replaces your settings. The panel checks that each file is in place
  and parses, but not that the content is sensible.

## If it doesn't work

When the panel refuses a sign in, check that you copied the whole token. When it
answers `400`, add the host name. See also
[Troubleshooting](troubleshooting.md).

---
[← Media](media.md) · [Home](index.md) · [Next →](accessibility.md)
