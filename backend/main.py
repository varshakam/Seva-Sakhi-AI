import base64
import logging
import os
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import json

from database import init_db, connect
from knowledge_base import SCHEMES, DOCUMENTS
from agents import AgentOrchestrator
from kannada_tts import KannadaTtsUnavailable, synthesize_kannada

init_db()
app = FastAPI(title="SevaSakhi AI")
ALLOWED_ORIGINS = [o.strip() for o in os.getenv('ALLOWED_ORIGINS', '*').split(',') if o.strip()]
if not ALLOWED_ORIGINS:
    ALLOWED_ORIGINS = ['*']
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=['*'], allow_headers=['*'])
logger = logging.getLogger(__name__)

MAX_KANNADA_TEXT_BYTES = 50_000

class QueryRequest(BaseModel):
    text: str
    language: str = "kn"
    session_id: Optional[int] = None
    eligibility_details: Optional[dict] = None

class DocumentRequest(BaseModel):
    scheme_id: str
    document_key: str
    available: bool
    language: str = "kn"
    session_id: Optional[int] = None

class WorkflowStateRequest(BaseModel):
    scheme_id: str
    language: str = "kn"
    session_id: Optional[int] = None

class EligibilityRequest(BaseModel):
    scheme_id: str
    language: str = "kn"
    adult: bool = False
    resident: bool = False
    girl: bool = False
    age60: bool = False
    session_id: Optional[int] = None

class ProtectionRequest(BaseModel):
    language: str = "kn"
    scenario: str = "third_party_collection"
    session_id: Optional[int] = None

class GuidanceRequest(BaseModel):
    scheme_id: str
    language: str = "kn"
    session_id: int

class GuidanceProgressRequest(BaseModel):
    scheme_id: str
    current_step: int

class GuidanceQuestionRequest(BaseModel):
    scheme_id: str
    language: str = "kn"
    session_id: int
    question: str

class KannadaSpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=50_000)
    session_id: Optional[int] = Field(default=None, gt=0)

PROTECTION_GUIDANCE = {
    "kn": {
        "title": "ನಿಮ್ಮ ಸಹಮತಿ ಏಕೆ ಮುಖ್ಯ",
        "intro": "ನಿಮ್ಮ ಹಣ ಮತ್ತು ಖಾತೆಯ ಬಗ್ಗೆ ನಿರ್ಧಾರ ನಿಮ್ಮದು. ನಿಮ್ಮ ಸ್ಪಷ್ಟ ಸಹಮತಿಯಿಲ್ಲದೆ ಯಾರಿಗೂ ನಿಮ್ಮ ಪರವಾಗಿ ಹಣ ಪಡೆಯಲು ಅನುಮತಿ ಇದೆ ಎಂದು ಊಹಿಸಬೇಡಿ.",
        "steps": [
            ("ನಿಮ್ಮ ಸಹಮತಿ ಮುಖ್ಯ", "ನಿಮ್ಮ ಹಣದ ಬಗ್ಗೆ ನಿರ್ಧಾರ ನಿಮ್ಮದು. ಯಾರಾದರೂ ನಿಮ್ಮ ಪರವಾಗಿ ಬರಲು ಕೇಳಿದರೆ, ನೀವು ಒಪ್ಪುತ್ತೀರಾ ಎಂಬುದನ್ನು ಅಂಚೆ ಕಚೇರಿ ಸಿಬ್ಬಂದಿಗೆ ನೀವೇ ಸ್ಪಷ್ಟವಾಗಿ ತಿಳಿಸಿ."),
            ("ಅನುಮತಿಯಿಲ್ಲದ ಹಣ ಪಡೆಯುವ ಅಪಾಯ", "ಸಂಬಂಧಿ ಅಥವಾ ಬೇರೆ ಯಾರಾದರೂ ನಿಮ್ಮ ಅನುಮತಿಯಿಲ್ಲದೆ ಹಣ ಪಡೆಯಲು ಪ್ರಯತ್ನಿಸಬಹುದು. ಒತ್ತಡಕ್ಕೆ ಮಣಿಯಬೇಡಿ. ನಿಮಗೆ ತಿಳಿಯದ ಅರ್ಜಿ ಅಥವಾ ಹಣ ತೆಗೆಯುವ ಕೋರಿಕೆಗೆ ಒಪ್ಪಬೇಡಿ."),
            ("ಸಿಬ್ಬಂದಿ ಪರಿಶೀಲನೆ", "ಅಂಚೆ ಕಚೇರಿ ಸಿಬ್ಬಂದಿ ಅನ್ವಯಿಸುವ ನಿಯಮದಂತೆ ನಿಮ್ಮ ಗುರುತು, ದಾಖಲೆ ಮತ್ತು ಮಾನ್ಯ ಅಧಿಕಾರವನ್ನು ಪರಿಶೀಲಿಸಬೇಕು. ಈ AI ಸಹಾಯಕಿ ಗುರುತನ್ನಾಗಲಿ ಅಧಿಕಾರವನ್ನಾಗಲಿ ಪರಿಶೀಲಿಸುವುದಿಲ್ಲ."),
            ("ಯಾರಾದರೂ ನಿಮ್ಮ ಒಪ್ಪಿಗೆಯಿಲ್ಲದೆ ಹಣ ಪಡೆಯಲು ಬಂದರೆ", "ನೀವು ಒಪ್ಪಿಲ್ಲ ಎಂದು ಸಿಬ್ಬಂದಿಗೆ ನೇರವಾಗಿ ಹೇಳಿ. ಅಂಚೆ ಕಚೇರಿ ಮುಖ್ಯಸ್ಥರು ಅಥವಾ ಕೌಂಟರ್ ಸಿಬ್ಬಂದಿಯಿಂದ ಸಹಾಯ ಕೇಳಿ. ಸುರಕ್ಷಿತವಿಲ್ಲವೆಂದು ಅನಿಸಿದರೆ ಅಲ್ಲಿಂದ ದೂರ ಸರಿದು ವಿಶ್ವಾಸದ ವ್ಯಕ್ತಿಗೆ ತಿಳಿಸಿ."),
            ("ಸಹಾಯ ಪಡೆಯುವುದು", "ನಿಮ್ಮ ಅನುಮಾನವನ್ನು ಕೌಂಟರ್ ಸಿಬ್ಬಂದಿ ಅಥವಾ ಅಂಚೆ ಕಚೇರಿ ಮುಖ್ಯಸ್ಥರಿಗೆ ತಿಳಿಸಿ. ಅವರು ಅನ್ವಯಿಸುವ ಅಧಿಕೃತ ಕ್ರಮವನ್ನು ವಿವರಿಸುತ್ತಾರೆ. ವ್ಯವಹಾರದ ನಿರ್ಧಾರವನ್ನು ಅಧಿಕೃತ ಸಿಬ್ಬಂದಿಯೇ ಮಾಡುತ್ತಾರೆ."),
            ("ಸಹಿ ಅಥವಾ ಅಧಿಕಾರ ನೀಡುವ ಮೊದಲು", "ಕಾಗದವನ್ನು ಓದಿ, ಅರ್ಥವಾಗದಿದ್ದರೆ ವಿವರ ಕೇಳಿ. ಖಾಲಿ ಕಾಗದಕ್ಕೆ ಸಹಿ ಮಾಡಬೇಡಿ. PIN ಅಥವಾ OTP ಯಾರಿಗೂ ಹೇಳಬೇಡಿ. ವಿಶ್ವಾಸದ ವ್ಯಕ್ತಿಗೆ ಅಧಿಕಾರ ನೀಡುವ ಮೊದಲು ಅದರ ಮಿತಿ ಮತ್ತು ಅಧಿಕೃತ ವಿಧಾನವನ್ನು ಸಿಬ್ಬಂದಿಯಿಂದ ತಿಳಿದುಕೊಳ್ಳಿ."),
        ],
        "notice": "ಈ ಸಹಾಯಕಿ ಖಾತೆಗಳನ್ನು ಪ್ರವೇಶಿಸುವುದಿಲ್ಲ, ಗುರುತು ಅಥವಾ ಅಧಿಕಾರವನ್ನು ದೃಢೀಕರಿಸುವುದಿಲ್ಲ, ಹಣ ತೆಗೆಯುವುದನ್ನು ತಡೆಯುವುದಿಲ್ಲ ಅಥವಾ ವ್ಯವಹಾರವನ್ನು ಅನುಮೋದಿಸುವುದಿಲ್ಲ. ಪರಿಶೀಲನೆ ಮತ್ತು ವ್ಯವಹಾರದ ನಿರ್ಧಾರಗಳನ್ನು ಅನ್ವಯಿಸುವ ನಿಯಮದಂತೆ ಅಧಿಕೃತ ಅಂಚೆ ಸಿಬ್ಬಂದಿ ಮಾಡುತ್ತಾರೆ.",
    },
    "hi": {
        "title": "आपकी सहमति क्यों जरूरी है",
        "intro": "आपके पैसे और खाते के बारे में फैसला आपका है। आपकी साफ सहमति के बिना किसी को भी आपकी ओर से पैसे लेने की अनुमति न मानें।",
        "steps": [
            ("आपकी सहमति जरूरी है", "आपके पैसे के बारे में फैसला आपका है। यदि कोई आपकी ओर से आए, तो डाकघर के कर्मचारी को खुद साफ बताएं कि आप इसके लिए सहमत हैं या नहीं।"),
            ("बिना अनुमति पैसे लेने का खतरा", "कोई रिश्तेदार या दूसरा व्यक्ति आपकी अनुमति के बिना पैसे लेने की कोशिश कर सकता है। दबाव में न आएं। जिस आवेदन या पैसे निकालने की बात आप नहीं समझते, उसके लिए सहमति न दें।"),
            ("डाकघर कर्मचारी की जांच", "डाकघर के कर्मचारी लागू नियमों के अनुसार आपकी पहचान, दस्तावेज और वैध अधिकार की जांच करें। यह AI सहायक पहचान या अधिकार की जांच नहीं करती।"),
            ("कोई आपकी सहमति के बिना पैसे लेने आए", "कर्मचारी को सीधे बताएं कि आपने सहमति नहीं दी है। डाकघर के प्रभारी या काउंटर कर्मचारी से मदद मांगें। असुरक्षित लगे तो वहां से हटें और किसी भरोसेमंद व्यक्ति को बताएं।"),
            ("मदद कैसे लें", "अपनी चिंता काउंटर कर्मचारी या डाकघर के प्रभारी को बताएं। वे लागू आधिकारिक प्रक्रिया समझाएंगे। लेनदेन का फैसला अधिकृत कर्मचारी ही करते हैं।"),
            ("हस्ताक्षर या अधिकार देने से पहले", "कागज पढ़ें और समझ न आए तो समझाने को कहें। खाली कागज पर हस्ताक्षर न करें। अपना पिन या ओटीपी किसी को न बताएं। किसी भरोसेमंद व्यक्ति को अधिकार देने से पहले उसकी सीमा और आधिकारिक तरीका कर्मचारी से पूछें।"),
        ],
        "notice": "यह सहायक खाते नहीं खोलती, पहचान या अधिकार प्रमाणित नहीं करती, पैसे निकालना नहीं रोकती और लेनदेन मंजूर नहीं करती। लागू नियमों के अनुसार जांच और लेनदेन का फैसला अधिकृत डाकघर कर्मचारी करते हैं।",
    },
    "en": {
        "title": "Why your consent matters",
        "intro": "Decisions about your money and account are yours. Do not assume anyone may collect money for you without your clear consent.",
        "steps": [
            ("Your consent matters", "You decide what happens to your money. If someone visits on your behalf, tell post-office staff yourself whether you agree."),
            ("Risk of collection without permission", "A relative or another person may try to collect money without your permission. Do not give in to pressure or agree to a form or withdrawal request you do not understand."),
            ("Checks by postal staff", "Post-office staff must check your identity, documents and valid authorization under applicable rules. This AI assistant does not verify identity or authorization."),
            ("If someone comes without your consent", "Tell staff directly that you have not agreed. Ask the post-office in-charge or counter staff for help. If you feel unsafe, move away and contact someone you trust."),
            ("How to get help", "Tell counter staff or the post-office in-charge what concerns you. They can explain the official process that applies. Authorized staff make transaction decisions."),
            ("Before signing or authorizing someone", "Read the paper and ask for an explanation if needed. Never sign a blank paper. Never share your PIN or OTP. Before authorizing someone you trust, ask staff about the limits and official process."),
        ],
        "notice": "This assistant does not access accounts, verify identity or authorization, block withdrawals, or approve transactions. Authorized postal staff handle verification and transaction decisions under applicable rules.",
    },
}

