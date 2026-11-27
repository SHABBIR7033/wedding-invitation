import base64
import hashlib
import json
import secrets
import string
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client

st.set_page_config(
    page_title="Wedding Invitation",
    page_icon="💍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

BASE_DIR = Path(__file__).parent
HTML_FILE = BASE_DIR / "wedding_invitation.html"
MUSIC_FILE = BASE_DIR / "assets" / "wedding-music.mp3"

st.markdown(
    """
    <style>
      [data-testid="stAppViewContainer"] {padding:0!important;}
      [data-testid="stMainBlockContainer"] {padding:2rem 1rem 2rem!important;max-width:1100px!important;}
      iframe {display:block;width:100%!important;border:0!important;}
      .stApp {background:#f5eddd;}
    </style>
    """,
    unsafe_allow_html=True,
)


def get_config():
    """Read secrets from Streamlit secrets first, then environment variables."""
    import os

    def read(key):
        try:
            value = st.secrets.get(key)
            if value:
                return str(value)
        except Exception:
            pass
        return os.getenv(key, "")

    return {
        "supabase_url": read("SUPABASE_URL"),
        "supabase_service_role_key": read("SUPABASE_SERVICE_ROLE_KEY"),
        "admin_password": read("ADMIN_PASSWORD"),
    }


CONFIG = get_config()


def db_client():
    if not CONFIG["supabase_url"] or not CONFIG["supabase_service_role_key"]:
        return None
    return create_client(CONFIG["supabase_url"], CONFIG["supabase_service_role_key"])


@st.cache_data(show_spinner=False)
def load_invitation_template():
    html = HTML_FILE.read_text(encoding="utf-8")
    if MUSIC_FILE.exists():
        data = base64.b64encode(MUSIC_FILE.read_bytes()).decode("ascii")
        music_url = f"data:audio/mpeg;base64,{data}"
    else:
        music_url = ""
    return html.replace("__STREAMLIT_MUSIC_DATA__", music_url)


def get_wedding_settings(client):
    defaults = {
        "bride": "Bride Name",
        "bride_father": "Bride's Father",
        "bride_mother": "Bride's Mother",
        "groom": "Groom Name",
        "groom_father": "Groom's Father",
        "groom_mother": "Groom's Mother",
    }
    if client is None:
        return defaults
    result = client.table("wedding_settings").select("key,value").execute()
    for row in result.data or []:
        if row.get("key") in defaults:
            defaults[row["key"]] = row.get("value") or ""
    return defaults


def save_wedding_settings(client, values):
    rows = [{"key": key, "value": value.strip()} for key, value in values.items()]
    client.table("wedding_settings").upsert(rows, on_conflict="key").execute()


def code_hash(code):
    return hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()


def make_guest_code():
    alphabet = string.ascii_uppercase + string.digits
    # Avoid ambiguous characters in codes.
    alphabet = alphabet.replace("O", "").replace("0", "").replace("I", "").replace("1", "")
    return "WED-" + "".join(secrets.choice(alphabet) for _ in range(10))


def log_access(client, guest_id, guest_name, outcome, detail=""):
    try:
        client.table("access_logs").insert({
            "guest_id": guest_id,
            "guest_name": guest_name,
            "outcome": outcome,
            "detail": detail[:250],
            "accessed_at": datetime.now(timezone.utc).isoformat(),
        }).execute()
    except Exception:
        # Access control must not fail open if logging is temporarily unavailable.
        pass


def admin_panel(client):
    st.title("💍 Wedding Admin")
    st.caption("Manage approved guests, family names and invitation access.")

    if not st.session_state.get("admin_authenticated"):
        with st.form("admin_login"):
            st.subheader("Administrator login")
            password = st.text_input("Admin password", type="password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            if CONFIG["admin_password"] and secrets.compare_digest(password, CONFIG["admin_password"]):
                st.session_state.admin_authenticated = True
                st.rerun()
            st.error("Incorrect password, or ADMIN_PASSWORD is not configured in Streamlit secrets.")
        st.info("Guest access is separate. Only the administrator can manage the allowlist.")
        return

    top = st.columns([1, 1, 5])
    with top[0]:
        if st.button("Log out"):
            st.session_state.admin_authenticated = False
            st.rerun()
    with top[1]:
        if st.button("Refresh"):
            st.rerun()

    tab_guests, tab_family, tab_logs = st.tabs(["Guest access", "Wedding & family details", "Access history"])

    
    with tab_guests:
        st.subheader("Approved guest list")
        st.write(
            "Only active guests whose names are on this list "
            "can open the invitation."
        )

        with st.form("add_guest_form", clear_on_submit=True):
            guest_name = st.text_input("Guest full name", max_chars=100)
            submitted = st.form_submit_button(
                "Add approved guest",
                type="primary"
            )

        if submitted:
            clean_name = " ".join(guest_name.split())

            if not clean_name:
                st.error("Enter the guest's name.")
            else:
                existing_guests = (
                    client.table("wedding_guests")
                    .select("id,guest_name")
                    .execute()
                    .data or []
                )

                duplicate = any(
                    " ".join(row["guest_name"].split()).casefold()
                    == clean_name.casefold()
                    for row in existing_guests
                )

                if duplicate:
                    st.error("A guest with this name already exists.")
                else:
                    # Keep the legacy code_hash column populated for
                    # compatibility with the existing Supabase schema.
                    placeholder_hash = hashlib.sha256(
                        secrets.token_bytes(32)
                    ).hexdigest()

                    client.table("wedding_guests").insert({
                        "guest_name": clean_name,
                        "code_hash": placeholder_hash,
                        "is_active": True,
                    }).execute()

                    st.success(f"{clean_name} added to the approved guest list.")
                    st.rerun()

        guests = (
            client.table("wedding_guests")
            .select("id,guest_name,is_active,created_at")
            .order("created_at", desc=True)
            .execute()
            .data or []
        )

        if not guests:
            st.info("No guests have been added yet.")

        for guest in guests:
            with st.container(border=True):
                c1, c2, c3 = st.columns([3, 1, 1])

                c1.markdown(f"**{guest['guest_name']}**")
                c2.write("Active" if guest["is_active"] else "Inactive")

                new_active = c3.toggle(
                    "Allow access",
                    value=bool(guest["is_active"]),
                    key=f"active_{guest['id']}",
                    label_visibility="collapsed"
                )

                if new_active != bool(guest["is_active"]):
                    client.table("wedding_guests").update({
                        "is_active": new_active
                    }).eq("id", guest["id"]).execute()
                    st.rerun()

                with st.expander("Edit or remove"):
                    edited_name = st.text_input(
                        "Guest name",
                        value=guest["guest_name"],
                        key=f"name_{guest['id']}"
                    )

                    e1, e2 = st.columns(2)

                    if e1.button("Save name", key=f"save_{guest['id']}"):
                        clean_edited_name = " ".join(edited_name.split())

                        if not clean_edited_name:
                            st.error("Guest name cannot be empty.")
                        else:
                            duplicate = any(
                                row["id"] != guest["id"]
                                and " ".join(row["guest_name"].split()).casefold()
                                == clean_edited_name.casefold()
                                for row in guests
                            )

                            if duplicate:
                                st.error("Another guest already has this name.")
                            else:
                                client.table("wedding_guests").update({
                                    "guest_name": clean_edited_name
                                }).eq("id", guest["id"]).execute()
                                st.rerun()

                    if e2.button("Delete guest", key=f"delete_{guest['id']}"):
                        client.table("wedding_guests").delete().eq(
                            "id", guest["id"]
                        ).execute()
                        st.rerun()


    with tab_family:
        st.subheader("Names shown on the invitation")
        current = get_wedding_settings(client)
        with st.form("family_details_form"):
            st.markdown("**Bride's family**")
            bride = st.text_input("Bride's full name", value=current["bride"])
            bride_father = st.text_input("Bride's father's name", value=current["bride_father"])
            bride_mother = st.text_input("Bride's mother's name", value=current["bride_mother"])
            st.divider()
            st.markdown("**Groom's family**")
            groom = st.text_input("Groom's full name", value=current["groom"])
            groom_father = st.text_input("Groom's father's name", value=current["groom_father"])
            groom_mother = st.text_input("Groom's mother's name", value=current["groom_mother"])
            save = st.form_submit_button("Save wedding details", type="primary")
        if save:
            save_wedding_settings(client, {
                "bride": bride,
                "bride_father": bride_father,
                "bride_mother": bride_mother,
                "groom": groom,
                "groom_father": groom_father,
                "groom_mother": groom_mother,
            })
            st.success("Wedding and family details saved.")

    with tab_logs:
        st.subheader("Invitation access history")
        logs = client.table("access_logs").select("guest_name,outcome,detail,accessed_at").order("accessed_at", desc=True).limit(200).execute().data or []
        if logs:
            st.dataframe(logs, use_container_width=True, hide_index=True)
        else:
            st.info("No access attempts have been recorded yet.")



def guest_gate(client):
    st.markdown(
        "<div style='text-align:center;font-size:42px'>💍</div>",
        unsafe_allow_html=True
    )
    st.title("A Personal Invitation Awaits")
    st.markdown(
        "<p style='text-align:center;color:#746f63'>"
        "This invitation is private. Please enter your name to continue."
        "</p>",
        unsafe_allow_html=True
    )

    with st.form("guest_access_form"):
        guest_name = st.text_input(
            "Your full name",
            placeholder="Enter your name",
            max_chars=100
        ).strip()

        submitted = st.form_submit_button(
            "Verify & open invitation",
            type="primary",
            use_container_width=True
        )

    if submitted:
        if not guest_name:
            st.error("Please enter your name.")
            return None

        normalized_name = " ".join(guest_name.split()).casefold()

        result = (
            client.table("wedding_guests")
            .select("id,guest_name,is_active")
            .eq("is_active", True)
            .execute()
        )

        matches = [
            row for row in (result.data or [])
            if " ".join(row["guest_name"].split()).casefold()
            == normalized_name
        ]

        if len(matches) == 1:
            guest = matches[0]

            log_access(
                client,
                guest["id"],
                guest["guest_name"],
                "approved",
                "Name verified"
            )

            st.session_state.authorized_guest = {
                "id": guest["id"],
                "name": guest["guest_name"]
            }
            st.rerun()

        elif len(matches) > 1:
            log_access(
                client, None, guest_name, "blocked",
                "Ambiguous guest name"
            )
            st.error(
                "We couldn't uniquely verify this name. "
                "Please contact the host."
            )

        else:
            log_access(
                client, None, guest_name, "blocked",
                "Name not found or guest inactive"
            )
            st.error(
                "This name is not on the guest list. "
                "Please contact the host."
            )

    return None



def render_invitation(client, guest):
    wedding = get_wedding_settings(client)
    html = load_invitation_template()
    config_json = json.dumps(wedding, ensure_ascii=False).replace("</", "<\\/")
    guest_json = json.dumps(guest["name"], ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("__WEDDING_CONFIG_JSON__", config_json)
    html = html.replace("__AUTHORIZED_GUEST_NAME__", guest_json)
    components.html(html, height=1500, scrolling=True)
    if st.button("Close invitation / sign out"):
        st.session_state.pop("authorized_guest", None)
        st.rerun()


client = db_client()
if client is None:
    st.error("Supabase is not configured. Add SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and ADMIN_PASSWORD to Streamlit secrets, then run the SQL setup file.")
    st.stop()

# Admin mode is available at ?admin=1. Guest mode is the default public experience.
admin_mode = st.query_params.get("admin") == "1"
if admin_mode:
    admin_panel(client)
else:
    authorized_guest = st.session_state.get("authorized_guest")
    if authorized_guest:
        render_invitation(client, authorized_guest)
    else:
        guest_gate(client)
