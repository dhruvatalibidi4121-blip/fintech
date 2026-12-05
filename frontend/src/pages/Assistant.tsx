import { useEffect, useRef, useState } from "react"
import { Bot, Loader2, Mic, MicOff, Send, Sparkles, Square, Volume2, VolumeX, Wand2 } from "lucide-react"
import toast from "react-hot-toast"
import { api, apiError } from "@/lib/api"
import { useI18n } from "@/lib/i18n"
import { useAuth } from "@/contexts/AuthContext"
import { cn } from "@/lib/utils"
import { PageHeader } from "@/components/shared"

interface Message {
  role: "user" | "assistant"
  content: string
  engine?: string
}

const SPEECH_LANG: Record<string, string> = { en: "en-IN", kn: "kn-IN", hi: "hi-IN" }

const STARTERS: Record<string, string[]> = {
  en: [
    "What business suits my capital and location?",
    "Explain the micro finance scheme in simple words",
    "Is a dairy business viable in my village?",
    "How much loan can I get and what will the EMI be?",
  ],
  kn: [
    "ನನ್ನ ಬಂಡವಾಳ ಮತ್ತು ಸ್ಥಳಕ್ಕೆ ಯಾವ ವ್ಯಾಪಾರ ಸರಿಯಾಗಿದೆ?",
    "ಮೈಕ್ರೋ ಫೈನಾನ್ಸ್ ಯೋಜನೆಯನ್ನು ಸರಳವಾಗಿ ವಿವರಿಸಿ",
    "ನನ್ನ ಊರಿನಲ್ಲಿ ಹಾಲು ಉತ್ಪಾದನೆ ಲಾಭದಾಯಕವೇ?",
    "ನನಗೆ ಎಷ್ಟು ಸಾಲ ಸಿಗುತ್ತದೆ ಮತ್ತು ಮಾಸಿಕ ಕಂತು ಎಷ್ಟು?",
  ],
  hi: [
    "मेरी पूंजी और स्थान के लिए कौन सा व्यवसाय उपयुक्त है?",
    "माइक्रो फाइनेंस योजना को आसान शब्दों में समझाएं",
    "क्या मेरे गांव में डेयरी व्यवसाय लाभदायक है?",
    "मुझे कितना ऋण मिल सकता है और मासिक किस्त कितनी होगी?",
  ],
}

type SpeechRecognitionLike = {
  lang: string
  continuous: boolean
  interimResults: boolean
  start: () => void
  stop: () => void
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
}

