from app.domain import processor


def test_condition_equal():
    assert processor.condition_matches("ABC", "=", "abc") is True


def test_process_row_description():
    steps = [
        ("COL", "", "", {"col": "A"}),
        ("SEP", "", "", {"text": "-"}),
        ("COL", "", "", {"col": "B"}),
    ]
    row = {"A": "X", "B": "Y"}
    assert processor.process_row_description(row, steps, prefix="P", suffix="S") == "PX-YS"


def test_process_rows_reports_progress():
    rows = [{"A": str(i)} for i in range(5)]
    steps = [("COL", "", "", {"col": "A"})]
    seen = []
    result = processor.process_rows(rows, steps, "A", progress=lambda done, total: seen.append((done, total)))
    assert len(result) == 5
    # siempre avisa al terminar con (total, total)
    assert seen[-1] == (5, 5)
    # el avance es monotono y nunca excede el total
    assert all(0 < d <= 5 and t == 5 for d, t in seen)
