import unittest
from main import DEFAULT_MODEL, ChatRequest, Message, app


class MangalAIQwenTests(unittest.TestCase):
    def test_chat_request_accepts_message_and_history(self):
        request = ChatRequest(
            message="Merhaba",
            history=[Message(role="user", content="Selam")],
        )
        self.assertEqual(request.message, "Merhaba")
        self.assertEqual(request.history[0].role, "user")

    def test_default_model_is_qwen3(self):
        self.assertEqual(DEFAULT_MODEL, "Qwen/Qwen3-4B-Instruct-2507")

    def test_only_expected_routes_are_exposed(self):
        paths = {route.path for route in app.routes}
        self.assertIn("/", paths)
        self.assertIn("/api/health", paths)
        self.assertIn("/api/chat", paths)
        self.assertNotIn("/api/dev/projects", paths)


if __name__ == "__main__":
    unittest.main()