SOURCE_TITLES = {
    "kn": "ಅಧಿಕೃತ ಯೋಜನೆ ಮಾಹಿತಿ",
    "hi": "योजना की आधिकारिक जानकारी",
    "en": "India Post official scheme information",
}

GUIDANCE_WORDING = {
    "kn": [
        ("ಎಲ್ಲಿ ಹೋಗಬೇಕು", "{scheme} ಅರ್ಜಿಯನ್ನು ಸ್ವೀಕರಿಸುತ್ತಾರೆಯೇ ಎಂದು ಹತ್ತಿರದ ಅಂಚೆ ಕಚೇರಿಯಲ್ಲಿ ಮೊದಲು ಕೇಳಿ. ಯಾವ ಕಚೇರಿಯಲ್ಲಿ ಈ ಅರ್ಜಿ ಸ್ವೀಕಾರವಾಗುತ್ತದೆ ಎಂಬ ವಿವರ ಲಭ್ಯವಿಲ್ಲ; ಅಲ್ಲಿಯೇ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ."),
        ("ಯಾವ ದಾಖಲೆಗಳನ್ನು ತೆಗೆದುಕೊಂಡು ಹೋಗಬೇಕು", "{scheme}ಗೆ ತೋರಿಸಿರುವ ಪಟ್ಟಿಯಲ್ಲಿನ ದಾಖಲೆಗಳನ್ನು ತೆಗೆದುಕೊಂಡು ಹೋಗಿ: {documents}. ಈ ಪಟ್ಟಿ ಸಾಮಾನ್ಯ ಸಹಾಯ ಮಾತ್ರ; ನಿಮ್ಮ ದಾಖಲೆಗಳನ್ನು ಅಧಿಕೃತವಾಗಿ ಪರಿಶೀಲಿಸಲಾಗಿಲ್ಲ. ಮೂಲ ಅಥವಾ ಪ್ರತಿಗಳಲ್ಲಿ ಯಾವುದನ್ನು ತರಬೇಕು ಎಂದು ಕಚೇರಿಯಲ್ಲಿ ಕೇಳಿ."),
        ("ಯಾವ ಅರ್ಜಿ ನಮೂನೆ ಬೇಕು", "{scheme}ಗೆ ಪ್ರಸ್ತುತ ಅರ್ಜಿ ನಮೂನೆಯ ಹೆಸರು ಲಭ್ಯವಿಲ್ಲ. ಕಚೇರಿಯಲ್ಲಿ ಈ ಯೋಜನೆಗೆ ಬೇಕಾದ ಇತ್ತೀಚಿನ ಅಧಿಕೃತ ನಮೂನೆಯನ್ನು ಕೇಳಿ."),
        ("ನಮೂನೆಯನ್ನು ಹೇಗೆ ತುಂಬಬೇಕು", "{scheme}ಗಾಗಿ ಕಚೇರಿ ನೀಡುವ ಇತ್ತೀಚಿನ ಅಧಿಕೃತ ನಮೂನೆಯನ್ನು ಬಳಸಿ. ಪ್ರತಿ ಜಾಗವನ್ನು ಹೇಗೆ ತುಂಬಬೇಕು ಎಂದು ಸಿಬ್ಬಂದಿಯಿಂದ ಕೇಳಿ. ಖಾಲಿ ನಮೂನೆಗೆ ಸಹಿ ಮಾಡಬೇಡಿ; ಅರ್ಥವಾಗದ ಜಾಗವನ್ನು ಊಹಿಸಿ ತುಂಬಬೇಡಿ."),
        ("ಎಲ್ಲಿ ಮತ್ತು ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು", "{scheme}ಗೆ ತುಂಬಿದ ನಮೂನೆ ಮತ್ತು ದಾಖಲೆಗಳನ್ನು ಅರ್ಜಿ ಸ್ವೀಕರಿಸುವ ಅಧಿಕೃತ ಅಂಚೆ ಕಚೇರಿ ಕೌಂಟರ್‌ಗೆ ಸಲ್ಲಿಸಿ. ನಿಖರ ಕೌಂಟರ್ ವಿಧಾನವನ್ನು ಅಲ್ಲಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ."),
        ("ಸಲ್ಲಿಸಿದ ನಂತರ ಏನಾಗುತ್ತದೆ", "{scheme} ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ ನಂತರದ ಪರಿಶೀಲನೆ, ಕ್ರಮ ಮತ್ತು ಸಮಯದ ವಿವರಗಳು ಲಭ್ಯವಿಲ್ಲ. ನಿಮ್ಮ ಅರ್ಜಿಯ ಮುಂದಿನ ಕ್ರಮ ಏನು ಎಂದು ಕೌಂಟರ್‌ನಲ್ಲಿ ಕೇಳಿ."),
        ("ಠೇವಣಿ ಅಥವಾ ಪಾವತಿ ಬೇಕೇ", "{scheme}ಗೆ ಅನ್ವಯಿಸುವ ಪ್ರಸ್ತುತ ಆರಂಭಿಕ ಠೇವಣಿ ಅಥವಾ ಶುಲ್ಕದ ಮೊತ್ತ ಲಭ್ಯವಿಲ್ಲ. ಪಾವತಿಸುವ ಮೊದಲು ಅಧಿಕೃತ ಕೌಂಟರ್‌ನಲ್ಲಿ ಮೊತ್ತ ಮತ್ತು ಪಾವತಿ ವಿಧಾನವನ್ನು ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ."),
        ("ಯಾವ ಸ್ವೀಕೃತಿ ಪಡೆಯಬೇಕು", "{scheme} ಅರ್ಜಿಗೆ ಯಾವ ಅಧಿಕೃತ ಸ್ವೀಕೃತಿ ಅಥವಾ ರಸೀದಿ ನೀಡುತ್ತಾರೆ ಎಂದು ಕೇಳಿ. ನೀಡಿದರೆ ಅದನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಇಟ್ಟುಕೊಳ್ಳಿ; ಅರ್ಜಿ ಉಲ್ಲೇಖ ಸಂಖ್ಯೆ ಇದ್ದರೆ ಅದನ್ನೂ ಬರೆದುಕೊಳ್ಳಿ."),
        ("ಸಹಾಯ ಅಥವಾ ವಿಳಂಬವಾದರೆ ಏನು ಮಾಡಬೇಕು", "{scheme} ಕುರಿತು ಸಹಾಯ ಬೇಕಾದರೆ ಕೌಂಟರ್ ಸಿಬ್ಬಂದಿ ಅಥವಾ ಅಂಚೆ ಕಚೇರಿ ಮುಖ್ಯಸ್ಥರನ್ನು ಕೇಳಿ. ವಿಳಂಬವಾದರೆ ರಸೀದಿ ಅಥವಾ ಉಲ್ಲೇಖ ಸಂಖ್ಯೆಯೊಂದಿಗೆ ಅರ್ಜಿಯ ಸ್ಥಿತಿ ಮತ್ತು ಮುಂದಿನ ಸಂಪರ್ಕ ಕ್ರಮವನ್ನು ವಿಚಾರಿಸಿ. ನಿಗದಿತ ಸಮಯ ಅಥವಾ ಸಂಪರ್ಕ ಸಂಖ್ಯೆ ಲಭ್ಯವಿಲ್ಲ."),
    ],
    "hi": [
        ("कहां जाना है", "पहले नजदीकी डाकघर में पूछें कि वहां {scheme} के आवेदन लिए जाते हैं या नहीं। किस डाकघर में यह आवेदन स्वीकार होगा, इसकी जानकारी उपलब्ध नहीं है; वहीं पुष्टि करें।"),
        ("कौन से दस्तावेज ले जाने हैं", "{scheme} की सूची में दिए दस्तावेज साथ ले जाएं: {documents}। यह केवल सामान्य सहायता सूची है; आपके दस्तावेजों का आधिकारिक सत्यापन नहीं हुआ है। मूल दस्तावेज या प्रतियां क्या ले जानी हैं, डाकघर में पूछें।"),
        ("कौन सा आवेदन फॉर्म चाहिए", "{scheme} के मौजूदा आवेदन फॉर्म का नाम उपलब्ध नहीं है। डाकघर में इस योजना का नया आधिकारिक फॉर्म मांगें।"),
        ("फॉर्म कैसे भरना है", "{scheme} के लिए डाकघर से मिला नया आधिकारिक फॉर्म ही उपयोग करें। हर जगह क्या लिखना है, कर्मचारी से पूछें। खाली फॉर्म पर हस्ताक्षर न करें और समझ न आए तो अनुमान लगाकर न भरें।"),
        ("कहां और कैसे जमा करना है", "{scheme} का भरा हुआ फॉर्म और दस्तावेज उस आधिकारिक डाकघर काउंटर पर दें जो इसके आवेदन लेता है। सही काउंटर और तरीका वहीं पूछें।"),
        ("जमा करने के बाद क्या होगा", "{scheme} का आवेदन जमा करने के बाद की जांच, अगली कार्रवाई और समय की जानकारी उपलब्ध नहीं है। काउंटर पर पूछें कि आपके आवेदन के बाद क्या होगा।"),
        ("क्या शुरुआती जमा या भुगतान जरूरी है", "{scheme} की मौजूदा शुरुआती जमा राशि या शुल्क की पुष्टि की जानकारी उपलब्ध नहीं है। भुगतान से पहले आधिकारिक काउंटर से राशि और भुगतान का तरीका पूछें।"),
        ("कौन सी रसीद लेनी है", "{scheme} के आवेदन के लिए पूछें कि कौन सी आधिकारिक पावती या रसीद मिलेगी। मिले तो उसे संभालकर रखें और आवेदन संदर्भ संख्या हो तो लिख लें।"),
        ("मदद या देरी होने पर क्या करें", "{scheme} के बारे में मदद के लिए काउंटर कर्मचारी या डाकघर के प्रभारी से बात करें। देरी हो तो रसीद या संदर्भ संख्या के साथ स्थिति और आगे संपर्क करने का तरीका पूछें। तय समय या संपर्क नंबर की जानकारी उपलब्ध नहीं है।"),
    ],
    "en": [
        ("Where to visit", "Ask your nearest post office whether it accepts applications for {scheme}. The verified information does not identify a specific office; confirm locally before travelling."),
        ("Documents to carry", "Carry the items in the {scheme} checklist: {documents}. This is a general assistance checklist, not official verification of your documents. Ask whether originals, copies, or both are needed."),
        ("Which application form", "The current application form name for {scheme} is not available in the verified information. Ask the post office for its latest official form."),
        ("How to fill the form", "Use the latest official form provided for {scheme}. Ask staff to explain each field. Do not sign a blank form or guess at anything you do not understand."),
        ("Where and how to submit", "Submit the completed {scheme} form and documents at the official post-office counter that accepts its applications. Confirm the exact counter and submission method there."),
        ("What happens after submission", "The review process, next action, and timing for {scheme} are not available in the verified information. Ask the counter what will happen to your application next."),
        ("Is an initial deposit or payment required", "The current initial deposit or fee for {scheme} is not available in the verified information. Before paying, confirm the amount and payment method at the official counter."),
        ("What acknowledgement to collect", "Ask which official acknowledgement or receipt is issued for a {scheme} application. Keep it safe if issued, and note any application reference number."),
        ("Where to get help or ask about delays", "For help with {scheme}, ask counter staff or the post-office in-charge. If delayed, use your receipt or reference number to ask for the status and the next contact step. No timeline or contact number is available here."),
    ],
}

