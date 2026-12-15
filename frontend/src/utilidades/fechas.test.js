import { describe, expect, it } from 'vitest'
import { diasEntre, hoyPanama, mesAnterior, primerDiaDelMes, rangosRapidos, sumarDias } from './fechas.js'

describe('fechas de Panamá', () => {
  it('hoy se calcula en America/Panama y no con la zona del equipo', () => {
    // 02:00 UTC del 15 todavía es 21:00 del 14 en Panamá (UTC-5).
    expect(hoyPanama(new Date('2026-12-15T02:00:00Z'))).toBe('2026-12-14')
    expect(hoyPanama(new Date('2026-12-15T05:00:00Z'))).toBe('2026-12-15')
    expect(hoyPanama(new Date('2027-01-01T04:59:59Z'))).toBe('2026-12-31')
  })

  it('suma días y cruza meses y años', () => {
    expect(sumarDias('2026-12-31', 1)).toBe('2027-01-01')
    expect(sumarDias('2026-03-01', -1)).toBe('2026-02-28')
    expect(sumarDias('2028-03-01', -1)).toBe('2028-02-29')
    expect(sumarDias('no es fecha', 1)).toBeNull()
  })

  it('arma los accesos rápidos', () => {
    const r = Object.fromEntries(rangosRapidos('2026-12-14').map((x) => [x.clave, [x.desde, x.hasta]]))
    expect(r).toEqual({
      hoy: ['2026-12-14', '2026-12-14'],
      7: ['2026-12-08', '2026-12-14'],
      mes: ['2026-12-01', '2026-12-14'],
      pasado: ['2026-11-01', '2026-11-30'],
    })
  })

  it('el mes pasado de enero es diciembre del año anterior', () => {
    expect(mesAnterior('2027-01-05')).toEqual({ desde: '2026-12-01', hasta: '2026-12-31' })
    expect(mesAnterior('2028-03-10')).toEqual({ desde: '2028-02-01', hasta: '2028-02-29' })
  })

  it('primer día del mes y días entre fechas', () => {
    expect(primerDiaDelMes('2026-12-14')).toBe('2026-12-01')
    expect(diasEntre('2026-01-01', '2027-01-01')).toBe(366)
    expect(diasEntre('2026-12-14', '2026-12-14')).toBe(1)
    expect(diasEntre('x', '2026-12-14')).toBeNull()
  })
})
