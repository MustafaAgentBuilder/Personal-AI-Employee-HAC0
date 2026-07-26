# Credentials Setup Guide — for Mustafa

Follow these two checklists exactly. Total time: ~25 minutes. When you're done you
will have **3 files** in `P:\Hackathon-00\secrets\` and **2 values** to paste into
`.env` — hand nothing to chat; files on disk are enough (and safer).

> First, once: copy `.env.example` to `.env` (`copy .env.example .env` in
> PowerShell) and create the folder `P:\Hackathon-00\secrets\` if it doesn't exist.
> Both are gitignored — they can never reach GitHub.

---

## Part 1 — Gmail (≈15 min) → produces `secrets/gmail_oauth_client.json`

**Which account?** Decide now which inbox the AI Employee manages:

- **Your Workspace email** (`...@tahirgroupofindustries.org`) → in step 4 choose
  **Internal**. Cleanest: no verification, tokens don't expire weekly.
- **A personal `@gmail.com`** → in step 4 choose **External** + Testing mode, and
  add yourself as a test user. ⚠️ Testing-mode refresh tokens expire every 7 days —
  you'll re-run one command weekly (`uv run python -m ai_watchers.gmail_auth`).

**Steps:**

1. Go to **console.cloud.google.com** → sign in with the chosen account.
2. Top bar project dropdown → **New Project** → Name: `AI-Employee` → **Create** →
   wait for the notification → **Select project**.
3. ☰ menu → **APIs & Services → Library** → search **Gmail API** → open it →
   **Enable**.
4. ☰ → **APIs & Services → OAuth consent screen** (Google may call it "Google Auth
   Platform → Branding/Audience"):
   - App name: `AI Employee` · Support email: you · Developer contact: you
   - **User type / Audience:** `Internal` (Workspace) **or** `External` (personal)
   - If External: after saving, find **Test users → + Add users** → add your own
     email → Save. Leave "Publishing status" as **Testing**.
   - Scopes screen: skip — leave empty (our code requests scopes at runtime).
5. ☰ → **APIs & Services → Credentials** → **+ Create credentials → OAuth client
   ID** → Application type: **Desktop app** → Name: `ai-employee-desktop` →
   **Create** → **Download JSON**.
6. Move/rename the downloaded file to exactly:
   `P:\Hackathon-00\secrets\gmail_oauth_client.json`
7. Done for now. Later (Wave 1 gate passed), you'll run
   `cd watchers; uv run python -m ai_watchers.gmail_auth` — a browser opens, you
   click Allow once, and `secrets/gmail_token.json` appears automatically. If you
   see "Google hasn't verified this app": **Advanced → Continue** — that's your own
   Testing-mode app, it's expected and safe.

✅ **Check:** `secrets\gmail_oauth_client.json` exists. Nothing else needed from you.

---

## Part 2 — Facebook Page (≈10 min) → produces 2 files + 2 `.env` values

You need: a Facebook **Page** you admin (posts will go there).

1. Go to **developers.facebook.com** → log in with the Facebook account that
   admins your Page → **Get Started** (accept developer terms if asked).
2. **My Apps → Create App** → choose use case **Other** → app type **Business** →
   App name: `AI-Employee` → **Create App**. (It stays in **Development Mode** —
   perfect: only you can use it, and posting to your own Page works without any
   Meta review.)
3. From the app **Dashboard**, copy the **App ID** → open `P:\Hackathon-00\.env`
   and set: `FB_APP_ID=<paste it>`
4. **App settings → Basic → App secret → Show** (re-enter password) → copy →
   save it as the ONLY contents of the file:
   `P:\Hackathon-00\secrets\fb_app_secret.txt`
5. Your **Page ID**: open your Page on facebook.com → **About** (or
   Settings → Page transparency) → copy the numeric **Page ID** → in `.env` set:
   `FB_PAGE_ID=<paste it>`
6. Short-lived token: go to **developers.facebook.com/tools/explorer**:
   - Top right "Meta App": select `AI-Employee`
   - "User or Page": **Get User Access Token**
   - Permissions box — add these five: `pages_show_list`,
     `pages_manage_posts`, `pages_read_engagement`, `instagram_basic`,
     `instagram_content_publish` (the last two power Instagram posting at Gold)
   - Click **Generate Access Token** → approve the popup (select your Page) →
     copy the long string → save as the ONLY contents of:
     `P:\Hackathon-00\secrets\fb_short_token.txt`
7. Done. In Wave 2, S3's helper (`uv run python mcp/facebook/get_page_token.py`)
   exchanges that short token into a **never-expiring Page token** automatically
   (`secrets/fb_page_token.txt`). ⚠️ The short token dies in ~1 hour — if the
   helper isn't run in time, just repeat step 6 whenever we need it; 60 seconds.

✅ **Check:** `.env` has `FB_APP_ID` + `FB_PAGE_ID`; `secrets\` has
`fb_app_secret.txt` (+ `fb_short_token.txt`, refreshable anytime).

---

## Part 3 — Look ahead (nothing to do today)

- **Wave 3 (Odoo):** you'll need **Docker Desktop** (with WSL2). Check:
  `docker --version` in PowerShell. If missing, install from docker.com — flag it
  in the S0 tab and we'll schedule it before Wave 3.
- **Wave 4 (Cloud):** an **Oracle Cloud Free Tier** account (or any free VM). We'll
  do this together when Wave 4 opens.
- **Never** put any of these values inside `AI_Employee_Vault/` or paste them into
  chat — file paths above are exactly where the code looks (see `.env.example`).
