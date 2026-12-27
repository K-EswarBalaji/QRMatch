import segno

from saydo.agent import scan


def test_pay_reminder_is_never_shown_with_stop(tmp_path):
    def result(name, upi):
        p = tmp_path / "code.png"
        segno.make(f"upi://pay?pa={upi}&pn={name}&cu=INR").save(str(p), scale=8, border=4)
        return scan(p, claim={"org": "Ravi General Store", "says": "Scan & Pay"})

    wrong = result("Fatima%20Shaikh", "fatima5272@ybl")
    assert wrong["verdict"] == "Stop" and "check_before_paying" not in wrong
    right = result("Ravi%20General%20Store", "ravigenerals@okaxis")
    assert right["verdict"] == "Safe" and "Ravi General Store" in right["check_before_paying"]
