"""可选：调用你自己配置的生图 API（任意 OpenAI 兼容 images 接口）出图。不配置也能用——
直接用 WorkBuddy 内置 ImageGen 工具，或使用已有照片（放 photos/ 目录）。

配置环境变量:
  set IMAGE_API_KEY=sk-xxx                              (必需)
  set IMAGE_BASE_URL=https://api.openai.com/v1          (可选，默认官方；可填火山方舟/阿里/硅基流动/自建网关等兼容端点)
  set IMAGE_MODEL=gpt-image-1                           (可选；如 doubao-seedream-3-0-t2i-250415 / wanx2.1-t2i-turbo 等)

用法:
  python gen_image.py --prompt "提示词或提示词文件.txt" --out refs/地标.png
         [--ref 参考图.jpg] [--size 1536x1024] [--aspect 16:9] [--model ...] [--base-url ...]

说明:
  - 文生图: POST {base}/images/generations  JSON {model, prompt, size}
  - 图生图/改图: 带 --ref 时 POST {base}/images/edits  multipart (model, prompt, image, size)，
    参考图会自动压到 1600px / JPEG q88 以内（很多 API 限制 5MB）。
  - 输出图片按接口返回的 b64_json 或 url 落盘为 --out（PNG/JPG 按扩展名）。
"""
import argparse
import base64
import io
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from PIL import Image

SIZE_BY_ASPECT = {"16:9": "1536x1024", "1:1": "1024x1024", "9:16": "1024x1536", "4:3": "1536x1024", "3:2": "1536x1024"}


def shrink_ref(path, out_tmp, max_side=1600, q=88):
    im = Image.open(path).convert("RGB")
    if max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((int(im.size[0] * s), int(im.size[1] * s)), Image.LANCZOS)
    im.save(out_tmp, "JPEG", quality=q)
    return Path(out_tmp)


def multipart(fields, files):
    boundary = "----yuanhu" + uuid.uuid4().hex
    body = io.BytesIO()
    for k, v in fields.items():
        body.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf8"))
    for k, (fname, data, ctype) in files.items():
        body.write(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fname}\"\r\n".encode("utf8"))
        body.write(f"Content-Type: {ctype}\r\n\r\n".encode("utf8"))
        body.write(data)
        body.write(b"\r\n")
    body.write(f"--{boundary}--\r\n".encode("utf8"))
    return boundary, body.getvalue()


def save_result(data, out):
    item = data["data"][0]
    raw = None
    if item.get("b64_json"):
        raw = base64.b64decode(item["b64_json"])
    elif item.get("url"):
        with urllib.request.urlopen(item["url"], timeout=300) as r:
            raw = r.read()
    if raw is None:
        raise RuntimeError(f"响应中没有图片数据: {str(data)[:300]}")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if out.suffix.lower() in (".jpg", ".jpeg"):
        im.save(out, "JPEG", quality=93)
    else:
        im.save(out)
    print("saved", out, im.size)


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 可选生图 API 调用（OpenAI 兼容）")
    ap.add_argument("--prompt", required=True, help="提示词文本或 .txt 文件路径")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ref", default="", help="参考图路径（图生图/改图）")
    ap.add_argument("--aspect", default="16:9", choices=list(SIZE_BY_ASPECT))
    ap.add_argument("--size", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--base-url", default="")
    args = ap.parse_args()

    key = os.environ.get("IMAGE_API_KEY", "").strip()
    if not key:
        print("未配置 IMAGE_API_KEY。可以用：\n"
              "  1) WorkBuddy 内置 ImageGen 工具直接生成（无需 key，推荐）；\n"
              "  2) 把用户已有照片放进 photos/ 直接使用（不需要生图）；\n"
              "  3) 或配置任意 OpenAI 兼容生图端点后重跑：set IMAGE_API_KEY=... [IMAGE_BASE_URL=...] [IMAGE_MODEL=...]")
        sys.exit(2)
    base = (args.base_url or os.environ.get("IMAGE_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
    model = args.model or os.environ.get("IMAGE_MODEL", "gpt-image-1")
    size = args.size or SIZE_BY_ASPECT[args.aspect]
    p = Path(args.prompt)
    prompt = p.read_text(encoding="utf8").strip() if p.suffix.lower() == ".txt" and p.exists() else args.prompt

    try:
        if args.ref:
            ref = Path(args.ref)
            tmp = Path(str(Path(args.out).with_suffix("")) + "._ref.jpg")
            shr = shrink_ref(ref, tmp)
            boundary, body = multipart({"model": model, "prompt": prompt, "size": size},
                                       {"image": (shr.name, shr.read_bytes(),
                                                  mimetypes.guess_type(str(shr))[0] or "image/jpeg")})
            req = urllib.request.Request(f"{base}/images/edits", data=body, method="POST",
                                         headers={"Authorization": f"Bearer {key}",
                                                  "Content-Type": f"multipart/form-data; boundary={boundary}"})
        else:
            payload = json.dumps({"model": model, "prompt": prompt, "size": size, "n": 1}).encode("utf8")
            req = urllib.request.Request(f"{base}/images/generations", data=payload, method="POST",
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.loads(r.read().decode("utf8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf8", "ignore")[:600]
            print(f"生图 API 报错 {e.code}: {detail}\n可检查 IMAGE_BASE_URL / IMAGE_MODEL / size={size} 是否被该服务支持。")
            sys.exit(1)
        save_result(data, args.out)
    finally:
        if args.ref:
            try:
                Path(str(Path(args.out).with_suffix("")) + "._ref.jpg").unlink(missing_ok=True)
            except Exception:
                pass


if __name__ == "__main__":
    main()
