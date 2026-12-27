import { useCallback, useEffect, useRef, useState } from 'react'
import { speechService, type SpeechSnapshot } from './speech'
import './App.css'

type Lang = 'kn' | 'hi' | 'en'
type Scheme = { id: string; name: string; purpose: string; source: string; source_title?: string; source_status?: string; verified: string; demo?: boolean }
type ProcedureStep = { title: string; text: string }
type ProtectionStep = { title: string; text: string }

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8001'

type ListenButtonProps = { text: string; language: Lang; label: string; className?: string }

function ListenButton({ text, language, label, className = 'listen-icon' }: ListenButtonProps) {
  return <button type="button" className={className} aria-label={label} title={label} onClick={()=>void speechService.speak(text,language)}>
    <span aria-hidden="true">🔊</span><span className="sr-only">{label}</span>
  </button>
}

const copy = {
  kn: {brand:'ಸೇವಾಸಖಿ AI',tag:'ಅಂಚೆ ಸೇವೆಗಳ ವಿಶ್ವಾಸಾರ್ಹ ಸಹಾಯಕಿ',welcome:'ನಮಸ್ಕಾರ, ನಾನು ಸೇವಾಸಖಿ',intro:'ಅಂಚೆ ಸೇವೆಗಳು, ಉಳಿತಾಯ ಯೋಜನೆಗಳು ಮತ್ತು ದಾಖಲೆಗಳ ಬಗ್ಗೆ ಸರಳವಾಗಿ ತಿಳಿಯಿರಿ.',start:'ಮಾತನಾಡಲು ಪ್ರಾರಂಭಿಸಿ',ask:'ಸೇವಾಸಖಿಗೆ ಕೇಳಿ',speak:'ಮಾತನಾಡಿ',type:'ಅಥವಾ ಇಲ್ಲಿ ಬರೆಯಿರಿ...',send:'ಕಳುಹಿಸಿ',listen:'ಉತ್ತರ ಕೇಳಿ',stop:'ನಿಲ್ಲಿಸಿ',explore:'ಉಳಿತಾಯ ಯೋಜನೆಗಳು',eligibility:'ನನ್ನ ಅರ್ಹತೆ ಪರಿಶೀಲಿಸಿ',documents:'ನನ್ನ ದಾಖಲೆಗಳ ಪಟ್ಟಿ',protection:'ಸುರಕ್ಷತಾ ಸಹಾಯ',agents:'ನಮ್ಮ ಸಹಾಯಕರು',sources:'ಮೂಲಗಳು ಮತ್ತು ಸಹಾಯ',choose:'ಯೋಜನೆ ಆಯ್ಕೆಮಾಡಿ',adult:'ನಾನು ವಯಸ್ಕರು',resident:'ನಾನು ಭಾರತೀಯ ನಿವಾಸಿ',girl:'ಮಗು ಹೆಣ್ಣುಮಗು',age60:'ನಾನು 60ಕ್ಕಿಂತ ಮೇಲು ವಯಸ್ಸಿನವರು',result:'ಪರಿಣಾಮ',missing:'ಇನ್ನಷ್ಟು ಮಾಹಿತಿ ಬೇಕು',activities:'ನಿಜವಾದ ಸಹಾಯಕ ಚಟುವಟಿಕೆ',all:'ಹೆಚ್ಚಿನ ಮಾಹಿತಿ',demo:'ಕನ್ನಡ ಸಂವಾದ ಡೆಮೊ',micOff:'ಮೈಕ್ ಲಭ್ಯವಿಲ್ಲ: ಬರೆಯಿರಿ.',footer:'ಅಂಚೆ ಸೇವೆಗಳ ಸಹಾಯಕಿ · ಹಣದ ವ್ಯವಹಾರಗಳಿಲ್ಲ'},
  hi: {brand:'सेवासखी AI',tag:'डाक सेवाओं की विश्वसनीय सहायक',welcome:'नमस्कार, मैं सेवासखी हूं',intro:'डाक सेवाएं, बचत योजनाएं और दस्तावेजों की सरल जानकारी।',start:'बोलना शुरू करें',ask:'सेवासखी से पूछें',speak:'बोलें',type:'या यहां लिखें...',send:'भेजें',listen:'उत्तर सुनें',stop:'रोकें',explore:'बचत योजनाएं',eligibility:'मेरी पात्रता जांचें',documents:'मेरे दस्तावेज',protection:'सुरक्षा सहायता',agents:'हमारे सहायक',sources:'स्रोत और सहायता',choose:'योजना चुनें',adult:'मैं वयस्क हूं',resident:'मैं भारतीय निवासी हूं',girl:'बालिका के लिए है',age60:'मैं 60 वर्ष से अधिक हूं',result:'परिणाम',missing:'और जानकारी चाहिए',activities:'वास्तविक सहायक गतिविधि',all:'और जानकारी',demo:'हिंदी संवाद डेमो',micOff:'माइक्रोफोन उपलब्ध नहीं: लिखें।',footer:'डाक सेवा सहायक · कोई वित्तीय लेनदेन नहीं'},
  en: {brand:'SevaSakhi AI',tag:'Your Trusted Companion for Postal Services',welcome:'Namaste, I am SevaSakhi',intro:'Understand postal services, savings schemes and documents with simple guidance.',start:'Start speaking',ask:'Ask SevaSakhi',speak:'Speak',type:'Or type here...',send:'Send',listen:'Listen',stop:'Stop',explore:'Explore savings schemes',eligibility:'Check my eligibility',documents:'My document checklist',protection:'Beneficiary protection',agents:'Meet the AI Assistants',sources:'Sources and help',choose:'Choose a scheme',adult:'I am an adult',resident:'I am an Indian resident',girl:'For a girl child',age60:'I am above 60',result:'Result',missing:'More information needed',activities:'Real assistant activity',all:'Learn more',demo:'Local conversation demo',micOff:'Microphone unavailable. Please type.',footer:'India Post assistance demo · No financial transactions'}
}

const sectionCopy = {
  kn: {postOffice:'ಅಂಚೆ ಕಚೇರಿ',agents:'ಸೇವಾಸಖಿಯ ಸಹಾಯಕರು',selectScheme:'ಯೋಜನೆ ಆಯ್ಕೆಮಾಡಿ',eligibilityPrompt:'ಈ ಪ್ರಶ್ನೆ ನಿಮ್ಮ ಸ್ಥಿತಿಗೆ ಹೊಂದುತ್ತದೆಯೇ ಎಂದು ಗುರುತಿಸಿ.',sources:'ಮೂಲಗಳು ಮತ್ತು ನೆರವು'},
  hi: {postOffice:'डाकघर',agents:'सेवासखी के सहायक',selectScheme:'योजना चुनें',eligibilityPrompt:'बताएं कि क्या यह बात आपकी स्थिति पर लागू होती है।',sources:'स्रोत और सहायता'},
  en: {postOffice:'Post Office',agents:'SevaSakhi assistants',selectScheme:'Select a scheme',eligibilityPrompt:'Mark the statements that apply to you.',sources:'Sources and help'}
}