def validate_language(language):
    if language not in ("kn", "hi", "en"):
        raise HTTPException(status_code=400, detail="Unsupported language")
    return language

def save_workflow_state(cur, session_id, scheme_id, language):
    cur.execute("""
        INSERT INTO guidance_workflows(session_id, scheme_id, language)
        VALUES (?, ?, ?)
        ON CONFLICT(session_id, scheme_id) DO UPDATE SET
            language = excluded.language,
            updated_at = datetime('now')
    """, (session_id, scheme_id, language))

def build_guidance(scheme, document_result, language):
    document_names = "、".join(item["label"][language][0] for item in document_result["documents"]) if language == "kn" else (
        "، ".join(item["label"][language][0] for item in document_result["documents"]) if language == "hi" else
        ", ".join(item["label"][language][0] for item in document_result["documents"])
    )
    steps = []
    for title, text in GUIDANCE_WORDING[language]:
        steps.append({
            "title": title,
            "text": text.format(documents=document_names, scheme=scheme["name"][language]),
        })
    return steps

def guidance_step_for_question(question, language, current_step):
    keyword_groups = {
        "kn": [
            (0, ("ಎಲ್ಲಿ", "ಹೋಗ", "ಕಚೇರಿ")),
            (1, ("ದಾಖಲೆ", "ಪತ್ರ")),
            (2, ("ನಮೂನೆ", "ಅರ್ಜಿ")),
            (3, ("ತುಂಬ", "ಸಹಿ")),
            (4, ("ಸಲ್ಲ", "ಕೊಡ")),
            (5, ("ನಂತರ", "ಆಮೇಲೆ")),
            (6, ("ಠೇವಣಿ", "ಪಾವತಿ", "ಶುಲ್ಕ", "ಹಣ")),
            (7, ("ರಸೀದಿ", "ಸ್ವೀಕೃತಿ")),
            (8, ("ಸಹಾಯ", "ವಿಳಂಬ")),
        ],
        "hi": [
            (0, ("कहां", "कहाँ", "जाना", "डाकघर")),
            (1, ("दस्तावेज", "कागज")),
            (2, ("फॉर्म", "आवेदन")),
            (3, ("भर", "हस्ताक्षर")),
            (4, ("आवेदन जमा", "फॉर्म जमा")),
            (5, ("बाद", "फिर")),
            (6, ("जमा राशि", "भुगतान", "शुल्क", "पैसा")),
            (7, ("रसीद", "पावती")),
            (8, ("मदद", "देरी")),
        ],
        "en": [
            (0, ("where", "visit", "office")),
            (1, ("document", "paper")),
            (2, ("form", "application")),
            (3, ("fill", "sign")),
            (4, ("submit", "submission")),
            (5, ("after", "submitted", "submission")),
            (6, ("deposit", "payment", "fee", "pay")),
            (7, ("receipt", "acknowledgement", "acknowledgment")),
            (8, ("help", "delay", "late")),
        ],
    }
    normalized = question.casefold()
    for step, keywords in keyword_groups[language]:
        if any(keyword in normalized for keyword in keywords):
            return step
    return current_step

