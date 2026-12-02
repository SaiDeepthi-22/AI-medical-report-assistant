import json
from pathlib import Path

import pytest

from core import auth, chat, compare, db, extraction, llm, rag
from core.analysis import analyze_text, build_template_summary, generate_summary
from core.pdf_export import build_pdf
from core.prompts import mask_pii

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


# ----------------------------------------------------------------- auth
def test_password_hash_roundtrip_and_no_plaintext():
    h = auth.hash_password("S3cret-pass")
    assert "S3cret-pass" not in h and h.startswith("pbkdf2_sha256$")
    assert auth.verify_password("S3cret-pass", h)
    assert not auth.verify_password("wrong", h)
    assert not auth.verify_password("x", "garbage")


def test_register_login_and_validation():
    assert auth.register("ab", "Passw0rdX", "Passw0rdX")[0] is False
    assert auth.register("deepthi", "short1", "short1")[0] is False
    assert auth.register("deepthi", "Passw0rdX", "different")[0] is False
    assert auth.register("deepthi", "Passw0rdX", "Passw0rdX")[0] is True
    assert auth.register("DEEPTHI", "Passw0rdX", "Passw0rdX")[0] is False  # case-insensitive unique
    ok, _, user = auth.login("deepthi", "Passw0rdX")
    assert ok and user["username"] == "deepthi"
    assert auth.login("deepthi", "nope")[0] is False
    stored = db.get_user_by_username("deepthi")["password_hash"]
    assert "Passw0rdX" not in stored


def test_login_lockout():
    auth.register("deepthi", "Passw0rdX", "Passw0rdX")
    for _ in range(auth.MAX_FAILED_ATTEMPTS):
        auth.login("deepthi", "bad")
    ok, msg, _ = auth.login("deepthi", "Passw0rdX")
    assert not ok and "Too many" in msg


def test_change_password():
    auth.register("deepthi", "Passw0rdX", "Passw0rdX")
    uid = db.get_user_by_username("deepthi")["id"]
    assert auth.change_password(uid, "wrong", "NewPassw0rd1", "NewPassw0rd1")[0] is False
    assert auth.change_password(uid, "Passw0rdX", "NewPassw0rd1", "NewPassw0rd1")[0] is True
    assert auth.login("deepthi", "NewPassw0rd1")[0] is True


# --------------------------------------------------------- db isolation
def _save(uid, name, text):
    r = analyze_text(text)
    return db.add_report(uid, name, "text", text, r["report_date"], "summary", "offline-template",
                         r["warnings"], r["parameters"])


def test_users_cannot_access_each_others_reports():
    auth.register("alice", "Passw0rdX", "Passw0rdX")
    auth.register("bobby", "Passw0rdX", "Passw0rdX")
    a, b = db.get_user_by_username("alice")["id"], db.get_user_by_username("bobby")["id"]
    rid = _save(a, "a.txt", (SAMPLES / "Report-3 Text Report.txt").read_text())
    assert db.get_report(b, rid) is None
    assert db.get_parameters(b, rid) == []
    assert db.list_reports(b) == []
    with pytest.raises(PermissionError):
        db.add_chat_message(b, rid, "user", "hi")
    db.delete_report(b, rid)  # no effect
    assert db.get_report(a, rid) is not None
    db.delete_user(a)
    assert db.get_parameters(a, rid) == []  # cascade


# ------------------------------------------------------------ extraction
def test_upload_validation():
    v = extraction.validate_upload
    assert v("a.txt", b"hello world this is text") == "text"
    for bad in [("a.exe", b"abc"), ("a.pdf", b"not a pdf"), ("a.png", b"abc"), ("a.jpg", b"abc"),
                ("a.txt", b""), ("a.txt", b"\x00\x01\x02")]:
        with pytest.raises(extraction.ExtractionError):
            v(*bad)
    with pytest.raises(extraction.ExtractionError):
        v("big.txt", b"a" * (11 * 1024 * 1024))


def test_pdf_extraction():
    data = (SAMPLES / "Report-2 Normal_Clinical_Report.pdf").read_bytes()
    text, ftype, method = extraction.extract_text("r.pdf", data)
    assert ftype == "pdf" and method == "pdf-text" and "Hemoglobin" in text


