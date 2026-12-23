"""The difference between two versions of a file: zstd compresses the new one with the old one as its dictionary.

python pair_delta.py old-file new-file        Needs: pip install zstandard. Takes a minute or two for 40 MB.
"""
import sys
from pathlib import Path

import zstandard as z

old, new = (Path(name).read_bytes() for name in sys.argv[1:3])
known = z.ZstdCompressionDict(old, dict_type=z.DICT_TYPE_RAWCONTENT)
settings = z.ZstdCompressionParameters.from_level(19, window_log=27, enable_ldm=True)
delta = z.ZstdCompressor(dict_data=known, compression_params=settings).compress(new)
rebuilt = z.ZstdDecompressor(dict_data=known, max_window_size=2 ** 27).decompress(delta)
print(f"new file {len(new):,} bytes, delta {len(delta):,} bytes, rebuilt correctly: {rebuilt == new}")
