export function mockMarkdown(text: string) {
  const lines = text.split(/\r?\n/)
  const boundary =
    /(?:ページ\s*\d+[/／]\d+(?:[.．]\d+)?[%％]|\d+[/／]\d+ページ(?:[ ●]*\d+[%％])?|【リフロー型】|←Kindle)[ \u3000:：]*/i
  const heading =
    /^(?:第?[0-9一二三四五六七八九十百〇零]+章|第?[0-9]+部|[0-9]+年目(?=[「『]|$)|(?:chapter|part)\d+|序章|終章|最終章|序論|あとがき|おわりに)(?!では|は、|で紹介|について|を参照|のまとめ|の実践|の練習問題)/i
  const chapters = lines.flatMap((line, i) => {
    const marker = boundary.exec(line.slice(0, 256))
    const offset = marker ? marker.index + marker[0].length : 0
    const title = line.slice(offset).trim()
    if (
      title.length > 100 ||
      title.includes('。') ||
      !heading.test(title.normalize('NFKC').replace(/\s/g, ''))
    )
      return []
    lines[i] = (offset ? line.slice(0, offset) + '\n\n' : '') + '## ' + title
    return [{ id: i + 1, title, start_line: i + 1, end_line: i + 1 }]
  })
  return { chapters, markdown: chapters.length ? lines.join('\n') : null }
}