const voiceCopy = {
  kn: {listen:'ಕೇಳಿ',pause:'ವಿರಾಮ',resume:'ಮುಂದುವರಿಸಿ',stop:'ಧ್ವನಿ ನಿಲ್ಲಿಸಿ',speaking:'ಮಾತನಾಡುತ್ತಿದೆ',paused:'ವಿರಾಮದಲ್ಲಿದೆ',loading:'ಧ್ವನಿ ಸಿದ್ಧವಾಗುತ್ತಿದೆ',loadingModel:'ಕನ್ನಡ ಧ್ವನಿ ಮಾದರಿ ಲೋಡ್ ಆಗುತ್ತಿದೆ',autoRead:'ಮುಖ್ಯ ಸೂಚನೆಗಳನ್ನು ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಓದಿ',unsupported:'ಈ ಸಾಧನದಲ್ಲಿ ಧ್ವನಿ ಓದು ಬೆಂಬಲವಿಲ್ಲ.',missing:'ಈ ಸಾಧನದಲ್ಲಿ ಕನ್ನಡ ಧ್ವನಿ ಲಭ್ಯವಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',failed:'ಧ್ವನಿ ಓದಿನಲ್ಲಿ ತೊಂದರೆ ಉಂಟಾಯಿತು. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',modelLoadFailed:'ಕನ್ನಡ ಧ್ವನಿ ಮಾದರಿ ಲೋಡ್ ಆಗಲಿಲ್ಲ. ಇಂಟರ್ನೆಟ್ ಸಂಪರ್ಕ ಪರಿಶೀಲಿಸಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.'},
  hi: {listen:'सुनें',pause:'रोकें',resume:'जारी रखें',stop:'आवाज बंद करें',speaking:'बोल रहा है',paused:'रुका हुआ है',loading:'आवाज तैयार हो रही है',loadingModel:'कन्नड़ आवाज का मॉडल लोड हो रहा है',autoRead:'जरूरी निर्देश अपने आप पढ़ें',unsupported:'इस डिवाइस में आवाज पढ़ने की सुविधा नहीं है।',missing:'इस डिवाइस में हिंदी आवाज उपलब्ध नहीं है। हिंदी आवाज स्थापित करें या पाठ पढ़ें।',failed:'आवाज पढ़ने में समस्या हुई। फिर कोशिश करें।',modelLoadFailed:'कन्नड़ आवाज का मॉडल लोड नहीं हो सका। इंटरनेट जांचकर फिर कोशिश करें।'},
  en: {listen:'Listen',pause:'Pause',resume:'Resume',stop:'Stop speech',speaking:'Speaking',paused:'Paused',loading:'Preparing speech',loadingModel:'Loading the Kannada speech model',autoRead:'Automatically read important instructions aloud',unsupported:'Speech is not supported on this device.',missing:'A voice for the selected language is not installed on this device. Install one or read the text.',failed:'Speech could not be played. Please try again.',modelLoadFailed:'The Kannada speech model could not be loaded. Check your internet connection and try again.'}
}

const protectionCopy = {
  kn: {heading:'ನಿಮ್ಮ ಸಹಮತಿ ಮತ್ತು ಸುರಕ್ಷತೆ',intro:'ನಿಮ್ಮ ಹಣದ ಬಗ್ಗೆ ನಿರ್ಧಾರ ನಿಮ್ಮದು. ಯಾರಾದರೂ ನಿಮ್ಮ ಪರವಾಗಿ ಬರಲು ಕೇಳಿದರೆ, ಸಿಬ್ಬಂದಿಗೆ ನೀವೇ ತಿಳಿಸಿ.',request:'ಸುರಕ್ಷತಾ ಮಾರ್ಗದರ್ಶನ ತೆರೆಯಿರಿ',loading:'ಮಾರ್ಗದರ್ಶನ ತೆರೆಯುತ್ತಿದೆ…',listenAll:'ಪೂರ್ಣ ಸುರಕ್ಷತಾ ಮಾರ್ಗದರ್ಶನ ಕೇಳಿ',listen:'ಈ ಸೂಚನೆ ಕೇಳಿ',error:'ಸುರಕ್ಷತಾ ಮಾರ್ಗದರ್ಶನ ತೆರೆಯಲಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.'},
  hi: {heading:'आपकी सहमति और सुरक्षा',intro:'आपके पैसे के बारे में फैसला आपका है। यदि कोई आपकी ओर से आए, तो कर्मचारी को खुद बताएं।',request:'सुरक्षा मार्गदर्शन खोलें',loading:'मार्गदर्शन खुल रहा है…',listenAll:'पूरा सुरक्षा मार्गदर्शन सुनें',listen:'यह निर्देश सुनें',error:'सुरक्षा मार्गदर्शन नहीं खुल सका। फिर कोशिश करें।'},
  en: {heading:'Your consent and safety',intro:'You decide what happens to your money. If someone visits for you, tell staff yourself.',request:'Open Safety Guidance',loading:'Opening guidance…',listenAll:'Listen to all safety guidance',listen:'Listen to this instruction',error:'Safety guidance could not be opened. Please try again.'}
}

const agentDescriptions = {
  kn: {understanding:'ನಿಮ್ಮ ಮಾತು ಅಥವಾ ಪ್ರಶ್ನೆಯನ್ನು ಅರ್ಥಮಾಡಿಕೊಳ್ಳುತ್ತದೆ.',scheme:'ಅಂಚೆ ಯೋಜನೆಗಳ ಅಧಿಕೃತ ಮಾಹಿತಿಯನ್ನು ಹುಡುಕುತ್ತದೆ.',eligibility:'ನೀವು ನೀಡಿದ ವಿವರಗಳ ಆಧಾರದಲ್ಲಿ ಅರ್ಹತೆಯನ್ನು ಪರಿಶೀಲಿಸುತ್ತದೆ.',documents:'ಯೋಜನೆಗೆ ಬೇಕಾಗುವ ದಾಖಲೆಗಳ ಪಟ್ಟಿಯನ್ನು ನೀಡುತ್ತದೆ.',protection:'ಸಹಮತಿ ಮತ್ತು ಸುರಕ್ಷತೆಯ ಬಗ್ಗೆ ಮಾರ್ಗದರ್ಶನ ನೀಡುತ್ತದೆ.'},
  hi: {understanding:'आपकी बात या सवाल को समझता है।',scheme:'डाक योजनाओं की आधिकारिक जानकारी देता है।',eligibility:'आपकी दी हुई जानकारी के आधार पर पात्रता जांचता है।',documents:'योजना के दस्तावेजों की सूची देता है।',protection:'सहमति और सुरक्षा के बारे में मार्गदर्शन देता है।'},
  en: {understanding:'Understands your spoken or written question.',scheme:'Finds official information about postal schemes.',eligibility:'Checks eligibility using the details you provide.',documents:'Provides the document checklist for a scheme.',protection:'Provides guidance about consent and safety.'}
}

