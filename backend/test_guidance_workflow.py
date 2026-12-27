import base64
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from google.auth.exceptions import DefaultCredentialsError, TransportError

import database
import kannada_tts
import main
from kannada_tts import KannadaTtsUnavailable, split_text, synthesize_kannada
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

    def test_long_kannada_text_is_split_without_losing_punctuation_or_text(self):
        text = " ".join(["ಇದು ಮೊದಲ ಸೂಚನೆ. ಇದು ಮುಂದಿನ ಸೂಚನೆ।"] * 400)
        chunks = split_text(text)
        self.assertGreater(len(chunks), 1)
        self.assertEqual("".join(chunks), text)
        self.assertTrue(all(len(chunk.encode("utf-8")) <= kannada_tts.MAX_CHUNK_BYTES for chunk in chunks))
        self.assertEqual("".join(chunks).count("."), text.count("."))
        self.assertEqual("".join(chunks).count("।"), text.count("।"))

    def test_cloud_voice_and_session_cache_use_mocked_google_client(self):
        kannada_tts.clear_audio_cache()
        session_id = 9_821_006
        text = "ನಮಸ್ಕಾರ. ದಯವಿಟ್ಟು ಈ ಸೂಚನೆ ಕೇಳಿ।"
        with patch.dict(os.environ, {"GOOGLE_TTS_KN_VOICE": "kn-IN-Wavenet-A"}):
            with patch.object(kannada_tts.texttospeech, "TextToSpeechClient") as client_factory:
                client = client_factory.return_value
                client.synthesize_speech.return_value = SimpleNamespace(audio_content=b"mock-mp3")

                first, was_cached, voice = synthesize_kannada(text, session_id)
                second, replayed_cached, _ = synthesize_kannada(text, session_id)
                isolated, other_session_cached, _ = synthesize_kannada(text, session_id + 1)

                self.assertEqual(first, (b"mock-mp3",))
                self.assertFalse(was_cached)
                self.assertTrue(replayed_cached)
                self.assertEqual(second, first)
                self.assertEqual(isolated, first)
                self.assertFalse(other_session_cached)
                self.assertEqual(voice, "kn-IN-Wavenet-A")
                self.assertEqual(client.synthesize_speech.call_count, 2)
                call = client.synthesize_speech.call_args
                self.assertEqual(call.kwargs["voice"].language_code, "kn-IN")
                self.assertEqual(call.kwargs["voice"].name, "kn-IN-Wavenet-A")
                self.assertEqual(call.kwargs["audio_config"].speaking_rate, 0.82)

    def test_long_text_is_sent_to_google_in_all_punctuation_preserving_chunks(self):
        text = " ".join(["ನಮಸ್ಕಾರ. ಮುಂದಿನ ಹಂತವನ್ನು ಓದಿ।"] * 400)
        expected_chunks = split_text(text)
        with patch.dict(os.environ, {"GOOGLE_TTS_KN_VOICE": "kn-IN-Wavenet-A"}):
            with patch.object(kannada_tts.texttospeech, "TextToSpeechClient") as client_factory:
                client = client_factory.return_value
                client.synthesize_speech.return_value = SimpleNamespace(audio_content=b"mock-mp3")

                audio_chunks, cached, _ = synthesize_kannada(text, None)

        sent_chunks = [
            call.kwargs["input"].text
            for call in client.synthesize_speech.call_args_list
        ]
        self.assertEqual(len(sent_chunks), len(expected_chunks))
        self.assertEqual("".join(sent_chunks), text)
        self.assertEqual(len(audio_chunks), len(expected_chunks))
        self.assertFalse(cached)
        self.assertTrue(all(len(chunk.encode("utf-8")) <= kannada_tts.MAX_CHUNK_BYTES for chunk in sent_chunks))

    def test_unrelated_voice_and_missing_credentials_are_reported(self):
        with patch.dict(os.environ, {"GOOGLE_TTS_KN_VOICE": "en-IN-Wavenet-D"}):
            with self.assertRaises(KannadaTtsUnavailable):
                synthesize_kannada("ನಮಸ್ಕಾರ", None)

        with patch.dict(os.environ, {"GOOGLE_TTS_KN_VOICE": "kn-IN-Wavenet-A"}):
            with patch.object(
                kannada_tts.texttospeech,
                "TextToSpeechClient",
                side_effect=DefaultCredentialsError("credentials unavailable"),
            ):
                with self.assertRaises(KannadaTtsUnavailable):
                    synthesize_kannada("ನಮಸ್ಕಾರ", None)

            with patch.object(
                kannada_tts.texttospeech,
                "TextToSpeechClient",
                side_effect=TransportError("network unavailable"),
            ):
                with self.assertRaises(KannadaTtsUnavailable):
                    synthesize_kannada("ನಮಸ್ಕಾರ", None)

    def test_speech_endpoint_returns_playable_chunk_payload_and_reports_provider_failure(self):
        client = TestClient(main.app)
        session_id = 9_821_007
        with patch.object(
            main,
            "synthesize_kannada",
            return_value=((b"first-mp3", b"second-mp3"), False, "kn-IN-Wavenet-A"),
        ) as synthesize:
            response = client.post("/api/speech/kannada", json={
                "text": "ನಮಸ್ಕಾರ.",
                "session_id": session_id,
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "private, no-store")
        payload = response.json()
        self.assertEqual(payload["language"], "kn-IN")
        self.assertEqual(payload["voice"], "kn-IN-Wavenet-A")
        self.assertEqual(payload["content_type"], "audio/mpeg")
        self.assertEqual(
            payload["audio_chunks"],
            [base64.b64encode(b"first-mp3").decode("ascii"), base64.b64encode(b"second-mp3").decode("ascii")],
        )
        synthesize.assert_called_once_with("ನಮಸ್ಕಾರ.", session_id)

        with patch.object(main, "synthesize_kannada", side_effect=KannadaTtsUnavailable):
            unavailable = client.post("/api/speech/kannada", json={"text": "ನಮಸ್ಕಾರ."})
        self.assertEqual(unavailable.status_code, 503)
        self.assertIn("Kannada cloud speech is unavailable", unavailable.json()["detail"])

    def test_speech_endpoint_rejects_text_over_google_request_limit(self):
        response = TestClient(main.app).post(
            "/api/speech/kannada",
            json={"text": "ಕ" * 17_000},
        )
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
