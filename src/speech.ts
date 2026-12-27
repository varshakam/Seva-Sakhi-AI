export type SpeechLanguage = 'kn' | 'hi' | 'en'
export type SpeechStatus = 'idle' | 'loading' | 'speaking' | 'paused' | 'error'
export type SpeechError = 'unsupported' | 'voice-missing' | 'failed' | 'model-load-failed'

export type SpeechSnapshot = {
  status: SpeechStatus
  error: SpeechError | null
  language: SpeechLanguage | null
  loadingPhase: 'model' | 'synthesis' | null
  progress: number | null
}

type MithiWorkerMessage = {
  type: string
  id?: number
  loaded?: number
  total?: number
  audio?: Float32Array
  stats?: { audio?: number; chunks?: number }
}

const languageTags: Record<SpeechLanguage, string> = {
  kn: 'kn-IN',
  hi: 'hi-IN',
  en: 'en-IN',
}

const MITHI_BASE = 'https://huggingface.co/Oomni/mithi-tiny/resolve/main/'

function chooseVoice(voices: SpeechSynthesisVoice[], language: SpeechLanguage) {
  const requested = languageTags[language].toLowerCase()
  const prefix = `${language}-`
  const normalized = (voice: SpeechSynthesisVoice) => voice.lang.toLowerCase().replace('_', '-')
  return voices.find(voice => normalized(voice) === requested)
    || voices.find(voice => normalized(voice) === language)
    || voices.find(voice => normalized(voice).startsWith(prefix))
    || null
}

function splitText(text: string, limit = 220) {
  const sentences = text.match(/[^.!?।。！？\n]+[.!?।。！？\n]*/gu) || [text]
  const chunks: string[] = []
  for (const sentence of sentences) {
    let remaining = sentence.trim()
    while (Array.from(remaining).length > limit) {
      const chars = Array.from(remaining)
      let splitAt = chars.slice(0, limit + 1).lastIndexOf(' ')
      if (splitAt < 1) splitAt = limit
      chunks.push(chars.slice(0, splitAt).join('').trim())
      remaining = chars.slice(splitAt).join('').trim()
    }
    if (remaining) chunks.push(remaining)
  }
  return chunks
}

class BrowserSpeechService {
  private snapshot: SpeechSnapshot = {
    status: 'idle',
    error: null,
    language: null,
    loadingPhase: null,
    progress: null,
  }
  private listeners = new Set<(snapshot: SpeechSnapshot) => void>()
  private token = 0
  private synthesis: SpeechSynthesis | null = null
  private chunks: string[] = []
  private chunkIndex = 0
  private language: SpeechLanguage | null = null
  private voice: SpeechSynthesisVoice | null = null
  private audioContext: AudioContext | null = null
  private audioNode: AudioWorkletNode | null = null
  private audioNodeReady: Promise<void> | null = null
  private worker: Worker | null = null
  private workerReady = false
  private pendingKannada: { text: string; token: number } | null = null
  private activeKannadaId: number | null = null
  private nextKannadaId = 0
  private kannadaDone = false
  private playedSamples = 0

  subscribe(listener: (snapshot: SpeechSnapshot) => void) {
    this.listeners.add(listener)
    listener(this.snapshot)
    return () => {
      this.listeners.delete(listener)
    }
  }

  private update(
    status: SpeechStatus,
    error: SpeechError | null = null,
    loadingPhase: SpeechSnapshot['loadingPhase'] = null,
    progress: number | null = null,
  ) {
    this.snapshot = { status, error, language: this.language, loadingPhase, progress }
    this.listeners.forEach(listener => listener(this.snapshot))
  }

  private getSynthesis() {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return null
    return window.speechSynthesis
  }

  private cancelActive() {
    this.synthesis?.cancel()
    this.synthesis = null
    this.pendingKannada = null
    if (this.activeKannadaId !== null) this.worker?.postMessage({ type: 'stop' })
    this.activeKannadaId = null
    this.kannadaDone = false
    this.playedSamples = 0
    this.audioNode?.port.postMessage({ type: 'clear' })
  }

  private async prepareKannadaOutput() {
    if (typeof window === 'undefined' || typeof window.AudioContext === 'undefined') {
      throw new Error('AudioContext is unavailable')
    }

    const context = this.audioContext ?? new AudioContext({ sampleRate: 24000 })
    this.audioContext = context
    if (!context.audioWorklet || typeof AudioWorkletNode === 'undefined') {
      throw new Error('AudioWorklet is unavailable')
    }

    if (!this.audioNodeReady) {
      const workletPath = `${import.meta.env.BASE_URL}mithi/player-worklet.js`
      const workletUrl = new URL(workletPath, window.location.origin)
      this.audioNodeReady = context.audioWorklet.addModule(workletUrl.href).then(() => {
        const node = new AudioWorkletNode(context, 'mithi-player', { outputChannelCount: [1] })
        node.port.onmessage = event => this.handlePlaybackState(event.data)
        node.connect(context.destination)
        this.audioNode = node
      }).catch(error => {
        this.audioNodeReady = null
        throw error
      })
    }

    await Promise.all([context.resume(), this.audioNodeReady])
  }

