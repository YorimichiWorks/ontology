// scanLimit は指定しない。超えると広い範囲が丸ごと差分になり、
// 本1冊分の原文では同じ行まで着色される。極端な差分は時間で打ち切る。
export const DIFF_CONFIG = { timeout: 2000 }
