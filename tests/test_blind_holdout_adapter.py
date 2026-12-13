import benchmarks.blind_holdout_adapter as adapter


def normalize_arabic(text):
    return adapter.re.sub(
        r"[\u064B-\u065F\u0670]", "", text.lower()
    ).replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")


def test_adapter_wires_shared_multilingual_encoder_and_abstention(monkeypatch):
    captured = {}

    class FakeEncoder:
        pass

    encoder = FakeEncoder()
    monkeypatch.setattr(adapter, "_SEMANTIC_ENCODER", encoder)
    monkeypatch.setenv("SENTIENCE_OPENAI_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("SENTIENCE_MODEL", "test-model")
    monkeypatch.setenv("SENTIENCE_API_KEY", "test-key")

    class FakeModel:
        def __init__(self, *args, **kwargs):
            pass

    class FakeMemory:
        def observe(self, *args, **kwargs):
            pass

    class FakeBrain:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            self.memory = FakeMemory()

        def run(self, query):
            captured["query"] = query
            return {"response": "Insufficient evidence to answer.", "model_calls": 1}

    monkeypatch.setattr(adapter, "OpenAICompatibleChatAdapter", FakeModel)
    monkeypatch.setattr(adapter, "UniversalAgentBrain", FakeBrain)

    result = adapter.predict_blind_holdout(
        memories=[{"id": "m1", "text": "A stored fact."}],
        query="What happened?",
        case_id="case-1",
    )

    assert captured["embedding_fn"] is encoder
    assert captured["query"] == "What happened?"
    assert result["abstained"] is True
    assert result["model_calls"] == 1


def test_adapter_detects_arabic_abstention():
    answer = "لا أعلم، لا توجد معلومات كافية."
    assert adapter._ABSTENTION.search(normalize_arabic(answer))


def test_adapter_detects_common_arabic_missing_evidence_phrases():
    phrases = [
        "لا اعرف",
        "لا توجد معلومات كافية",
        "لا تتوفر معلومات كافية",
        "لم يرد ذلك في الذاكرة",
        "المعلومات غير متاحة",
    ]
    for phrase in phrases:
        assert adapter._ABSTENTION.search(normalize_arabic(phrase)), phrase
