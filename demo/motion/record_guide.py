"""guide.html을 영상(guide.mp4)으로 녹화한다. Playwright(Chromium)와 ffmpeg가 필요하다.

    python3 demo/motion/record_guide.py

실시간으로 찍지 않고 프레임마다 시각을 지정해 그리므로 끊김이 없다.
전체를 구간으로 나눠 동시에 녹화한 뒤 이어 붙인다.
"""

import base64
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = "file://" + os.path.join(HERE, "guide.html") + "#still"
FPS = 30
WORKERS = 4
BATCH = 15  # 한 번에 받아 오는 프레임 수
GRAB = """([first, count, fps]) => Array.from({length: count}, (_, i) => {
  film.render((first + i) / fps);
  return document.getElementById('c').toDataURL('image/jpeg', 0.95).split(',')[1];
})"""


def open_page(playwright):
    page = playwright.chromium.launch().new_page()
    page.goto(PAGE)
    page.evaluate("film.ready")
    if not page.evaluate("[...document.fonts].some(f => f.status === 'loaded')"):
        raise RuntimeError("글꼴을 불러오지 못했습니다. 인터넷 연결을 확인하세요.")
    return page


def record(job):
    first, last, path = job
    encoder = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
         "-threads", "2", path], stdin=subprocess.PIPE)
    with sync_playwright() as playwright:
        page = open_page(playwright)
        for start in range(first, last, BATCH):
            for frame in page.evaluate(GRAB, [start, min(BATCH, last - start), FPS]):
                encoder.stdin.write(base64.b64decode(frame))
        page.context.browser.close()
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError("ffmpeg 인코딩에 실패했습니다: " + path)
    return path


def main():
    target = os.path.join(HERE, "guide.mp4")
    with sync_playwright() as playwright:
        page = open_page(playwright)
        total = round(page.evaluate("film.duration") * FPS)
        page.context.browser.close()
    with tempfile.TemporaryDirectory() as folder:
        edges = [total * i // WORKERS for i in range(WORKERS + 1)]
        jobs = [(edges[i], edges[i + 1], os.path.join(folder, "{}.mp4".format(i))) for i in range(WORKERS)]
        with ProcessPoolExecutor(WORKERS) as pool:
            parts = list(pool.map(record, jobs))
        listing = os.path.join(folder, "list.txt")
        with open(listing, "w", encoding="utf-8") as fh:
            fh.writelines("file '{}'\n".format(part) for part in parts)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
                        "-c", "copy", "-movflags", "+faststart", target], check=True)
    print("{} ({:,} bytes, {}프레임)".format(target, os.path.getsize(target), total))


if __name__ == "__main__":
    sys.exit(main())
