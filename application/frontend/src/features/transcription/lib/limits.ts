/** backend の上限(docs/application/backend/transcription.md)に合わせる。 */
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024
export const MAX_IMAGES = 1000
export const ACCEPTED_TYPES: readonly string[] = ['image/png', 'image/jpeg', 'image/webp']
export const PDF_TYPE = 'application/pdf'
/** PDF は全体をメモリに読み込むため、上限を設ける。backend には送らない。 */
export const MAX_PDF_BYTES = 500 * 1024 * 1024
export const CONCURRENCY = 3
export const MAX_RETRIES = 3
