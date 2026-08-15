"""
S3Store — uploads and retrieves PDFs from our S3 bucket.

Key layout (matches Jigar's folder structure):
    pdfs/ZEN-TECHNOLOGIES/2026-07-27_Q1_FY27/transcript.pdf
    ^prefix ^company slug   ^call-date + quarter  ^filename
"""
from pathlib import Path
from typing import Optional

import boto3

from config import settings


class S3Store:
    def __init__(self):
        self.bucket = settings.S3_BUCKET_NAME
        self.client = boto3.client(
            "s3",
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION,
        )

    @staticmethod
    def transcript_key(slug: str, quarter: str, fy: str) -> str:
        """('ZEN-TECHNOLOGIES', 'Q1', 'FY27') -> 'pdfs/ZEN-TECHNOLOGIES/Q1_FY27.pdf'"""
        return f"{settings.S3_PDF_PREFIX}/{slug}/{quarter}_{fy}.pdf"

    def upload_file(self, local_path: Path, key: str) -> str:
        """Upload a local file to s3://bucket/key. Returns the key."""
        self.client.upload_file(str(local_path), self.bucket, key)
        return key

    def exists(self, key: str) -> bool:
        """True if this key already exists in the bucket (skip re-uploads)."""
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except self.client.exceptions.ClientError:
            return False

    def download_file(self, key: str, local_path: Path) -> Path:
        """Download s3://bucket/key to a local file (used later by the API)."""
        local_path.parent.mkdir(parents=True, exist_ok=True)
        self.client.download_file(self.bucket, key, str(local_path))
        return local_path


# ---------------------------------------------------------------------------
# Smoke test — uploads a tiny test file, checks it exists, downloads it back,
# then deletes it from S3. Leaves your bucket clean.
#   python -m src.storage.s3_store
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import tempfile

    store = S3Store()
    test_key = "test/hello.txt"

    # 1. make a tiny local file
    tmp = Path(tempfile.gettempdir()) / "s3_test.txt"
    tmp.write_text("hello from transcripts-pipeline")

    # 2. upload
    store.upload_file(tmp, test_key)
    print(f"uploaded  → s3://{store.bucket}/{test_key}")

    # 3. exists?
    print(f"exists    → {store.exists(test_key)}")

    # 4. download back
    back = store.download_file(test_key, Path(tempfile.gettempdir()) / "s3_back.txt")
    print(f"downloaded→ {back} : {back.read_text()!r}")

    # 5. clean up
    store.client.delete_object(Bucket=store.bucket, Key=test_key)
    print(f"deleted   → {test_key}")
    print(f"exists    → {store.exists(test_key)}  (should be False)")