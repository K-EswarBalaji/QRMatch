from pathlib import Path

from saydo.claim import read_claim

FIX = Path(__file__).parent / "fixtures"


def test_tilted_photo_without_model():
    # a grainy photo tilted 12 degrees, with the venue name in white on a dark band
    c = read_claim(FIX / "claim_tilted_photo.jpg", use_model=False)
    flat = c["says"].lower().replace(" ", "")
    assert "spiceroute" in c["org"].lower().replace(" ", "")
    assert "secureguestwi-fi" in flat and "phonecamera" not in flat  # boilerplate dropped


def test_email_reads_sender_subject_body():
    c = read_claim(FIX / "claim_email.eml", use_model=False)
    assert c["org"] == "Airtel" and c["sender"] == "alerts@airtel-mail.top"
    assert c["says"].startswith("Verify your account") and "unusual activity" in c["says"]


def test_call_to_action_is_not_an_org(monkeypatch):
    import saydo.claim as cm
    monkeypatch.setattr(cm, "_ollama", lambda *a, **k: {"org": "Scantodonate"})
    assert cm.pick_org("LittleHandsOrphanage Scantodonate", "a poster", "Little Hands Orphanage") == ("Little Hands Orphanage", "text_model_rejected")
