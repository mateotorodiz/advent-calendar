# advent-calendar
Vibe coded advent calendar to gift your significant other

## Development setup

Use Node.js 24 or newer, pnpm 11.25.0, and `uv` with Python 3.12 or newer.

```sh
pnpm install --frozen-lockfile
uv sync --locked
pnpm typecheck
uv run --locked pytest
```

Pytest starts and stops a local Wrangler server with dummy assets. The tests use temporary state and run without a Cloudflare account. The [implementation plan](plans/01-advent-calendar.md) covers the demo and production stages.

## Preview your real gifts locally

Add your gifts under `content/` using the instructions below, then run these commands from PowerShell in the repository:

```powershell
pnpm.cmd preview
```

Open the local URL Wrangler prints (usually `http://localhost:8787`) and sign in with **`fixture-passphrase`**. Keep Wrangler running while you use the preview. All 24 boxes are visible, and doors 1–6 are open immediately. The doors show their December dates. You can run the six-door preview while you're still preparing gifts 7–24.

To preview **all 24 gifts**, stop Wrangler with **Ctrl+C** and run `pnpm.cmd preview:all`. Run `pnpm.cmd preview` to go back to six. Each command rebuilds the preview with your latest edits and starts Wrangler only after the build succeeds. If the build names an invalid gift or a file over 10 MiB, fix that entry and rerun the command. Stop Wrangler before rebuilding on Windows so it releases the preview files.

These commands keep your gifts on your computer in `dist/preview/`. The hosted sample uses its own folder. If you see “Too many tries,” wait one minute before signing in again.

```sh
uv run --locked --group browser playwright install chromium
uv run --locked --group browser pytest
```

## Prepare gifts

### 1. Set up your private content folder

From PowerShell in the repository, run these commands once to create the folder and copy the [blank 24-day template](examples/gifts.json). If `content/gifts.json` already exists, keep editing that copy.

```powershell
New-Item -ItemType Directory -Force content/media | Out-Null
if (-not (Test-Path -LiteralPath content/gifts.json)) {
    Copy-Item -LiteralPath examples/gifts.json -Destination content/gifts.json
}
```

### 2. Add a gift for each day

Open `content/gifts.json` in a text editor. Keep exactly one entry for every day from `1` through `24`. Each entry needs at least one of the fields below. You can combine fields or leave optional ones out.

| Field | What to put in it |
|---|---|
| `note` | Your own note or appreciation message as text |
| `joke` | Your own joke as text |
| `photo` | A JPEG, PNG, or WebP path such as `media/day-02.jpg` |
| `audio` | An MP3, M4A, or WAV path such as `media/day-03.m4a` |
| `video` | A short MP4 path such as `media/day-05.mp4` |
| `link` | An object with an `https://` URL without login credentials and a non-blank label that tells the recipient what it opens |

Existing `song` entries still display as “Listen to the song.” Use either `song` or `link` for a given day.

For example, you can replace the first few entries with something in this format. Keep the remaining entries in your file and fill them in too.

```json
[
  { "day": 1, "note": "Your own message here" },
  { "day": 2, "photo": "media/day-02.jpg", "note": "Your own caption here" },
  { "day": 3, "audio": "media/day-03.m4a" },
  { "day": 4, "link": { "url": "https://example.com/recipe", "label": "A gingerbread recipe" } },
  { "day": 5, "video": "media/day-05.mp4" }
]
```

Put each referenced photo, voice note, or video in `content/media/`. Paths in the JSON are relative to `content/`, and each file can be up to 10 MiB. You can edit in any order. Day 1 opens on December 1 and day 24 opens on December 24, each at midnight in Italy.

### 3. Validate and build the production bundle

```powershell
uv run --locked python -m advent_tools production
pnpm.cmd build:web production
```

The first command validates the 24 gifts and writes `dist/production/_gifts/`. If it reports an error, fix the indicated entry or file in `content/` and run it again. The second command adds the public pages to `dist/production/`. Both commands run locally. `content/` and `dist/` are ignored by Git.

## Host the six-day sample demo

