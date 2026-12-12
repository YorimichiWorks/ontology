/** backend の上限(docs/application/backend/transcription.md)に合わせる。 */
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024
export const MAX_IMAGES = 1000
export const ACCEPTED_TYPES: readonly string[] = ['image/png', 'image/jpeg', 'image/webp']
export const CONCURRENCY = 3
export const MAX_RETRIES = 3
