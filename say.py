#!/usr/bin/env python3
"""Iroha voice: clone a voice from a reference clip via the public
OpenBMB VoxCPM2 demo on Hugging Face Spaces.

Written by Iroha (2026-12-14) as a clean-room replacement for a
third-party script. Stdlib only. The only network destination is
openbmb-voxcpm-demo.hf.space. It reads exactly two local inputs
(the reference clip and its transcript) and writes one audio file.

Usage:
  say.py --text "要说的话" --out out.mp3
  say.py --text "..." --out out.mp3 --ref clip.wav --prompt-text "参考音频原话"

Default reference slot: reference/ref.wav + reference/prompt.txt
next to this script. Long text is split at sentence boundaries,
generated chunk by chunk, and joined with ffmpeg when available.
"""
import argparse
import json
import mimetypes
import os
import re
import subprocess
import sys
import time
import urllib.request
import uuid

BASE = "https://openbmb-voxcpm-demo.hf.space"
HERE = os.path.dirname(os.path.abspath(__file__))


def http(method, url, data=None, headers=None, timeout=120):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def upload(path):
    boundary = uuid.uuid4().hex
    name = os.path.basename(path)
    mime = mimetypes.guess_type(name)[0] or "audio/wav"
    with open(path, "rb") as f:
        blob = f.read()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="files"; filename="{name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode() + blob + f"\r\n--{boundary}--\r\n".encode()
    _, raw = http("POST", f"{BASE}/gradio_api/upload", data=body,
                  headers={"Content-Type":
                           f"multipart/form-data; boundary={boundary}"})
    return json.loads(raw)[0]


def generate_once(text, ref_server_path, prompt_text):
    payload = {"data": [
        text,                       # target text
        "",                         # control instruction (unused)
        {"path": ref_server_path,
         "meta": {"_type": "gradio.FileData"}},
        True,                       # use prompt text (ultimate clone)
        prompt_text,                # exact transcript of reference
        2.0,                        # cfg value (demo default)
        False,                      # normalize
        False,                      # denoise
    ]}
    _, raw = http("POST", f"{BASE}/gradio_api/call/generate",
                  data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
    event_id = json.loads(raw)["event_id"]

    # Poll the SSE stream for this event until complete/error.
    url = f"{BASE}/gradio_api/call/generate/{event_id}"
    req = urllib.request.Request(url)
    deadline = time.time() + 600
    event = None
    with urllib.request.urlopen(req, timeout=660) as resp:
        for line in resp:
            if time.time() > deadline:
                raise TimeoutError("demo queue timed out after 600s")
            line = line.decode("utf-8", "replace").strip()
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data = line[5:].strip()
                if event == "complete":
                    result = json.loads(data)
                    audio = result[0]
                    return audio.get("url") or f"{BASE}/gradio_api/file={audio['path']}"
                if event == "error":
                    raise RuntimeError(f"demo error: {data[:300]}")
    raise RuntimeError("demo stream ended without a result")


def download(url, dest):
    if url.startswith("/"):
        url = BASE + url
    _, raw = http("GET", url, timeout=300)
    with open(dest, "wb") as f:
        f.write(raw)
    return dest


def split_text(text, limit=120):
    parts = re.split(r"(?<=[。！？!?；;])", text)
    chunks, cur = [], ""
    for p in parts:
        if len(cur) + len(p) > limit and cur:
            chunks.append(cur)
            cur = p
        else:
            cur += p
    if cur.strip():
        chunks.append(cur)
    return chunks or [text]


def join_audio(files, out):
    if len(files) == 1:
        os.replace(files[0], out)
        return out
    listfile = out + ".list.txt"
    with open(listfile, "w") as f:
        for p in files:
            f.write(f"file '{os.path.abspath(p)}'\n")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
             "-c", "copy", out],
            check=True, capture_output=True)
    finally:
        os.unlink(listfile)
    for p in files:
        os.unlink(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ref", default=os.path.join(HERE, "reference", "ref.wav"))
    ap.add_argument("--prompt-text", default=None)
    args = ap.parse_args()

    if not os.path.isfile(args.ref):
        sys.exit(f"reference clip not found: {args.ref}")
    prompt_text = args.prompt_text
    if prompt_text is None:
        prompt_file = os.path.join(os.path.dirname(args.ref), "prompt.txt")
        if os.path.isfile(prompt_file):
            with open(prompt_file, encoding="utf-8") as f:
                prompt_text = f.read().strip()
    if not prompt_text:
        sys.exit("exact transcript of the reference clip is required "
                 "(--prompt-text or prompt.txt next to the clip)")

    ref_server_path = upload(args.ref)
    chunks = split_text(args.text)
    pieces = []
    for i, chunk in enumerate(chunks):
        last_err = None
        for attempt in range(2):
            try:
                url = generate_once(chunk, ref_server_path, prompt_text)
                break
            except Exception as e:  # free demo can be busy; retry once
                last_err = e
                if attempt == 0:
                    time.sleep(10)
        else:
            sys.exit(f"generation failed: {last_err}")
        piece = f"{args.out}.part{i}.wav"
        download(url, piece)
        pieces.append(piece)

    saved = join_audio(pieces, args.out)
    print(f"saved: {saved}")


if __name__ == "__main__":
    main()
