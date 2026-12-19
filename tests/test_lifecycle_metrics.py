from benchmarks.lifecycle import score


def test_missing_capture_is_not_a_retrieval_miss() -> None:
    result = score([{0, 1}, {1}, set()], {1}, [{1}, {1, 3}, {1}])
    assert result["captured"] == 1 and result["required"] == 2
    assert result["recall_hits"] == result["recall_required"] == 2
    assert result["joint_hits"] == 1 and result["questions"] == 2
    assert result["extra"] == 2 and result["false_answers"] == 1
