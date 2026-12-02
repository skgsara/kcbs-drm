"""Inspect the original WAV and optionally refresh public catalogues and the alternate WAV header."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree


def chunks(data, start):
    while start < len(data):
        name, size = struct.unpack_from("<4sI", data, start)
        end = start + 8 + size
        if end > len(data):
            raise ValueError("Truncated RIFF chunk")
        yield name.decode("ascii"), start + 8, data[start + 8:end]
        start = end + size % 2


def tags(parts):
    info = {name: body.rstrip(b"\0").decode() for name, _, body in chunks(parts["LIST"], 4)}
    bext = parts["bext"]
    xml = ElementTree.fromstring(parts["_PMX"])
    xmp = {e.tag.split("}")[-1]: (e.text or "").strip() for e in xml.iter() if e.tag.split("}")[-1] in
           ("CreatorTool", "CreateDate", "ModifyDate", "MetadataDate", "OriginalDocumentID", "DocumentID", "InstanceID")}
    history = [e.text for e in xml.iter() if e.tag.endswith("}changed")]
    parents = [e.text for e in xml.iter() if e.tag.endswith("}originalDocumentID")]
    return dict(info=info, bext=dict(originator=bext[256:288].rstrip(b"\0").decode(),
                originator_reference=bext[288:320].rstrip(b"\0").decode(), date=bext[320:330].decode(),
                time=bext[330:338].decode(), sample_time_reference=struct.unpack_from("<Q", bext, 338)[0]),
                xmp=xmp, xmp_changed=history, xmp_parent_ids=parents)


def inspect(path):
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE" or struct.unpack_from("<I", data, 4)[0] + 8 != len(data):
        raise ValueError("Invalid RIFF extent")
    members = list(chunks(data, 12))
    parts = {name: body for name, _, body in members}
    code, channels, rate, _, stride, bits = struct.unpack_from("<HHIIHH", parts["fmt "])
    frames, remainder = divmod(len(parts["data"]), stride)
    if remainder or code != 1 or stride != bits // 8 * channels:
        raise ValueError("Invalid PCM extent")
    return dict(name=path.name, bytes=len(data), sha256=sha256(data).hexdigest(),
                pcm_sha256=sha256(parts["data"]).hexdigest(), rate_hz=rate, channels=channels, bits=bits,
                sample_pairs=frames, seconds=frames/rate, chunks=[dict(tag=n, offset=i, bytes=len(b)) for n,i,b in members],
                **tags(parts))


def fetch(url, byte_range=None):
    headers = {"User-Agent": "kcbs-iq-provenance", "Accept-Encoding": "identity"}
    if byte_range:
        start, end, total = byte_range
        headers["Range"] = f"bytes={start}-{end}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        if byte_range:
            if response.status != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/{total}":
                raise ValueError("Server did not return the requested metadata-only range")
            data = response.read(end-start+1)
            if len(data) != end-start+1:
                raise ValueError("Truncated metadata range")
            return data
        return json.load(response)


def catalogue(iq_sha):
    github = "https://api.github.com/repos/skgsara/kcbs-drm"
    release = fetch(github + "/releases/tags/samples-2026-11-28")
    assets = {v["name"]: v for v in release["assets"]}
    alt = assets["6140.wav"]
    url, size = alt["browser_download_url"], alt["size"]
    header = fetch(url, (0, 45, size))
    if header[38:42] != b"data":
        raise ValueError("Unexpected alternate WAV header")
    boundary = 46 + struct.unpack_from("<I", header, 42)[0]
    tail = fetch(url, (boundary, size-1, size))
    issue = fetch(github + "/issues/4")
    def search(query):
        url = "https://archive.org/advancedsearch.php?" + urlencode(dict(q=query, output="json", rows=200, **{"fl[]":"identifier"}))
        response = fetch(url)["response"]
        if len(response["docs"]) != response["numFound"]:
            raise ValueError("Incomplete catalogue page")
        return dict(query=query, identifiers=sorted(row["identifier"] for row in response["docs"]))
    dates = {}
    for day in range(24, 29):
        item = "kcbs2.2026-11-" + str(day)
        result = fetch("https://archive.org/metadata/" + item)
        dates[item] = {"has_metadata": bool(result.get("metadata")), "files": len(result.get("files", []))}
    return dict(release=release["html_url"], release_assets=len(assets),
                identical_assets=[name for name, row in assets.items() if row["digest"] == "sha256:" + iq_sha],
                other_wav=dict(url=url, release_digest=alt["digest"], bytes=size,
                               metadata_ranges_inclusive=[[0,45],[boundary,size-1]],
                               header_sha256=sha256(header).hexdigest(), metadata_tail_sha256=sha256(tail).hexdigest(),
                               **tags({n:b for n,_,b in chunks(tail,0)})),
                issue=dict(url=issue["html_url"], title=issue["title"], updated=issue["updated_at"],
                           comments=issue["comments"], mentions_6140="6140" in issue["body"],
                           body_sha256=sha256(issue["body"].encode()).hexdigest()),
                kcbs2_items=search("identifier:kcbs2.2026-11*"), daily_metadata=dates,
                november_25_to_27=search('(identifier:kcbs* OR identifier:pyongyang* OR title:"Korean Central Broadcasting Station") AND date:[2026-11-25 TO 2026-11-27]'))


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("iq", type=Path)
    cmd.add_argument("--catalogues", action="store_true")
    args = cmd.parse_args()
    iq = inspect(args.iq)
    out = dict(wav=iq)
    if args.catalogues:
        out["catalogues"] = catalogue(iq["sha256"])
    print(json.dumps(out, indent=2, ensure_ascii=False))
