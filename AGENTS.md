# AGENTS.md

## Cursor Cloud specific instructions

### Overview

This is a simple Node.js/Express SMS sender application (`sms-sender`). It serves a static HTML frontend and proxies SMS requests to the Esoft Asia SMS gateway API.

### Services

| Service | Command | Port |
|---|---|---|
| Express server | `npm start` | 3000 |

### Key Notes

- **No lint/build/test tools configured**: The project has no ESLint, TypeScript, or build step. `npm test` is a no-op (`echo "No tests specified"`).
- **`package.json` encoding**: The original `package.json` contained an inline Korean comment (`←★ 새로 추가된 부분`) that broke JSON parsing. This was fixed by removing the comment. If you see `npm install` fail with `EJSONPARSE`, check `package.json` for non-JSON content.
- **External API dependency**: The `/send-sms` endpoint calls `http://login.esoft.asia/submitsms.jsp` with hardcoded credentials. SMS sending works but depends on the external service being available.
- **No database or Docker required**: The entire application is a single Express server with no external infrastructure dependencies.
- **Dev server**: Run `npm start` (equivalent to `node server.js`). The server listens on `PORT` env var or defaults to port 3000. There is no hot-reload; restart the server manually after code changes.
