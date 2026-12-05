#!/usr/bin/env bash
# 使い方: gcs_upload.sh <file> <object>
# 作成権限だけで動くように JSON API を直接呼ぶ。同名のオブジェクトは上書きしない。
set -euo pipefail

file=$1
object=${2//\//%2F}
token=$(gcloud auth print-access-token)
curl --fail --silent --show-error --max-time 300 --output /dev/null \
  -H "Authorization: Bearer ${token}" \
  -H "Content-Type: application/gzip" \
  --data-binary "@${file}" \
  "https://storage.googleapis.com/upload/storage/v1/b/${BACKUP_BUCKET}/o?uploadType=media&name=${object}&ifGenerationMatch=0"
