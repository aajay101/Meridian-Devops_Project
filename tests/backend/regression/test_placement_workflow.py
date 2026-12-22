import pytest
from lab import BRANCH, PASSWORD
from models import User, db

FUTURE = "2099-02-01T12:00:00+00:00"


@pytest.mark.parametrize("scope", ["student", "company", "admin", "auth", "jobs"])
def test_blueprint_health(client, scope):
    response = client.get(f"/api/{scope}/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "scope": scope}


def test_registration_approval_login_and_drive(world):
    w = world
    for role,fields in [("student",dict(name="New",branch=BRANCH,cgpa=8,year=4,phone_number="9000000001")),
                        ("company",dict(company_name="New",hr_contact="9000000003",phone_number="9000000002"))]:
        payload = dict(email=role+"new@example.org",password=PASSWORD)
        account = w.call(None,f"/api/auth/{role}/register","POST",201,json=dict(payload,**fields))
        if role=="company":
            with w.app.app_context():
                profile = db.session.get(User,account["user_id"]).company_profile.id
            w.call(None,"/api/auth/login","POST",403,json=dict(payload,role=role))
            w.call("admin",f"/api/admin/company/{profile}/approve","POST")
        client = w.client(None)
        login = client.post("/api/auth/login",json=dict(payload,role=role))
        assert login.status_code==200 and login.json["role"]==role and login.headers["X-CSRF-Token"]
    drive = w.call("company","/api/company/drives","POST",201,json=dict(job_title="Engineer",
        job_description="Develop",eligibility_branches=[BRANCH],eligibility_cgpa=7,
        eligibility_year=4,application_deadline=FUTURE))
    assert w.call("admin",f"/api/admin/drive/{drive['drive_id']}/approve","POST")["status"]=="Approved"
    dashboard = w.call("admin","/api/admin/dashboard")
    assert (dashboard["total_students"],dashboard["total_companies"],dashboard["total_drives"]) == (5,4,3)


def test_eligibility_and_duplicate_applications(world):
    w = world
    path = f"/api/student/drives/{w.ids.Approved}/apply"
    assert w.call("low",path,"POST",403,json={})["error"]=="ineligible"
    assert w.call("alice",path,"POST",201,json={})["status"]=="Applied"
    assert w.call("alice",path,"POST",409,json={})["error"]=="already_applied"


@pytest.mark.parametrize("assessment",[True,False])
@pytest.mark.parametrize("action,status",[("accept","Accepted"),("decline","Declined")])
def test_offer_journey_with_and_without_exam(world,assessment,action,status):
    w = world
    if assessment:
        w.draft().publish().submit()
    for suffix,body,expected in [("shortlist",{},"Shortlisted"),
            ("schedule-interview",dict(interview_datetime=FUTURE),"Interview Scheduled"),("select",{},"Selected")]:
        assert w.call("company",w.decision+"/"+suffix,"POST",json=body)["status"]==expected
    path = f"/api/student/applications/{w.ids.alice_app}/{action}-offer"
    w.call("bob",path,"POST",403)
    assert w.call("alice",path,"POST")["offer_status"]==status
    assert w.call("alice","/api/student/applications")["applications"][0]["offer_status"]==status