def scheme_count_text(lang):
    return {
        "kn": "ಅಂಚೆ ಕಚೇರಿಯಲ್ಲಿ ಮುಖ್ಯವಾಗಿ ಸುಕನ್ಯಾ ಸಮೃದ್ಧಿ ಯೋಜನೆ, ಪಿಪಿಎಫ್, ಹಿರಿಯ ನಾಗರಿಕರ ಉಳಿತಾಯ ಯೋಜನೆ, ಅಂಚೆ ಕಚೇರಿ ಉಳಿತಾಯ ಖಾತೆ ಮತ್ತು ಆವರ್ತಕ ಠೇವಣಿ ಯೋಜನೆ ಲಭ್ಯ.",
        "hi": "डाकघर में सुकन्या समृद्धि योजना, पीपीएफ, वरिष्ठ नागरिक बचत योजना, डाकघर बचत खाता और आवर्ती जमा उपलब्ध हैं।",
        "en": "Post offices offer savings products including Sukanya Samriddhi Yojana, PPF, Senior Citizens' Savings Scheme, Post Office Savings Account and Recurring Deposit."
    }[lang]

def make_response(text, lang, orchestration):
    understood = orchestration["understood"]
    results = orchestration["results"]
    if any(k in text.lower() for k in ["document", "documents", "ದಾಖಲೆ", "दस्तावेज", "papers"]):
        scheme_info = results.get("scheme")
        if scheme_info and scheme_info["found"]:
            scheme = scheme_info["scheme"]
            names = [DOCUMENTS[k][lang][0] for k in scheme["documents"]]
            separator = "、" if lang == "kn" else "、" if lang == "hi" else ", "
            return {
                "kn": f"{scheme['name']['kn']}ಗೆ ಸಾಮಾನ್ಯ ದಾಖಲೆಗಳು: " + separator.join(names),
                "hi": f"{scheme['name']['hi']} के लिए सामान्य दस्तावेज: " + separator.join(names),
                "en": f"Common documents for {scheme['official_name']}: " + separator.join(names)
            }[lang]
    if understood["intent"] == "scheme_list":
        return scheme_count_text(lang)
    if understood["intent"] == "protection" or "protection" in results:
        return {
            "kn": "ಮತ್ತೊಬ್ಬ ವ್ಯಕ್ತಿಯು ನಿಮ್ಮ ಪರವಾಗಿ ಹಣ ತೆಗೆದುಕೊಳ್ಳಲು ಬಂದಿದ್ದಾರೆ ಎಂದರೆ, ಅಧಿಕೃತ ಅಧಿಕಾರ ಪತ್ರ, ಗುರುತು ಪರಿಶೀಲನೆ ಮತ್ತು ನೇರವಾಗಿ ನಿಮ್ಮ ದೃಢೀಕರಣದ ಅಗತ್ಯವಿರುತ್ತದೆ. ಅಂಚೆ ಕಚೇರಿ ಸಿಬ್ಬಂದಿ ಸರ್ಕಾರಿತ ಪ್ರಕ್ರಿಯೆ ಮತ್ತು ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಬೇಕು. ಈ ಸಹಾಯಕಿ ಹಣದ ವ್ಯವಹಾರವನ್ನು ಅನುಮೋದಿಸುವುದಿಲ್ಲ ಅಥವಾ ತಿರಸ್ಕರಿಸುವುದಿಲ್ಲ.",
            "hi": "यदि कोई व्यक्ति आपके लिए पैसा लेने आया है, तो आधिकारिक प्राधिकरण, पहचान सत्यापन और आपकी प्रत्यक्ष पुष्टि आवश्यक है। डाकघर कर्मचारी निर्धारित प्रक्रिया और दस्तावेज जांचें। यह सहायक लेनदेन स्वीकार या अस्वीकार नहीं करता।",
            "en": "If someone claims to collect money on your behalf, official authorization, identity verification and direct confirmation with you are required. Post Office staff must follow official procedures and verify documents. This assistant cannot approve or reject transactions."
        }[lang]
    scheme_info = results.get("scheme")
    if scheme_info and scheme_info["found"]:
        scheme = scheme_info["scheme"]
        purpose = scheme["purpose"][lang]
        eligibility = scheme["eligibility"][lang]
        source = scheme["source"]
        if understood["intent"] == "eligibility":
            return {
                "kn": f"{scheme['name']['kn']}: {purpose} ಪ್ರಸ್ತುತ ಶಬ್ದಾಯಿತ ಅರ್ಹತೆ: {eligibility}",
                "hi": f"{scheme['name']['hi']}: {purpose} वर्तमान योग्यता: {eligibility}",
                "en": f"{scheme['official_name']}: {purpose} Current eligibility guidance: {eligibility}"
            }[lang]
        if understood["intent"] == "documents":
            names = [DOCUMENTS[k][lang][0] for k in scheme["documents"]]
            return {
                "kn": f"{scheme['name']['kn']}ಗೆ ಸಾಮಾನ್ಯ ದಾಖಲೆಗಳು: " + "、".join(names),
                "hi": f"{scheme['name']['hi']} के लिए सामान्य दस्तावेज: " + "、".join(names),
                "en": f"Common documents for {scheme['official_name']}: " + ", ".join(names)
            }[lang]
        return {
            "kn": f"{scheme['name']['kn']}: {purpose} {eligibility} ಅಧಿಕೃತ ಮಾಹಿತಿ ಮೂಲ: {source}",
            "hi": f"{scheme['name']['hi']}: {purpose} {eligibility} आधिकारिक स्रोत: {source}",
            "en": f"{scheme['official_name']}: {purpose} {eligibility} Official source: {source}"
        }[lang]
    if any(k in text.lower() for k in ["ಯಾವ", "उपलब्ध", "available", "list", "schemes", "ಯೋಜನೆಗಳು"]):
        return scheme_count_text(lang)
    return {
        "kn": "ನಾನು ನಿಮ್ಮ ಪ್ರಶ್ನೆಯನ್ನು ಅರ್ಥಮಾಡಿಕೊಂಡಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ಯೋಜನೆ ಅಥವಾ ಸೇವೆಯ ಹೆಸರನ್ನು ಹೇಳಿ.",
        "hi": "मैं आपका प्रश्न समझ रहा हूं। कृपया योजना या सेवा का नाम बताएं।",
        "en": "I understand. Please name a scheme or postal service for specific guidance."
    }[lang]

