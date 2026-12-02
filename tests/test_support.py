import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from google.genai import errors, types

from app.graph.builder import build_graph
from app.graph.nodes import MAX_STEPS, SupportAgent
from app.main import app
from app.tools.faq import PolicyIndex


class SupportTests(unittest.TestCase):
    def test_policy_evidence_context_and_ticket_persistence(self):
        with TemporaryDirectory() as tmp:
            url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{Path(tmp) / 'support.db'}"
            with patch.dict(os.environ, {"AGENT_MODE": "demo", "DATABASE_URL": url}):
                with TestClient(app) as client:
                    reply = client.post("/chat", json={"message": "Can I return a jacket after 12 days?"})
                    self.assertEqual(reply.status_code, 200)
                    policy_answer = reply.json()
                    self.assertEqual(policy_answer["sources"][0]["id"], "returns-window")
                    self.assertIn("30 calendar days", policy_answer["reply"])

                    order = client.post("/chat", json={"message": "Track order 12345."}).json()
                    follow_up = client.post("/chat", json={
                        "session_id": order["session_id"],
                        "message": "Which carrier is delivering it?",
                    }).json()
                    self.assertEqual(follow_up["order"]["order_id"], "12345")
                    self.assertEqual(follow_up["order"]["carrier"], "Blue Dart")

                    unknown = client.post("/chat", json={
                        "message": "Can I return an item I bought with a gift card?",
                    }).json()
                    self.assertEqual(unknown["sources"], [])
                    self.assertEqual(unknown["ticket"]["category"], "Policy question")

                    handoff = client.post("/chat", json={
                        "message": "My jacket arrived damaged. Can you approve a replacement?",
                    }).json()
                    ticket_id = handoff["ticket"]["id"]
                    self.assertEqual(handoff["ticket"]["category"], "Damaged item")
                    self.assertEqual(handoff["steps_taken"], 0)

                with TestClient(app) as client:
                    queue = {ticket["id"]: ticket for ticket in client.get("/tickets").json()}
                    self.assertEqual(queue[ticket_id]["status"], "open")
                    resolved = client.patch(f"/tickets/{ticket_id}/resolve")
                    self.assertEqual(resolved.json()["status"], "resolved")

                with TestClient(app) as client:
                    queue = {ticket["id"]: ticket for ticket in client.get("/tickets").json()}
                    self.assertEqual(queue[ticket_id]["status"], "resolved")

    def test_hindi_policy_order_follow_up_and_human_review(self):
        with TemporaryDirectory() as tmp:
            url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{Path(tmp) / 'support.db'}"
            with patch.dict(os.environ, {"AGENT_MODE": "demo", "DATABASE_URL": url}), TestClient(app) as client:
                policy = client.post("/chat", json={"message": "क्या मैं 12 दिन बाद जैकेट वापस कर सकता हूँ?"}).json()
                self.assertEqual(policy["language"], "hi")
                self.assertEqual(policy["sources"][0]["id"], "returns-window")
                self.assertIn("30 कैलेंडर दिनों", policy["reply"])
                self.assertIn("स्टोर की नीतियाँ", policy["sources"][0]["source"])

                ask = client.post("/chat", json={"message": "मेरा ऑर्डर कहाँ है?"}).json()
                self.assertIn("पाँच अंकों", ask["reply"])
                session_id = ask["session_id"]
                order = client.post("/chat", json={"session_id": session_id, "message": "१२३४५"}).json()
                self.assertEqual(order["order"]["order_id"], "12345")
                self.assertIn("रास्ते में है", order["reply"])
                follow_up = client.post("/chat", json={
                    "session_id": session_id, "message": "कौन सा कूरियर इसे डिलीवर कर रहा है?",
                }).json()
                self.assertEqual(follow_up["order"]["carrier"], "Blue Dart")

                message = "मेरी जैकेट टूटी हुई आई है। क्या इसे बदल सकते हैं?"
                handoff = client.post("/chat", json={"message": message}).json()
                self.assertEqual(handoff["ticket"]["category"], "Damaged item")
                self.assertIn("सहायता टीम", handoff["reply"])
                self.assertEqual(handoff["ticket"]["summary"], message)

                unsupported = client.post("/chat", json={
                    "message": "क्या गिफ़्ट कार्ड से खरीदा गया सामान वापस कर सकता हूँ?",
                }).json()
                self.assertEqual(unsupported["ticket"]["category"], "Policy question")
                self.assertEqual(unsupported["sources"], [])

    def test_invalid_order_number_stays_in_tracking_without_opening_ticket(self):
        with TemporaryDirectory() as tmp:
            url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{Path(tmp) / 'support.db'}"
            with patch.dict(os.environ, {"AGENT_MODE": "demo", "DATABASE_URL": url}), TestClient(app) as client:
                ask = client.post("/chat", json={"message": "Where is my order?"}).json()
                session_id = ask["session_id"]
                for message in ("70F49", "#1234", "Order #A12345B"):
                    with self.subTest(message=message):
                        result = client.post("/chat", json={
                            "session_id": session_id, "message": message,
                        }).json()
                        self.assertIn("five-digit order number", result["reply"])
                        self.assertIsNone(result["ticket"])
                        self.assertIsNone(result["order"])

                order = client.post("/chat", json={
                    "session_id": session_id, "message": "12345",
                }).json()
                self.assertEqual(order["order"]["carrier"], "Blue Dart")
                self.assertIsNone(order["ticket"])

                new_chat = client.post("/chat", json={"message": "Where is my order?"}).json()
                policy = client.post("/chat", json={
                    "session_id": new_chat["session_id"],
                    "message": "Can I return a jacket after 12 days?",
                }).json()
                self.assertEqual(policy["sources"][0]["id"], "returns-window")
                self.assertIsNone(policy["ticket"])

    def test_graph_escalates_without_executing_a_tool_on_the_last_step(self):
        policy = Mock()
        policy.search.return_value = [{"id": "returns-window", "text": "30 days"}]
        call = types.FunctionCall(name="search_faq", args={"query": "returns"})
        content = types.Content(role="model", parts=[types.Part(function_call=call)])
        client = SimpleNamespace(models=Mock())
        client.models.generate_content.return_value = SimpleNamespace(
            function_calls=[call], candidates=[SimpleNamespace(content=content)]
        )
        agent = SupportAgent(policy, client)
        agent.execute_tool = Mock(wraps=agent.execute_tool)
        result = build_graph(agent).invoke({
            "question": "How many days do I have to return an item?",
            "history": [], "steps": 0, "trace": [],
        })

        self.assertEqual(result["steps"], MAX_STEPS)
        self.assertEqual(client.models.generate_content.call_count, MAX_STEPS)
        self.assertEqual(agent.execute_tool.call_count, MAX_STEPS - 1)
        self.assertIn("three-step", result["reason"])
        second_request = client.models.generate_content.call_args_list[1].kwargs["contents"]
        self.assertEqual(second_request[-2].parts[0].function_call.name, "search_faq")
        self.assertEqual(second_request[-1].parts[0].function_response.name, "search_faq")

    def test_rate_limit_falls_back_to_hindi_policy_excerpt(self):
        client = SimpleNamespace(models=Mock())
        client.models.generate_content.side_effect = errors.ClientError(
            429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Rate limited"}}
        )
        result = build_graph(SupportAgent(PolicyIndex(), client)).invoke({
            "question": "रिफंड मिलने में कितना समय लगता है?",
            "language": "hi", "history": [], "steps": 0, "trace": [],
        })
        self.assertEqual(result["steps"], 1)
        self.assertIn("Local fallback", result["trace"])
        self.assertEqual(result["sources"][0]["id"], "refund-timing")
        self.assertIn("पाँच कार्यदिवसों", result["reply"])

    def test_small_talk_leaves_queue_empty_and_quality_complaints_open_tickets(self):
        with TemporaryDirectory() as tmp:
            url = f"sqlite:///{Path(tmp) / 'support.db'}"
            with patch.dict(os.environ, {"AGENT_MODE": "demo", "DATABASE_URL": url}), TestClient(app) as client:
                for text in ("How are you?", "wow!", "नमस्ते।"):
                    with self.subTest(text=text):
                        result = client.post("/chat", json={"message": text}).json()
                        self.assertIsNone(result["ticket"])
                        self.assertEqual(result["steps_taken"], 0)
                self.assertEqual(client.get("/tickets").json(), [])

                for text in ("The product quality is very bad.", "सामान की गुणवत्ता बहुत खराब है।"):
                    with self.subTest(text=text):
                        result = client.post("/chat", json={"message": text}).json()
                        self.assertEqual(result["ticket"]["category"], "Product quality")
                        self.assertEqual(result["ticket"]["summary"], text)
                        self.assertEqual(result["sources"], [])
                self.assertEqual(len(client.get("/tickets").json()), 2)

    def test_unretrieved_citation_triggers_human_review(self):
        decision = SupportAgent.final_answer(
            {"question": "Can I return a jacket?", "history": [], "sources": []},
            '{"status": "resolved", "answer": "Yes", "source_id": "fabricated-policy"}',
        )
        self.assertEqual(decision["route"], "escalate")
        self.assertEqual(decision["category"], "policy_question")


if __name__ == "__main__":
    unittest.main()
