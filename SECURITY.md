# Security

This project is a local art piece. It calls no external services, has no accounts, and knows nothing about the person using it.

## Reading scores

The bundled chorales are read from the installed package. With `--source`, only regular files ending in `.krn` directly inside the named folder are read; symbolic links and subfolders are ignored, at most 1000 files are considered, and each file is read up to a fixed size. The reader is strict: it accepts four-voice `**kern` scores with a known set of tokens, refuses spine splits, very long lines, very long scores and pitches outside the MIDI range, and skips any file it cannot read. Score contents are never executed or evaluated.

## Rendering

The `render` and `docs` commands write PNG files with fixed names to the chosen directory. Image sizes are bounded. Generated PNG files contain only the `IHDR`, `IDAT` and `IEND` chunks, with no text or metadata.

## What the viewer stores

Nothing persistent. It keeps the most recently rendered images (at most 24) in memory and loses them when it stops. The server sets no cookies, does not read or store IP addresses, user agents or referrers, and writes no request log: the standard request logging is disabled.

## Network

The viewer binds to `127.0.0.1` by default, so it is reachable only on the same machine. Binding to another address is possible but warned against.

Requests whose `Host` header is not the address the server listens on are refused, which protects against DNS rebinding. Requests that a browser marks as coming from another site (through the `Origin` or `Sec-Fetch-Site` headers) are refused.

## HTTP surface

- `GET /` shows the first chorale.
- `GET /c/N` shows chorale number N (1 to 104), with links to the others.
- `GET /c/N/notes` shows that chorale's notes beside its silences.
- `GET /style.css` serves the stylesheet.

`HEAD` is accepted on the same paths. The viewer is read-only: there are no forms, and `POST`, `PUT`, `DELETE` and every other method return 405. Paths are matched exactly against these patterns; query strings, paths longer than 32 characters and anything else return 404.

Every response carries `Content-Security-Policy: default-src 'none'; style-src 'self'; img-src data:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'`, which also forbids all scripts, along with `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy` and `Cross-Origin-Resource-Policy` set to `same-origin`, a restrictive `Permissions-Policy`, and `Cache-Control: no-store`. The server header does not reveal the Python version. Titles and labels taken from the scores are HTML-escaped before they are placed in a page.

## Reporting

Please report security issues privately through the repository's security advisory page rather than in a public issue.
