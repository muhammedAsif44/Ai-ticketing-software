import { Languages } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { LANGUAGES, otherLanguage, setLanguage } from '@/lib/i18n'

/** Switches to the other language. The label is in that language, so its readers can find it. */
export function LanguageSwitch({ className }: { className?: string }) {
  return (
    <Button variant="ghost" size="sm" className={className} lang={otherLanguage} onClick={() => setLanguage(otherLanguage)}>
      <Languages aria-hidden />
      {LANGUAGES[otherLanguage]}
    </Button>
  )
}
