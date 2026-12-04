/**
 * Importes de una compra en el navegador, solo para mostrar mientras se edita. Replican la regla del servidor
 * (subtotal = cantidad × precio redondeado a 2 decimales, mitad hacia arriba; total = suma de subtotales; precio
 * unitario con hasta 4 decimales) con aritmética entera: el dinero nunca pasa por `number`. Tras guardar manda el valor del servidor.
 */

const QUANTITY_SCALE = 3;
const PRICE_SCALE = 4;
const SUBTOTAL_SCALE = 2;
const MONEY_MAX_CENTS = 999999999999n; // 9 999 999 999.99
/** Importe máximo de una línea (el mismo `MONEY_MAX` del servidor); el valor en sí está permitido. */
export const MONEY_MAX = '9999999999.99';
const PLAIN_DECIMAL = /^\d+(\.\d+)?$/;

/** Convierte un decimal simple a entero escalado, o `null` si no es un decimal válido con esos decimales. */
function toScaled(text: string, scale: number): bigint | null {
  const value = text.trim();
  if (!PLAIN_DECIMAL.test(value)) return null;
  const [whole, fraction = ''] = value.split('.');
  if (fraction.length > scale) return null;
  return BigInt(whole + fraction.padEnd(scale, '0'));
}

function format(cents: bigint): string {
  const digits = cents.toString().padStart(3, '0');
  return `${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/** Cantidad × precio en centavos, sin tope; `null` si la cantidad o el precio no son válidos todavía. */
function rawSubtotalCents(quantity: string, unitPrice: string): bigint | null {
  const q = toScaled(quantity, QUANTITY_SCALE);
  const p = toScaled(unitPrice, PRICE_SCALE);
  if (q === null || p === null || q === 0n) return null;
  const scale = 10n ** BigInt(QUANTITY_SCALE + PRICE_SCALE - SUBTOTAL_SCALE); // q y p llevan 3 y 4 decimales; el producto, 7
  const product = q * p;
  return (product + scale / 2n) / scale;
}

/** Subtotal en centavos, o `null` si la línea no es válida o el subtotal supera el máximo (como el servidor). */
export function subtotalCents(quantity: string, unitPrice: string): bigint | null {
  const cents = rawSubtotalCents(quantity, unitPrice);
  return cents === null || cents > MONEY_MAX_CENTS ? null : cents;
}

/** `true` si cantidad y precio son válidos pero su subtotal supera el máximo (9 999 999 999.99 sí se permite). */
export function subtotalExceedsMax(quantity: string, unitPrice: string): boolean {
  const cents = rawSubtotalCents(quantity, unitPrice);
  return cents !== null && cents > MONEY_MAX_CENTS;
}

/**
 * Precio unitario (4 decimales) que reproduce un subtotal con una cantidad: subtotal ÷ cantidad, mitad hacia arriba.
 * `null` si la cantidad no es > 0, el subtotal no es válido o el resultado excede el máximo permitido.
 */
export function unitPriceFromSubtotal(quantity: string, subtotal: string): string | null {
  const q = toScaled(quantity, QUANTITY_SCALE);
  const s = toScaled(subtotal, SUBTOTAL_SCALE);
  if (q === null || s === null || q === 0n) return null;
  // precio (escala 4) = s/10² ÷ (q/10³) × 10⁴ = s × 10⁵ ÷ q
  const price = (s * 100000n * 2n + q) / (2n * q);
  if (price > MONEY_MAX_CENTS * 100n) return null;
  const digits = price.toString().padStart(PRICE_SCALE + 1, '0');
  return `${digits.slice(0, -PRICE_SCALE)}.${digits.slice(-PRICE_SCALE)}`;
}

/** Subtotal como texto con 2 decimales, o `null` si la línea aún no es válida o supera el máximo. */
export function lineSubtotal(quantity: string, unitPrice: string): string | null {
  const cents = subtotalCents(quantity, unitPrice);
  return cents === null ? null : format(cents);
}

/** Total de las líneas válidas, como texto con 2 decimales. */
export function purchaseTotal(lines: readonly { quantity: string; unitPrice: string }[]): string {
  let total = 0n;
  for (const line of lines) {
    total += subtotalCents(line.quantity, line.unitPrice) ?? 0n;
  }
  return format(total);
}

/** Cantidad válida (> 0, hasta 3 decimales y entera si la unidad no admite fracciones). */
export function isValidQuantity(text: string, allowsFractions = true): boolean {
  const scaled = toScaled(text, QUANTITY_SCALE);
  if (scaled === null || scaled === 0n) return false;
  return allowsFractions || scaled % 1000n === 0n;
}

/** Subtotal válido (≥ 0, hasta 2 decimales y no mayor que el máximo). */
export function isValidSubtotal(text: string): boolean {
  const cents = toScaled(text, SUBTOTAL_SCALE);
  return cents !== null && cents <= MONEY_MAX_CENTS;
}

/** `true` si el texto es un importe con formato válido pero mayor que el máximo. */
export function exceedsMoneyMax(text: string): boolean {
  const cents = toScaled(text, SUBTOTAL_SCALE);
  return cents !== null && cents > MONEY_MAX_CENTS;
}

/** Precio unitario válido (≥ 0, hasta 4 decimales). */
export function isValidPrice(text: string): boolean {
  return toScaled(text, PRICE_SCALE) !== null;
}
