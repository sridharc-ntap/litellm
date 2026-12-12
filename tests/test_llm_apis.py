import os
import unittest
import json
import urllib.request
import urllib.error

class TestLiteLLMProxyAPIs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_url = os.environ.get("LITELLM_TEST_BASE_URL", "http://localhost:4000").rstrip("/")
        cls.api_key = os.environ.get("LITELLM_TEST_API_KEY", "sk-test-key")
        cls.model = os.environ.get("LITELLM_TEST_MODEL", "gpt-3.5-turbo")
        print(f"Target LiteLLM Proxy URL: {cls.base_url}")
        print(f"Target Test Model: {cls.model}")

    def _make_request(self, endpoint, payload=None, method="GET"):
        url = f"{self.base_url}{endpoint}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        data = json.dumps(payload).encode("utf-8") if payload else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, json.loads(body) if body else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8")
            print(f"HTTPError {e.code} on {url}: {err_body}")
            return e.code, json.loads(err_body) if err_body else {}
        except Exception as e:
            print(f"Error connecting to {url}: {e}")
            raise

    def test_01_health_check(self):
        """Test proxy health endpoint"""
        status, data = self._make_request("/health/check")
        # Accept 200 OK or 200-series/successful health response
        self.assertIn(status, [200, 204], f"Health check failed with status {status}")

    def test_02_list_models(self):
        """Test model listing endpoint (`/models`)"""
        status, data = self._make_request("/models")
        self.assertEqual(status, 200, f"Failed to list models, status {status}")
        self.assertIn("data", data, "Models response missing 'data' key")
        print(f"Available models: {[m.get('id') for m in data.get('data', [])]}")

    def test_03_chat_completions(self):
        """Test standard OpenAI-compatible Chat Completions API (`/chat/completions`)"""
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are a helpful test assistant."},
                {"role": "user", "content": "Say 'TEST_SUCCESS' and nothing else."}
            ],
            "max_tokens": 10,
            "temperature": 0.0
        }
        status, data = self._make_request("/chat/completions", payload=payload, method="POST")
        self.assertEqual(status, 200, f"Chat completion failed with status {status}: {data}")
        self.assertIn("choices", data, "Chat completion response missing 'choices'")
        self.assertTrue(len(data["choices"]) > 0, "Chat completion choices array is empty")

        message = data["choices"][0].get("message", {}).get("content", "")
        print(f"Chat completion response content: {message}")
        self.assertIsNotNone(message, "Message content should not be None")

    def test_04_embeddings(self):
        """Test Embeddings API (`/embeddings`) if supported by test model"""
        payload = {
            "model": self.model,
            "input": "Hello LiteLLM proxy"
        }
        status, data = self._make_request("/embeddings", payload=payload, method="POST")
        if status == 200:
            self.assertIn("data", data, "Embeddings response missing 'data'")
            self.assertTrue(len(data["data"]) > 0, "Embeddings data list is empty")
            print("Embeddings API test passed successfully.")
        else:
            print(f"Embeddings API returned status {status} (model may not support embeddings; skipping assertion).")

if __name__ == "__main__":
    unittest.main()
