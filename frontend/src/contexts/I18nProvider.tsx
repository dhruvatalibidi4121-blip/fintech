import { useCallback, useMemo, useState, type ReactNode } from "react"
import { DICTS, I18nContext, type Lang } from "@/lib/i18n"

const LANG_KEY = "gramsetu_lang"

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    const stored = localStorage.getItem(LANG_KEY)
    const l = stored === "kn" || stored === "hi" || stored === "en" ? stored : "en"
    document.documentElement.lang = l
    return l
  })

  const setLang = useCallback((l: Lang) => {
    setLangState(l)
    localStorage.setItem(LANG_KEY, l)
    document.documentElement.lang = l === "kn" ? "kn" : l === "hi" ? "hi" : "en"
  }, [])

  const t = useCallback(
    (key: string) => DICTS[lang][key] ?? DICTS.en[key] ?? key,
    [lang],
  )

  const value = useMemo(() => ({ lang, setLang, t }), [lang, setLang, t])
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}
