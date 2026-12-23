"""A file deleted in a later image layer is hidden, not removed. Layers are plain tar files."""
import io, tarfile


def layer(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        for name, body in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(body)
            t.addfile(entry, io.BytesIO(body))
    return out.getvalue()


def names(data):
    return tarfile.open(fileobj=io.BytesIO(data)).getnames()


def running_container(layers):
    """Apply the layers in order. A name that starts with .wh. hides the file it names in the layers below."""
    seen = {}
    for n, data in enumerate(layers, 1):
        for path in names(data):
            folder, _, file = path.rpartition("/")
            if file.startswith(".wh."):
                seen.pop(f"{folder}/{file[4:]}", None)
            else:
                seen[path] = n
    return list(seen)


copied = layer({"app/larkspur": b"program", "root/bucket.key": b"the key to the bucket"})
deleted = layer({"root/.wh.bucket.key": b""})   # what 'RUN rm /root/bucket.key' adds
print("layer 1                 ", names(copied))
print("layer 2                 ", names(deleted))
print("a running container sees", running_container([copied, deleted]))
key = tarfile.open(fileobj=io.BytesIO(copied)).extractfile("root/bucket.key").read()
print("read from layer 1       ", key)
