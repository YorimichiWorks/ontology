import logging
from time import time

from domain.chat.ports.delivery import Job, Record
from domain.chat.use_cases.reply import Reply

logger = logging.getLogger(__name__)


async def deliver(job: Job, record: Record, reply: Reply) -> bool:
    """再試行が必要なときだけ False を返す。"""
    state = await record.read()
    if state.get("status") in ("success", "failed"):
        return True
    now = time()
    if state.get("lease", 0) > now:
        return False
    answer = state.get("answer")
    if answer is None and job.deadline - now > 6:
        await record.write({"status": "generating", "lease": now + 43})
        answer = await reply.generate(
            job.user, job.text, min(40, job.deadline - time() - 6)
        )
        await record.write({"status": "ready", "answer": answer})
    if answer is not None and time() < job.deadline:
        await record.write({"status": "sending", "lease": time() + 6, "answer": answer})
        result = (
            await reply.send(job.token, answer) if time() < job.deadline else "expired"
        )
        if result == "success":
            await record.write({"status": "success"})
            return True
        if result == "rejected":
            await record.write({"status": "failed"})
            return True
        if time() + 1 < job.deadline:
            await record.write({"status": "retry", "answer": answer})
            return False
    logger.error("LINE delivery deadline exceeded")
    await record.write({"status": "failed"})
    return True
