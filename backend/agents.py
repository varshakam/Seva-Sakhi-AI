from knowledge_base import SCHEMES, DOCUMENTS

AGENT_NAMES = ["understanding", "scheme", "eligibility", "documents", "protection"]

class VoiceQueryUnderstandingAgent:
    def run(self, text, language):
        lower = text.lower()
        scheme = "unknown"
        intent = "general"
        if any(k in lower for k in ["document", "documents", "ದಾಖಲೆ", "ದಾಖಲೆಗಳು", "दस्तावेज", "पेपर", "papers"]):
            intent = "documents"
        if intent != "documents" and any(k in lower for k in [
            "available schemes", "what schemes", "savings schemes", "scheme list", "list schemes",
            "ಯಾವ ಯೋಜನೆಗಳು ಲಭ್ಯ", "ಯಾವ ಉಳಿತಾಯ ಯೋಜನೆಗಳು ಲಭ್ಯ", "ಯಾವುದೇ ಯೋಜನೆ",
            "कौन-कौन", "कौन कौन", "उपलब्ध योजन", "बचत योजनाएं", "योजनाएं बताएं", "योजना सूची",
            "डाकघर में बचत", "पोस्ट ऑफिस में बचत", "schemes available"
        ]):
            intent = "scheme_list"
            return {"language": language, "intent": intent, "scheme": scheme, "text": text}
        if any(k in lower for k in ["ಸುಗನ್ಯ", "ಸುಕನ್ಯ", "ಸುಕನ್ಯ", "सुकन्या", "sukanya", "ssy"]): scheme = "ssy"
        elif any(k in lower for k in ["public provident", "ppf", "ಸಾರ್ವಜನಿಕ ಭವಿಷ್ಯ", "पब्लिक"]): scheme = "ppf"
        elif any(k in lower for k in ["senior", "ಹಿರಿಯ", "वरिष्ठ"]): scheme = "scss"
        elif any(k in lower for k in ["recurring", "rd", "ಠೇವಣಿ", "आवर्ती"]): scheme = "rd"
        elif any(k in lower for k in ["saving", "ಖಾತೆ", "बचत", "account"]): scheme = "savings"
        if intent == "general":
            if any(k in lower for k in ["eligible", "eligibility", "ಅರ್ಹತೆ", "योग्यता", "qualif"]): intent = "eligibility"
            elif any(k in lower for k in ["document", "ದಾಖಲೆ", "दस्तावेज", "papers"]): intent = "documents"
            elif any(k in lower for k in ["collection", "collect", "behalf", "ನಾನು", "लेने", "represent"]): intent = "protection"
            else: intent = "scheme"
        return {"language": language, "intent": intent, "scheme": scheme, "text": text}

class SchemeInformationAgent:
    def run(self, understood):
        sid = understood["scheme"]
        if sid not in SCHEMES:
            return {"found": False}
        return {"found": True, "scheme": SCHEMES[sid], "scheme_id": sid}

class EligibilityCheckingAgent:
    def run(self, understood, details=None):
        details = details or {}
        sid = understood["scheme"]
        if sid not in SCHEMES:
            missing = {"kn": "ಯೋಜನೆ ಆಯ್ಕೆ", "hi": "योजना चुनें", "en": "Choose a scheme"}
            return {"status": "missing", "missing": missing, "scheme_id": sid}
        missing_keys = []
        if not details.get("adult"): missing_keys.append("adult")
        if not details.get("resident"): missing_keys.append("resident")
        if sid == "ssy" and not details.get("girl"): missing_keys.append("girl")
        if sid == "scss" and not details.get("age60"): missing_keys.append("age60")
        result = {"status": "needs_info", "missing": missing_keys, "scheme_id": sid}
        if not missing_keys:
            result["status"] = "potential" if details.get("resident") else "not_eligible"
        return result

class DocumentAssistanceAgent:
    def run(self, understood):
        sid = understood["scheme"]
        keys = SCHEMES[sid]["documents"] if sid in SCHEMES else ["identity", "address", "photos"]
        readiness = understood.get("document_readiness", {})
        return {
            "scheme_id": sid,
            "documents": [
                {
                    "key": key,
                    "available": bool(readiness.get(key, False)),
                    "label": DOCUMENTS[key],
                }
                for key in keys
            ],
            "eligibility_result": understood.get("eligibility_result"),
        }

class BeneficiaryProtectionAgent:
    def run(self, understood=None):
        return {"consent_required": True, "staff_verification": True, "no_transaction_authority": True}

class AgentOrchestrator:
    def __init__(self):
        self.agents = {
            "understanding": VoiceQueryUnderstandingAgent(),
            "scheme": SchemeInformationAgent(),
            "eligibility": EligibilityCheckingAgent(),
            "documents": DocumentAssistanceAgent(),
            "protection": BeneficiaryProtectionAgent(),
        }
        self.runs = []

    def run(self, text, language, eligibility_details=None):
        self.runs = []
        understood = self.agents["understanding"].run(text, language)
        self._record("understanding", text, understood)
        specialist_results = {}

        if understood["intent"] in ("scheme", "eligibility", "documents") or understood["scheme"] != "unknown":
            specialist_results["scheme"] = self.agents["scheme"].run(understood)
            self._record("scheme", understood["scheme"], specialist_results["scheme"])

        if understood["intent"] == "eligibility":
            specialist_results["eligibility"] = self.agents["eligibility"].run(understood, eligibility_details)
            self._record("eligibility", eligibility_details or {}, specialist_results["eligibility"])

        if understood["intent"] == "documents":
            specialist_results["documents"] = self.agents["documents"].run(understood)
            self._record("documents", understood["scheme"], specialist_results["documents"])

        if understood["intent"] == "protection" or any(k in text.lower() for k in ["behalf", "ಪಕ್ಷ", "प्रतिनिधि", "collect", "collection"]):
            specialist_results["protection"] = self.agents["protection"].run(understood)
            self._record("protection", text, specialist_results["protection"])

        return {"understood": understood, "results": specialist_results, "runs": self.runs}

    def run_guidance(self, scheme_id, language, eligibility_details, document_readiness, text=None):
        self.runs = []
        text = text or f"Guide the next steps for {SCHEMES[scheme_id]['official_name']}"
        understood = self.agents["understanding"].run(text, language)
        understood.update({
            "scheme": scheme_id,
            "intent": "guidance",
            "language": language,
            "eligibility_details": eligibility_details,
            "document_readiness": document_readiness,
        })

        eligibility = self.agents["eligibility"].run(understood, eligibility_details)
        understood["eligibility_result"] = eligibility
        scheme = self.agents["scheme"].run(understood)
        documents = self.agents["documents"].run(understood)
        self._record("understanding", {
            "text": text,
            "scheme_id": scheme_id,
            "language": language,
            "eligibility_result": eligibility,
            "document_readiness": document_readiness,
        }, understood)
        self._record("scheme", understood, scheme)
        self._record("eligibility", understood, eligibility)
        self._record("documents", understood, documents)
        return {
            "understood": understood,
            "results": {
                "scheme": scheme,
                "eligibility": eligibility,
                "documents": documents,
            },
            "runs": self.runs,
        }

    def _record(self, name, input_value, output_value):
        self.runs.append({"agent": name, "status": "completed", "input": str(input_value)[:180], "output": str(output_value)[:180]})
