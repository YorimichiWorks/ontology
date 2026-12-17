from domain.line_bot.ports.message_replier import MessageReplier

# 仮の文言。ナレッジの検索などに置き換えるまでの間、すべてのメンションに返す。
FIXED_REPLY_TEXT = "メンションありがとうございます。この機能は準備中です。"


class ReplyToMention:
    """ボットへのメンションに、固定の文言で返信する。"""

    def __init__(self, replier: MessageReplier) -> None:
        self._replier = replier

    async def execute(self, reply_token: str) -> None:
        await self._replier.reply(reply_token, FIXED_REPLY_TEXT)
