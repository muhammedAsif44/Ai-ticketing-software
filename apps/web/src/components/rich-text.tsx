/**
 * A translated sentence with <b>bold</b> and <i>italic</i> parts. The whole
 * sentence stays one translation, so each language can order its own words.
 */
export function RichText({ text }: { text: string }) {
  return text.split(/(<[bi]>.*?<\/[bi]>)/).map((part, index) => {
    const match = /^<([bi])>(.*)<\/[bi]>$/.exec(part)
    if (!match) return part
    const Tag = match[1] as 'b' | 'i'
    return <Tag key={index}>{match[2]}</Tag>
  })
}
