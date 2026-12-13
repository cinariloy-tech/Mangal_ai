import unittest
from main import ChatRequest, Message, app


class MinimalGeminiChatTests(unittest.TestCase):
    def test_chat_request_accepts_message_and_history(self):
        request = ChatRequest(
            message="Merhaba",
            history=[Message(role="user", content="Selam")],
        )
        self.assertEqual(request.message, "Merhaba")
        self.assertEqual(request.history[0].role, "user")

    def test_only_minimal_chat_routes_are_exposed(self):
        paths = {route.path for route in app.routes}
        self.assertIn("/", paths)
        self.assertIn("/api/health", paths)
        self.assertIn("/api/chat", paths)
        self.assertNotIn("/api/dev/projects", paths)


if __name__ == "__main__":
    unittest.main()
