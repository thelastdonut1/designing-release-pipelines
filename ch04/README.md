# Chapter 4. Buckets, registries and release pages

Programs that need more than Python 3.11 or later say so.

- `bucket_open.py`: step 1: a bucket that stores anything from anyone, on port 9000.
- `bucket_signed.py`: step 2: whole uploads only, and every request signed.
- `bucket_rules.py`: step 3: rules for each caller, and uploads that ask for a free name.
- `tiny_bucket.py`: the finished bucket, with history, on port 9000.
- `wire.py`: starts a bucket on a free port and talks to it. The `try_` programs use it.
- `try_open.py`: puts a file into step 1 and gets it back, byte by byte on the wire.
- `try_signed.py`: signed links, altered links, expired links, and a signature without newlines.
- `try_rules.py`: who may do what, and twenty uploads of one name at the same moment.
- `try_history.py`: the life of one name: written, refused, replaced, deleted, restored.
- `front_desk.py`: who may have which files: it hands out links that last five minutes.
- `try_front_desk.py`: two customers at the front desk, one of them cut off.
- `console_view.py`: how a storage console turns a flat list of names into folders.
- `check_listing.py`: compares console_view.py with an S3 listing. Needs `moto` and `boto3`.
- `folder.py`: what "may write" means in an ordinary folder. Linux or macOS; as root it also plays a second user.
- `presign.py`: Amazon's signed link, standard library only.
- `check_presign.py`: compares it with Amazon's own library, a thousand times. Needs `botocore`.
- `capture_put.py`: shows the upload that Amazon's library builds, without sending it. Needs `botocore`.
- `upload_headers.py`: what Amazon's own tools put into an upload. Needs `botocore` and `awscli`.
- `redirect_token.py`: does a client send its token on to the host it is redirected to?.
- `setup/`: the six commands and three settings files for two buckets on S3.
- `try_setup.py`: runs them against a simulated S3 and then tries to break the rules. Needs `awscli` and `moto`.
- `layers.py`: a file deleted in a later image layer is hidden, not removed.
- `run_registry.py`: runs the four `registry_` programs against a container registry. Give it the `registry` program from https://github.com/distribution/distribution.
- `registry_push.py`: pushes and pulls a file with nothing but HTTP.
- `registry_more.py`: moves a tag, attaches a parts list, tries to delete.
- `registry_resolve.py`: looks a tag up once, because somebody moves it between two jobs.
- `registry_delete.py`: what deleting means in a registry.
