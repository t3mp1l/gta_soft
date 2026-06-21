"""Вытащить один кадр из видео в PNG.

Использование:
    python -m scripts.extract_frame path/to/video.mp4 <seconds> [output.png]

Пример:
    python -m scripts.extract_frame bot.mp4 15 frame.png
    # сохранит кадр на 15-й секунде как frame.png
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import cv2
except ImportError:
    print("Установи: pip install opencv-python")
    sys.exit(1)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    video_path = Path(sys.argv[1]).resolve()
    seconds = float(sys.argv[2])
    out_path = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else video_path.with_name(f"{video_path.stem}_at_{seconds:.1f}s.png")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"не могу открыть: {video_path}")
        return 2

    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    frame_index = int(seconds * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
    ok, frame = cap.read()
    cap.release()

    if not ok or frame is None:
        print(f"кадр не прочитан (возможно, секунда {seconds} за пределами видео длительностью {cap.get(cv2.CAP_PROP_FRAME_COUNT)/fps:.1f}s)")
        return 3

    cv2.imwrite(str(out_path), frame)
    print(f"сохранено: {out_path} ({frame.shape[1]}×{frame.shape[0]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
