import base64
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

import database
import main
from knowledge_base import DOCUMENTS, SCHEMES


class GuidanceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "test.db"
        database.init_db()
        self.client = TestClient(main.app)

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_all_schemes_languages_readiness_routing_and_resume(self):
        for scheme_id, scheme in SCHEMES.items():
            for language in ("kn", "hi", "en"):
                with self.subTest(scheme=scheme_id, language=language):
                    eligibility = {
                        "scheme_id": scheme_id,
                        "language": language,
                        "adult": True,
                        "resident": True,
                        "girl": scheme_id == "ssy",
                        "age60": scheme_id == "scss",
                    }
                    checked = self.client.post("/api/eligibility", json=eligibility)
                    self.assertEqual(checked.status_code, 200)
                    self.assertEqual(checked.json()["status"], "potential")
                    session_id = checked.json()["session_id"]

                    first_document = scheme["documents"][0]
                    missing = self.client.post("/api/guidance", json={
                        "scheme_id": scheme_id,
                        "language": language,
                        "session_id": session_id,
                    })
                    self.assertEqual(missing.status_code, 409)

                    for document_key in scheme["documents"]:
                        saved = self.client.post("/api/documents", json={
                            "scheme_id": scheme_id,
                            "document_key": document_key,
                            "available": True,
                            "language": language,
                            "session_id": session_id,
                        })
                        self.assertEqual(saved.status_code, 200)

                    generated = self.client.post("/api/guidance", json={
                        "scheme_id": scheme_id,
                        "language": language,
                        "session_id": session_id,
                    })
                    self.assertEqual(generated.status_code, 200)
                    guidance = generated.json()
                    self.assertEqual(guidance["scheme_id"], scheme_id)
                    self.assertEqual(guidance["language"], language)
                    self.assertTrue(all(guidance["document_readiness"].values()))
                    self.assertEqual(len(guidance["steps"]), 9)
                    self.assertTrue(guidance["source"]["url"].startswith("https://"))
                    self.assertIn(scheme["name"][language], guidance["steps"][0]["text"])
                    self.assertIn(
                        DOCUMENTS[first_document][language][0],
                        guidance["steps"][1]["text"],
                    )
                    if language == "kn":
                        self.assertGreaterEqual(ord(guidance["steps"][0]["title"][0]), 0x0C80)
                    elif language == "hi":
                        self.assertGreaterEqual(ord(guidance["steps"][0]["title"][0]), 0x0900)
                    else:
                        self.assertEqual(guidance["steps"][0]["title"], "Where to visit")
                    self.assertNotIn("1", guidance["steps"][6]["text"])
                    self.assertEqual(
                        {run["agent"] for run in guidance["agent_runs"]},
                        {"understanding", "scheme", "eligibility", "documents"},
                    )
                    self.assertIn(first_document, guidance["document_readiness"])

                    progress = self.client.post(
                        f"/api/guidance/progress?session_id={session_id}",
                        json={"scheme_id": scheme_id, "current_step": 4},
                    )
                    self.assertEqual(progress.status_code, 200)
                    resumed = self.client.get(
                        f"/api/sessions/{session_id}/workflow?scheme_id={scheme_id}"
                    ).json()
                    self.assertEqual(resumed["workflow"]["current_step"], 4)
                    self.assertEqual(resumed["workflow"]["language"], language)
                    self.assertEqual(resumed["workflow"]["scheme_id"], scheme_id)
                    self.assertEqual(len(resumed["workflow"]["guidance"]), 9)

                    follow_up = self.client.post("/api/guidance/question", json={
                        "scheme_id": scheme_id,
                        "language": language,
                        "session_id": session_id,
                        "question": {
                            "kn": "ಯಾವ ಪಾವತಿ ಬೇಕು?",
                            "hi": "कितना भुगतान चाहिए?",
                            "en": "What payment is required?",
                        }[language],
                    })
                    self.assertEqual(follow_up.status_code, 200)
                    self.assertTrue(
                        follow_up.json()["response"].startswith(guidance["steps"][6]["text"])
                    )
                    self.assertEqual(
                        {run["agent"] for run in follow_up.json()["agent_runs"]},
                        {"understanding", "scheme", "eligibility", "documents"},
                    )

                    con = database.connect()
                    stored = con.execute("""
                        SELECT scheme_id, language, current_step, document_readiness
                        FROM guidance_workflows
                        WHERE session_id = ? AND scheme_id = ?
                    """, (session_id, scheme_id)).fetchone()
                    con.close()
                    self.assertEqual(stored["scheme_id"], scheme_id)
                    self.assertEqual(stored["language"], language)
                    self.assertEqual(stored["current_step"], 4)

                    unchecked = self.client.post("/api/documents", json={
                        "scheme_id": scheme_id,
                        "document_key": first_document,
                        "available": False,
                        "language": language,
                        "session_id": session_id,
                    })
                    self.assertEqual(unchecked.status_code, 200)
                    self.assertFalse(self.client.get(
                        f"/api/sessions/{session_id}/guidance?scheme_id={scheme_id}"
                    ).json()["found"])
                    blocked_progress = self.client.post(
                        f"/api/guidance/progress?session_id={session_id}",
                        json={"scheme_id": scheme_id, "current_step": 5},
                    )
                    self.assertEqual(blocked_progress.status_code, 404)

    def test_guidance_requires_completed_eligibility(self):
        response = self.client.post("/api/eligibility", json={
            "scheme_id": "ssy",
            "language": "en",
        })
        session_id = response.json()["session_id"]
        for document_key in SCHEMES["ssy"]["documents"]:
            self.client.post("/api/documents", json={
                "scheme_id": "ssy",
                "document_key": document_key,
                "available": True,
                "language": "en",
                "session_id": session_id,
            })
        guidance = self.client.post("/api/guidance", json={
            "scheme_id": "ssy",
            "language": "en",
            "session_id": session_id,
        })
        self.assertEqual(guidance.status_code, 409)

    def test_protection_guidance_is_complete_and_localized(self):
        for language in ("kn", "hi", "en"):
            with self.subTest(language=language):
                response = self.client.post("/api/protection", json={"language": language})
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data["language"], language)
                self.assertEqual(len(data["guidance"]), 6)
                self.assertTrue(data["intro"])
                self.assertTrue(data["notice"])
                self.assertTrue(all(step["title"] and step["text"] for step in data["guidance"]))
                self.assertEqual(data["agent_runs"], ["understanding", "protection"])

    def test_scheme_source_titles_match_selected_language(self):
        expected = {
            "kn": "ಅಧಿಕೃತ ಯೋಜನೆ ಮಾಹಿತಿ",
            "hi": "योजना की आधिकारिक जानकारी",
            "en": "India Post official scheme information",
        }
        for language, title in expected.items():
            with self.subTest(language=language):
                schemes = self.client.get(f"/api/schemes?language={language}").json()
                self.assertTrue(all(scheme["source_title"] == title for scheme in schemes))
                detail = self.client.get(
                    f"/api/schemes/ssy?language={language}"
                ).json()
                self.assertEqual(detail["source_title"], title)


class KannadaSpeechTests(unittest.TestCase):
    def tearDown(self):
        kannada_tts.clear_audio_cache()

if __name__ == "__main__":
    unittest.main()
