import pytest

from app.ai import priority, similarity


@pytest.mark.parametrize(
    "text,category,expected",
    [
        ("There is a ransom note on my screen", "Security", "critical"),
        ("The entire office cannot work", "Network", "critical"),
        ("My laptop will not turn on", "Hardware", "high"),
        ("Suspicious popup", "Security", "high"),
        ("Please install Zoom", "Software", "low"),
        ("Excel shows a warning", "Software", "medium"),
    ],
)
def test_priority_rules(text, category, expected):
    assert priority.predict(text, category)[0] == expected


def test_similarity_finds_only_related_text():
    rows = [(1, "vpn connection times out at home"), (2, "printer paper jam")]
    assert [i for i, _ in similarity.find_similar("vpn times out from home", rows)] == [1]
    assert similarity.find_similar("the and of", rows) == []
