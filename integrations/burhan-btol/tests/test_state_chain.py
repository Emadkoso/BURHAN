from btol.state_chain import GENESIS_HASH, StateChain

def test_hash_link_and_monotonic_sequence():
    chain = StateChain()
    first = chain.append("t1", 1, {"error": 0.2})
    second = chain.append("t2", 2, {"error": 0.1})
    assert first["prev_state_hash"] == GENESIS_HASH
    assert second["prev_state_hash"] == first["state_hash"]
    assert second["monotonic_sequence"] == 2
    assert StateChain.verify(first, GENESIS_HASH, 1)
    assert StateChain.verify(second, first["state_hash"], 2)

def test_tampering_breaks_verification():
    state = StateChain().append("t", 0, {"x": 1})
    state["learning_record"]["x"] = 2
    assert not StateChain.verify(state)