  private ensureWorker() {
    if (this.worker) return
    const workerPath = `${import.meta.env.BASE_URL}mithi/worker.mjs`
    const workerUrl = new URL(workerPath, window.location.origin)
    const worker = new Worker(workerUrl, { type: 'module' })
    this.worker = worker
    worker.onmessage = event => this.handleWorkerMessage(worker, event.data as MithiWorkerMessage)
    worker.onerror = () => {
      if (this.worker !== worker) return
      const token = this.pendingKannada?.token ?? (this.activeKannadaId === null ? null : this.token)
      this.resetWorker(worker)
      this.audioNode?.port.postMessage({ type: 'clear' })
      if (token === this.token) this.update('error', 'model-load-failed')
    }
    worker.postMessage({ type: 'init', base: MITHI_BASE, threads: 2, frontend: true })
  }

  private resetWorker(worker: Worker) {
    worker.onmessage = null
    worker.onerror = null
    worker.terminate()
    if (this.worker === worker) {
      this.worker = null
      this.workerReady = false
    }
    this.pendingKannada = null
    this.activeKannadaId = null
    this.kannadaDone = false
  }

  private handleWorkerMessage(worker: Worker, message: MithiWorkerMessage) {
    if (this.worker !== worker) return
    if (message.type === 'progress') {
      const pending = this.pendingKannada
      if (pending?.token === this.token && message.total && message.total > 0) {
        const progress = Math.max(0, Math.min(100, Math.round((message.loaded ?? 0) / message.total * 100)))
        this.update('loading', null, 'model', progress)
      }
      return
    }

    if (message.type === 'ready') {
      this.workerReady = true
      const pending = this.pendingKannada
      if (pending?.token === this.token) this.startKannada(pending)
      return
    }

    if (message.type === 'chunk') {
      if (message.id !== this.activeKannadaId || !message.audio || !this.audioNode) return
      const transfer = message.audio.buffer instanceof ArrayBuffer ? [message.audio.buffer] : []
      this.audioNode.port.postMessage({ type: 'push', audio: message.audio }, transfer)
      return
    }

    if (message.type === 'done') {
      if (message.id !== this.activeKannadaId) return
      if (!message.stats?.chunks || !message.stats.audio) {
        this.failKannada(this.token, 'failed')
        return
      }
      this.kannadaDone = true
      this.audioNode?.port.postMessage({ type: 'end' })
      return
    }

    if (message.type === 'error') {
      if (message.id !== undefined && message.id !== this.activeKannadaId) return
      const token = this.activeKannadaId === null
        ? this.pendingKannada?.token ?? null
        : this.token
      this.failKannada(token, this.workerReady ? 'failed' : 'model-load-failed', !this.workerReady)
    }
  }

  private handlePlaybackState(value: unknown) {
    if (!value || typeof value !== 'object') return
    const state = value as { played?: number; idle?: boolean }
    if (typeof state.played === 'number' && state.played > this.playedSamples) {
      this.playedSamples = state.played
      if (this.snapshot.status === 'loading' && this.language === 'kn') this.update('speaking')
    }
    if (this.kannadaDone && state.idle && this.activeKannadaId !== null) {
      this.activeKannadaId = null
      this.kannadaDone = false
      this.update('idle')
    }
  }

  private failKannada(token: number | null, error: SpeechError, resetWorker = false) {
    if (resetWorker && this.worker) this.resetWorker(this.worker)
    this.pendingKannada = null
    this.activeKannadaId = null
    this.kannadaDone = false
    this.audioNode?.port.postMessage({ type: 'clear' })
    if (token === this.token) this.update('error', error)
  }

  private startKannada(pending: { text: string; token: number }) {
    if (pending.token !== this.token || !this.worker || !this.workerReady) return
    this.pendingKannada = null
    const id = ++this.nextKannadaId
    this.activeKannadaId = id
    this.kannadaDone = false
    this.playedSamples = 0
    this.audioNode?.port.postMessage({ type: 'reset' })
    this.update('loading', null, 'synthesis')
    try {
      this.worker.postMessage({
        type: 'synth',
        id,
        text: pending.text,
        lang: 'kn',
        voice: 'charvi',
        opts: { speed: 0.82 },
      })
    } catch {
      this.failKannada(pending.token, 'failed')
    }
  }

