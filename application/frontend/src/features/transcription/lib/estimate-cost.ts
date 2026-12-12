// Document AI の Enterprise Document OCR の単価(USD、1000 ページあたり)。
// 画像 1 枚を 1 ページと数える。料金が変わったら直す。
// https://cloud.google.com/document-ai/pricing
const USD_PER_1000_PAGES = 1.5

const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
})

/** 無料枠と再試行の分は考えない、概算の料金。 */
export function estimateCost(imageCount: number): string {
  return usd.format((imageCount * USD_PER_1000_PAGES) / 1000)
}
