from decimal import Decimal as D
from types import SimpleNamespace as Obj
import pytest
from lab import NOW
from services.assessment_service import finalize, qualification, average_score


def grade(kind, marks, selection, count=1):
    questions = [Obj(id=i, question_type=kind, marks=D(marks),
                     correct_answers=list("ABC" if kind == "MSQ" else "A")) for i in range(count)]
    attempt = Obj(answers={str(i): list(selection) for i in range(count)}, maximum=D(marks)*count, marked=[0])
    finalize(Obj(questions=questions), attempt, NOW)
    return attempt


@pytest.mark.parametrize("selection,expected", [("ABC",3),("CBA",3),("AB",2),("A",1),
    ("AD",0),("ABD",0),("ABCD",0),("D",0),("",0)])
def test_msq_partial_credit(selection, expected):
    assert grade("MSQ","3",selection).score == expected


@pytest.mark.parametrize("selection,expected", [("A","2.5"),("B","0"),("","0")])
def test_mcq_marked_exact_only(selection, expected):
    assert grade("MCQ","2.5",selection).score == D(expected)


@pytest.mark.parametrize("weight,n,score,percent", [
    ("1",1,"0.3333","33.33"),("1",3,"1","33.33"),("0.5",1,"0.1667","33.33"),("0",1,"0","0")])
def test_round_once_and_zero(weight,n,score,percent):
    attempt = grade("MSQ", weight, "A", n)
    assert (attempt.score, attempt.percentage) == (D(score),D(percent))


def test_average_half_up_excludes_missing():
    assert average_score([None,grade("MCQ","0.0001","A"),grade("MCQ","1","")]) == 0.0001
    assert average_score([]) is None


def test_halfway_score_and_percent_round_up():
    q = Obj(id=1,question_type="MSQ",correct_answers=["A","B"],marks=D("0.0001"))
    other = Obj(id=2,question_type="MCQ",correct_answers=["B"],marks=D("0.9999"))
    row = Obj(answers={"1":["A"]},maximum=D("1"))
    finalize(Obj(questions=[q,other]),row,NOW)
    assert (row.score,row.percentage)==(D("0.0001"),D("0.01"))


@pytest.mark.parametrize("cutoff,label", [(None,"No Cutoff"),("1","Qualified"),("1.0001","Below Cutoff"),("0.9999","Qualified")])
def test_cutoff_comparison(cutoff,label):
    assert qualification(Obj(passing_mark=D(cutoff) if cutoff else None), grade("MCQ","1","A")) == label