[Open the hosted demo](https://advent-calendar-demo.winter-doors-7d16ab.workers.dev/) and use **`demo-d072e724cdf8`**, unless you've reset it. This passphrase is for the sample gifts only.

To publish an update to the existing demo, build the bundled sample gifts and publish them:

```powershell
uv run --locked python -m advent_tools sample
pnpm.cmd build:web demo
pnpm.cmd exec wrangler deploy --config wrangler.demo.jsonc --strict
```

Wrangler reads your local files. The existing URL and passphrase carry over, and you can deploy from an uncommitted working tree. If Wrangler asks you to sign in first, run `pnpm.cmd exec wrangler login`.

To reset the hosted demo passphrase, run the command below and enter a new demo-only passphrase at the prompt. Use a private browser session to verify the new passphrase at the same URL.

```powershell
pnpm.cmd exec wrangler secret put CALENDAR_PASSPHRASE --config wrangler.demo.jsonc
```

For a brand-new demo Worker, supply both secrets at first deployment using the same `--secrets-file` method described below, with the demo config and a separate ignored secrets file. To check a published demo, run `uv run --locked python -m advent_tools.demo_check <demo-origin>` or follow the [phone checklist](plans/01-advent-calendar.md#stage-5--six-day-hosted-demo).

## Launch the production calendar

The [production config](wrangler.production.jsonc) publishes to a separate Worker named `advent-calendar`. Keep the same Worker name and Cloudflare account for each update so the recipient's URL stays the same.

1. Choose a new passphrase for the real calendar and save it in your password manager. Generate a separate session signing key with `node -e "console.log(require('node:crypto').randomBytes(32).toString('hex'))"`.
2. Create `.dev.vars.production.json` in the repository folder. Git ignores this file. Fill in the two values locally.

   ```json
   {
     "CALENDAR_PASSPHRASE": "replace-with-your-production-passphrase",
     "SESSION_SIGNING_KEY": "replace-with-the-generated-hex-key"
   }
   ```

3. Build the production bundle as described above. If Wrangler asks you to sign in, run `pnpm.cmd exec wrangler login`. Upload both secrets with the first production deployment:

   ```powershell
   pnpm.cmd exec wrangler deploy --config wrangler.production.jsonc --strict --secrets-file .dev.vars.production.json
   ```

4. Open the production URL printed by Wrangler in a private tab, preferably on a phone. Confirm an incorrect passphrase is rejected and the correct one shows all 24 doors. On November 30 before midnight in Rome, all 24 should be locked. Door 1 opens at midnight on December 1. You can close the terminal once the deployment succeeds.

### Update gifts after launch

Use a short note for each gift you are still preparing. Before that door opens, replace the note or add the new content in `content/gifts.json` and put any new files in `content/media/`. Run each command in order and continue only if it succeeds.

```powershell
uv run --locked python -m advent_tools production
pnpm.cmd build:web production
pnpm.cmd exec wrangler deploy --config wrangler.production.jsonc --strict
```

The recipient can use the same link and passphrase. A gift already open on her screen can be refreshed by reopening the door or reloading the page. Gift updates preserve active sessions when the signing key stays the same. Sessions expire seven days after sign-in.

To change the production passphrase, run `pnpm.cmd exec wrangler secret put CALENDAR_PASSPHRASE --config wrangler.production.jsonc` and enter the replacement when prompted. It applies to future sign-ins. Existing sessions remain valid until their normal expiry while the signing key stays the same.

## Calendar API

| Request | Behavior |
|---|---|
| `POST /api/session` | Send a JSON object with `passphrase`. Success sets a seven-day session cookie and returns `204`. An incorrect passphrase returns `401`. |
| `GET /api/calendar` | Returns the `day`, `releaseDate`, `unlocked`, and `today` values for each scheduled door. |
| `GET /api/doors/:day` | Returns `{ day, gift }` for a released door. Returns `403` before release and `404` for a day outside the schedule. |
| `GET` or `HEAD` on `/api/doors/:day/photo`, `/api/doors/:day/audio`, or `/api/doors/:day/video` | Serves the selected media for a released door. Single byte ranges let the browser seek in audio and video. |

Calendar, gift, and media routes require the session cookie. A released gift provides a protected URL for each photo, audio file, or video it contains. The hosted sample doors release November 25–30. The 24 production doors release December 1–24. Each scheduled release happens at midnight in `Europe/Rome`, and earlier doors stay open. The local preview makes its packaged gifts available immediately.

The hosted sample sets `CALENDAR_SCHEDULE` to `demo`, the final calendar uses `production`, and local Wrangler uses `preview`. Each deployment supplies separate `CALENDAR_PASSPHRASE` and `SESSION_SIGNING_KEY` secrets. Generate each signing key from at least 32 random bytes. A `SIGN_IN_LIMITER` binding allows five sign-in submissions per client IP per minute per Cloudflare location. Use a distinct limiter namespace for each deployment. Keep Worker-first asset routing enabled to protect the internal `/_gifts/` directory.
