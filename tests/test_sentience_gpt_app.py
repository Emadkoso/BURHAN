import os
import unittest
from unittest.mock import patch

from apps.sentience_gpt.server import build_embedding_fn, provider_config


class ProviderConfigTests(unittest.TestCase):
    def test_prefers_openrouter_by_default_when_multiple_keys_exist(self):
        env = {
            "OPENROUTER_API_KEY": "or-secret",
            "GEMINI_API_KEY": "gem-secret",
            "OPENAI_API_KEY": "oa-secret",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "openrouter")
        self.assertEqual(cfg["api_key"], "or-secret")
        self.assertEqual(cfg["base_url"], "https://openrouter.ai/api/v1")

    def test_explicit_provider_selection(self):
        env = {
            "SENTIENCE_LLM_PROVIDER": "gemini",
            "GEMINI_API_KEY": "gem-secret",
            "GEMINI_MODEL": "gemini-test-model",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "gemini")
        self.assertEqual(cfg["model"], "gemini-test-model")

    def test_cerebras_provider_configuration(self):
        env = {
            "CEREBRAS_API_KEY": "cerebras-secret",
            "CEREBRAS_MODEL": "gpt-oss-120b",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "cerebras")
        self.assertEqual(cfg["api_key"], "cerebras-secret")
        self.assertEqual(cfg["base_url"], "https://api.cerebras.ai/v1")
        self.assertEqual(cfg["model"], "gpt-oss-120b")

    def test_explicit_cerebras_provider_selection(self):
        env = {
            "SENTIENCE_LLM_PROVIDER": "cerebras",
            "CEREBRAS_API_KEY": "cerebras-secret",
            "CEREBRAS_MODEL": "cerebras-test-model",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "cerebras")
        self.assertEqual(cfg["model"], "cerebras-test-model")

    def test_custom_openai_compatible_endpoint(self):
        env = {
            "SENTIENCE_LLM_API_KEY": "custom-secret",
            "SENTIENCE_LLM_BASE_URL": "https://example.invalid/v1",
            "SENTIENCE_LLM_MODEL": "test-model",
        }
        with patch.dict(os.environ, env, clear=True):
            cfg = provider_config()
        self.assertEqual(cfg["provider"], "custom")
        self.assertEqual(cfg["base_url"], "https://example.invalid/v1")

    def test_missing_provider_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                provider_config()

class LocalEmbeddingConfigTests(unittest.TestCase):
    def test_embeddings_are_disabled_without_local_model_path(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(build_embedding_fn())

    def test_model_load_is_lazy_and_local_only(self):
        import sys
        import tempfile
        import types

        calls = []

        class FakeSentenceTransformer:
            def __init__(self, model_path, local_files_only=False):
                calls.append(("load", model_path, local_files_only))

            def encode(self, text, normalize_embeddings=False, convert_to_numpy=False):
                calls.append(("encode", text, normalize_embeddings, convert_to_numpy))
                return [0.6, 0.8]

        fake_module = types.ModuleType("sentence_transformers")
        fake_module.SentenceTransformer = FakeSentenceTransformer
        with tempfile.TemporaryDirectory() as model_dir:
            with patch.dict(os.environ, {"SENTIENCE_EMBEDDING_MODEL_PATH": model_dir}, clear=True):
                with patch.dict(sys.modules, {"sentence_transformers": fake_module}):
                    embed = build_embedding_fn()
                    second_embed = build_embedding_fn()
                    self.assertEqual(calls, [])
                    self.assertEqual(embed("مرحبا"), [0.6, 0.8])
                    self.assertEqual(second_embed("hello"), [0.6, 0.8])
        self.assertEqual(calls[0], ("load", model_dir, True))
        self.assertEqual(calls[1], ("encode", "مرحبا", True, True))
        self.assertEqual(calls[2], ("encode", "hello", True, True))

    def test_missing_local_model_fails_only_when_embedding_is_used(self):
        with patch.dict(os.environ, {
            "SENTIENCE_EMBEDDING_MODEL_PATH": "/path/that/does/not/exist"
        }, clear=True):
            embed = build_embedding_fn()
        with self.assertRaisesRegex(RuntimeError, "directory is unavailable"):
            embed("query")


if __name__ == "__main__":
    unittest.main()
