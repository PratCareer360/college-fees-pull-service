"""aws helper module"""

import tempfile
from datetime import date
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError
from cnext_backend.settings.aws import AWS_STORAGE_BUCKET_NAME, S3_EXPIRE_TIME
from django.conf import settings


class S3Helper:
    """AWS s3 helper"""

    BUCKET = AWS_STORAGE_BUCKET_NAME
    directory = ""

    def __init__(self, directory="temp") -> None:
        self.client = boto3.client(
            "s3",
            config= boto3.session.Config(signature_version='s3v4'),
            region_name = settings.AWS_REGION,
            # # uncomment below part to run on local
            # aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            # aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
        self.directory = directory

    def get_presigned_url(
        self, object_key: str, expiry_time=S3_EXPIRE_TIME
    ) -> str:
        """method to get presigned url

        Args:
            object_key (str): _description_
            expiry_time (int, optional): expiry time presigned url.
                Defaults to settings.S3_EXPIRE_TIME 5 mins.

        Raises:
            exc: when file not present on aws bucket

        Returns:
            str: returns presigned url
        """
        # check if object present at s3
        self.client.head_object(Bucket=self.BUCKET, Key=object_key)
        # generate presigned url
        return self.client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.BUCKET, "Key": object_key},
            ExpiresIn=expiry_time,
        )

    def upload(self, name: str, file_content: str, acl_type="private") -> str:
        """upload binary file to s3

        Args:
            name (str):
            file (binary object): binary object
            acl_type (str): acl option Default: private
            [
                private','public-read','public-read-write','authenticated-read',
                'aws-exec-read','bucket-owner-read','bucket-owner-full-control'
            ]

        Returns:
            str: path to
        """

        tmp = tempfile.NamedTemporaryFile()
        file_path = f"{self.directory}/{date.today()}/{uuid4()}/{name}"
        with open(tmp.name, "wb+") as file:
            file.write(file_content)
        # Open the file for reading.
        with open(file.name, "rb+") as file:
            self.client.upload_fileobj(
                file, self.BUCKET, file_path, ExtraArgs={"ACL": acl_type}
            )
        return file_path

    def check_aws_path(self, path: str, prefix: str):
        """check if path exist on aws"""
        try:
            if prefix and not path.startswith(prefix):
                path = f"{prefix}/{path}"
            self.client.head_object(Bucket=self.BUCKET, Key=path)
            return self.remove_prefix(path, prefix + "/")
        except ClientError as exc:
            raise Exception(f"{path} is not uploaded properly") from exc

    def get_presigned_upload_url(self, file_name):
        """get presigned post url"""
        return self.client.generate_presigned_post(self.BUCKET, file_name)

    @classmethod
    def remove_prefix(cls, input_string: str, prefix: str):
        """remove prefix to a path"""
        if prefix and input_string.startswith(prefix):
            return input_string[len(prefix) :]
        return input_string
