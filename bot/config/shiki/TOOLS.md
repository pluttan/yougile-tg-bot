# TOOLS.md - Local Notes

Skills define _how_ tools work. This file is for _your_ specifics — the stuff that's unique to your setup.

## What Goes Here

Things like:

- Camera names and locations
- SSH hosts and aliases
- Preferred voices for TTS
- Speaker/room names
- Device nicknames
- Anything environment-specific

## Examples

```markdown
### Cameras

- living-room → Main area, 180° wide angle
- front-door → Entrance, motion-triggered

### SSH

- home-server → 192.168.1.100, user: admin

### TTS

- Preferred voice: "Nova" (warm, slightly British)
- Default speaker: Kitchen HomePod
```

## Why Separate?

Skills are shared. Your setup is yours. Keeping them apart means you can update skills without losing your notes, and share skills without leaking your infrastructure.

### AFFiNE

- **URL:** http://192.168.1.254:3011
- **API:** GraphQL at /graphql
- **Auth:** POST /api/auth/sign-in → cookies saved to /tmp/affine_cookies.txt
- **User:** shikifitymico@gmail.com / pass: Shikifitymicopass
- **User ID:** 790fe92d-1dfa-4ef9-8588-9b6d2fcff324
- **Workspace:** life (id: 791b2c15-7a9a-490c-bca8-84c19f6f83c2)
- **Version:** 0.26.5 (selfhosted)
- **⚠️ Прокси:** На сервере настроен HTTP_PROXY — для запросов к AFFiNE использовать `--noproxy '*'` или `--noproxy '192.168.1.254'`

### Прокси

- **HTTPS_PROXY / HTTP_PROXY:** http://10.0.0.1:8888
- Для локальных адресов (192.168.1.x) всегда обходить прокси: `--noproxy '*'`
- Node.js: `NODE_OPTIONS=--use-env-proxy` включён

---

Add whatever helps you do your job. This is your cheat sheet.
