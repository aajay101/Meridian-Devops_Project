from io import BytesIO
import pytest
from werkzeug.datastructures import FileStorage
from lab import HEADER, MCQ, MSQ, upload
from services.assessment_service import parse_questions


@pytest.mark.parametrize("rows", [[MCQ], [MSQ], [MCQ, MSQ], [MCQ]*250])
def test_csv_valid_rows_preserved(rows):
    questions = parse_questions(upload(rows))
    assert [(q.position, q.question_type, q.correct_answers) for q in questions] == [
        (i, r[0], r[6].split("|")) for i, r in enumerate(rows, 1)]


def test_csv_bom_quotes_and_case_preserved():
    row = ["MCQ", 'π, "x"  != C++', "X", "x", "a,b", "a  b", "B", "1"]
    q, = parse_questions(upload([row], encoding="utf-8-sig"))
    assert q.question == row[1]
    assert q.options == dict(zip("ABCD", row[2:6]))


@pytest.mark.parametrize("raw", [b"", b"\xff", (HEADER+'\r\n"open').encode(),
    b"x"*1048577, upload([]).read(), upload([MCQ]*251).read(),
    upload(header=HEADER[:-6]).read(), upload(header="bad,"+HEADER).read(),
    upload(header=HEADER.replace("option_a,option_b","option_b,option_a")).read()],
    ids=["empty","encoding","quotes","oversize","header-only","too-many","missing-marks","extra","order"])
def test_csv_invalid_file_rejected(raw):
    with pytest.raises(ValueError):
        parse_questions(FileStorage(stream=BytesIO(raw), filename="bad.csv"))


@pytest.mark.parametrize("row", [MCQ[:-1], MCQ+["x"]] + [
    MCQ[:i]+[value]+MCQ[i+1:] for i, value in
    [(0,"TF"), (0,"MSQ"), (1," "), (1,"a\0"), (3,""), (3,"Python"),
     (6,"Z"), (6,"A|B"), (6,"A|A"), (7,"")]])
def test_csv_error_identifies_row(row):
    with pytest.raises(ValueError, match="Row 3"):
        parse_questions(upload([MCQ, row]))


def test_csv_exact_limit_accepted():
    rows = [MCQ[:1]+["x"*10000]+MCQ[2:]]*100+[MCQ]
    left = 1048576-len(upload(rows).read())
    rows[-1] = MCQ[:1]+["a"*left+MCQ[1]]+MCQ[2:]
    assert len(upload(rows).read()) == 1048576
    assert len(parse_questions(upload(rows))) == 101
