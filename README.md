# Islamic Wedding Invitation — Private Streamlit App

A mobile-friendly invitation with server-verified guest access, an admin guest allowlist, access history, and editable bride/groom family names.

## 1. Project files

```text
wedding_invitation_streamlit/
├── app.py
├── wedding_invitation.html
├── supabase_setup.sql
├── requirements.txt
└── assets/
    └── wedding-music.mp3   # optional
```

## 2. Configure Supabase

1. Create/open your Supabase project.
2. Open **SQL Editor** and run the complete contents of `supabase_setup.sql`.
3. Open **Project Settings → API** (or API Keys).
4. Copy the Project URL and the `service_role` / secret key. Never put the service-role key in HTML, JavaScript, GitHub, or a public client app.

## 3. Configure Streamlit secrets

For local development, create `.streamlit/secrets.toml` beside `app.py`:

```toml
SUPABASE_URL = "https://YOUR-PROJECT.supabase.co"
SUPABASE_SERVICE_ROLE_KEY = "YOUR-SUPABASE-SERVICE-ROLE-KEY"
ADMIN_PASSWORD = "use-a-long-unique-admin-password"
```

Add `.streamlit/secrets.toml` to `.gitignore`. For Streamlit Community Cloud, open **App → Settings → Secrets** and add the same three values there.

Do not commit secrets or share the service-role key. Rotate it immediately if it is ever exposed.

## 4. Install and run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 5. Use the admin dashboard

Open your app URL with `?admin=1`, for example:

```text
https://YOUR-APP.streamlit.app/?admin=1
```

Sign in using `ADMIN_PASSWORD`.

- **Guest access:** add guests, issue a unique invitation code, deactivate/reactivate access, edit names, or delete a guest.
- **Wedding & family details:** update bride, bride's father, bride's mother, groom, groom's father, and groom's mother.
- **Access history:** review successful and blocked code attempts.

The generated guest code is shown only once. Copy it and send it privately to that guest. The database stores only a SHA-256 hash of the code, not the original code.

Guests open the normal app URL and enter their code. A valid active code is checked against Supabase on the server before the invitation HTML is sent to their browser. A guest who is deactivated or deleted can no longer pass the gate on a new session.

## 6. Important security notes

- The admin page is protected by the server-side `ADMIN_PASSWORD` secret.
- Guest codes are high-entropy, unique, and verified server-side. Names alone do not grant access.
- Supabase Row Level Security is enabled with no public policies. The service-role key is used only by the Streamlit server.
- This is an invitation access gate, not a guarantee against screenshots, forwarding an already-open browser session, or an authorized guest sharing their code. If you need stronger session expiry/device limits, add a dedicated authenticated backend/session layer.
- Streamlit Community Cloud may restart app processes. Guest records, family details, and access logs remain in Supabase.

## 7. Wedding event and music details

The original event date, venue, map, RSVP, calendar, and music settings remain in `wedding_invitation.html`'s invitation configuration area. The bride/groom and parent names are now managed in the admin dashboard.

Put an optional MP3 at `assets/wedding-music.mp3`. Guests must tap the music button; audio does not autoplay.