@app.get("/api/health")
def health():
    con = connect()
    counts = {
        "sessions": con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
        "agent_runs": con.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0],
        "eligibility_results": con.execute("SELECT COUNT(*) FROM eligibility_results").fetchone()[0],
        "document_states": con.execute("SELECT COUNT(*) FROM document_states").fetchone()[0],
    }
    con.close()
    return {"status": "ok", "database": "ok", "verified_schemes": len(SCHEMES), "records": counts}

@app.post("/api/speech/kannada")
def kannada_speech(req: KannadaSpeechRequest, response: Response):
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Text is required")
    if len(text.encode("utf-8")) > MAX_KANNADA_TEXT_BYTES:
        raise HTTPException(status_code=413, detail="Kannada speech text is too long")
    try:
        audio_chunks, cached, voice_name = synthesize_kannada(text, req.session_id)
    except KannadaTtsUnavailable as exc:
        logger.warning("Kannada cloud speech unavailable (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Kannada cloud speech is unavailable. Please try again later.",
        ) from exc
    response.headers["Cache-Control"] = "private, no-store"
    return {
        "language": "kn-IN",
        "voice": voice_name,
        "content_type": "audio/mpeg",
        "audio_chunks": [base64.b64encode(chunk).decode("ascii") for chunk in audio_chunks],
        "cached": cached,
    }

@app.get("/api/sessions")
def sessions(limit: int = 20):
    con = connect()
    rows = con.execute("""
        SELECT s.id, s.language, s.question, s.response, s.created_at,
               COUNT(DISTINCT ar.id) AS agent_run_count
        FROM sessions s
        LEFT JOIN agent_runs ar ON ar.session_id = s.id
        GROUP BY s.id
        ORDER BY s.id DESC
        LIMIT ?
    """, (max(1, min(limit, 100)),)).fetchall()
    con.close()
    return [dict(row) for row in rows]

