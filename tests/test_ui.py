"""Headless UI smoke tests using Streamlit's AppTest (renders every page and clicks key buttons)."""
from pathlib import Path

import pdfplumber
import pytest
from streamlit.testing.v1 import AppTest

from core import auth, db
from core.analysis import analyze_text

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
PAGES = ["Dashboard", "Upload Report", "Report Analysis", "AI Assistant", "Compare Reports",
         "Report History", "Profile & Settings"]


def new_app():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    return at


def seed_user():
    auth.register("deepthi", "Passw0rdX", "Passw0rdX")
    user = db.get_user_by_username("deepthi")
    texts = [
        ("Report-4 Earlier Lipid Profile.txt", (SAMPLES / "Report-4 Earlier Lipid Profile.txt").read_text()),
        ("Report-1.pdf", "\n".join(p.extract_text() or "" for p in pdfplumber.open(SAMPLES / "Report-1 Lipid_Profile_Report.pdf").pages)),
    ]
    ids = []
    for name, text in texts:
        r = analyze_text(text)
        ids.append(db.add_report(user["id"], name, "text", text, r["report_date"],
                                 "### Overview\nTest summary", "offline-template", r["warnings"], r["parameters"]))
    return {"id": user["id"], "username": "deepthi", "created_at": user["created_at"]}, ids


def test_login_screen_signup_and_login():
    at = new_app().run()
    assert not at.exception
    assert [t.label for t in at.tabs] == ["Log in", "Sign up"]
    # sign up
    at.text_input[2].set_value("newuser1")
    at.text_input[3].set_value("Passw0rdX")
    at.text_input[4].set_value("Passw0rdX")
    at.button[1].click().run()
    assert any("Account created" in s.value for s in at.success)
    # wrong password
    at.text_input[0].set_value("newuser1")
    at.text_input[1].set_value("wrong-pass")
    at.button[0].click().run()
    assert any("Invalid" in e.value for e in at.error)
    # correct password
    at.text_input[1].set_value("Passw0rdX")
    at.button[0].click().run()
    assert not at.exception
    assert at.session_state["user"]["username"] == "newuser1"
    assert at.title[0].value == "Health Dashboard"
    assert any("no reports yet" in i.value.lower() for i in at.info)


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_with_data(page):
    user, ids = seed_user()
    at = new_app()
    at.session_state["user"] = user
    at.session_state["current_report_id"] = ids[-1]
    at.session_state["nav"] = page
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def test_every_page_renders_without_data():
    auth.register("empty1", "Passw0rdX", "Passw0rdX")
    u = db.get_user_by_username("empty1")
    for page in PAGES:
        at = new_app()
        at.session_state["user"] = {"id": u["id"], "username": "empty1", "created_at": u["created_at"]}
        at.session_state["nav"] = page
        at.run()
        assert not at.exception, (page, [e.value for e in at.exception])


def test_analysis_page_content_and_labels():
    user, ids = seed_user()
    at = new_app()
    at.session_state["user"] = user
    at.session_state["current_report_id"] = ids[1]
    at.session_state["nav"] = "Report Analysis"
    at.run()
    html = " ".join(m.value for m in at.markdown)
    assert "Extracted from your report" in html and "AI-generated explanation" in html
    assert "Medical disclaimer" in html
    assert len(at.dataframe) >= 1


def test_chatbot_flow_offline():
    user, ids = seed_user()
    at = new_app()
    at.session_state["user"] = user
    at.session_state["current_report_id"] = ids[1]
    at.session_state["nav"] = "AI Assistant"
    at.run()
    at.chat_input[0].set_value("What is my LDL?").run()
    assert not at.exception
    msgs = db.get_chat_messages(user["id"], ids[1])
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert "LDL" in msgs[1]["content"]


def test_compare_page_shows_table():
    user, ids = seed_user()
    at = new_app()
    at.session_state["user"] = user
    at.session_state["nav"] = "Compare Reports"
    at.run()
    assert not at.exception
    assert len(at.dataframe) == 1
    df = at.dataframe[0].value
    assert {"Parameter", "Report A", "Report B", "Direction"} <= set(df.columns)


def test_history_delete_and_logout():
    user, ids = seed_user()
    at = new_app()
    at.session_state["user"] = user
    at.session_state["nav"] = "Report History"
    at.run()
    at.checkbox[0].check().run()
    delete_btn = [b for b in at.button if b.label == "Delete"][0]
    delete_btn.click().run()
    assert len(db.list_reports(user["id"])) == 1
    [b for b in at.button if b.label == "Log out"][0].click().run()
    assert "user" not in at.session_state



def _logged_in_upload_app(name="uploader"):
    auth.register(name, "Passw0rdX", "Passw0rdX")
    u = db.get_user_by_username(name)
    user = {"id": u["id"], "username": name, "created_at": u["created_at"]}
    at = new_app()
    at.session_state["user"] = user
    at.session_state["nav"] = "Upload Report"
    at.run()
    return at, user


def test_upload_pdf_saves_report_and_opens_analysis():
    at, user = _logged_in_upload_app()
    at.file_uploader[0].upload("Report-2.pdf", (SAMPLES / "Report-2 Normal_Clinical_Report.pdf").read_bytes(),
                               "application/pdf").run()
    [b for b in at.button if b.label == "Analyze report"][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    reports = db.list_reports(user["id"])
    assert len(reports) == 1 and reports[0]["n_params"] == 7 and reports[0]["report_date"] == "2026-03-07"
    assert at.session_state["nav"] == "Report Analysis"
    assert at.title[0].value == "Report Analysis"


def test_upload_rejects_bad_and_empty_files():
    at, user = _logged_in_upload_app("uploader2")
    at.file_uploader[0].upload("fake.pdf", b"this is not a pdf", "application/pdf").run()
    [b for b in at.button if b.label == "Analyze report"][0].click().run()
    assert any("not a valid PDF" in e.value for e in at.error)
    assert db.list_reports(user["id"]) == []
    at.file_uploader[0].upload("notes.txt", b"Dear diary, I went for a walk today and felt great.", "text/plain").run()
    [b for b in at.button if b.label == "Analyze report"][0].click().run()
    assert any("No lab values" in e.value for e in at.error)
    assert db.list_reports(user["id"]) == []
