from benchmarks.universal_cognitive_benchmark_v4_live import UniversalV4LiveExecutor


def test_live_executor_passes_multilingual_retrieval_provider_to_every_brain(tmp_path):
    class Encoder:
        def embed_query(self, text):
            return [1.0, 0.0]

        def embed_passage(self, text):
            return [1.0, 0.0]

    encoder = Encoder()
    reranker = lambda query, passage: 1.0
    executor = UniversalV4LiveExecutor(
        adapter=lambda messages: '{"response":"ok"}',
        persistence_root=str(tmp_path),
        embedding_fn=encoder,
        reranker_fn=reranker,
    )

    brain = executor._new_brain(lambda messages: '{"response":"ok"}')
    assert brain.embedding_fn is encoder
    assert brain.reranker_fn is reranker