@app.get("/api/sessions/{session_id}")
def session_detail(session_id: int):
    con = connect()
    session = con.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not session:
        con.close()
        return {"found": False}
    agent_runs = con.execute("SELECT agent_name, status, input_summary, output_summary, created_at FROM agent_runs WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
    eligibility = con.execute("SELECT scheme_id, details, result, created_at FROM eligibility_results WHERE session_id = ? ORDER BY id DESC", (session_id,)).fetchall()
    documents = con.execute("SELECT scheme_id, document_key, available, created_at FROM document_states WHERE session_id = ? ORDER BY scheme_id, document_key", (session_id,)).fetchall()
    sources = con.execute("SELECT scheme_id, source_title, source_url, verified_at, source_status, created_at FROM source_references WHERE session_id = ? ORDER BY id DESC", (session_id,)).fetchall()
    con.close()
    return {
        "found": True,
        "session": dict(session),
        "agent_runs": [dict(row) for row in agent_runs],
        "eligibility": [dict(row) for row in eligibility],
        "documents": [dict(row) for row in documents],
        "sources": [dict(row) for row in sources],
    }

@app.post("/api/query")
def query(req: QueryRequest):
    if req.language not in ("kn", "hi", "en"): req.language = "kn"
    orchestrator = AgentOrchestrator()
    orchestration = orchestrator.run(req.text, req.language, req.eligibility_details)
    response = make_response(req.text, req.language, orchestration)
    con = connect()
    cur = con.cursor()
    session_id = req.session_id
    if session_id:
        cur.execute("SELECT id FROM sessions WHERE id = ?", (session_id,))
        if not cur.fetchone():
            session_id = None
    if session_id:
        cur.execute("UPDATE sessions SET language = ?, question = ?, response = ? WHERE id = ?", (req.language, req.text, response, session_id))
    else:
        cur.execute("INSERT INTO sessions(language, question, response) VALUES (?, ?, ?)", (req.language, req.text, response))
        session_id = cur.lastrowid
    for run in orchestration["runs"]:
        cur.execute("INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary) VALUES (?, ?, ?, ?, ?)",
                    (session_id, run["agent"], run["status"], run["input"], run["output"]))
    scheme_result = orchestration["results"].get("scheme")
    if scheme_result and scheme_result.get("found"):
        scheme = scheme_result["scheme"]
        cur.execute("""
            INSERT INTO source_references(session_id, scheme_id, source_title, source_url, verified_at, source_status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (session_id, scheme_result["scheme_id"], scheme["source_title"], scheme["source"], scheme["verified"], scheme["source_status"]))
    con.commit()
    con.close()
    return {"session_id": session_id, "response": response, "language": req.language, "agent_runs": orchestration["runs"], "understood": orchestration["understood"], "results": orchestration["results"]}

@app.get("/api/schemes")
def schemes(language: str = "kn"):
    validate_language(language)
    out = []
    for sid, data in SCHEMES.items():
        out.append({"id": sid, "name": data["name"][language], "purpose": data["purpose"][language], "source": data["source"], "source_title": SOURCE_TITLES[language], "source_status": data["source_status"], "verified": data["verified"], "demo": data["demo"]})
    return out

@app.get("/api/schemes/{scheme_id}")
def scheme_detail(scheme_id: str, language: str = "kn"):
    validate_language(language)
    data = SCHEMES.get(scheme_id)
    if not data: return {"found": False}
    return {"found": True, "id": scheme_id, "name": data["name"][language], "purpose": data["purpose"][language], "eligibility": data["eligibility"][language], "documents": [{"key": k, "name": DOCUMENTS[k][language][0], "why": DOCUMENTS[k][language][1]} for k in data["documents"]], "source": data["source"], "source_title": SOURCE_TITLES[language], "source_status": data["source_status"], "verified": data["verified"], "demo": data["demo"]}

@app.post("/api/workflow/state")
def update_workflow_state(req: WorkflowStateRequest):
    if req.scheme_id not in SCHEMES:
        raise HTTPException(status_code=404, detail="Unknown scheme")
    language = validate_language(req.language)
    con = connect()
    cur = con.cursor()
    session_id = req.session_id
    if session_id:
        cur.execute("SELECT id FROM sessions WHERE id = ?", (session_id,))
        if not cur.fetchone():
            session_id = None
    if session_id:
        cur.execute("UPDATE sessions SET language = ? WHERE id = ?", (language, session_id))
    else:
        cur.execute("INSERT INTO sessions(language, question, response) VALUES (?, ?, ?)", (language, f"workflow:{req.scheme_id}", ""))
        session_id = cur.lastrowid
    save_workflow_state(cur, session_id, req.scheme_id, language)
    con.commit()
    con.close()
    return {"session_id": session_id, "scheme_id": req.scheme_id, "language": language}

@app.get("/api/sessions/{session_id}/workflow")
def session_workflow(session_id: int, scheme_id: Optional[str] = None):
    con = connect()
    scheme_filter = "AND scheme_id = ?" if scheme_id else ""
    params = (session_id, scheme_id) if scheme_id else (session_id,)
    workflow = con.execute("""
        SELECT session_id, scheme_id, language, eligibility_status, eligibility_details,
               document_readiness, guidance, current_step, updated_at
        FROM guidance_workflows
        WHERE session_id = ?
    """ + scheme_filter + """
        ORDER BY updated_at DESC, rowid DESC
        LIMIT 1
    """, params).fetchone()
    if not workflow:
        con.close()
        return {"found": False}
    documents = con.execute("""
        SELECT document_key, available
        FROM document_states
        WHERE session_id = ? AND scheme_id = ?
    """, (session_id, workflow["scheme_id"])).fetchall()
    con.close()
    return {
        "found": True,
        "workflow": {
            **dict(workflow),
            "document_readiness": json.loads(workflow["document_readiness"]),
            "guidance": json.loads(workflow["guidance"]) if workflow["guidance"] else None,
        },
        "documents": [dict(row) for row in documents],
    }

@app.get("/api/sessions/{session_id}/guidance")
def session_guidance(session_id: int, scheme_id: str):
    con = connect()
    row = con.execute("""
        SELECT scheme_id, language, guidance, current_step
        FROM guidance_workflows
        WHERE session_id = ? AND scheme_id = ?
    """, (session_id, scheme_id)).fetchone()
    con.close()
    if not row or not row["guidance"]:
        return {"found": False}
    return {
        "found": True,
        "scheme_id": row["scheme_id"],
        "language": row["language"],
        "steps": json.loads(row["guidance"]),
        "current_step": row["current_step"],
    }

@app.post("/api/guidance")
def generate_guidance(req: GuidanceRequest):
    if req.scheme_id not in SCHEMES:
        raise HTTPException(status_code=404, detail="Unknown scheme")
    language = validate_language(req.language)
    con = connect()
    cur = con.cursor()
    workflow = cur.execute("""
        SELECT eligibility_status, eligibility_details, document_readiness, guidance, current_step
        FROM guidance_workflows
        WHERE session_id = ? AND scheme_id = ?
    """, (req.session_id, req.scheme_id)).fetchone()
    if not workflow:
        con.close()
        raise HTTPException(status_code=409, detail="Complete the eligibility check and document checklist first")
    if workflow["eligibility_status"] != "potential":
        con.close()
        raise HTTPException(status_code=409, detail="Complete the eligibility check before requesting guidance")

    rows = cur.execute("""
        SELECT document_key, available
        FROM document_states
        WHERE session_id = ? AND scheme_id = ?
    """, (req.session_id, req.scheme_id)).fetchall()
    available = {row["document_key"]: bool(row["available"]) for row in rows}
    readiness = {key: available.get(key, False) for key in SCHEMES[req.scheme_id]["documents"]}
    if not all(readiness.values()):
        con.close()
        raise HTTPException(status_code=409, detail="Mark every required document as available before requesting guidance")

    details = json.loads(workflow["eligibility_details"])
    orchestration = AgentOrchestrator().run_guidance(req.scheme_id, language, details, readiness)
    steps = build_guidance(
        orchestration["results"]["scheme"]["scheme"],
        orchestration["results"]["documents"],
        language,
    )
    current_step = min(workflow["current_step"], len(steps) - 1) if workflow["guidance"] else 0
    cur.execute("""
        UPDATE guidance_workflows
        SET language = ?, document_readiness = ?, guidance = ?, current_step = ?, updated_at = datetime('now')
        WHERE session_id = ? AND scheme_id = ?
    """, (language, json.dumps(readiness), json.dumps(steps, ensure_ascii=False), current_step, req.session_id, req.scheme_id))
    current_response = steps[current_step]["text"]
    cur.execute("UPDATE sessions SET language = ?, question = ?, response = ? WHERE id = ?",
                (language, f"guidance:{req.scheme_id}", current_response, req.session_id))
    for run in orchestration["runs"]:
        cur.execute("""
            INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary)
            VALUES (?, ?, ?, ?, ?)
        """, (req.session_id, run["agent"], run["status"], run["input"], run["output"]))
    scheme = SCHEMES[req.scheme_id]
    cur.execute("""
        INSERT INTO source_references(session_id, scheme_id, source_title, source_url, verified_at, source_status)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (req.session_id, req.scheme_id, scheme["source_title"], scheme["source"], scheme["verified"], scheme["source_status"]))
    con.commit()
    con.close()
    return {
        "session_id": req.session_id,
        "scheme_id": req.scheme_id,
        "language": language,
        "eligibility": {"status": workflow["eligibility_status"], "details": details},
        "document_readiness": readiness,
        "steps": steps,
        "current_step": current_step,
        "source": {"title": scheme["source_title"], "url": scheme["source"], "verified": scheme["verified"]},
        "agent_runs": orchestration["runs"],
    }