const actionCopy = {
  kn: {schemeSelected:'ಯೋಜನೆ ಆಯ್ಕೆಮಾಡಲಾಗಿದೆ.',documentsReady:'ದಾಖಲೆಗಳ ಪರಿಶೀಲನಾ ಪಟ್ಟಿ ಪೂರ್ಣವಾಗಿದೆ. ಅಧಿಕೃತ ಸಿಬ್ಬಂದಿ ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಬೇಕು.'},
  hi: {schemeSelected:'योजना चुनी गई है।',documentsReady:'दस्तावेजों की सूची पूरी है। आधिकारिक कर्मचारी दस्तावेजों की जांच करेंगे।'},
  en: {schemeSelected:'Scheme selected.',documentsReady:'The document checklist is complete. Authorized staff must verify your documents.'}
}

const workflowCopy = {
  kn: {available:'ಲಭ್ಯ / ಒದಗಿಸಲಾಗಿದೆ',markAvailable:'ಲಭ್ಯವೆಂದು ಗುರುತಿಸಿ',eligible:'ಅರ್ಹತೆ ಸಾಧ್ಯವೆಂದು ತೋರುತ್ತದೆ — ಅಧಿಕೃತ ಸಿಬ್ಬಂದಿಯಿಂದ ಖಚಿತಪಡಿಸಿಕೊಳ್ಳಿ.',notVerified:'ನೀವು ಗುರುತಿಸಿದ ದಾಖಲೆಗಳನ್ನು ಅಧಿಕೃತವಾಗಿ ಪರಿಶೀಲಿಸಲಾಗಿಲ್ಲ.',progress:'ದಾಖಲೆಗಳ ಸಿದ್ಧತೆ',missing:'ಇನ್ನೂ ಬೇಕಾದ ದಾಖಲೆಗಳು',guide:'ಮುಂದಿನ ಹಂತಗಳನ್ನು ತಿಳಿಸಿ',eligibilityNeeded:'ಮೊದಲು ಅರ್ಹತೆ ಪರಿಶೀಲನೆಯನ್ನು ಪೂರ್ಣಗೊಳಿಸಿ.',step:'ಹಂತ',previous:'ಹಿಂದಿನ ಹಂತ',next:'ಮುಂದಿನ ಹಂತ',done:'ಎಲ್ಲ ಹಂತಗಳನ್ನು ನೋಡಿದ್ದೀರಿ.',listen:'ಈ ಹಂತವನ್ನು ಕೇಳಿ',question:'ಇನ್ನೊಂದು ಪ್ರಶ್ನೆ ಕೇಳಿ',ask:'ಕೇಳಿ',placeholder:'ಈ ಯೋಜನೆಯ ಮುಂದಿನ ಕ್ರಮದ ಬಗ್ಗೆ ಕೇಳಿ...',source:'ಅಧಿಕೃತ ಯೋಜನೆ ಮಾಹಿತಿ',error:'ಮಾರ್ಗದರ್ಶನ ಪಡೆಯಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',followupError:'ಪ್ರಶ್ನೆಗೆ ಉತ್ತರ ಪಡೆಯಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.'},
  hi: {available:'उपलब्ध / दिया गया',markAvailable:'उपलब्ध के रूप में चिह्नित करें',eligible:'संभावित रूप से पात्र — आधिकारिक कर्मचारी से पुष्टि करें।',notVerified:'आपके द्वारा चिह्नित दस्तावेजों का आधिकारिक सत्यापन नहीं हुआ है।',progress:'दस्तावेजों की तैयारी',missing:'अभी जरूरी दस्तावेज',guide:'आगे के चरण बताएं',eligibilityNeeded:'पहले पात्रता जांच पूरी करें।',step:'चरण',previous:'पिछला चरण',next:'अगला चरण',done:'आपने सभी चरण देख लिए हैं।',listen:'यह चरण सुनें',question:'एक और सवाल पूछें',ask:'पूछें',placeholder:'इस योजना के अगले कदम के बारे में पूछें...',source:'योजना की आधिकारिक जानकारी',error:'मार्गदर्शन नहीं मिल सका। फिर कोशिश करें।',followupError:'जवाब नहीं मिल सका। फिर कोशिश करें।'},
  en: {available:'Available / Provided',markAvailable:'Mark as available / provided',eligible:'Potentially eligible — confirm with authorized staff.',notVerified:'Documents you mark here have not been officially verified.',progress:'Document readiness',missing:'Documents still needed',guide:'Guide Me Through the Next Steps',eligibilityNeeded:'Complete the eligibility check first.',step:'Step',previous:'Previous step',next:'Next step',done:'You have viewed every step.',listen:'Listen to this step',question:'Ask a follow-up question',ask:'Ask',placeholder:'Ask about the next steps for this scheme...',source:'Official scheme information',error:'Could not load guidance. Please try again.',followupError:'Could not get an answer. Please try again.'}
}

