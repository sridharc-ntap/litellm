import os
import unittest
import json
import urllib.request
import urllib.error

class TestLiteLLMChatCompletion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Default to the direct in-cluster service URL to bypass ingress WAF / JS cookie challenges
        cls.base_url = os.environ.get(
            "LITELLM_TEST_BASE_URL",
            "http://dev-litellm-gateway.litellm-dev.svc.cluster.local:4000"
        ).rstrip("/")
        cls.api_key = os.environ.get("LITELLM_TEST_API_KEY", "sk-test-key")
        cls.model = os.environ.get("LITELLM_TEST_MODEL", "gemini-3.5-flash-lite")

        print("=" * 60)
        print(f"🚀 Starting LiteLLM Chat Completion Test Suite (Direct In-Cluster)")
        print(f"   Target Base URL : {cls.base_url}")
        print(f"   Target Model    : {cls.model}")
        print("=" * 60)

    def _make_request(self, endpoint, payload=None, method="GET"):
        url = f"{self.base_url}{endpoint}"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cls.api_key}" if 'cls' in locals() else f"Bearer {self.api_key}",
            "User-Agent": "LiteLLM-CI-TestClient/1.0"
        }
        # Use instance variables correctly
        headers["Authorization"] = f"Bearer {self.api_key}"

        data = json.dumps(payload).encode("utf-8") if payload else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)

        print(f"\n[HTTP {method}] Request -> {url}")
        if payload:
            print(f"[Payload]: {json.dumps(payload, indent=2)}")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status = resp.status
                body = resp.read().decode("utf-8")
                print(f"[HTTP Response] Status: {status}")
                print(f"[Response Body Preview]: {body[:500]}...")

                try:
                    parsed_json = json.loads(body) if body else {}
                    return status, parsed_json
                except json.JSONDecodeError as jde:
                    print(f"❌ ERROR: Failed to parse JSON response: {jde}")
                    print(f"Raw body received:\n{body}")
                    raise
        except urllib.error.HTTPError as e:
            status = e.code
            err_body = e.read().decode("utf-8")
            print(f"❌ HTTPError {status} on {url}")
            print(f"Error body:\n{err_body}")
            try:
                return status, json.loads(err_body) if err_body else {}
            except Exception:
                return status, {"raw_error": err_body}
        except Exception as e:
            print(f"❌ Connection Error on {url}: {e}")
            raise

    def test_chat_completion(self):
        """Test standard OpenAI-compatible Chat Completions API (`/chat/completions`)"""
        endpoint = "/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are a helpful test assistant."},
                {"role": "user", "content": "Say 'TEST_SUCCESS' and nothing else."}
            ],
            "max_tokens": 100,
        }

        status, data = self._make_request(endpoint, payload=payload, method="POST")

        self.assertEqual(
            status, 200,
            f"Chat completion failed with status {status}. Response data: {data}"
        )
        self.assertIn(
            "choices", data,
            f"Chat completion response missing 'choices' key. Response: {data}"
        )
        self.assertTrue(
            len(data["choices"]) > 0,
            "Chat completion choices array is empty."
        )

        message = data["choices"][0].get("message", {}).get("content", "")
        print(f"✅ Chat Completion Successful! Response content: '{message.strip()}'")
        self.assertIsNotNone(message, "Message content should not be None")

if __name__ == "__main__":
    unittest.main()
