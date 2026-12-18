"""环境自检：python check_env.py
检查 Python 依赖（numpy / opencv-python / Pillow）与 ffmpeg / ffprobe 是否可用，并给出安装命令。
"""
import importlib
import shutil
import subprocess
import sys


def main():
    ok = True
    for mod, pkg in [("numpy", "numpy"), ("cv2", "opencv-python"), ("PIL", "Pillow")]:
        try:
            m = importlib.import_module(mod)
            ver = getattr(m, "__version__", "?")
            print(f"[OK]   python {mod:6s} {ver}")
        except Exception as e:
            ok = False
            print(f"[缺少] python {mod:6s} ({e})  ->  pip install {pkg}")
    for exe in ["ffmpeg", "ffprobe"]:
        p = shutil.which(exe)
        if p:
            try:
                v = subprocess.run([exe, "-version"], capture_output=True, text=True).stdout.splitlines()[0]
            except Exception:
                v = p
            print(f"[OK]   {exe:8s} {v[:60]}")
        else:
            ok = False
            print(f"[缺少] {exe} -> 安装 ffmpeg 并加入 PATH")
    print("env:", "READY" if ok else "NOT READY")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