  private async speakKannada(text: string, token: number) {
    try {
      await this.prepareKannadaOutput()
    } catch {
      if (token === this.token) this.update('error', 'unsupported')
      return false
    }
    if (token !== this.token) return false

    const pending = { text, token }
    this.pendingKannada = pending
    this.update('loading', null, this.workerReady ? 'synthesis' : 'model', this.workerReady ? null : 0)
    try {
      if (this.workerReady) this.startKannada(pending)
      else this.ensureWorker()
      return true
    } catch {
      this.failKannada(token, 'model-load-failed', true)
      return false
    }
  }

  private async loadVoice(language: SpeechLanguage, synthesis: SpeechSynthesis) {
    const immediate = chooseVoice(synthesis.getVoices(), language)
    if (immediate) return immediate

    return new Promise<SpeechSynthesisVoice | null>(resolve => {
      let finished = false
      const finish = (voice: SpeechSynthesisVoice | null) => {
        if (finished) return
        finished = true
        clearTimeout(timeout)
        synthesis.removeEventListener('voiceschanged', onVoicesChanged)
        resolve(voice)
      }
      const onVoicesChanged = () => {
        const voice = chooseVoice(synthesis.getVoices(), language)
        if (voice) finish(voice)
      }
      const timeout = window.setTimeout(() => {
        finish(chooseVoice(synthesis.getVoices(), language))
      }, 5000)
      synthesis.addEventListener('voiceschanged', onVoicesChanged)
      onVoicesChanged()
    })
  }

  async speak(text: string, language: SpeechLanguage) {
    const cleanText = text.trim()
    const token = ++this.token
    this.cancelActive()
    this.language = language
    this.voice = null
    this.chunks = []
    this.chunkIndex = 0
    if (!cleanText) {
      this.update('idle')
      return false
    }

    this.update('loading', null, language === 'kn' ? (this.workerReady ? 'synthesis' : 'model') : null)
    if (language === 'kn') return this.speakKannada(cleanText, token)

    const synthesis = this.getSynthesis()
    if (!synthesis) {
      this.update('error', 'unsupported')
      return false
    }
    this.synthesis = synthesis
    try {
      const voice = await this.loadVoice(language, synthesis)
      if (token !== this.token) return false
      if (!voice) {
        this.update('error', 'voice-missing')
        return false
      }

      this.voice = voice
      this.chunks = splitText(cleanText)
      this.update('speaking')
      this.speakNext(token)
      return true
    } catch {
      if (token === this.token) this.update('error', 'failed')
      return false
    }
  }

  private speakNext(token: number) {
    if (token !== this.token || !this.synthesis || !this.voice) return
    const text = this.chunks[this.chunkIndex]
    if (!text) {
      this.update('idle')
      return
    }

    const utterance = new SpeechSynthesisUtterance(text)
    utterance.voice = this.voice
    utterance.lang = this.language ? languageTags[this.language] : this.voice.lang
    utterance.rate = 0.82
    utterance.onstart = () => {
      if (token === this.token) this.update('speaking')
    }
    utterance.onend = () => {
      if (token !== this.token) return
      this.chunkIndex += 1
      this.speakNext(token)
    }
    utterance.onerror = event => {
      if (token !== this.token || event.error === 'canceled' || event.error === 'interrupted') return
      this.update('error', 'failed')
    }
    try {
      this.synthesis.speak(utterance)
    } catch {
      if (token === this.token) this.update('error', 'failed')
    }
  }

  pause() {
    if (this.snapshot.status !== 'speaking') return
    if (this.language === 'kn') {
      const token = this.token
      void this.audioContext?.suspend().then(() => {
        if (token === this.token) this.update('paused')
      }).catch(() => {
        if (token === this.token) this.update('error', 'failed')
      })
      return
    }
    this.synthesis?.pause()
    this.update('paused')
  }

  resume() {
    if (this.snapshot.status !== 'paused') return
    if (this.language === 'kn') {
      const token = this.token
      void this.audioContext?.resume().then(() => {
        if (token === this.token) this.update('speaking')
      }).catch(() => {
        if (token === this.token) this.update('error', 'failed')
      })
      return
    }
    this.synthesis?.resume()
    this.update('speaking')
  }

  stop() {
    this.token += 1
    this.cancelActive()
    this.chunks = []
    this.chunkIndex = 0
    this.update('idle')
  }
}

export const speechService = new BrowserSpeechService()
