#!/usr/bin/env python3
"""Rewrite an sdist deterministically: sorted entries, mtime = SOURCE_DATE_EPOCH, no owners,
and a gzip header without a timestamp. setuptools leaves build times in the archive."""
import gzip, io, os, sys, tarfile

def normalize(path: str) -> None:
    epoch = int(os.environ.get("SOURCE_DATE_EPOCH", "315532800"))
    with tarfile.open(path, "r:gz") as src:
        members = sorted(src.getmembers(), key=lambda m: m.name)
        payload = [(m, src.extractfile(m).read() if m.isfile() else None) for m in members]
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as dst:
        for m, data in payload:
            m.mtime, m.uid, m.gid, m.uname, m.gname = epoch, 0, 0, "", ""
            m.mode = 0o755 if (m.isdir() or m.mode & 0o111) else 0o644
            m.pax_headers = {}
            dst.addfile(m, io.BytesIO(data) if data is not None else None)
    with open(path, "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0, filename="") as gz:
        gz.write(buf.getvalue())

for p in sys.argv[1:]:
    normalize(p)