def test_image_ocr_end_to_end(tmp_path):
    pytest.importorskip("pytesseract")
    import shutil
    if not shutil.which("tesseract"):
        pytest.skip("tesseract not installed")
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1000, 400), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 32)
    except OSError:
        pytest.skip("no font available")
    d.text((30, 40), "Hemoglobin 11.2 g/dL 12.0 - 15.5", fill="black", font=font)
    d.text((30, 120), "Glucose 92 mg/dL 70 - 100", fill="black", font=font)
    path = tmp_path / "scan.png"
    img.save(path)
    text, ftype, method = extraction.extract_text("scan.png", path.read_bytes())
    params = analyze_text(text)["parameters"]
    names = {p["name"]: p for p in params}
    assert ftype == "image" and method == "ocr"
    assert names["Hemoglobin"]["value"] == 11.2 and names["Hemoglobin"]["status"] == "Low"
    assert names["Glucose"]["status"] == "Normal"


# ------------------------------------------------------- compare / rag / chat
def test_compare_reports():
    old = analyze_text((SAMPLES / "Report-4 Earlier Lipid Profile.txt").read_text())["parameters"]
    import pdfplumber
    with pdfplumber.open(SAMPLES / "Report-1 Lipid_Profile_Report.pdf") as pdf:
        new_text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    new = analyze_text(new_text)["parameters"]
    res = compare.compare_reports(old, new)
    rows = {r["name"]: r for r in res["rows"]}
    assert rows["Total Cholesterol"]["direction"] == "Increased" and rows["Total Cholesterol"]["change"] == 15
    assert rows["HDL"]["direction"] == "Decreased"
    assert "Fasting Glucose" in res["only_a"]
    assert "judg" not in json.dumps(res).lower()


def test_compare_stable_and_unit_mismatch():
    a = [{"key": "x", "name": "X", "value": 100.0, "unit": "mg/dL", "status": "Normal"},
         {"key": "y", "name": "Y", "value": 5.0, "unit": "mg/dL", "status": "Normal"}]
    b = [{"key": "x", "name": "X", "value": 100.5, "unit": "mg/dL", "status": "Normal"},
         {"key": "y", "name": "Y", "value": 5.0, "unit": "mmol/L", "status": "Normal"}]
    res = compare.compare_reports(a, b)
    assert res["rows"][0]["direction"] == "Stable" and res["unit_mismatch"] == ["Y"]


def test_retrieval_finds_relevant_chunk():
    text = (SAMPLES / "Report-3 Text Report.txt").read_text()
    params = analyze_text(text)["parameters"]
    hits = rag.retrieve("what is my potassium level", rag.build_chunks(params, text))
    assert hits and "Potassium" in hits[0][1]
    assert rag.retrieve("the and of", rag.build_chunks(params, text)) == []


def test_chat_offline_and_safety_note():
    text = (SAMPLES / "Report-3 Text Report.txt").read_text()
    params = analyze_text(text)["parameters"]
    r = chat.answer_question("Should I stop taking my medicine for LDL?", params, text, [])
    assert r["mode"] == "offline" and "can't diagnose" in r["answer"]


def test_mask_pii():
    masked = mask_pii("Patient Name: Jane Roe\nPhone: 9876543210\nHemoglobin 11 g/dL\nmail a@b.com")
    assert "Jane" not in masked and "9876543210" not in masked and "a@b.com" not in masked
    assert "Hemoglobin 11 g/dL" in masked


# ----------------------------------------------------- LLM (mocked HTTP)
class FakeResp:
    def __init__(self, status, payload):
        self.status_code, self._p, self.text = status, payload, json.dumps(payload)

    def json(self):
        return self._p


def test_gemini_request_and_response(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, body=json, headers=headers)
        return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": "Hello "}, {"text": "there"}]}}]})

    monkeypatch.setattr(llm.requests, "post", fake_post)
    out = llm.complete("sys", [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "yo"},
                               {"role": "user", "content": "again"}])
    assert out == "Hello there"
    assert "test-key" not in seen["url"] and seen["headers"]["x-goog-api-key"] == "test-key"
    assert [c["role"] for c in seen["body"]["contents"]] == ["user", "model", "user"]
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "sys"


def test_gemini_errors(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResp(429, {"error": {"message": "quota"}}))
    with pytest.raises(llm.LLMError, match="limit"):
        llm.complete("s", [{"role": "user", "content": "x"}])
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResp(400, {"error": {"message": "API key not valid"}}))
    with pytest.raises(llm.LLMError, match="API key not valid"):
        llm.complete("s", [{"role": "user", "content": "x"}])
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResp(200, {"candidates": [{"finishReason": "SAFETY"}]}))
    with pytest.raises(llm.LLMError, match="no text"):
        llm.complete("s", [{"role": "user", "content": "x"}])
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(llm.LLMError, match="GEMINI_API_KEY"):
        llm.complete("s", [{"role": "user", "content": "x"}])


