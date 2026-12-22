import pytest
from lab import MCQ, NOW, form, upload
from models import Assessment, Application, PlacementDrive, db


def test_draft_replacement_atomic_and_recreatable(world):
    w = world.draft()
    path = w.company
    w.call("company",path,"POST",409,data=form())
    before = w.call("company",path)["assessment"]
    assert before["maximum"] == 5.5 and before["questions"][1]["correct_answers"] == ["A","B","C"]
    w.call("company",path,"PATCH",400,data=form(questions=upload([MCQ[:-1]])))
    assert w.call("company",path)["assessment"] == before
    w.call("company",path,"PATCH",data=form(title="Edited",questions=upload([MCQ]),passing_mark="2"))
    with w.app.app_context():
        exam = Assessment.query.one()
        assert (exam.title,exam.maximum,len(exam.questions)) == ("Edited",2.5,1)
    w.call("company",path,"DELETE")
    assert w.call("company",path)["assessment"] is None
    previous = w.exam
    assert w.draft().exam != previous


@pytest.mark.parametrize("actor,code", [("pending",403),("other",403),("company",400)])
def test_invalid_creation_leaves_no_exam(world,actor,code):
    w = world
    w.call(actor,w.company,"POST",code,data=form(scheduled_date="2031-12-01" if actor=="company" else "2032-01-15"))
    with w.app.app_context():
        assert Assessment.query.count() == 0


@pytest.mark.parametrize("mode", ["empty","open","elapsed","closed"])
def test_publication_guards(world,mode):
    w = world.draft()
    with w.app.app_context():
        drive = db.session.get(PlacementDrive,w.ids.Closed)
        if mode == "empty":
            Application.query.delete()
        if mode in ("open","elapsed"):
            drive.status = "Approved"
            drive.application_deadline = NOW.replace(year=2031 if mode=="elapsed" else 2033)
        db.session.commit()
    if mode in ("empty","open"):
        w.call("company",w.company+"/start","POST",409)
        assert w.call("company",w.company)["assessment"]["state"] == "Draft"
    else:
        w.publish()
        for suffix,method in [("/start","POST"),("","DELETE"),("","PATCH")]:
            w.call("company",w.company+suffix,method,409)
        assert w.call("company",w.company)["assessment"]["state"] == "Active"