export default function Assistant() {
  const { lang } = useI18n()
  const { user } = useAuth()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState("")
  const [sessionKey, setSessionKey] = useState<string | undefined>()
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [engine, setEngine] = useState<string>("")
  const [sending, setSending] = useState(false)
  const [listening, setListening] = useState(false)
  const [speakReplies, setSpeakReplies] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null)

  useEffect(() => {
    setSuggestions(STARTERS[lang] ?? STARTERS.en)
  }, [lang])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
  }, [messages, sending])

  useEffect(() => {
    return () => {
      window.speechSynthesis?.cancel()
      recognitionRef.current?.stop()
    }
  }, [])

  function speak(text: string) {
    if (!("speechSynthesis" in window)) return
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text.replace(/[₹*#_]/g, " "))
    u.lang = SPEECH_LANG[lang] ?? "en-IN"
    u.onstart = () => setSpeaking(true)
    u.onend = () => setSpeaking(false)
    u.onerror = () => setSpeaking(false)
    window.speechSynthesis.speak(u)
  }

  async function send(text: string) {
    const message = text.trim()
    if (!message || sending) return
    setInput("")
    setMessages((m) => [...m, { role: "user", content: message }])
    setSending(true)
    try {
      const { data } = await api.post("/ai/chat", { message, language: lang, session_key: sessionKey })
      setSessionKey(data.session_key)
      setEngine(data.engine)
      setMessages((m) => [...m, { role: "assistant", content: data.reply }])
      setSuggestions(data.suggestions?.length ? data.suggestions : STARTERS[lang] ?? STARTERS.en)
      if (speakReplies) speak(data.reply)
    } catch (err) {
      toast.error(apiError(err))
      setMessages((m) => [...m, { role: "assistant", content: "Sorry, I couldn't respond right now. Please try again." }])
    } finally {
      setSending(false)
    }
  }

  function toggleMic() {
    if (listening) {
      recognitionRef.current?.stop()
      setListening(false)
      return
    }
    const Ctor = (window as unknown as { SpeechRecognition?: new () => SpeechRecognitionLike; webkitSpeechRecognition?: new () => SpeechRecognitionLike }).SpeechRecognition
      ?? (window as unknown as { webkitSpeechRecognition?: new () => SpeechRecognitionLike }).webkitSpeechRecognition
    if (!Ctor) {
      toast.error("Voice input is not supported in this browser. Please type your question.")
      return
    }
    const rec = new Ctor()
    rec.lang = SPEECH_LANG[lang] ?? "en-IN"
    rec.continuous = false
    rec.interimResults = false
    rec.onresult = (e) => {
      const transcript = e.results[0]?.[0]?.transcript ?? ""
      if (transcript) send(transcript)
    }
    rec.onerror = () => toast.error("Voice input stopped. Try again or type your question.")
    rec.onend = () => setListening(false)
    recognitionRef.current = rec
    rec.start()
    setListening(true)
  }

  function newChat() {
    setMessages([])
    setSessionKey(undefined)
    setEngine("")
    setSuggestions(STARTERS[lang] ?? STARTERS.en)
    window.speechSynthesis?.cancel()
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={Bot}
        eyebrow="Multilingual AI advisor"
        title="AI Business Advisor"
        description="Ask about business ideas, schemes, loans, plans, reports or how to use GRAM-SETU. Advisory guidance only — not an official loan approval."
        actions={
          <button onClick={newChat} className="btn-secondary"><Wand2 className="size-4" /> New chat</button>
        }
      />

      <div className="grid gap-5 lg:grid-cols-[1fr_300px]">
        <div className="card-surface flex h-[calc(100vh-18rem)] min-h-[520px] flex-col p-0">
          <div className="flex items-center justify-between border-b border-[#dce6df] px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="grid size-8 place-items-center rounded-xl bg-forest-500 text-white"><Bot className="size-4" /></span>
              <div>
                <p className="text-[15px] font-semibold text-heading">Gram-Setu Advisor</p>
                <p className="flex items-center gap-1 text-[13px] text-muted"><span className="size-1.5 rounded-full bg-emerald-brand" /> {engine === "anthropic" ? "Claude AI" : engine === "openai" || engine === "llm" ? "AI model" : engine === "rule-based" || engine === "rules" ? "Rule-based guidance" : "Ready to help"}</p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button onClick={() => setSpeakReplies((s) => !s)} title={speakReplies ? "Mute replies" : "Speak replies"} className={cn("grid size-8 place-items-center rounded-lg transition", speakReplies ? "bg-forest-50 text-forest-600" : "text-muted hover:bg-canvas")}>
                {speakReplies ? <Volume2 className="size-4" /> : <VolumeX className="size-4" />}
              </button>
              {speaking && (
                <button onClick={() => { window.speechSynthesis.cancel(); setSpeaking(false) }} title="Stop speaking" className="grid size-8 place-items-center rounded-lg bg-red-50 text-[#C0392B]"><Square className="size-3.5" /></button>
              )}
            </div>
          </div>

          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
            {messages.length === 0 && (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <span className="grid size-14 place-items-center rounded-3xl bg-forest-50 text-forest-600"><Sparkles className="size-6" /></span>
                <h3 className="mt-3 font-display text-xl font-semibold text-heading">Namaste{user?.full_name ? `, ${user.full_name.split(" ")[0]}` : ""}!</h3>
                <p className="mt-1 max-w-sm text-[13px] text-muted">I can help you explore businesses, understand schemes, plan loans and repayment, explain plans and reports, or guide you around the website in your language.</p>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={cn("flex gap-2", m.role === "user" ? "justify-end" : "justify-start")}>
                {m.role === "assistant" && <span className="mt-1 grid size-7 shrink-0 place-items-center rounded-lg bg-forest-500 text-white"><Bot className="size-3.5" /></span>}
                <div className={cn("max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed", m.role === "user" ? "rounded-br-sm bg-forest-500 text-white" : "rounded-bl-sm border border-[#dce6df] bg-white text-body")}>
                  <p className="whitespace-pre-wrap">{m.content}</p>
                  {m.role === "assistant" && (
                    <button onClick={() => speak(m.content)} className="mt-2 inline-flex items-center gap-1 text-[13px] font-semibold text-forest-600 hover:underline"><Volume2 className="size-3" /> Listen</button>
                  )}
                </div>
                {m.role === "user" && <span className="mt-1 grid size-7 shrink-0 place-items-center rounded-lg bg-gold-soft/20 text-xs font-bold text-[#8A5A12]">{user?.full_name?.[0] ?? "U"}</span>}
              </div>
            ))}
            {sending && (
              <div className="flex items-center gap-2">
                <span className="grid size-7 place-items-center rounded-lg bg-forest-500 text-white"><Bot className="size-3.5" /></span>
                <div className="flex items-center gap-1 rounded-2xl border border-[#dce6df] bg-white px-3 py-2.5">
                  {[0, 1, 2].map((i) => <span key={i} className="size-1.5 animate-bounce rounded-full bg-forest-400" style={{ animationDelay: `${i * 120}ms` }} />)}
                </div>
              </div>
            )}
          </div>

          <div className="border-t border-[#dce6df] p-3">
            <div className="mb-2 flex flex-wrap gap-1.5">
              {suggestions.slice(0, 3).map((s) => (
                <button key={s} onClick={() => send(s)} className="rounded-full border border-[#cfe0d6] bg-white px-3 py-1.5 text-[13px] font-medium text-body transition hover:border-forest-300 hover:bg-forest-50 hover:text-forest-700">{s}</button>
              ))}
            </div>
            <form onSubmit={(e) => { e.preventDefault(); send(input) }} className="flex items-end gap-2">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input) } }}
                rows={1}
                placeholder="Ask about a business, scheme or loan…"
                className="field-input max-h-28 min-h-10 flex-1 resize-none py-2.5"
              />
              <button type="button" onClick={toggleMic} title="Voice input" className={cn("grid size-10 shrink-0 place-items-center rounded-xl border transition", listening ? "animate-pulse border-red-200 bg-red-50 text-[#C0392B]" : "border-[#cfe0d6] bg-white text-[#4f645b] hover:border-forest-300 hover:text-forest-600")}>
                {listening ? <MicOff className="size-4" /> : <Mic className="size-4" />}
              </button>
              <button type="submit" disabled={sending || !input.trim()} className="grid size-10 shrink-0 place-items-center rounded-xl bg-forest-500 text-white transition hover:bg-forest-600 disabled:cursor-not-allowed disabled:border disabled:border-[#dce6df] disabled:bg-[#e5f3ec] disabled:text-[#4f645b] disabled:opacity-100">
                {sending ? <Loader2 className="size-4 animate-spin" /> : <Send className="size-4" />}
              </button>
            </form>
          </div>
        </div>

        <div className="space-y-4">
          <div className="card-surface">
            <h3 className="font-display text-lg font-semibold text-heading">What I can help with</h3>
            <ul className="mt-2 space-y-2 text-[13px] text-body">
              {["Business idea fit for your capital", "Scheme caps, interest and tenure", "Loan eligibility and instalments", "Repayment affordability", "Market demand and competition", "Plans, reports and website help"].map((x) => (
                <li key={x} className="flex items-start gap-1.5"><span className="mt-1 size-1.5 shrink-0 rounded-full bg-emerald-brand" /> {x}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-[#e8c98f] bg-[#fdf3e2] p-3 text-[13px] text-[#7a4e10]">
            <p className="font-semibold">Important</p>
            <p className="mt-1">Responses are advisory and may use demonstration data. Verify numbers and speak to your institution before applying. AI output is not an official approval.</p>
          </div>
          <div className="card-surface text-[13px] text-body">
            <p className="font-semibold text-heading">Voice & language</p>
            <p className="mt-1">Voice input uses your browser’s speech recognition. Replies can be read aloud in English, Kannada or Hindi. Switch language from the top bar.</p>
          </div>
        </div>
      </div>
    </div>
  )
}
