# scripts/

Вспомогательные скрипты для калибровки и отладки без запуска самого оверлея.

## calibrate.py — визуализация координат

Рисует на скриншоте все прямоугольники и точки кликов из `src/config/coords.py`. Нужно, чтобы проверить: попадают ли координаты именно туда, куда надо.

```bash
python -m scripts.calibrate путь/к/скриншоту.png
# → сохранит скриншот_calibrated.png с наложенной сеткой
```

**Рабочий процесс калибровки:**
1. Сделать эталонный скриншот 1920×1080 с открытым целевым окном (полноэкранный PrintScreen, не обрезать)
2. `python -m scripts.calibrate screenshot.png`
3. Открыть `screenshot_calibrated.png` и посмотреть: рамки карточек совпадают с реальными карточками? точка `SEARCH` попадает на лупу поиска?
4. Если мимо — подправить значения в `src/config/coords.py` и повторить с п.2

## test_ocr.py — прогон EasyOCR

Режет скриншот по координатам карточек и распознаёт каждую через EasyOCR. Печатает таблицу: `#  TITLE  PRICE`.

```bash
# полный экран 1920×1080
python -m scripts.test_ocr screenshot.png

# уже обрезанная область маркетплейса
python -m scripts.test_ocr marketplace_only.png --crop-only
```

Смотрим что получается. Если половина цен не распозналась — надо тюнить предобработку в `src/core/ocr.py` (функция `_preprocess`).

Первый запуск **долгий** — EasyOCR скачает модели для русского (~64 МБ).

## extract_frame.py — кадр из видео

Быстро достать PNG из mp4 для тестов.

```bash
python -m scripts.extract_frame bot.mp4 15 frame.png
# сохранит кадр с 15-й секунды
```

## Типичный чек-лист после установки зависимостей

```bash
# 1) запустить UI — убедиться что оверлей появляется
python -m src.main

# 2) выдернуть кадр из видео заказчика для тестов
python -m scripts.extract_frame bot.mp4 5 test_frame.png

# 3) посмотреть, куда бьют координаты
python -m scripts.calibrate test_frame.png

# 4) проверить, что OCR читает карточки
python -m scripts.test_ocr test_frame.png
```
