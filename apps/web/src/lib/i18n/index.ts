import i18next from 'i18next'
import ar from './ar.json'
import en from './en.json'

/**
 * Screen text in English and Arabic. The English sentence is the key, so
 * `ar.json` holds the Arabic and `en.json` only the plural forms. A key that is
 * missing from both is a type error.
 */
export const LANGUAGES = { en: 'English', ar: 'العربية' } as const
export type Language = keyof typeof LANGUAGES

type PluralSuffix = 'zero' | 'one' | 'two' | 'few' | 'many' | 'other'
type BaseKey<K> = K extends `${infer Base}_${PluralSuffix}` ? Base : K
export type TextKey = BaseKey<keyof typeof ar | keyof typeof en>

const STORAGE_KEY = 'ticketing.language'

function readLanguage(): Language {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'ar' ? 'ar' : 'en'
  } catch {
    return 'en' // storage blocked (private mode)
  }
}

export const language = readLanguage()
export const otherLanguage: Language = language === 'ar' ? 'en' : 'ar'
export const direction = language === 'ar' ? 'rtl' : 'ltr'
/** For dates and numbers. Arabic keeps Western digits; English follows the browser. */
export const locale = language === 'ar' ? 'ar-AE-u-nu-latn' : undefined

document.documentElement.lang = language
document.documentElement.dir = direction

void i18next.init({
  lng: language,
  fallbackLng: false,
  resources: { en: { translation: en }, ar: { translation: ar } },
  keySeparator: false,
  nsSeparator: false,
  interpolation: { escapeValue: false }, // React already escapes
  initAsync: false, // ready before any module reads a text
})

type Values = Record<string, string | number>

export function t(key: TextKey, values?: Values): string {
  return i18next.t(key, values ?? {})
}

/**
 * For fixed wording that comes from the API, such as built-in role names and
 * permission labels (apps/api/app/services/permissions.py and roles.py).
 * Anything unknown, such as a custom role, stays as it is.
 */
export function translateName(name: string): string {
  return i18next.t(name)
}

const listFormat = new Intl.ListFormat(locale ?? 'en', { style: 'long', type: 'conjunction' })

/** "Sara, Omar and Lina", joined the way the language does it. */
export function formatList(items: string[]): string {
  return listFormat.format(items)
}

/** Reloads the page so text that is read once (menus, form rules) changes too. */
export function setLanguage(next: Language) {
  try {
    localStorage.setItem(STORAGE_KEY, next)
  } catch {
    return // cannot be remembered, so a reload would not change it
  }
  window.location.reload()
}