function App() {
  const [lang,setLang] = useState<Lang>(()=> {
    const stored=localStorage.getItem('sevasakhi-language')
    return stored==='kn'||stored==='hi'||stored==='en'?stored:'kn'
  })
  const [text,setText] = useState('')
  const [response,setResponse] = useState('')
  const [schemes,setSchemes] = useState<Scheme[]>([])
  const [activeScheme,setActiveScheme] = useState('ssy')
  const [detail,setDetail] = useState<any>(null)
  const [runs,setRuns] = useState<any[]>([])
  const [listening,setListening] = useState(false)
  const [eligibility,setEligibility] = useState({adult:false,resident:false,girl:false,age60:false})
  const [eligibilityResult,setEligibilityResult] = useState('')
  const [eligibilityStatus,setEligibilityStatus] = useState('')
  const [checks,setChecks] = useState<Record<string,boolean>>({})
  const [guidance,setGuidance] = useState<ProcedureStep[]|null>(null)
  const [guidanceSource,setGuidanceSource] = useState<{url:string;verified:string}|null>(null)
  const [guidanceStep,setGuidanceStep] = useState(0)
  const [guidanceLoading,setGuidanceLoading] = useState(false)
  const [guidanceError,setGuidanceError] = useState('')
  const [guidanceQuestion,setGuidanceQuestion] = useState('')
  const [guidanceAnswer,setGuidanceAnswer] = useState('')
  const [speech,setSpeech] = useState<SpeechSnapshot>({status:'idle',error:null,language:null,loadingPhase:null,progress:null})
  const [autoRead,setAutoRead] = useState(()=>localStorage.getItem('sevasakhi-auto-read')==='true')
  const [protectionOpen,setProtectionOpen] = useState(false)
  const [protectionBusy,setProtectionBusy] = useState(false)
  const [protectionError,setProtectionError] = useState('')
  const [protectionIntro,setProtectionIntro] = useState('')
  const [protectionTitle,setProtectionTitle] = useState('')
  const [protectionGuidance,setProtectionGuidance] = useState<ProtectionStep[]>([])
  const [protectionNotice,setProtectionNotice] = useState('')
  const [largeText,setLargeText] = useState(false)
  const [contrast,setContrast] = useState(false)
  const [sessionId,setSessionId] = useState<number|undefined>(()=> {
    const stored=localStorage.getItem('sevasakhi-session')
    const parsed=stored?Number(stored):NaN
    return Number.isInteger(parsed)&&parsed>0?parsed:undefined
  })
  const restoredSession=useRef(false)
  const protectionRequest=useRef(0)
  const recognitionRef = useRef<any>(null)
  const t = copy[lang]
  const workflow = workflowCopy[lang]
  const voice = voiceCopy[lang]
  const sections = sectionCopy[lang]
  const safety = protectionCopy[lang]
  const speechErrorMessage = speech.error==='unsupported'?voice.unsupported:speech.error==='voice-missing'?voice.missing:speech.error==='model-load-failed'?voice.modelLoadFailed:speech.error==='failed'?voice.failed:''
  const speechStatusLabel = speech.status==='loading'?speech.loadingPhase==='model'?`${voice.loadingModel}${speech.progress===null?'':` ${speech.progress}%`}`:voice.loading:speech.status==='speaking'?voice.speaking:speech.status==='paused'?voice.paused:''

  useEffect(()=>speechService.subscribe(setSpeech),[])
  useEffect(()=>{fetch(`${API}/api/schemes?language=${lang}`).then(r=>r.json()).then(setSchemes).catch(()=>setSchemes([]))},[lang])
  useEffect(()=>{fetch(`${API}/api/schemes/${activeScheme}?language=${lang}`).then(r=>r.json()).then(setDetail).catch(()=>{})},[activeScheme,lang])

  useEffect(()=>{localStorage.setItem('sevasakhi-language',lang)},[lang])
  useEffect(()=>{if(sessionId)localStorage.setItem('sevasakhi-session',String(sessionId))},[sessionId])
  useEffect(()=>{localStorage.setItem('sevasakhi-auto-read',String(autoRead))},[autoRead])

  const restoreWorkflow=useCallback(async(id:number,schemeId:string)=>{
    const r=await fetch(`${API}/api/sessions/${id}/workflow?scheme_id=${schemeId}`)
    if(!r.ok)throw new Error('workflow restore request failed')
    const data=await r.json()
    if(!data.found){setChecks({});setGuidance(null);setGuidanceSource(null);return}
    const restored:Record<string,boolean>={}
    data.documents.forEach((row:any)=>{restored[row.document_key]=!!row.available})
    setChecks(restored)
    const state=data.workflow
    setEligibilityStatus(state.eligibility_status||'')
    if(state.eligibility_details){
      const details=JSON.parse(state.eligibility_details)
      setEligibility({adult:!!details.adult,resident:!!details.resident,girl:!!details.girl,age60:!!details.age60})
    }
    setGuidance(state.guidance)
    setGuidanceStep(state.current_step||0)
    setEligibilityResult(state.eligibility_status==='potential'?workflowCopy[lang].eligible:'')
    if(state.guidance&&state.language!==lang){
      const localized=await fetch(`${API}/api/guidance`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:schemeId,language:lang,session_id:id})})
      if(!localized.ok)throw new Error('guidance language request failed')
      const localizedData=await localized.json()
      setGuidance(localizedData.steps);setGuidanceStep(localizedData.current_step);setGuidanceSource(localizedData.source)
    }else if(state.guidance){
      const schemeResponse=await fetch(`${API}/api/schemes/${schemeId}?language=${lang}`)
      const schemeData=await schemeResponse.json()
      setGuidanceSource({url:schemeData.source,verified:schemeData.verified})
    }else{
      setGuidanceSource(null)
    }
  },[lang])

  useEffect(()=>{
    if(!sessionId||restoredSession.current)return
    restoredSession.current=true
    fetch(`${API}/api/sessions/${sessionId}/workflow`).then(r=>r.json()).then(async data=>{
      if(data.found){
        const schemeId=data.workflow.scheme_id
        setActiveScheme(schemeId)
        const restored:Record<string,boolean>={}
        data.documents.forEach((row:any)=>{restored[row.document_key]=!!row.available})
        setChecks(restored)
        await restoreWorkflow(sessionId,schemeId)
      }
    }).catch(()=>setGuidanceError(workflowCopy[lang].error))
  },[sessionId,restoreWorkflow,lang])

  const submit = async (value=text) => {
    if(!value.trim()) return
    setResponse(''); setRuns([])
    try {
      const r=await fetch(`${API}/api/query`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:value,language:lang,session_id:sessionId,eligibility_details:eligibility})})
      const data=await r.json(); setSessionId(data.session_id); setResponse(data.response); setRuns(data.agent_runs||[])
      if(autoRead)void speechService.speak(data.response,lang)
    } catch {setResponse(t.micOff)}
  }
  const saveWorkflowState=async(schemeId:string,language:Lang)=>{
    const r=await fetch(`${API}/api/workflow/state`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:schemeId,language,session_id:sessionId})})
    if(!r.ok)throw new Error('workflow state request failed')
    const data=await r.json()
    setSessionId(data.session_id)
    return data.session_id as number
  }
  const loadProtection=async(language:Lang)=>{
    const requestId=++protectionRequest.current
    setProtectionBusy(true);setProtectionError('')
    try {
      const r=await fetch(`${API}/api/protection`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({language,scenario:'third_party_collection',session_id:sessionId})})
      if(!r.ok)throw new Error('protection request failed')
      const data=await r.json()
      if(data.language!==language)throw new Error('protection language mismatch')
      if(requestId!==protectionRequest.current)return false
      setSessionId(data.session_id);setProtectionTitle(data.title);setProtectionIntro(data.intro);setProtectionGuidance(data.guidance);setProtectionNotice(data.notice)
      setRuns([{agent:'understanding',status:'completed'},{agent:'protection',status:'completed'}])
      if(autoRead)void speechService.speak([data.title,data.intro,...data.guidance.map((step:ProtectionStep)=>`${step.title}. ${step.text}`),data.notice].join('. '),language)
      return true
    } catch {
      if(requestId!==protectionRequest.current)return false
      setProtectionGuidance([]);setProtectionNotice('');setProtectionError(protectionCopy[language].error)
      return false
    } finally {if(requestId===protectionRequest.current)setProtectionBusy(false)}
  }
  const selectScheme=async(schemeId:string)=>{
    if(schemeId===activeScheme){
      if(autoRead){
        const scheme=schemes.find(item=>item.id===schemeId)
        if(scheme)void speechService.speak(`${actionCopy[lang].schemeSelected} ${scheme.name}. ${scheme.purpose}`,lang)
      }
      return
    }
    setActiveScheme(schemeId);setEligibilityResult('');setEligibilityStatus('');setEligibility({adult:false,resident:false,girl:false,age60:false});setChecks({});setGuidance(null);setGuidanceSource(null);setGuidanceError('')
    try {
      const id=await saveWorkflowState(schemeId,lang)
      await restoreWorkflow(id,schemeId)
      if(autoRead){
        const scheme=schemes.find(item=>item.id===schemeId)
        if(scheme)void speechService.speak(`${actionCopy[lang].schemeSelected} ${scheme.name}. ${scheme.purpose}`,lang)
      }
    } catch {setGuidance(null);setGuidanceSource(null);setGuidanceError(workflow.error)}
  }
  const changeLanguage=async(language:Lang)=>{
    speechService.stop()
    setLang(language);setText('');setResponse('');setRuns([]);setEligibilityResult('');setGuidanceAnswer('');setGuidanceError('')
    if(protectionOpen){protectionRequest.current+=1;setProtectionBusy(false);setProtectionTitle(protectionCopy[language].heading);setProtectionIntro(protectionCopy[language].intro);setProtectionGuidance([]);setProtectionNotice('');setProtectionError('')}
    if(!sessionId)return
    try {
      const r=await fetch(`${API}/api/workflow/state`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,language,session_id:sessionId})})
      if(!r.ok)throw new Error('workflow language request failed')
      if(eligibilityStatus){
        const eligibilityResponse=await fetch(`${API}/api/eligibility`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,language,session_id:sessionId,...eligibility})})
        if(!eligibilityResponse.ok)throw new Error('eligibility language request failed')
        const data=await eligibilityResponse.json()
        setSessionId(data.session_id);setEligibilityResult(data.response);setEligibilityStatus(data.status)
      }
      if(guidance){
        const guidanceResponse=await fetch(`${API}/api/guidance`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,language,session_id:sessionId})})
        if(!guidanceResponse.ok)throw new Error('guidance language request failed')
        const data=await guidanceResponse.json()
        setGuidance(data.steps);setGuidanceStep(data.current_step);setGuidanceSource(data.source)
      }
      if(protectionOpen)await loadProtection(language)
    } catch {setGuidance(null);setGuidanceSource(null);setGuidanceError(workflowCopy[language].error)}
  }
  const demoPrompt=lang==='kn'?'ನನಗೆ ಅಂಚೆ ಕಚೇರಿಯಲ್ಲಿ ಯಾವ ಉಳಿತಾಯ ಯೋಜನೆಗಳು ಲಭ್ಯವಿವೆ?':lang==='hi'?'डाकघर में कौन-कौन सी बचत योजनाएं उपलब्ध हैं?':'What savings schemes are available at the post office?'
  const speak=()=>{
    const SpeechRecognition=(window as any).SpeechRecognition||(window as any).webkitSpeechRecognition
    if(!SpeechRecognition){setResponse(t.micOff);return}
    const recognition=new SpeechRecognition()
    recognition.lang=lang==='kn'?'kn-IN':lang==='hi'?'hi-IN':'en-IN'; recognition.continuous=false; recognition.interimResults=true
    recognition.onresult=(event:any)=>setText(event.results[0][0].transcript)
    recognition.onend=()=>setListening(false)
    recognition.onerror=()=>{setListening(false);setResponse(t.micOff)}
    recognitionRef.current=recognition; setListening(true); recognition.start()
  }
  const stopListening=()=>{recognitionRef.current?.stop();setListening(false)}
  const generateGuidance=async(language:Lang=lang)=>{
    if(!sessionId)return
    setGuidanceLoading(true);setGuidanceError('')
    try {
      const r=await fetch(`${API}/api/guidance`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,language,session_id:sessionId})})
      const data=await r.json()
      if(!r.ok)throw new Error(data.detail||'guidance request failed')
      setGuidance(data.steps);setGuidanceStep(data.current_step);setGuidanceSource(data.source)
      setRuns(data.agent_runs||[])
      if(autoRead&&data.steps[data.current_step])void speechService.speak(`${data.steps[data.current_step].title}. ${data.steps[data.current_step].text}`,language)
    } catch {setGuidanceError(workflow.error)} finally {setGuidanceLoading(false)}
  }
  const goToGuidanceStep=async(step:number)=>{
    if(!sessionId||!guidance)return
    try {
      const r=await fetch(`${API}/api/guidance/progress?session_id=${sessionId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,current_step:step})})
      if(!r.ok)throw new Error('guidance progress request failed')
      setGuidanceStep(step);setGuidanceError('')
      if(autoRead&&guidance[step])void speechService.speak(`${guidance[step].title}. ${guidance[step].text}`,lang)
    } catch {setGuidanceError(workflow.error)}
  }
  const askGuidance=async()=>{
    if(!sessionId||!guidanceQuestion.trim())return
    try {
      const r=await fetch(`${API}/api/guidance/question`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,language:lang,session_id:sessionId,question:guidanceQuestion})})
      const data=await r.json()
      if(!r.ok)throw new Error('guidance question request failed')
      setGuidanceAnswer(data.response);setRuns(data.agent_runs||[]);setGuidanceQuestion('')
      if(autoRead)void speechService.speak(data.response,lang)
    } catch {setGuidanceAnswer(workflow.followupError)}
  }
  const checkEligibility=async()=>{
    setEligibilityResult('')
    try {
      const r=await fetch(`${API}/api/eligibility`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,language:lang,session_id:sessionId,...eligibility})})
      if(!r.ok) throw new Error('eligibility request failed')
      const data=await r.json(); setSessionId(data.session_id); setEligibilityResult(data.response); setEligibilityStatus(data.status); setRuns([{agent:'understanding',status:'completed'},{agent:'eligibility',status:'completed'}])
      if(data.status!=='potential'){setGuidance(null);setGuidanceSource(null);setGuidanceAnswer('')}
      if(autoRead)void speechService.speak(data.response,lang)
    } catch {
      setEligibilityResult(t.micOff)
    }
  }
  const saveDocument=async(key:string,available:boolean)=>{
    const previous=!!checks[key]
    const checklist=detail?.documents||[]
    const completed=available&&checklist.length>0&&checklist.filter((document:any)=>!!checks[document.key]).length===checklist.length-1
    setChecks(current=>({...current,[key]:available}))
    try {
      const r=await fetch(`${API}/api/documents`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scheme_id:activeScheme,document_key:key,available,language:lang,session_id:sessionId})})
      if(!r.ok) throw new Error('document request failed')
      const data=await r.json(); setSessionId(data.session_id)
      if(!available){setGuidance(null);setGuidanceSource(null);setGuidanceStep(0);setGuidanceAnswer('')}
      if(completed&&autoRead)void speechService.speak(actionCopy[lang].documentsReady,lang)
      setGuidanceError('')
      setRuns(prev=>[...prev.filter(run=>run.agent!=='documents'),{agent:'documents',status:'completed'}])
    } catch {
      setChecks(current=>({...current,[key]:previous}))
      setGuidanceError(workflow.error)
    }
  }
  const changeEligibility=(field:keyof typeof eligibility,value:boolean)=>{
    setEligibility(current=>({...current,[field]:value}))
    setEligibilityResult('');setEligibilityStatus('');setGuidance(null);setGuidanceSource(null);setGuidanceAnswer('')
  }
  const scrollTo=(id:string)=>document.getElementById(id)?.scrollIntoView({behavior:'smooth'})
  const openProtection=async()=>{
    setProtectionOpen(true)
    scrollTo('protection')
    if(protectionGuidance.length>0)return
    await loadProtection(lang)
  }
  const requiredDocuments=detail?.documents||[]
  const readyCount=requiredDocuments.filter((document:any)=>!!checks[document.key]).length
  const documentsReady=requiredDocuments.length>0&&readyCount===requiredDocuments.length
  const missingDocuments=requiredDocuments.filter((document:any)=>!checks[document.key])
  const selectedScheme=schemes.find(scheme=>scheme.id===activeScheme)
  const eligibilityQuestions=[
    {field:'adult' as const,label:t.adult},
    {field:'resident' as const,label:t.resident},
    ...(activeScheme==='ssy'?[{field:'girl' as const,label:t.girl}]:[]),
    ...(activeScheme==='scss'?[{field:'age60' as const,label:t.age60}]:[]),
  ]
  const fullProtectionSpeech=[protectionTitle,protectionIntro,...protectionGuidance.map(step=>`${step.title}. ${step.text}`),protectionNotice].filter(Boolean).join('. ')

  return <div className={`app ${largeText?'large-text':''} ${contrast?'high-contrast':''}`}>
    <div className="tricolor"/><header><div className="header-inner">
      <button className="brand" onClick={()=>scrollTo('welcome')}><span className="brand-mark">✦</span><span><strong>{t.brand}</strong><small>{t.tag}</small></span></button>
      <div className="header-tools"><button className="icon-btn" aria-label={lang==='kn'?'ಅಕ್ಷರ ಗಾತ್ರ ಬದಲಿಸಿ':lang==='hi'?'अक्षर का आकार बदलें':'Change text size'} onClick={()=>setLargeText(v=>!v)}>A<span>अ</span></button><button className="icon-btn" aria-label={lang==='kn'?'ಹೆಚ್ಚು ಕಾಂಟ್ರಾಸ್ಟ್':lang==='hi'?'अधिक कॉन्ट्रास्ट':'High contrast'} onClick={()=>setContrast(v=>!v)}>◐</button><select aria-label={lang==='kn'?'ಭಾಷೆ ಆಯ್ಕೆಮಾಡಿ':lang==='hi'?'भाषा चुनें':'Select language'} value={lang} onChange={e=>changeLanguage(e.target.value as Lang)}><option value="kn">ಕನ್ನಡ</option><option value="hi">हिन्दी</option><option value="en">English – India</option></select></div>
      <div className="auto-read-setting"><label><input type="checkbox" checked={autoRead} onChange={e=>setAutoRead(e.target.checked)}/><span>{voice.autoRead}</span></label><ListenButton text={voice.autoRead} language={lang} label={voice.listen}/></div>
      {speech.status!=='idle'&&<div className="speech-toolbar" aria-live="polite"><span>{speechErrorMessage||speechStatusLabel}</span>{speech.status==='speaking'&&<button onClick={()=>speechService.pause()}>{voice.pause}</button>}{speech.status==='paused'&&<button onClick={()=>speechService.resume()}>{voice.resume}</button>}<button onClick={()=>speechService.stop()}>{voice.stop}</button></div>}
    </div></header>
    <main>
      <section className="hero" id="welcome"><div className="hero-copy"><div className="welcome-pill">● {lang==='kn'?'ಸುರಕ್ಷಿತ ಸಹಾಯ':lang==='hi'?'सुरक्षित सहायता':'Safe assistance'}</div><div className="readable-heading"><h1>{t.welcome}</h1><ListenButton text={`${t.welcome}. ${t.intro}`} language={lang} label={voice.listen}/></div><p>{t.intro}</p><button className="primary" onClick={()=>{scrollTo('ask');speak()}}>🎙 <span>{t.start}</span></button><button className="text-btn" onClick={()=>{setText(demoPrompt);submit(demoPrompt)}}>{t.demo} →</button></div>
        <div className="hero-art" aria-hidden="true"><div className="sun"/><div className="postmark">✦</div><div className="envelope">✉</div><div className="person"><div className="head">👩🏽</div><div className="torso"/></div><div className="bot">AI</div></div>
      </section>
      <section className="section ask" id="ask"><div className="section-heading"><span className="heading-icon saffron">🎙</span><div><p>{t.brand}</p><h2>{t.ask}</h2></div><ListenButton text={`${t.brand}. ${t.ask}`} language={lang} label={voice.listen}/></div>
        <div className="voice-card"><button className={`mic ${listening?'listening':''}`} onClick={listening?stopListening:speak}><span>{listening?'■':'🎙'}</span></button><button className="listen-link" onClick={speak}>{listening?t.stop:t.speak}</button>
          <div className="input-row"><textarea value={text} onChange={e=>setText(e.target.value)} placeholder={t.type}/><button className="send" onClick={()=>submit()}>{t.send} <span>➜</span></button></div>
          {response&&<div className="answer"><div className="answer-avatar">✦</div><div><strong>{t.brand}</strong><p>{response}</p><div className="answer-actions"><ListenButton text={response} language={lang} label={voice.listen}/></div></div></div>}
        </div>
      </section>
      <section className="section" id="schemes"><div className="section-heading"><span className="heading-icon green">₹</span><div><p>{sections.postOffice}</p><h2>{t.explore}</h2></div><ListenButton text={`${sections.postOffice}. ${t.explore}`} language={lang} label={voice.listen}/></div>
        <div className="scheme-grid">{schemes.map((s,i)=><div className="scheme-card-container" key={s.id}><button className={`scheme-card ${activeScheme===s.id?'selected':''}`} onClick={()=>{void selectScheme(s.id);scrollTo('eligibility')}}><span className={`scheme-symbol symbol-${i}`}>{['SY','₹','60','₹','RD'][i]}</span><strong>{s.name}</strong><small>{s.purpose}</small><span className="card-link">{t.all} →</span></button><ListenButton text={`${s.name}. ${s.purpose}`} language={lang} label={`${voice.listen}: ${s.name}`} className="scheme-listen"/></div>)}</div>
      </section>
      <section className="section two-col" id="eligibility">
        <div className="panel">
          <div className="section-heading"><span className="heading-icon blue">✓</span><div><p>{t.missing}</p><h2>{t.eligibility}</h2></div><ListenButton text={`${t.eligibility}. ${sections.eligibilityPrompt}`} language={lang} label={voice.listen}/></div>
          <div className="readable-label"><label className="field-label">{sections.selectScheme}</label><ListenButton text={selectedScheme?.name||sections.selectScheme} language={lang} label={voice.listen}/></div>
          <select className="wide-select" aria-label={sections.selectScheme} value={activeScheme} onChange={e=>void selectScheme(e.target.value)}>{schemes.map(s=><option value={s.id} key={s.id}>{s.name}</option>)}</select>
          <div className="checks">{eligibilityQuestions.map(question=><div className="check-row" key={question.field}><label><input type="checkbox" checked={eligibility[question.field]} onChange={e=>changeEligibility(question.field,e.target.checked)}/><span>{question.label}</span></label><ListenButton text={question.label} language={lang} label={`${voice.listen}: ${question.label}`}/></div>)}</div>
          <div className="action-row"><button className="primary full" onClick={checkEligibility}>{t.eligibility}</button><ListenButton text={t.eligibility} language={lang} label={voice.listen}/></div>
          {eligibilityResult&&<div className="result"><strong>{t.result}</strong><p>{eligibilityResult}</p><ListenButton text={`${t.result}. ${eligibilityResult}`} language={lang} label={voice.listen}/></div>}
        </div>
        <div className="panel" id="documents">
          <div className="section-heading"><span className="heading-icon saffron">▤</span><div><p>{t.documents}</p><h2>{t.documents}</h2></div><ListenButton text={t.documents} language={lang} label={voice.listen}/></div>
          {requiredDocuments.map((document:any)=><div className="doc" key={document.key}>
            <input id={`doc-${document.key}`} type="checkbox" aria-label={`${document.name}: ${checks[document.key]?workflow.available:workflow.markAvailable}`} checked={!!checks[document.key]} onChange={e=>saveDocument(document.key,e.target.checked)}/>
            <span className="doc-box" aria-hidden="true">▧</span>
            <label className="doc-label" htmlFor={`doc-${document.key}`}><strong>{document.name}</strong><small>{document.why}</small><small className={`doc-status ${checks[document.key]?'marked':''}`}>{checks[document.key]?workflow.available:workflow.markAvailable}</small></label>
            <ListenButton text={`${document.name}. ${document.why}. ${checks[document.key]?workflow.available:workflow.markAvailable}`} language={lang} label={`${voice.listen}: ${document.name}`}/>
          </div>)}
          {requiredDocuments.length>0&&<div className="readiness"><div className="readable-label"><strong>{workflow.progress}: {readyCount}/{requiredDocuments.length}</strong><ListenButton text={`${workflow.progress}: ${readyCount} of ${requiredDocuments.length}`} language={lang} label={voice.listen}/></div><div className="readiness-track" role="progressbar" aria-valuenow={readyCount} aria-valuemin={0} aria-valuemax={requiredDocuments.length}><span style={{width:`${readyCount/requiredDocuments.length*100}%`}}/></div><div className="readable-label"><p>{workflow.notVerified}</p><ListenButton text={workflow.notVerified} language={lang} label={voice.listen}/></div>
            {!documentsReady&&<div className="missing-docs"><div className="readable-label"><strong>{workflow.missing}:</strong><ListenButton text={`${workflow.missing}: ${missingDocuments.map((document:any)=>document.name).join(', ')}`} language={lang} label={voice.listen}/></div><ul>{missingDocuments.map((document:any)=><li key={document.key}>{document.name}</li>)}</ul></div>}
          </div>}
          {documentsReady&&<div className="guidance-workflow">
            <div className="action-row"><button className="primary full" onClick={()=>generateGuidance()} disabled={eligibilityStatus!=='potential'||guidanceLoading}>{guidanceLoading?'…':workflow.guide}</button><ListenButton text={workflow.guide} language={lang} label={voice.listen}/></div>
            {eligibilityStatus!=='potential'&&<div className="readable-label guidance-note"><p>{workflow.eligibilityNeeded}</p><ListenButton text={workflow.eligibilityNeeded} language={lang} label={voice.listen}/></div>}
            {guidanceError&&<div className="readable-label guidance-error" role="alert"><p>{guidanceError}</p><ListenButton text={guidanceError} language={lang} label={voice.listen}/></div>}
            {guidance&&eligibilityStatus==='potential'&&<div className="procedure"><div className="procedure-heading"><strong>{workflow.step} {guidanceStep+1} / {guidance.length}: {guidance[guidanceStep]?.title}</strong><ListenButton text={`${guidance[guidanceStep]?.title}. ${guidance[guidanceStep]?.text}`} language={lang} label={workflow.listen} className="listen-procedure"/></div><p>{guidance[guidanceStep]?.text}</p><div className="procedure-nav"><button className="outline" disabled={guidanceStep===0} onClick={()=>goToGuidanceStep(guidanceStep-1)}>{workflow.previous}</button><button className="outline" disabled={guidanceStep===guidance.length-1} onClick={()=>guidanceStep<guidance.length-1?goToGuidanceStep(guidanceStep+1):undefined}>{guidanceStep===guidance.length-1?workflow.done:workflow.next}</button></div><form className="guidance-question" onSubmit={e=>{e.preventDefault();void askGuidance()}}><label htmlFor="guidance-question">{workflow.question}</label><div><input id="guidance-question" value={guidanceQuestion} onChange={e=>setGuidanceQuestion(e.target.value)} placeholder={workflow.placeholder}/><button className="send">{workflow.ask}</button></div></form>{guidanceAnswer&&<div className="guidance-answer"><div className="readable-label"><p>{guidanceAnswer}</p><ListenButton text={guidanceAnswer} language={lang} label={voice.listen}/></div></div>}{guidanceSource&&<a className="guidance-source" href={guidanceSource.url} target="_blank" rel="noreferrer">{workflow.source}</a>}</div>}
          </div>}
        </div>
      </section>
      <section className="section protection" id="protection"><div className="protection-content"><span className="shield">🛡</span><div className="protection-copy"><div className="readable-heading"><div><p>{t.protection}</p><h2>{safety.heading}</h2></div><ListenButton text={`${t.protection}. ${safety.heading}`} language={lang} label={voice.listen}/></div><div className="readable-label"><p>{safety.intro}</p><ListenButton text={safety.intro} language={lang} label={voice.listen}/></div><button className="outline" aria-expanded={protectionOpen} aria-controls="protection-guidance" onClick={()=>void openProtection()} disabled={protectionBusy}>{protectionBusy?safety.loading:safety.request}</button>
        {protectionError&&<div className="readable-label protection-error" role="alert"><p>{protectionError}</p><ListenButton text={protectionError} language={lang} label={voice.listen}/></div>}
        {protectionOpen&&protectionGuidance.length>0&&<div className="protection-guidance" id="protection-guidance"><div className="readable-heading"><h3>{protectionTitle}</h3><ListenButton text={fullProtectionSpeech} language={lang} label={safety.listenAll}/></div><p>{protectionIntro}</p><ol>{protectionGuidance.map((step,index)=><li key={index}><div><strong>{step.title}</strong><p>{step.text}</p></div><ListenButton text={`${step.title}. ${step.text}`} language={lang} label={safety.listen}/></li>)}</ol><div className="protection-notice"><p>{protectionNotice}</p><ListenButton text={protectionNotice} language={lang} label={voice.listen}/></div></div>}
        </div></div></section>
      <section className="section" id="agents">
          <div className="section-heading"><span className="heading-icon green">✦</span><div><p>{t.activities}</p><h2>{t.agents}</h2></div><ListenButton text={`${t.activities}. ${sections.agents}`} language={lang} label={voice.listen}/></div>
        <div className="agent-grid">
          {[
              {icon:'🎙',name:'understanding',kn:'ಮಾತು ಮತ್ತು ಪ್ರಶ್ನೆ',hi:'आवाज और प्रश्न',en:'Voice & question'},
              {icon:'📘',name:'scheme',kn:'ಯೋಜನೆ ಮಾಹಿತಿ',hi:'योजना जानकारी',en:'Scheme information'},
              {icon:'✓',name:'eligibility',kn:'ಅರ್ಹತೆ',hi:'पात्रता',en:'Eligibility'},
              {icon:'▤',name:'documents',kn:'ದಾಖಲೆಗಳು',hi:'दस्तावेज',en:'Documents'},
              {icon:'🛡',name:'protection',kn:'ಸುರಕ್ಷತೆ',hi:'सुरक्षा',en:'Protection'}
          ].map(agent=>{
            const active=runs.some(r=>r.agent===agent.name)
            const label=lang==='kn'?agent.kn:lang==='hi'?agent.hi:agent.en
              const description=agentDescriptions[lang][agent.name as keyof typeof agentDescriptions.en]
            const status=active?(lang==='kn'?'✓ ಪೂರ್ಣ':lang==='hi'?'✓ पूर्ण':'✓ Completed'):(lang==='kn'?'ಸಜ್ಜು':lang==='hi'?'तैयार':'Ready')
              return <div className={`agent ${active?'active':''}`} key={agent.name}><span>{agent.icon}</span><div className="agent-body"><strong>{label}</strong><small>{status}</small><p>{description}</p></div><ListenButton text={`${label}. ${description}`} language={lang} label={`${voice.listen}: ${label}`}/></div>
          })}
        </div>
      </section>
        <section className="sources" id="sources"><div><h2>{sections.sources}</h2><p>{lang==='kn'?'ಪ್ರಸ್ತುತ ನಿಯಮಗಳು, ದರಗಳು ಮತ್ತು ದಾಖಲೆಗಳನ್ನು ಅಂಚೆ ಕಚೇರಿ ಸಿಬ್ಬಂದಿಯಿಂದ ಖಚಿತಪಡಿಸಿ.':lang==='hi'?'वर्तमान नियम, दर और दस्तावेज डाकघर कर्मचारी से सत्यापित करें।':'Confirm current rules, rates and documents with authorized post-office staff.'}</p></div><div className="source-list">{detail&&<><a href={detail.source} target="_blank" rel="noreferrer">{detail.source_title||sections.postOffice} — {detail.name}</a><small>{lang==='kn'?'ಅಧಿಕೃತ ಉಲ್ಲೇಖ ಪರಿಶೀಲನೆ':lang==='hi'?'आधिकारिक संदर्भ जांच':'Official reference checked'}: {detail.verified}</small>{detail.demo&&<small>{lang==='kn'?'ಸಾಂದರ್ಭಿಕ ಡೆಮೊ ಡೇಟಾ':lang==='hi'?'उदाहरणात्मक डेमೋ ಡೇಟಾ':'Illustrative demo data'}</small>}</>}<ListenButton text={`${sections.sources}. ${detail?.name||''}. ${detail?.verified||''}. ${lang==='kn'?'ಪ್ರಸ್ತುತ ನಿಯಮಗಳು, ದರಗಳು ಮತ್ತು ದಾಖಲೆಗಳನ್ನು ಅಂಚೆ ಕಚೇರಿ ಸಿಬ್ಬಂದಿಯಿಂದ ಖಚಿತಪಡಿಸಿ.':lang==='hi'?'वर्तमान नियम, दर और दस्तावेज डाकघर कर्मचारी से सत्यापित करें।':'Confirm current rules, rates and documents with authorized post-office staff.'}`} language={lang} label={voice.listen}/></div></section>
    </main><footer><span>{t.brand}</span><small>{t.footer}</small></footer>
  </div>
}
export default App
