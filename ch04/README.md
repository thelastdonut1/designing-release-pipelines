# Chapter 4. Buckets, registries and release pages

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**A bucket that obeys everyone**

- `bucket_open.py`: step 1: a bucket that stores anything from anyone, on port 9000.
- `try_open.py`: puts a file into step 1 and gets it back, byte by byte on the wire.
- `folder.py`: what "may write" means in an ordinary folder. Linux or macOS; as root it also plays a second user.

**Names that look like folders**

- `console_view.py`: how a storage console turns a flat list of names into folders.
- `check_listing.py`: compares console_view.py with an S3 listing. Needs `moto` and `boto3`.

**Who is asking**

- `bucket_signed.py`: step 2: whole uploads only, and every request signed.
- `try_signed.py`: signed links, altered links, expired links, and a signature without newlines.

**What they may do**

- `bucket_rules.py`: step 3: rules for each caller, and uploads that ask for a free name.
- `try_rules.py`: who may do what, and twenty uploads of one name at the same moment.

**The same link, signed by Amazon**

- `presign.py`: Amazon's signed link, standard library only.
- `check_presign.py`: compares it with Amazon's own library, a thousand times. Needs `botocore`.

**Files for some customers**

- `front_desk.py`: who may have which files: it hands out links that last five minutes.
- `try_front_desk.py`: two customers at the front desk, one of them cut off.

**What delete means**

- `tiny_bucket.py`: the finished bucket, with history, on port 9000.
- `try_history.py`: the life of one name: written, refused, replaced, deleted, restored.

**Setting one up**

- `capture_put.py`: shows the request behind one upload command and the link behind one signing command, without sending anything. Needs `awscli`.
- `upload_headers.py`: what Amazon's own tools put into an upload. Needs `botocore` and `awscli`.
- `setup/`: the commands and the rules for buckets, roles and keys on S3: `setup.sh`, `publish.sh`, `break.sh`, the JSON files, and `release.yml`, a whole workflow to start from.
- `try_setup.py`: runs the commands against a simulated Amazon and reads the settings back. Needs `awscli` and `moto`.
- `try_recipe.py`: the whole recipe on a server that acts on the rules, from the empty account to the link that has run out. Needs `awscli`, `cryptography`, bash and the Versity S3 gateway from https://github.com/versity/versitygw.
- `gateway.py`, `relay.py`: start that server, and stand between it and a client. try_recipe.py uses them.
- `rules.mjs`: asks a simulator of Amazon's rule language about each rule. Needs Node and `npm install @cloud-copilot/iam-simulate@0.1.173`.

**When the name is the hash**

- `layers.py`: a file deleted in a later image layer is hidden, not removed.
- `run_registry.py`, `registry.yml`, `registry-s3.yml`: run the four `registry_` programs against a container registry. Give it the `registry` program from https://github.com/distribution/distribution.
- `registry_push.py`: pushes and pulls a file with nothing but HTTP.
- `registry_more.py`: moves a tag, attaches a parts list, tries to delete.
- `registry_resolve.py`: looks a tag up once, because somebody moves it between two jobs.
- `registry_delete.py`: what deleting means in a registry.

**Set-up, and files that other programs use**

- `wire.py`: starts a bucket on a free port and talks to it. The `try_` programs use it.
- `check_printed.py`: compares the chapter's printed code with these files, if you have the chapter as a Markdown file.