@app.post("/api/guidance/progress")
def update_guidance_progress(req: GuidanceProgressRequest, session_id: int):
    con = connect()
    cur = con.cursor()
    row = cur.execute("""
        SELECT guidance, eligibility_status, document_readiness FROM guidance_workflows
        WHERE session_id = ? AND scheme_id = ?
    """, (session_id, req.scheme_id)).fetchone()
    if not row or not row["guidance"]:
        con.close()
        raise HTTPException(status_code=404, detail="Guidance has not been generated")
    if row["eligibility_status"] != "potential" or not all(json.loads(row["document_readiness"]).values()):
        con.close()
        raise HTTPException(status_code=409, detail="Complete eligibility and document readiness before continuing")
    steps = json.loads(row["guidance"])
    if req.current_step < 0 or req.current_step >= len(steps):
        con.close()
        raise HTTPException(status_code=400, detail="Procedure step is out of range")
    cur.execute("""
        UPDATE guidance_workflows
        SET current_step = ?, updated_at = datetime('now')
        WHERE session_id = ? AND scheme_id = ?
    """, (req.current_step, session_id, req.scheme_id))
    con.commit()
    con.close()
    return {"session_id": session_id, "scheme_id": req.scheme_id, "current_step": req.current_step}

@app.post("/api/guidance/question")
def guidance_question(req: GuidanceQuestionRequest):
    if req.scheme_id not in SCHEMES:
        raise HTTPException(status_code=404, detail="Unknown scheme")
    language = validate_language(req.language)
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question must not be empty")
    con = connect()
    cur = con.cursor()
    workflow = cur.execute("""
        SELECT eligibility_status, eligibility_details, document_readiness, guidance, current_step
        FROM guidance_workflows
        WHERE session_id = ? AND scheme_id = ?
    """, (req.session_id, req.scheme_id)).fetchone()
    if not workflow or not workflow["guidance"]:
        con.close()
        raise HTTPException(status_code=409, detail="Generate the scheme guidance before asking a follow-up question")

    readiness = json.loads(workflow["document_readiness"])
    if workflow["eligibility_status"] != "potential" or not all(readiness.values()):
        con.close()
        raise HTTPException(status_code=409, detail="Complete eligibility and document readiness before asking questions")
    details = json.loads(workflow["eligibility_details"])
    orchestration = AgentOrchestrator().run_guidance(
        req.scheme_id, language, details, readiness, text=req.question
    )
    steps = build_guidance(
        orchestration["results"]["scheme"]["scheme"],
        orchestration["results"]["documents"],
        language,
    )
    current_step = min(workflow["current_step"], len(steps) - 1)
    answer_step = guidance_step_for_question(req.question, language, current_step)
    response = {
        "kn": f"{steps[answer_step]['text']} ಯೋಜನೆಗೆ ಸಂಬಂಧಿಸಿದ ಇನ್ನಷ್ಟು ವಿವರಗಳು ಲಭ್ಯವಿಲ್ಲದಿದ್ದರೆ, ಅಧಿಕೃತ ಮೂಲ ಅಥವಾ ಅಂಚೆ ಕಚೇರಿಯಲ್ಲಿ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.",
        "hi": f"{steps[answer_step]['text']} योजना से जुड़ी और जानकारी उपलब्ध न हो तो आधिकारिक स्रोत या डाकघर से पुष्टि करें।",
        "en": f"{steps[answer_step]['text']} If you need details not covered here, confirm them with the official source or your post office.",
    }[language]
    cur.execute("""
        UPDATE guidance_workflows
        SET language = ?, guidance = ?, updated_at = datetime('now')
        WHERE session_id = ? AND scheme_id = ?
    """, (language, json.dumps(steps, ensure_ascii=False), req.session_id, req.scheme_id))
    cur.execute("UPDATE sessions SET language = ?, question = ?, response = ? WHERE id = ?",
                (language, req.question, response, req.session_id))
    for run in orchestration["runs"]:
        cur.execute("""
            INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary)
            VALUES (?, ?, ?, ?, ?)
        """, (req.session_id, run["agent"], run["status"], run["input"], run["output"]))
    con.commit()
    con.close()
    scheme = SCHEMES[req.scheme_id]
    return {
        "session_id": req.session_id,
        "scheme_id": req.scheme_id,
        "language": language,
        "response": response,
        "agent_runs": orchestration["runs"],
        "source": {"title": scheme["source_title"], "url": scheme["source"], "verified": scheme["verified"]},
    }

