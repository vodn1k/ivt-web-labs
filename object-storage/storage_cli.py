"""Small S3 CLI with explicit environment configuration and object prefix."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Mapping
from urllib.parse import urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


@dataclass(frozen=True)
class Settings:
    """No credential-provider fallback: all credentials must be explicit."""

    endpoint: str
    bucket: str
    access_key: str = field(repr=False)
    secret_key: str = field(repr=False)
    region: str = 'ru-central1'
    prefix: str = 'practice/'

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        """Read only the namespaced S3 settings, never standard AWS keys."""
        values = os.environ if env is None else env
        required = ('S3_ENDPOINT_URL', 'S3_BUCKET', 'S3_ACCESS_KEY_ID',
                    'S3_SECRET_ACCESS_KEY')
        missing = [name for name in required if not values.get(name)]
        if missing:
            raise ValueError('Missing environment settings: ' + ', '.join(missing))
        endpoint = values['S3_ENDPOINT_URL'].rstrip('/')
        parsed = urlparse(endpoint)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            raise ValueError('S3_ENDPOINT_URL must be an HTTP(S) URL')
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('Endpoint must not contain credentials or a query')
        if parsed.scheme == 'http' and parsed.hostname not in (
                '127.0.0.1', 'localhost', '::1'):
            raise ValueError('Plain HTTP is allowed only for a loopback endpoint')
        bucket = values['S3_BUCKET']
        if not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]', bucket):
            raise ValueError('S3_BUCKET must be a valid lowercase bucket name')
        prefix = values.get('S3_PREFIX', 'practice/')
        if (not prefix or not prefix.endswith('/') or prefix.startswith('/')
                or any(part in ('.', '..') for part in prefix.split('/'))):
            raise ValueError('S3_PREFIX must be a nonempty relative prefix ending /')
        return cls(endpoint=endpoint, bucket=bucket,
                   access_key=values['S3_ACCESS_KEY_ID'],
                   secret_key=values['S3_SECRET_ACCESS_KEY'],
                   region=values.get('S3_REGION', 'ru-central1'), prefix=prefix)


def make_client(settings: Settings) -> Any:
    """Create a SigV4 client with credentials explicitly supplied in memory."""
    session = boto3.session.Session(aws_access_key_id=settings.access_key,
                                    aws_secret_access_key=settings.secret_key,
                                    region_name=settings.region)
    return session.client('s3', endpoint_url=settings.endpoint,
                          config=Config(signature_version='s3v4',
                                        s3={'addressing_style': 'path'},
                                        connect_timeout=5, read_timeout=15,
                                        retries={'max_attempts': 2}))


def object_key(prefix: str, relative: str) -> str:
    """Keep CLI operations inside the specified prefix."""
    if (not relative or relative.startswith('/')
            or any(part in ('.', '..') for part in relative.split('/'))):
        raise ValueError('Object name must be nonempty and relative; no . or ..')
    return prefix + relative


def list_objects(client: Any, settings: Settings,
                 page_size: int = 1000) -> list[dict[str, Any]]:
    """List every page in the configured bucket and prefix only."""
    rows = []
    pages = client.get_paginator('list_objects_v2').paginate(
        Bucket=settings.bucket, Prefix=settings.prefix,
        PaginationConfig={'PageSize': page_size})
    for page in pages:
        for obj in page.get('Contents', []):
            rows.append({'key': obj['Key'], 'size': obj['Size'],
                         'storage_class': obj.get('StorageClass', 'STANDARD')})
    return rows


def file_sha256(path: Path) -> str:
    """Hash a file without loading its entire contents into memory."""
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(65536), b''):
            digest.update(block)
    return digest.hexdigest()


def execute(args: argparse.Namespace, settings: Settings) -> dict[str, Any]:
    """Perform one explicitly requested operation in one configured bucket."""
    client = make_client(settings)
    common = {'bucket': settings.bucket}
    if args.command == 'create-bucket':
        options: dict[str, Any] = {'Bucket': settings.bucket}
        if settings.region != 'us-east-1':
            options['CreateBucketConfiguration'] = {
                'LocationConstraint': settings.region}
        client.create_bucket(**options)
        return {**common, 'created': True}
    if args.command == 'list':
        return {**common, 'prefix': settings.prefix,
                'objects': list_objects(client, settings)}
    key = object_key(settings.prefix, args.key)
    if args.command == 'upload':
        source = Path(args.source)
        digest = file_sha256(source)
        with source.open('rb') as stream:
            client.put_object(Bucket=settings.bucket, Key=key, Body=stream,
                              StorageClass='STANDARD',
                              Metadata={'sha256': digest})
        return {**common, 'key': key, 'size': source.stat().st_size,
                'sha256': digest, 'storage_class': 'STANDARD'}
    if args.command == 'get':
        target = Path(args.destination)
        if target.exists():
            raise ValueError('Destination already exists; choose a new filename')
        response = client.get_object(Bucket=settings.bucket, Key=key)
        digest = hashlib.sha256()
        body = response['Body']
        created = False
        try:
            with target.open('xb') as stream:
                created = True
                for block in iter(lambda: body.read(65536), b''):
                    stream.write(block)
                    digest.update(block)
            expected = response.get('Metadata', {}).get('sha256')
            if expected and expected != digest.hexdigest():
                raise ValueError('Downloaded content does not match SHA256 metadata')
        except Exception:
            if created:
                target.unlink(missing_ok=True)
            raise
        finally:
            body.close()
        return {**common, 'key': key, 'size': target.stat().st_size,
                'sha256': digest.hexdigest()}
    client.delete_object(Bucket=settings.bucket, Key=key)
    return {**common, 'key': key, 'deleted': True}


def main() -> int:
    """Print JSON results; keep credentials out of output and error messages."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('create-bucket', help='Create only S3_BUCKET explicitly')
    commands.add_parser('list', help='List objects under S3_PREFIX')
    upload = commands.add_parser('upload')
    upload.add_argument('source')
    upload.add_argument('key', help='Object name relative to S3_PREFIX')
    get = commands.add_parser('get')
    get.add_argument('key')
    get.add_argument('destination')
    delete = commands.add_parser('delete')
    delete.add_argument('key')
    args = parser.parse_args()
    try:
        result = execute(args, Settings.from_env())
    except ClientError as error:
        print(json.dumps({'error': 'S3 operation failed',
                          'code': error.response.get('Error', {}).get('Code',
                                                                    'Unknown')}
                         ), file=sys.stderr)
        return 1
    except BotoCoreError as error:
        print(json.dumps({'error': 'S3 transport or SDK configuration failed',
                          'code': type(error).__name__}), file=sys.stderr)
        return 1
    except (ValueError, OSError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False),
              file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
