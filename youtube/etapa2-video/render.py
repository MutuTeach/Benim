import sys, json, subprocess, pathlib
from playwright.sync_api import sync_playwright
FF = "/Library/Frameworks/Python.framework/Versions/3.14/lib/python3.14/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
D = pathlib.Path(__file__).parent
mode = sys.argv[1]  # stills t1,t2,... | full
FPS = 30
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--force-device-scale-factor=1"])
    pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    msgs = []
    pg.on("console", lambda m: msgs.append(m.text))
    pg.goto((D / "video.html").as_uri())
    pg.wait_for_load_state("networkidle")
    pg.evaluate("document.fonts.ready")
    total = pg.evaluate("TL.total")
    if mode == "stills":
        ts = [float(x) for x in sys.argv[2].split(",")]
        for i, t in enumerate(ts):
            pg.evaluate(f"render({t})")
            pg.screenshot(path=str(D / f"still_{i:02d}.jpg"), type="jpeg", quality=80)
    else:
        n = int(total * FPS)
        ff = subprocess.Popen([FF, "-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-i", str(D / "voice.wav"), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(D / "etapa2-disciplina.mp4")], stdin=subprocess.PIPE)
        for f in range(n):
            pg.evaluate(f"render({f / FPS})")
            ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
            if f % 300 == 0: print(f, "/", n, flush=True)
        ff.stdin.close(); ff.wait()
    print("warnings:", [m for m in msgs if "miss" in m])
    b.close()