def test_gemini_busy_retries_then_falls_back_to_next_model(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_MODEL", "main-model")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "gone-model, backup-model")
    calls = []
    busy = {"error": {"code": 503, "message": "This model is currently experiencing high demand."}}

    def fake_post(url, json=None, headers=None, timeout=None):
        model = url.split("/models/")[1].split(":")[0]
        calls.append(model)
        if model == "main-model":
            return FakeResp(503, busy)
        if model == "gone-model":
            return FakeResp(404, {"error": {"message": "model not found"}})
        return FakeResp(200, {"candidates": [{"content": {"parts": [{"text": "ok from backup"}]}}]})

    monkeypatch.setattr(llm.requests, "post", fake_post)
    text, label = llm.complete_with_model("s", [{"role": "user", "content": "x"}])
    assert text == "ok from backup" and label == "gemini:backup-model"
    assert calls == ["main-model", "main-model", "gone-model", "backup-model"]  # 1 retry, 404 skipped at once


def test_gemini_all_models_busy_gives_friendly_message(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResp(503, {"error": {"message": "overloaded"}}))
    with pytest.raises(llm.LLMError, match="busy right now"):
        llm.complete("s", [{"role": "user", "content": "x"}])
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: FakeResp(404, {"error": {"message": "nf"}}))
    with pytest.raises(llm.LLMError, match="model not found"):
        llm.complete("s", [{"role": "user", "content": "x"}])


def test_list_gemini_models(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    payload = {"models": [{"name": "models/b-flash", "supportedGenerationMethods": ["generateContent"]},
                          {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]},
                          {"name": "models/a-flash", "supportedGenerationMethods": ["generateContent"]}]}
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: FakeResp(200, payload))
    assert llm.list_gemini_models() == ["a-flash", "b-flash"]


def test_ollama_request_response_and_down(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, body=json)
        return FakeResp(200, {"message": {"role": "assistant", "content": " answer "}})

    monkeypatch.setattr(llm.requests, "post", fake_post)
    assert llm.complete("sys", [{"role": "user", "content": "hi"}]) == "answer"
    assert seen["url"].endswith("/api/chat") and seen["body"]["stream"] is False
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}

    def boom(*a, **k):
        raise llm.requests.ConnectionError("refused")

    monkeypatch.setattr(llm.requests, "post", boom)
    with pytest.raises(llm.LLMError, match="ollama serve"):
        llm.complete("s", [{"role": "user", "content": "x"}])


def test_summary_and_chat_with_llm_use_masked_text_and_fall_back(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    text = "Patient Name: Jane Roe\n" + (SAMPLES / "Report-3 Text Report.txt").read_text()
    params = analyze_text(text)["parameters"]
    captured = {}

    def fake_complete(system, messages, max_tokens=2048):
        captured["system"], captured["messages"] = system, messages
        return "### Overview\nfine"

    monkeypatch.setattr(llm, "complete", fake_complete)
    monkeypatch.setattr(llm, "complete_with_model",
                        lambda s, m, max_tokens=2048: (fake_complete(s, m), "ollama:llama3.2"))
    summary, source = generate_summary(params, text)
    assert source == "ollama:llama3.2" and "Jane" not in captured["messages"][0]["content"]
    assert "Never diagnose" in captured["system"] or "never diagnose" in captured["system"].lower()
    result = chat.answer_question("What is my hemoglobin?", params, text,
                                  [{"role": "assistant", "content": "orphan"}, {"role": "user", "content": "q"},
                                   {"role": "assistant", "content": "a"}])
    assert result["mode"] == "llm" and captured["messages"][0]["role"] == "user"

    def failing(*a, **k):
        raise llm.LLMError("down")

    monkeypatch.setattr(llm, "complete", failing)
    monkeypatch.setattr(llm, "complete_with_model", failing)
    summary, source = generate_summary(params, text)
    assert "AI error" in source and "down" in summary and "Hemoglobin" in summary
    assert chat.answer_question("hi there", params, text, [])["mode"] == "error"


# --------------------------------------------------------------- PDF
def test_pdf_contains_values_and_disclaimer(tmp_path):
    text = (SAMPLES / "Report-3 Text Report.txt").read_text()
    r = analyze_text(text)
    summary = build_template_summary(r["parameters"])
    pdf = build_pdf({"filename": "r & <b>.txt", "report_date": None, "uploaded_at": "2026-12-01 10:00:00",
                     "summary": summary + "\nemoji 😀 µ", "summary_source": "offline-template"},
                    r["parameters"])
    assert pdf.startswith(b"%PDF")
    p = tmp_path / "x.pdf"
    p.write_bytes(pdf)
    import pdfplumber
    with pdfplumber.open(p) as doc:
        content = "\n".join(pg.extract_text() or "" for pg in doc.pages)
    assert "Hemoglobin" in content and "11.2" in content and "not medical advice" in content.lower()
    assert "AI-generated explanation" in content
