from app.services.step_editor import commit_step


def test_commit_insert_below_selected():
    steps = [1, 2, 3]
    idx, edit = commit_step(steps, 99, selected_index=1, edit_index=None)
    assert steps == [1, 2, 99, 3]
    assert idx == 2
    assert edit is None
