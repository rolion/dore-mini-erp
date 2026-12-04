import {
  exceedsMoneyMax,
  isValidPrice,
  isValidQuantity,
  isValidSubtotal,
  lineSubtotal,
  purchaseTotal,
  subtotalExceedsMax,
  unitPriceFromSubtotal,
} from './purchase-amounts';

describe('purchase-amounts (INV-06, EDGE-01, EDGE-02)', () => {
  it('multiplies quantity by price with two decimals', () => {
    expect(lineSubtotal('2.5', '10.00')).toBe('25.00');
    expect(lineSubtotal('3', '7')).toBe('21.00');
    expect(lineSubtotal('0.5', '3.00')).toBe('1.50');
  });

  it('rounds half up like the server', () => {
    expect(lineSubtotal('0.333', '10.00')).toBe('3.33');
    expect(lineSubtotal('1.005', '1.00')).toBe('1.01');
    expect(lineSubtotal('0.001', '0.01')).toBe('0.00');
  });

  it('accepts a zero price but not a zero quantity', () => {
    expect(lineSubtotal('3', '0')).toBe('0.00');
    expect(lineSubtotal('0', '5')).toBeNull();
  });

  it('returns null while the line is incomplete or invalid', () => {
    for (const [quantity, price] of [['', '1'], ['1', ''], ['abc', '1'], ['1', '-1'], ['1e3', '1'], ['1.0005', '1'], ['1', '1.00001']]) {
      expect(lineSubtotal(quantity, price)).withContext(`${quantity} × ${price}`).toBeNull();
    }
  });

  it('does not lose precision with large amounts', () => {
    expect(lineSubtotal('1', '9999999999.99')).toBe('9999999999.99');
    expect(lineSubtotal('12345678.901', '0.07')).toBe('864197.52');
  });

  it('allows a subtotal of exactly the maximum and rejects anything above it (REV-05)', () => {
    expect(subtotalExceedsMax('1', '9999999999.99')).toBeFalse();
    expect(subtotalExceedsMax('2', '9999999999.99')).toBeTrue();
    expect(subtotalExceedsMax('99999999.999', '9999999999.99')).toBeTrue();
    // REV-06: el precio derivado de un subtotal en el máximo, redondeado a 4 decimales, puede recalcular por encima.
    expect(unitPriceFromSubtotal('100.384', '9999999999.99')).toBe('99617468.9193');
    expect(subtotalExceedsMax('100.384', '99617468.9193')).toBeTrue();
    expect(lineSubtotal('2', '9999999999.99')).toBeNull();
    expect(subtotalExceedsMax('', '1')).toBeFalse();
    expect(purchaseTotal([{ quantity: '2', unitPrice: '9999999999.99' }, { quantity: '1', unitPrice: '5' }])).toBe('5.00');
    expect(isValidSubtotal('9999999999.99')).toBeTrue();
    expect(isValidSubtotal('10000000000.00')).toBeFalse();
    expect(exceedsMoneyMax('10000000000')).toBeTrue();
    expect(exceedsMoneyMax('9999999999.99')).toBeFalse();
    expect(exceedsMoneyMax('x')).toBeFalse();
  });

  it('keeps a typed subtotal when the unit price has four decimals (AC-01)', () => {
    expect(lineSubtotal('3', '33.3333')).toBe('100.00');
    expect(lineSubtotal('7', '1.4286')).toBe('10.00');
  });

  it('derives the unit price from quantity and subtotal (AC-01)', () => {
    expect(unitPriceFromSubtotal('5', '80')).toBe('16.0000');
    expect(unitPriceFromSubtotal('3', '100')).toBe('33.3333');
    expect(unitPriceFromSubtotal('7', '10')).toBe('1.4286');
    expect(unitPriceFromSubtotal('0.5', '3.00')).toBe('6.0000');
    expect(unitPriceFromSubtotal('3', '0')).toBe('0.0000');
    expect(unitPriceFromSubtotal('2', '0.01')).toBe('0.0050');
  });

  it('does not derive a unit price from incomplete or invalid data (AC-05)', () => {
    for (const [quantity, subtotal] of [['', '80'], ['0', '80'], ['abc', '80'], ['5', ''], ['5', 'x'], ['5', '80.001'], ['5', '-1']]) {
      expect(unitPriceFromSubtotal(quantity, subtotal)).withContext(`${quantity} / ${subtotal}`).toBeNull();
    }
    expect(unitPriceFromSubtotal('0.001', '9999999999.99')).toBeNull();
  });

  it('validates subtotals with two decimals and prices with four', () => {
    expect(isValidSubtotal('80')).toBeTrue();
    expect(isValidSubtotal('80.50')).toBeTrue();
    expect(isValidSubtotal('80.505')).toBeFalse();
    expect(isValidPrice('33.3333')).toBeTrue();
    expect(isValidPrice('33.33333')).toBeFalse();
  });

  it('totals only the valid lines', () => {
    expect(purchaseTotal([])).toBe('0.00');
    expect(
      purchaseTotal([
        { quantity: '2', unitPrice: '10.50' },
        { quantity: '0.5', unitPrice: '3.00' },
        { quantity: '', unitPrice: '9' },
      ]),
    ).toBe('22.50');
  });

  it('validates quantities (INV-04)', () => {
    expect(isValidQuantity('1')).toBeTrue();
    expect(isValidQuantity('0.001')).toBeTrue();
    expect(isValidQuantity('0')).toBeFalse();
    expect(isValidQuantity('-1')).toBeFalse();
    expect(isValidQuantity('1.0001')).toBeFalse();
    expect(isValidQuantity('1.5', false)).toBeFalse();
    expect(isValidQuantity('2.000', false)).toBeTrue();
    expect(isValidQuantity('')).toBeFalse();
  });

  it('validates prices (INV-04)', () => {
    expect(isValidPrice('0')).toBeTrue();
    expect(isValidPrice('10.25')).toBeTrue();
    expect(isValidPrice('-0.01')).toBeFalse();
    expect(isValidPrice('1.001')).toBeTrue();
    expect(isValidPrice('1.00001')).toBeFalse();
    expect(isValidPrice('')).toBeFalse();
  });
});
