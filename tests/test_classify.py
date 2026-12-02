import pytest

from sec_pipeline.classify import KeywordClassifier, html_to_text, load_categories, mask_item_headings


def test_html_to_text_drops_tags_and_styles():
    text = html_to_text("<html><style>p {color: red}</style><p>Hello&nbsp;there</p><p>World</p></html>")
    assert "color" not in text
    assert "Hello there" in text and "World" in text


def test_masking_removes_item_codes_and_titles():
    text = "Item 2.02 Results of Operations and Financial Condition.\nRevenue grew.\nSee Item 9.01 below."
    masked = mask_item_headings(text)
    assert "2.02" not in masked and "Results of Operations" not in masked
    assert "9.01" not in masked
    assert "Revenue grew." in masked


def test_categories_exclude_exhibits():
    categories = load_categories()
    assert "exhibits" not in categories
    assert "earnings_results" in categories


def test_keyword_baseline_finds_executive_change():
    clf = KeywordClassifier(load_categories())
    pred = clf.classify("The Board appointed Daniel Reyes as Chief Financial Officer.")
    assert pred.categories == ["executive_change"]


def test_keyword_baseline_falls_back_to_other():
    clf = KeywordClassifier(load_categories())
    assert clf.classify("The company moved its headquarters.").categories == ["other_event"]


def test_claude_classifier_request_and_parsing(monkeypatch):
    """Checks the request we send and how the reply is parsed, with a fake client (no API call, no cost)."""
    pytest.importorskip("anthropic")
    from types import SimpleNamespace

    from sec_pipeline.classify import ClaudeClassifier

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")
    clf = ClaudeClassifier(load_categories(), model="claude-opus-5-5")
    sent = {}

    def fake_create(**kwargs):
        sent.update(kwargs)
        return SimpleNamespace(
            stop_reason="end_turn",
            model="claude-opus-5-5",
            content=[SimpleNamespace(type="text", text='{"categories": ["executive_change"], "summary": "CFO left."}')],
            usage=SimpleNamespace(input_tokens=900, output_tokens=40),
        )

    monkeypatch.setattr(clf.client.beta.messages, "create", fake_create)
    pred = clf.classify("The chief financial officer resigned.")

    assert pred.categories == ["executive_change"]
    assert pred.summary == "CFO left."
    assert pred.input_tokens == 900
    schema = sent["output_config"]["format"]["schema"]
    assert "exhibits" not in schema["properties"]["categories"]["items"]["enum"]
    assert "Item" not in sent["messages"][0]["content"]