@app.post("/api/eligibility")
def eligibility(req: EligibilityRequest):
    if req.scheme_id not in SCHEMES:
        raise HTTPException(status_code=404, detail="Unknown scheme")
    lang = validate_language(req.language)
    understood = {"scheme": req.scheme_id, "intent": "eligibility", "language": req.language}
    orchestrator = AgentOrchestrator()
    result = orchestrator.agents["eligibility"].run(understood, req.model_dump())
    missing_names = {
        "kn": {"adult": "ವಯಸ್ಕ ಸ್ಥಿತಿ", "resident": "ಭಾರತೀಯ ನಿವಾಸ ಸ್ಥಿತಿ", "girl": "ಹೆಣ್ಣುಮಗು ವಿವರ", "age60": "60 ವರ್ಷ ವಯಸ್ಸಿನ ಸ್ಥಿತಿ"},
        "hi": {"adult": "वयस्कता", "resident": "भारतीय निवासी स्थिति", "girl": "बालिका विवरण", "age60": "60 वर्ष आयु स्थिति"},
        "en": {"adult": "Adult status", "resident": "Indian resident status", "girl": "Girl-child detail", "age60": "Age 60 or above"},
    }[lang]
    missing_list = [missing_names[key] for key in result["missing"]] if isinstance(result["missing"], list) else []
    if result["status"] == "needs_info":
        base = {"kn": "ಇನ್ನಷ್ಟು ಮಾಹಿತಿ ಬೇಕು.", "hi": "अधिक जानकारी की आवश्यकता है।", "en": "More information is required."}[lang]
        separator = "、" if lang != "en" else ", "
        text = base + ((" " + {"kn": "ಬೇಕಾದ ವಿವರ:", "hi": "आवश्यक विवरण:", "en": "Missing details:"}[lang] + " " + separator.join(missing_list)) if missing_list else "")
    else:
        text = {"kn": "ಸಮರ್ಪಕವಾಗಬಹುದು — ಅಧಿಕೃತ ಪಠ್ಯವು ಖಚಿತಪಡಿಸಬೇಕು.", "hi": "संभावित रूप से पात्र — आधिकारिक नियमों से पुष्टि करें।", "en": "Potentially eligible — confirm with authorized post-office staff."}[lang]
    con = connect()
    cur = con.cursor()
    sid = req.session_id
    if sid:
        cur.execute("SELECT id FROM sessions WHERE id = ?", (sid,))
        if not cur.fetchone():
            sid = None
    if sid:
        cur.execute("UPDATE sessions SET language = ?, question = ?, response = ? WHERE id = ?", (lang, f"eligibility:{req.scheme_id}", text, sid))
    else:
        cur.execute("INSERT INTO sessions(language, question, response) VALUES (?, ?, ?)", (lang, f"eligibility:{req.scheme_id}", text))
        sid = cur.lastrowid
    cur.execute("INSERT INTO eligibility_results(session_id, scheme_id, details, result) VALUES (?, ?, ?, ?)", (sid, req.scheme_id, json.dumps(req.model_dump()), text))
    save_workflow_state(cur, sid, req.scheme_id, lang)
    cur.execute("""
        UPDATE guidance_workflows
        SET eligibility_status = ?, eligibility_details = ?,
            guidance = CASE WHEN ? = 'potential' THEN guidance ELSE NULL END,
            current_step = CASE WHEN ? = 'potential' THEN current_step ELSE 0 END,
            updated_at = datetime('now')
        WHERE session_id = ? AND scheme_id = ?
    """, (result["status"], json.dumps(req.model_dump()), result["status"], result["status"], sid, req.scheme_id))
    cur.execute("INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary) VALUES (?, ?, ?, ?, ?)",
                (sid, "understanding", "completed", f"eligibility:{req.scheme_id}", "intent=eligibility"))
    cur.execute("INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary) VALUES (?, ?, ?, ?, ?)",
                (sid, "eligibility", "completed", str(req.model_dump()), str(result)))
    if req.scheme_id in SCHEMES:
        scheme = SCHEMES[req.scheme_id]
        cur.execute("""
            INSERT INTO source_references(session_id, scheme_id, source_title, source_url, verified_at, source_status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (sid, req.scheme_id, scheme["source_title"], scheme["source"], scheme["verified"], scheme["source_status"]))
    con.commit()
    con.close()
    return {"status": result["status"], "missing": result["missing"], "response": text, "session_id": sid}

@app.post("/api/documents")
def save_document(req: DocumentRequest):
    if req.scheme_id not in SCHEMES:
        raise HTTPException(status_code=404, detail="Unknown scheme")
    if req.document_key not in SCHEMES[req.scheme_id]["documents"]:
        raise HTTPException(status_code=400, detail="Document is not part of this scheme checklist")
    language = validate_language(req.language)
    con = connect()
    cur = con.cursor()
    sid = req.session_id
    if sid:
        cur.execute("SELECT id FROM sessions WHERE id = ?", (sid,))
        if not cur.fetchone():
            sid = None
    if sid is None:
        cur.execute("INSERT INTO sessions(language, question, response) VALUES (?, ?, ?)", (language, f"documents:{req.scheme_id}", "document checklist"))
        sid = cur.lastrowid
    cur.execute("UPDATE sessions SET language = ? WHERE id = ?", (language, sid))
    save_workflow_state(cur, sid, req.scheme_id, language)
    cur.execute("""
        DELETE FROM document_states
        WHERE session_id = ? AND scheme_id = ? AND document_key = ?
    """, (sid, req.scheme_id, req.document_key))
    cur.execute("""
        INSERT INTO document_states(session_id, scheme_id, document_key, available)
        VALUES (?, ?, ?, ?)
    """, (sid, req.scheme_id, req.document_key, 1 if req.available else 0))
    rows = cur.execute("""
        SELECT document_key, available
        FROM document_states
        WHERE session_id = ? AND scheme_id = ?
    """, (sid, req.scheme_id)).fetchall()
    available = {row["document_key"]: bool(row["available"]) for row in rows}
    readiness = {key: available.get(key, False) for key in SCHEMES[req.scheme_id]["documents"]}
    cur.execute("""
        UPDATE guidance_workflows
        SET document_readiness = ?,
            guidance = CASE WHEN ? = 1 THEN guidance ELSE NULL END,
            current_step = CASE WHEN ? = 1 THEN current_step ELSE 0 END,
            updated_at = datetime('now')
        WHERE session_id = ? AND scheme_id = ?
    """, (json.dumps(readiness), 1 if all(readiness.values()) else 0, 1 if all(readiness.values()) else 0, sid, req.scheme_id))
    cur.execute("INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary) VALUES (?, ?, ?, ?, ?)",
                (sid, "documents", "completed", f"{req.scheme_id}:{req.document_key}", "available" if req.available else "missing"))
    con.commit()
    con.close()
    return {"session_id": sid, "scheme_id": req.scheme_id, "document_key": req.document_key, "available": req.available}

@app.get("/api/sessions/{session_id}/documents")
def session_documents(session_id: int, scheme_id: str):
    con = connect()
    rows = con.execute("""
        SELECT document_key, available
        FROM document_states
        WHERE session_id = ? AND scheme_id = ?
        ORDER BY document_key
    """, (session_id, scheme_id)).fetchall()
    con.close()
    return [dict(row) for row in rows]

@app.post("/api/protection")
def protection(req: ProtectionRequest):
    lang = validate_language(req.language)
    guidance = PROTECTION_GUIDANCE[lang]
    response = " ".join(
        [guidance["intro"]]
        + [f"{title}. {text}" for title, text in guidance["steps"]]
        + [guidance["notice"]]
    )
    con = connect()
    cur = con.cursor()
    sid = req.session_id
    if sid:
        cur.execute("SELECT id FROM sessions WHERE id = ?", (sid,))
        if not cur.fetchone():
            sid = None
    if sid:
        cur.execute("UPDATE sessions SET language = ?, question = ?, response = ? WHERE id = ?", (lang, "beneficiary_protection", response, sid))
    else:
        cur.execute("INSERT INTO sessions(language, question, response) VALUES (?, ?, ?)", (lang, "beneficiary_protection", response))
        sid = cur.lastrowid
    cur.execute("INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary) VALUES (?, ?, ?, ?, ?)",
                (sid, "understanding", "completed", req.scenario, "intent=protection"))
    cur.execute("INSERT INTO agent_runs(session_id, agent_name, status, input_summary, output_summary) VALUES (?, ?, ?, ?, ?)",
                (sid, "protection", "completed", req.scenario, "consent_required;staff_verification;no_transaction_authority"))
    con.commit()
    con.close()
    return {
        "session_id": sid,
        "response": response,
        "language": lang,
        "title": guidance["title"],
        "intro": guidance["intro"],
        "guidance": [{"title": title, "text": text} for title, text in guidance["steps"]],
        "notice": guidance["notice"],
        "agent_runs": ["understanding", "protection"],
    }

if __name__ == '__main__':
    import uvicorn
    uvicorn.run('main:app', host='0.0.0.0', port=int(os.getenv('PORT', '8000')))

