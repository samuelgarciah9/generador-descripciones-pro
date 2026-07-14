
def commit_step(steps, step, selected_index=None, edit_index=None):
    if edit_index is not None and 0 <= edit_index < len(steps):
        steps[edit_index] = step
        return edit_index, None

    if selected_index is not None and 0 <= selected_index < len(steps):
        insert_at = selected_index + 1
        steps.insert(insert_at, step)
        return insert_at, None

    steps.append(step)
    return len(steps) - 1, None
