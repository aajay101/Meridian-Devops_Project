from models import Application, db


def test_reason_private_and_cache_invalidated(released):
    w = released
    path = "/api/student/applications"
    assert w.call("alice",path)["applications"][0]["status"] == "Applied"
    note = "x"*2000
    w.call("company",w.decision+"/reject","POST",json={"remarks":" "+note+" "})
    for url,key in [(path,"applications"),(path+"/history","placement_history")]:
        row = next(r for r in w.call("alice",url)[key] if r["application_id"] == w.ids.alice_app)
        assert row["status"] == "Rejected" and row["has_rejection_reason"] and not row["remarks"]
    result = w.call("alice",w.student+"/result")["result"]
    assert result["has_rejection_reason"] and note not in str(result)
    assert w.call("alice",w.reason)["reason"] == note
    w.call("bob",w.reason,code=404)
    w.call("company",w.reason,code=403)
    with w.app.app_context():
        assert db.session.get(Application,w.ids.alice_app).remarks == note


def test_legacy_no_note_hidden(world):
    w = world
    with w.app.app_context():
        db.session.get(Application,w.ids.alice_app).status = "Rejected"
        db.session.commit()
    assert not w.call("alice","/api/student/applications")["applications"][0]["has_rejection_reason"]
    w.call("alice",w.reason,code=404)
