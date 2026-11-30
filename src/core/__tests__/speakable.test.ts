import { describe, expect, it } from 'vitest'
import { speakable } from '../voice/speakable'

describe('speakable', () => {
  it('no deletrea palabras en mayúsculas', () => {
    expect(speakable('JEHOVÁ es mi pastor')).toBe('Jehová es mi pastor')
    expect(speakable('HE aquí el SEÑOR')).toBe('He aquí el Señor')
    expect(speakable('Y dijo Dios')).toBe('Y dijo Dios')
  })
  it('lee la «á» y la «ó» antiguas como «a» y «o»', () => {
    expect(speakable('ha dado á su Hijo unigénito')).toBe('ha dado a su Hijo unigénito')
    expect(speakable('plata ó oro, Á ti clamo')).toBe('plata o oro, A ti clamo')
    expect(speakable('Jehová está')).toBe('Jehová está')
  })
  it('respeta el portugués («é» es un verbo)', () => {
    expect(speakable('Deus é amor', 'pt')).toBe('Deus é amor')
  })
  it('quita signos que se leerían en voz alta', () => {
    expect(speakable('¶ Y dijo [a ellos]: *Paz*')).toBe('Y dijo a ellos: Paz')
  })
})
