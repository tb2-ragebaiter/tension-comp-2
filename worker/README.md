# In-browser "Pull my logbook" — Cloudflare Worker

This folder adds a serverless pull proxy so each climber can enter their
Tension username and password on the comp site and have their CSV fetched
and committed to `data/` automatically.

**Nothing you do here costs money.** The Worker lives on Cloudflare's free
plan (100,000 requests/day, 10 ms CPU per request); a friend-group comp
uses a few requests per day.

## One-time setup

Everything below runs on your Mac in Terminal. The repo root is
`~/tension-comp` throughout; adjust if yours is somewhere else.

### 1. Make a free Cloudflare account

- Go to https://dash.cloudflare.com/sign-up — email + password, no card.
- Confirm the verification email. That's it; you're in the free tier.

### 2. Install the Cloudflare CLI (`wrangler`)

```
brew install node          # if you don't already have node
npm install -g wrangler
wrangler login             # opens a browser tab, click Allow
```

### 3. Create the D1 (SQLite) database that holds the climb catalog

```
cd ~/tension-comp/worker
wrangler d1 create tension-catalog
```

The output includes a `database_id = "xxxxxxxx-..."`. Open `wrangler.toml`
in a text editor and paste that UUID over `PASTE_YOUR_D1_UUID_HERE`.

### 4. Build and import the climb catalog

You already have a BoardLib-synced `tension.sqlite3` on your Mac from
the daily pull setup (`~/Desktop/tension-comp/tension.sqlite3`). The
script here extracts just the three tables the Worker needs:

```
python3 scripts/build-catalog.py ~/Desktop/tension-comp/tension.sqlite3 > catalog.sql
wrangler d1 execute tension-catalog --remote --file=catalog.sql
```

That ships ~20,000 climbs' names + grades to D1 once. Refresh it every
few months by re-running those two lines; new climbs added to Tension in
the meantime will then appear with their correct name.

### 5. Create a GitHub token the Worker uses to commit CSVs

- Open https://github.com/settings/personal-access-tokens
- **Generate new token → Fine-grained personal access token**
- Name: `tension-comp-pull`
- Expiration: 1 year is fine
- Resource owner: your account (`tb2-ragebaiter`)
- Repository access: **Only select repositories** → pick `tension-comp-2`
- Permissions → Repository permissions → **Contents: Read and write**
- Generate, copy the token (starts with `github_pat_…`)

Hand the token to the Worker:
```
wrangler secret put GH_TOKEN
# paste the token, press enter
```

### 6. Deploy

```
wrangler deploy
```

This prints a URL like `https://tension-pull.<your-cf-handle>.workers.dev`.
Copy it.

### 7. Point the site at the Worker

Open `../index.html`, search for `WORKER_URL`, and replace the empty string
with your Worker URL. Commit and push:

```
cd ~/tension-comp
git add .
git commit -m "Wire up the pull-logbook form"
git push
```

Within a minute the Pages site has the new form.

## How a friend uses it

1. Opens the comp site in Safari/Chrome.
2. Clicks **Pull my logbook**.
3. Types their Tension username (or email), password, and display name.
4. Hits submit. The spinner runs for 10–30 seconds while the Worker
   signs in, fetches their logbook, and commits the CSV to the repo.
5. On success, reloads the page. Their scores show up in the yearly
   leaderboard and monthly Chad/Chud.

Credentials never persist anywhere — the Worker holds them in memory for
one request and discards them. The form never saves them in the browser.

## Updating the schedule

If you want friends' logbooks to auto-refresh (not just when they open the
site), add a cron trigger to `wrangler.toml`:

```toml
[triggers]
crons = ["5 15 * * *"]   # 9:05 AM America/Denver (UTC-7 in winter)
```

That fires once a day. You'd also add a scheduled handler to `worker.js`
that iterates the climbers in manifest.json and re-pulls each — ask Claude
if you want that bit added.
