/**
 * Prepara el texto bíblico para leerlo en voz alta. Los motores de voz
 * deletrean las palabras en mayúsculas («HE» → «hache e») y leen la «á»
 * suelta de la Reina-Valera antigua como «a acentuada».
 */
export function speakable(text: string, lang = 'es'): string {
  let s = text
    // Signos que algunos motores leen en voz alta («párrafo», «asterisco»…)
    .replace(/[¶§†‡*#_<>{}|~^[\]]/g, ' ')
    // Palabras en mayúsculas (JEHOVÁ, SEÑOR, HE aquí) → como nombre propio
    .replace(/(?<!\p{L})(\p{Lu})(\p{Lu}+)(?!\p{L})/gu, (_, first: string, rest: string) => first + rest.toLowerCase())
  if (lang === 'es') {
    // «á», «é», «ó», «ú» sueltas (preposición y conjunciones de la ortografía antigua)
    s = s.replace(/(?<!\p{L})([áéíóúÁÉÍÓÚ])(?!\p{L})/gu, (v: string) => v.normalize('NFD')[0])
  }
  return s.replace(/\s+/g, ' ').replace(/\s+([,.;:!?»])/g, '$1').trim()
}
