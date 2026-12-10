import { clsx } from 'clsx'
import type { ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** Tailwind のクラスを条件付きで結合し、競合するものは後勝ちにする。 */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
