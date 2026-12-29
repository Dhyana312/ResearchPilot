# ResearchPilot Authentication & Google OAuth 2.0 Setup Guide

ResearchPilot supports two secure, real authentication methods:

1. **Email & Password** — built-in, ready immediately out of the box using **salted `bcrypt` (cost 12)** password hashing and **SHA-256 hashed persistent server-side sessions** stored in SQLite (`users`, `user_sessions`, `password_reset_tokens`).
2. **Google OAuth 2.0** — real server-side Authorization Code flow with single-use DB-backed CSRF `state` verification (`oauth_states`). Client secrets are never sent to browser JavaScript.

---

## 1. Google Cloud Console Configuration

1. Go to https://console.cloud.google.com/ and create (or select) a project, e.g. **ResearchPilot**.
2. Open **APIs & Services → OAuth consent screen**:
   - Choose **External** (or **Internal** for Google Workspace).
   - Enter App name: `ResearchPilot`, support email, and developer contact email.
   - Add scopes: `openid`, `email`, `profile`.
   - While in *Testing* mode, add your Gmail address(es) under **Test users**.
3. Open **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Web application**.
   - Name: `ResearchPilot Local`.
   - **Authorized JavaScript origins**:
     - `http://localhost:8501`
   - **Authorized redirect URIs**:
     - `http://localhost:8501` (exact match with `GOOGLE_REDIRECT_URI` below)
     - For production, add your HTTPS app URL (e.g. `https://your-domain.com`).
4. Copy the generated **Client ID** and **Client Secret**.

---

## 2. Store Secrets Securely

### Option A: Root `.env` file (recommended for local runs)
Add these keys to your existing `.env` (already git-ignored):

```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8501

# Optional session duration settings
AUTH_SESSION_DAYS=30
AUTH_SHORT_SESSION_HOURS=24
```

### Option B: Streamlit Secrets (`.streamlit/secrets.toml`)
For Streamlit Community Cloud or production secrets:

```toml
[google_oauth]
client_id = "your-client-id.apps.googleusercontent.com"
client_secret = "your-client-secret"
redirect_uri = "https://your-domain.com"
```

---

## 3. Optional SMTP Setup (Password Reset Emails)

Without SMTP configured, Forgot Password still works locally by issuing a single-use 30-minute reset code directly in the UI. To email reset codes instead, add to `.env`:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM_EMAIL=your-email@gmail.com
```

---

## 4. Optional Supabase Google Auth + Row Level Security

If migrating from local SQLite to **Supabase** in the future:
1. Create a Supabase project and enable **Authentication → Providers → Google**, pasting the Google Client ID & Secret and adding Supabase's callback URL (`https://<project-ref>.supabase.co/auth/v1/callback`) to Google Cloud Console.
2. Enable Row Level Security (RLS) on `papers`, `notebooks`, `paper_comparisons`, `literature_reviews`, and `research_activities` with:
   ```sql
   CREATE POLICY "Users access only own records"
   ON papers FOR ALL
   USING (auth.uid()::text = user_id::text);
   ```

---

## 5. Claiming Existing Pre-Auth Research Data

Existing research papers and notebooks created before authentication was enabled remain safely untouched in SQLite (`user_id IS NULL`). After signing in, open **System → Settings → Account & Profile** and click **Import Legacy Workspace Data** to attach those existing records to your account.
