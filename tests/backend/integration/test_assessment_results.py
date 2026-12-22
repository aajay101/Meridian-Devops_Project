from datetime import timedelta


def test_release_and_lightweight_results(delayed):
    w = delayed
    pending = w.call("alice",w.student+"/result")["result"]
    assert pending["pending"] and "score" not in pending and "percentage" not in pending
    assert pending["qualification"] == "Pending"
    w.clock.now += timedelta(minutes=5)
    released = w.call("alice",w.student+"/result")["result"]
    assert (released["score"],released["maximum"],released["percentage"],released["qualification"]) == (3.5,5.5,63.64,"Qualified")
    w.submit("bob",False)
    results = w.call("company",w.company+"/results")["assessment"]
    assert "questions" not in results and results["average_score"] == 3
    assert [r["qualification"] for r in results["results"]] == ["Qualified","Below Cutoff"]
    w.clock.now += timedelta(days=2)
    history, = w.call("alice","/api/student/assessments")["assessments"]
    assert history["score"] == released["score"] and history["status"] == "Completed"


def test_lost_submission_recovered_by_status(released):
    w = released
    status = w.call("alice",w.student+"/status")
    assert status["status"] == "Completed" and "result" not in status
    assert w.call("alice",w.student+"/result")["result"]["score"] == 3.5
