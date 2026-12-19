# Guess Chat Bot

A Discord bot that scans a submissions channel for **GUESS CHAT** rounds, generates two Google Slides presentations (named and anonymous) from a template deck, and posts the links in a results channel.

---

## Overview

When a mod updates the submissions channel description to `Current Guess Chat: <topic>`, the bot detects the new topic and posts a `GUESS CHAT <topic>` announcement. Players reply with their `SUBMISSION <text>` messages (optionally attaching images). The bot:

1. Finds the latest marker and collects all submissions after it.
2. Copies a Google Slides template twice — one **named** deck (answers revealed) and one **anonymous** deck (for guessing).
3. Fills each deck with one slide per submission, inserting the player's answer and any images.
4. Shares both decks publicly ("anyone with the link can view").
5. Posts a summary message in the results channel with the anonymous link and the named link.

---

## Features

- **Round detection** — detects new rounds by tracking the marker message ID in `state.json`.
- **Channel-description announcement** — reads the channel description for the current topic and posts a `GUESS CHAT` marker automatically.
- **Announcement override** — set `MARKER_MESSAGE_ID` (or the `marker_message_id` workflow input) to point the bot at an announcement someone else posted; the bot adopts that message as the round marker instead of posting its own. See [Announcement Override](#announcement-override).
- **Manually added slides are listed** — the submitter list in the results message is read back off the **named** deck as well as from Discord, so slides added by hand (mod extras, submissions relayed from elsewhere) appear alongside the rest.
- **Mod channel confirmation** — after posting a new announcement, sends a confirmation to the mod channel with `@Mods`, the new theme, a link to the posted message, and asks whether there are any extras to add.
- **Friday reminder** — if the topic hasn't changed by the Friday run, sends a reminder to the mod channel asking if there's a new guess chat this week.
- **Error routing** — processing errors (e.g. image upload failures) are grouped into a single message in the mod channel when configured, falling back to the results channel.
- **Image support** — Discord attachment images (up to four) are re-uploaded to Google Drive (to avoid CDN link expiration) and placed on the slide at their natural shape.
- **Space-filling layout** — each slide's text and media are sized to fill the deck's actual page. The bot tries text beside or above the media and keeps the split that best balances big pictures against readable text (up to 54pt, preferring whole lines over wrapped list items). Images are packed into whichever rows or columns cover the most space at similar sizes.
- **YouTube video embedding** — YouTube links in submissions are detected and embedded as playable 16:9 videos on the slide (first video only; used when no image attachments are present).
- **Clickable hyperlinks** — URLs in submission text are automatically converted to clickable hyperlinks on the slides.
- **Markdown-tolerant detection** — `GUESS CHAT` and `SUBMISSION` prefixes are recognised even with leading markdown formatting (headings, bold, italic), e.g. `# GUESS CHAT` or `**SUBMISSION**`.
- **Display name resolution** — the bot fetches each submitter's guild member profile to use their server nickname (`display_name`) instead of their username.
- **Shuffled, numbered slides** — slides are shuffled (in the same order for both decks) so the order doesn't reveal who posted first, and numbered (`#7 — Answer:` anonymous, `#7 — Answer: Sam` named) so chat can refer to them while guessing.
- **Incremental updates** — if the bot runs again in the same round, it adds only the new submissions, each at a random position, and renumbers the decks. Numbers can therefore shift if submissions arrive after the decks have been shared.
- **Duplicate prevention** — processed message IDs are stored in state, and only each player's latest submission is kept (matched by Discord user ID, so a nickname change doesn't count as a new player). If someone resubmits after their slide has been built, that slide is updated in place in both decks, keeping its number and position. If the earlier slide can't be found, the new one is added and the mods are told to remove the old one.
- **Auto-posting** — posts results directly to a Discord channel.
- **API retry with backoff** — transient Google API errors (429, 500, 503) are retried with exponential backoff.
- **Scheduled runs** — GitHub Actions triggers every Friday at 11:30 AM UK time (handles BST/GMT automatically).
- **Manual trigger** — run from the GitHub Actions UI with an optional `force_reset` to start a fresh round.
- **Discord slash commands** *(optional)* — a small Vercel-hosted interactions endpoint gives mods `/guesschat preview`, `announce`, `time`, `marker`, `run` and `status` without leaving Discord. See [Slash Commands (Vercel)](#slash-commands-vercel).
- **Fun facts generation** *(optional)* — uses Google Gemini to generate 3–5 fun bullet points about submission commonalities, outliers, and patterns. Inserted into the `{{FUNFACTS}}` placeholder on the title slide. Enabled by setting the `GEMINI_API_KEY` environment variable; disabled (placeholder cleared) when the key is absent.
- **Automatic GitHub issue creation** *(optional)* — when an unhandled exception occurs during a bot run, a GitHub issue is automatically created with the traceback, bot mode, and timestamp. Duplicate issues are detected and skipped. Enabled by setting `GITHUB_TOKEN` and `GITHUB_REPOSITORY` environment variables (both are automatically available in GitHub Actions).
- **Copilot auto-fix** *(optional)* — when `COPILOT_ASSIGN_TOKEN` is set, new error issues that look like code bugs are assigned to Copilot's coding agent, which opens a fix pull request for review. Credential, rate-limit (429), Google 5xx, Discord 5xx and network errors are left for a person, with a note in the issue saying why. Copilot is told to treat the traceback as data, not instructions, since it can contain text from Discord users. See [Copilot Auto-Fix](#copilot-auto-fix).

---

## How the Game Works

1. A mod updates the submissions channel description to `Current Guess Chat: <topic>` (e.g. `Current Guess Chat: DnD Characters`).
2. The bot detects the new topic and posts a `GUESS CHAT <topic>` announcement in the submissions channel.
3. The bot sends a confirmation message to the mod channel with `@Mods`, the new theme, a link to the posted message, and asks if there are any extras to add.
4. Players reply with `SUBMISSION <their answer>`, optionally attaching images.
5. The bot runs on Friday and generates the two decks.
6. The results channel receives a message with:
   - A link to the **anonymous** deck (everyone can guess).
   - A link to the **named** deck (answers revealed).
7. If the channel description hasn't changed by Friday, the bot sends a reminder to the mod channel.

---

## Prerequisites

- **Python 3.10+**
- A **Discord bot** with the Message Content intent enabled.
- A **Google Cloud project** with the Slides API and Drive API enabled.
- An **OAuth2 Desktop App** client ID with a refresh token (see setup below).

---

## Setup

### Discord Bot

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and create a new application.
2. Navigate to **Bot**, enable **Message Content Intent** under *Privileged Gateway Intents*.
3. Under **OAuth2 → URL Generator**, select scopes: `bot` only.
4. Select permissions: `View Channels`, `Read Message History`, `Send Messages`.
5. Use the generated URL to invite the bot to your server.
6. Copy the bot token — this is your `DISCORD_TOKEN`.
7. Enable **Developer Mode** in Discord (User Settings → Advanced), then right-click the submissions channel and results channel to copy their IDs (`DISCORD_CHANNEL_ID` and `DISCORD_RESULTS_CHANNEL_ID`).

### Google Cloud

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. Enable the **Google Slides API** and **Google Drive API**.

#### OAuth2 User Credentials

3. Go to **APIs & Services → OAuth consent screen**, configure it (External type), and add your Google account as a test user.
4. Go to **APIs & Services → Credentials**, click **Create Credentials → OAuth client ID**, choose **Desktop app**, and download the JSON as `oauth_client.json`.
5. Generate a refresh token by running an OAuth flow (e.g. using `google-auth-oauthlib`'s `InstalledAppFlow`) with the scopes `https://www.googleapis.com/auth/presentations` and `https://www.googleapis.com/auth/drive`. Save the resulting token JSON (containing `client_id`, `client_secret`, `refresh_token`, and `token_uri`) as `oauth_token.json`.
6. Create a folder in Google Drive to store the generated decks. Note the folder ID from the URL (`DRIVE_FOLDER_ID`).

> **Note:** Publish the OAuth consent screen (**In production**, not **Testing**). Refresh tokens for apps left in "Testing" expire after 7 days; published apps issue tokens that do not expire on a timer. If you see `RefreshError: Token has been expired or revoked`, check the consent screen is still published, then re-run the OAuth flow and update the `GOOGLE_OAUTH_TOKEN` secret.

### Gemini API Key *(optional — for fun facts generation)*

The bot can automatically generate fun facts about each round's submissions using the **Google Gemini** LLM. This feature is **optional** — if no key is set, the `{{FUNFACTS}}` placeholder is simply cleared.

1. Go to [Google AI Studio](https://aistudio.google.com/apikey).
2. Sign in with your Google account.
3. Click **Create API key** and select (or create) a Google Cloud project.
4. Copy the generated key — this is your `GEMINI_API_KEY`.
5. Add it as a GitHub Actions secret (see [GitHub Secrets](#github-secrets) below) or to your `.env` file for local runs.

> **Cost:** The Gemini API free tier allows **15 requests per minute** and **1,500 requests per day** for Gemini Flash (the bot uses the `gemini-flash-latest` alias) — more than enough for this bot, which makes one request per round. There is no charge unless you explicitly upgrade to a paid plan. See the [Gemini API pricing page](https://ai.google.dev/pricing) for current limits.

### Template Deck

1. Create a new Google Slides presentation with **3 slides**:
   - **Slide 1 (Title)**: add a text box containing `{{TOPIC}}` — this will be replaced with the round topic. Optionally add a text box containing `{{FUNFACTS}}` — this will be filled with LLM-generated fun facts about the submissions (requires `GEMINI_API_KEY`; cleared if the feature is disabled).
   - **Slide 2 (Submission template)**: add text boxes containing `{{AUTHOR}}` and `{{BODY}}` — these are replaced for each submission; this slide is duplicated once per submission. Place `{{AUTHOR}}` at the top: everything below it is laid out by the bot, so the `{{BODY}}` box's position, size and font size are overridden (its font family and colour are kept). Any page size works.
   - **Slide 3 (End)**: a static closing slide — no modifications.
2. The presentation should already be accessible under your Google account (the one used for OAuth).
3. Copy the presentation ID from the URL (`TEMPLATE_DECK_ID`).

### GitHub Repository Setup

Push all the files to your repository:

```
guess-chat-bot/
├── .env.example
├── .gitignore
├── .github/
│   └── workflows/
│       └── weekly-slides.yml
├── README.md
├── requirements.txt
├── weekly_slides_bot.py
└── oauth_token.json        ← not committed (in .gitignore)
```

### GitHub Secrets

Add the following secrets to your repository (**Settings → Secrets and variables → Actions**):

| Secret | Description |
|---|---|
| `DISCORD_TOKEN` | Discord bot token |
| `DISCORD_CHANNEL_ID` | Submissions channel ID |
| `DISCORD_RESULTS_CHANNEL_ID` | Results channel ID |
| `DISCORD_MOD_CHANNEL_ID` | *(optional)* Mod channel ID — used for confirmations, reminders, and error notifications |
| `DISCORD_STRIM_CHANNEL_ID` | *(optional)* Stream channel ID — where `strim` mode posts the decks |
| `DRIVE_FOLDER_ID` | Google Drive folder ID for generated decks |
| `TEMPLATE_DECK_ID` | Google Slides template presentation ID |
| `GOOGLE_OAUTH_TOKEN` | OAuth2 token JSON with `client_id`, `client_secret`, `refresh_token`, and `token_uri` |
| `GEMINI_API_KEY` | *(optional)* Google Gemini API key — enables automatic fun facts generation on the title slide |
| `COPILOT_ASSIGN_TOKEN` | *(optional)* Personal access token used to assign error issues to Copilot's coding agent — see [Copilot Auto-Fix](#copilot-auto-fix) |

The following environment variables are set automatically by the workflow or have sensible defaults. Override them in `.env` when running locally:

| Variable | Default | Description |
|---|---|---|
| `BOT_MODE` | `slides` | `slides` to generate decks, `announce` to post the GUESS CHAT marker and mod confirmation, `strim` to generate decks and post them to the stream channel |
| `MARKER_MESSAGE_ID` | *(empty)* | Message ID to use as the round's `GUESS CHAT` announcement instead of the bot's own — see [Announcement Override](#announcement-override) |
| `MOD_ROLE_NAME` | `Mod` | Discord role name used to identify moderators |
| `GITHUB_TOKEN` | *(set by Actions)* | GitHub token — enables automatic issue creation on unhandled errors |
| `GITHUB_REPOSITORY` | *(set by Actions)* | Repository in `owner/repo` format — used with `GITHUB_TOKEN` for issue creation |

### Copilot Auto-Fix

Error issues can be handed straight to Copilot's coding agent, so a failed run turns into a fix pull request waiting for review. The Actions `GITHUB_TOKEN` can't assign Copilot, so this needs a user token:

1. Make sure Copilot coding agent is enabled for your account and this repository.
2. Create a fine-grained personal access token for this repository with **Metadata: read** and **Actions, Contents, Issues, Pull requests: read and write**.
3. Add it as the `COPILOT_ASSIGN_TOKEN` Actions secret.

If the token is missing, the error isn't code-fixable, or GitHub doesn't add Copilot (e.g. the agent isn't enabled), the bot falls back to self-assigning the issue as before and logs why.

---

## How to Run

### Automatic (Scheduled)

The workflow runs every **Friday at 11:30 AM UK time** (slides mode) and again at **6:00 PM UK time** (announce mode). Preview runs on **Monday and Thursday at 9:00 PM UK time** send results to the mod channel. Two cron expressions per mode handle the clocks-change:

- `30 10 * * 5` — 10:30 UTC = 11:30 BST (slides, summer)
- `30 11 * * 5` — 11:30 UTC = 11:30 GMT (slides, winter)
- `0 17 * * 5` — 17:00 UTC = 18:00 BST (announce, summer)
- `0 18 * * 5` — 18:00 UTC = 18:00 GMT (announce, winter)
- `0 20 * * 1` — 20:00 UTC = 21:00 BST (Monday preview, summer)
- `0 21 * * 1` — 21:00 UTC = 21:00 GMT (Monday preview, winter)
- `0 20 * * 4` — 20:00 UTC = 21:00 BST (Thursday preview, summer)
- `0 21 * * 4` — 21:00 UTC = 21:00 GMT (Thursday preview, winter)

At the start of each run the workflow reads the current UK time and sets the appropriate mode, skipping the run for any other time to prevent double-runs during DST change weekends.

> **Why doesn't the bot run exactly at the given times?**
> GitHub Actions scheduled workflows are not guaranteed to start at the exact cron time — jobs can be delayed by minutes to (rarely) tens of minutes during periods of high runner demand. The slides cron fires at `:30` past the hour, so even a modest delay can push the clock past the hour boundary (e.g., 11:30 BST → 12:05 BST). To keep the bot running despite such delays the DST guard accepts **UK hour 11 or UK hour 12 with minute < 30** for slides mode. This 30-minute grace window still correctly rejects the "wrong" DST-transition cron, which always fires at `:30` past the *next* hour (12:30 BST/GMT). The announce and preview crons fire at `:00`, so any delay up to 59 minutes stays within the expected UK hour and no extra tolerance is needed.

### Manual Trigger

1. Go to **Actions → Weekly Slides** in GitHub.
2. Click **Run workflow**.
3. The default mode is **preview**, which sends results to the mod channel for testing.
4. Set `force_reset` to `true` to wipe saved state and create brand-new decks even if the marker hasn't changed.
5. Set `marker_message_id` to adopt an announcement someone else posted — see [Announcement Override](#announcement-override).

### On Demand (Discord)

With the optional [slash commands](#slash-commands-vercel) deployed, mods can run `/guesschat preview` in Discord instead of opening the Actions UI.

### Running Locally

```bash
# Copy and fill in values
cp .env.example .env
# (edit .env with real values)

# Export env vars
export $(grep -v '^#' .env | xargs)

# Run
python weekly_slides_bot.py
```

---

## State Persistence

State is stored in `state.json` (excluded from the main branch by `.gitignore`) and persisted across runs on an **orphan `state` branch** in the same repository.

The workflow:
1. Fetches `state.json` from the `state` branch before running.
2. Runs the bot (which may update `state.json`).
3. Commits the updated `state.json` back to the `state` branch.

`state.json` contains:

```json
{
  "marker_id": "1234567890123456789",
  "topic": "DnD Characters",
  "named_pres_id": "abc123...",
  "anon_pres_id":  "xyz789...",
  "processed_ids": ["111", "222", "333"],
  "last_announced_topic": "DnD Characters",
  "marker_override_id": "9876543210987654321"
}
```

`marker_override_id` is only present when an [announcement override](#announcement-override) is in effect.

To reset state manually, delete or empty `state.json` on the `state` branch, or trigger the workflow with `force_reset = true`.

---

## Round Detection Logic

| Scenario | Behaviour |
|---|---|
| `MARKER_MESSAGE_ID` set (or saved in state) | That message is the marker; no history scan |
| New `GUESS CHAT` marker (different ID) | Creates fresh decks, resets processed IDs |
| Same marker + new `SUBMISSION` messages | Appends new slides to existing decks |
| Same marker + no new submissions | Exits early, nothing posted (in **preview** mode the existing deck links are still posted to the mod channel) |
| No `GUESS CHAT` marker found | Exits early, nothing posted |

---

## Slash Commands (Vercel)

An optional HTTP interactions endpoint in [`vercel/`](vercel/) lets mods drive the bot from Discord instead of the GitHub Actions UI.

### How it fits together

```
/guesschat preview
        │
        ▼
Discord ──signed POST──▶ Vercel function ──workflow_dispatch──▶ GitHub Actions
        ◀── "▶️ Started …" ──┘                                        │
        ◀────────────── results message ──────────────────────────────┘
```

Discord requires a reply within **3 seconds** and a deck build takes minutes, so the function does no work of its own: it verifies the request, triggers the workflow, and confirms. The workflow posts the results exactly as it does for a scheduled run.

**This does not make the bot a gateway bot.** It cannot react to messages as they are posted, and round detection still happens when the workflow runs. Only a persistently-connected host can do that.

### Commands

| Command | Effect |
|---|---|
| `/guesschat preview` | Rebuild the decks and post to the mod channel |
| `/guesschat announce` | Post the `GUESS CHAT` announcement to the submissions channel (pings `@everyone`) |
| `/guesschat time` | Guess chat time — generate the slides and post them to the stream channel |
| `/guesschat marker message_id:<id> [mode]` | Adopt an announcement someone else posted — see [Announcement Override](#announcement-override) |
| `/guesschat run mode:<mode> [marker_message_id] [force_reset]` | Full control over every workflow input |
| `/guesschat status` | Current round, deadline, who has submitted, last run, marker and deck links (private reply) |

The reply to a run command ends with a `⏳ Running…` line. When the run finishes, the bot replaces it with the outcome (e.g. `✅ Announced …` or `❌ The run failed …`) and a link to the run log. Discord only allows this within 15 minutes of the command, so a run that waits longer in the queue leaves the reply as it was. The interaction token travels as a workflow input. The bot reads it straight from the event payload and masks it, so it never shows up in this public repo's Actions logs.

Access is restricted two ways: the command is registered with `default_member_permissions` = `MANAGE_GUILD` so Discord hides it from non-mods, and the endpoint independently re-checks the guild ID and (optionally) a mod role ID, because the URL is public.

### Setup

1. **Deploy.** Create a Vercel project from this repo and set **Root Directory** to `vercel`. This matters — it keeps the function's dependencies (just PyNaCl) separate from the bot's, so cold starts stay fast.

2. **Create a GitHub token** — a fine-grained PAT scoped to this repository with **Actions: read and write** (to trigger the workflow) and **Contents: read** (so `/guesschat status` can read `state.json` from the `state` branch).

3. **Set the Vercel environment variables:**

   | Variable | Description |
   |---|---|
   | `DISCORD_PUBLIC_KEY` | Developer Portal → General Information → Public Key |
   | `DISCORD_GUILD_ID` | Your server's ID — commands from anywhere else are refused |
   | `DISCORD_MOD_ROLE_ID` | *(optional)* Role ID the invoker must hold |
   | `GH_DISPATCH_TOKEN` | The PAT from step 2 |
   | `GITHUB_REPOSITORY` | `owner/repo` |
   | `GITHUB_WORKFLOW_FILE` | *(optional)* Defaults to `weekly-slides.yml` |
   | `GITHUB_REF` | *(optional)* Branch to run from, defaults to `main` |

4. **Point Discord at it.** Developer Portal → General Information → **Interactions Endpoint URL** → `https://<your-project>.vercel.app/api/interactions`. Discord sends a signed PING and several deliberately-invalid probes when you save; the endpoint answers `200`/`401` accordingly. Saving fails if any env var is wrong.

5. **Register the commands** (once, and again whenever they change):

   ```bash
   cd vercel
   export DISCORD_APPLICATION_ID=...   # Developer Portal → General Information
   export DISCORD_TOKEN=...            # the bot token
   export DISCORD_GUILD_ID=...
   python register_commands.py         # --clear removes them again
   ```

   These are guild commands, so they appear immediately rather than taking up to an hour to propagate.

`GET /api/interactions` returns `{"status": "ok"}` for uptime monitoring.

### Cost

Vercel's Hobby plan is free for non-commercial use, and this endpoint is a handful of invocations per week. The heavy lifting stays on GitHub Actions, so nothing here approaches a paid tier.

---

## Announcement Override

Sometimes a round gets announced by a person rather than by the bot. Pointing the bot at that message keeps the round working without a duplicate announcement.

1. Enable **Developer Mode** in Discord, right-click the announcement message and **Copy Message ID**.
2. Go to **Actions → Weekly Slides → Run workflow** and paste the ID into **`marker_message_id`**. (Locally, set `MARKER_MESSAGE_ID` in `.env`.)

What each mode does with it:

| Mode | Behaviour |
|---|---|
| `announce` / `test_announce` | Posts **no** announcement. Adopts the given message, records its topic as `last_announced_topic`, and tells the mod channel which message it adopted. |
| `slides` / `preview` / `test_slides` | Skips the history scan and builds the decks from the given message, collecting every `SUBMISSION` posted after it. |

Notes:

- The override is saved to state as `marker_override_id`, so the rest of the round's scheduled runs keep using it without re-entering the ID. It is cleared automatically the next time the bot posts its own announcement (or by `force_reset`).
- The message does not have to be worded like the bot's announcement. When it does not start with `GUESS CHAT`, the topic is taken from the `Current Guess Chat: <topic>` channel description instead.
- The message must live in the submissions channel (`DISCORD_CHANNEL_ID`). If it cannot be fetched, `announce` mode does nothing and the slides modes log a warning and fall back to the normal history scan.

---

## Discord Results Message Format

```
## Guess Chat — DnD Characters

**Questions (anonymous):** https://docs.google.com/presentation/d/.../edit?usp=sharing
**Answers:** ||https://docs.google.com/presentation/d/.../edit?usp=sharing||

**Submissions (4):**
  • Alice
  • Bob
  • Charlie
  • Diana
```

The count and the names are the union of the Discord submitters and the names read off the **named** deck, so slides added by hand are included.

---

## DST / Timezone Handling

The UK observes **BST (UTC+1)** from late March to late October and **GMT (UTC+0)** otherwise. GitHub Actions cron uses UTC, so two cron triggers per mode are used:

- **Slides — Summer**: `30 10 * * 5` fires at 10:30 UTC = 11:30 BST.
- **Slides — Winter**: `30 11 * * 5` fires at 11:30 UTC = 11:30 GMT.
- **Announce — Summer**: `0 17 * * 5` fires at 17:00 UTC = 18:00 BST.
- **Announce — Winter**: `0 18 * * 5` fires at 18:00 UTC = 18:00 GMT.
- **Preview (Mon) — Summer**: `0 20 * * 1` fires at 20:00 UTC = 21:00 BST.
- **Preview (Mon) — Winter**: `0 21 * * 1` fires at 21:00 UTC = 21:00 GMT.
- **Preview (Thu) — Summer**: `0 20 * * 4` fires at 20:00 UTC = 21:00 BST.
- **Preview (Thu) — Winter**: `0 21 * * 4` fires at 21:00 UTC = 21:00 GMT.

On clocks-change days, both crons for the same mode fire. The DST guard at the start of the job reads `TZ='Europe/London' date +%H` and `+%M` and applies the following logic:

| Condition | Action |
|---|---|
| UK hour = 11, **or** UK hour = 12 and minute < 30 | Run in **slides** mode |
| UK hour = 18 | Run in **announce** mode |
| UK hour = 21 | Run in **preview** mode |
| Anything else | Skip (log "skipping this scheduled run") |

The slides guard uses a 30-minute grace window (12:00–12:29 UK) to survive GitHub Actions scheduling delays. The "wrong" DST-transition cron for slides always lands at exactly `:30` past the next hour, so it is still rejected (12:30 BST or 12:30 GMT fails `minute < 30`). Announce and preview crons fire at `:00`, so any delay under 60 minutes stays within the expected hour without needing an extra buffer.

---

## Cost

Running on GitHub Actions free tier: **$0/month**. Each run takes under a minute. The optional Gemini fun-facts feature uses the free tier of the Gemini API (up to 1,500 requests/day for Gemini Flash), so there is no additional cost.

---

## Testing

Run the test suite with:

```bash
pip install -r requirements.txt -r vercel/requirements.txt pytest pytest-asyncio
pytest tests/
```

Tests use `unittest.mock` (`MagicMock`, `AsyncMock`, `patch`) to mock all Discord, Google and GitHub API calls — no real credentials are needed. `vercel/requirements.txt` is needed for `test_interactions.py`, which signs real Ed25519 payloads to exercise the signature check.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| Bot can't find the channel | Ensure Message Content Intent is enabled and the bot has been invited with `View Channels` + `Read Message History` permissions |
| `KeyError: DISCORD_TOKEN` | Set the required environment variable or GitHub secret |
| Google API 403 error | Make sure your Google account has Editor access to both the template deck and the Drive folder, and that the OAuth token has the correct scopes |
| Template slide not found | Ensure Slide 2 of the template contains the text `{{AUTHOR}}` in a text box |
| Images not appearing | Discord CDN links expire; the bot re-uploads images to Drive — check the OAuth token has Drive write access |
| Double-run on DST change | The DST guard handles this; check the workflow logs for "skipping this scheduled run" |
| Bot skipped due to runner delay | The slides guard tolerates up to 30 min of GitHub Actions delay (accepts UK 12:00–12:29); if a run was still skipped, trigger it manually via **Actions → Run workflow** |
| State branch missing | It is created automatically on the first successful run |
| `RefreshError: Token has been expired or revoked` | Check the OAuth consent screen is still **In production** (tokens for apps in "Testing" expire after 7 days), then re-run the OAuth consent flow and update the `GOOGLE_OAUTH_TOKEN` secret. When `GITHUB_TOKEN` and `GITHUB_REPOSITORY` are set, the bot automatically creates a GitHub issue for this error |

---

## Security Notes

- `oauth_client.json`, `oauth_token.json`, and `.env` are excluded by `.gitignore` and must never be committed.
- Google access uses OAuth2 with your personal account, granting only the scopes authorised during the OAuth consent flow.
- Generated presentations are shared as "anyone with the link can view" — they are not indexed or searchable.
- All secrets are stored as GitHub Actions secrets and never echoed in logs.

---

## File Structure

```
guess-chat-bot/
├── .env.example                        # Environment variable template
├── .gitignore                          # Excludes secrets, state, build artifacts
├── .github/
│   └── workflows/
│       └── weekly-slides.yml           # GitHub Actions scheduled workflow
├── README.md                           # This file
├── requirements.txt                    # Python dependencies
├── tests/                              # pytest test suite
│   ├── test_cleanup.py
│   ├── test_deck_authors.py
│   ├── test_display_name.py
│   ├── test_error_notifications.py
│   ├── test_execute_retry.py
│   ├── test_hyperlinks.py
│   ├── test_image_handling.py
│   ├── test_image_insert_error.py
│   ├── test_interactions.py
│   ├── test_markdown_detection.py
│   ├── test_marker_override.py
│   ├── test_mod_channel.py
│   ├── test_rate_limit.py
│   ├── test_strim_mode.py
│   ├── test_thread_offload.py
│   └── test_youtube.py
├── vercel/                             # Discord slash-command front end (optional)
│   ├── api/
│   │   └── interactions.py             # HTTP interactions endpoint
│   ├── register_commands.py            # One-off slash command registration
│   ├── requirements.txt                # PyNaCl only — kept apart from the bot's deps
│   └── vercel.json
└── weekly_slides_bot.py                # Main bot script
```
