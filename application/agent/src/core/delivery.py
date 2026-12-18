from google.cloud import storage

from domain.chat.use_cases.deliver import Deliver
from domain.chat.use_cases.reply import Reply
from infrastructure.storage_record import StorageRecord


def build_delivery(bucket_name: str, reply: Reply) -> Deliver:
    bucket = storage.Client().bucket(bucket_name)
    return Deliver(lambda key: StorageRecord(bucket, key), reply)
