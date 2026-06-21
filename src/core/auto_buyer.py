from __future__ import annotations

import time
import traceback
from dataclasses import dataclass
from typing import Callable, Optional

from PyQt6.QtCore import QObject, QRunnable, Qt, QThread, QThreadPool, pyqtSignal
from rapidfuzz import fuzz

from ..config import coords
from ..config.constants import (
    FUZZY_MATCH_THRESHOLD,
    LOG_ERROR,
    LOG_INFO,
    LOG_WARN,
    MSG_AUTO_ACTIVATED,
    MSG_AUTO_DEACTIVATED,
    MSG_CONFIRM_DIALOG_NOT_SHOWN,
    MSG_ERROR_ITEM_GONE,
    MSG_ERROR_NO_MONEY,
    MSG_MARKETPLACE_NOT_OPEN,
    MSG_OCR_FAIL,
    MSG_PURCHASE,
    MSG_UNEXPECTED_ERROR,
    MSG_UNKNOWN_RESULT,
)
from . import input as game_input
from . import matcher, parser
from .capture import get_capture
from .db import DbItem, ItemDatabase
from .logger import get_logger
from .ocr import format_price
from .parser import ParsedItem
from .scan_worker import ScanSignals


# EasyOCR регулярно путает визуально одинаковые буквы кириллицы и латиницы:
# "Обезбол" может прочитаться как "Oбeзбoл" (смесь). fuzz.ratio на этом
# падает до ~70%. Канонизация приводит обе стороны к чистой кириллице перед
# сравнением — и OCR-ошибки и несовпадение регистра перестают мешать.
_LAT_TO_CYR = str.maketrans({
    "a": "а", "A": "А",
    "B": "В",
    "c": "с", "C": "С",
    "e": "е", "E": "Е",
    "H": "Н",
    "k": "к", "K": "К",
    "M": "М",
    "o": "о", "O": "О",
    "p": "р", "P": "Р",
    "T": "Т",
    "x": "х", "X": "Х",
    "y": "у", "Y": "У",
})


def _canonical(text: str) -> str:
    return text.translate(_LAT_TO_CYR).lower().strip()


@dataclass
class Timings:
    before_search_ms: int
    after_search_ms: int
    before_buy_ms: int
    idle_between_cycles_ms: int
    page_open_ms: int

    @classmethod
    def from_settings(cls, s: dict) -> "Timings":
        return cls(
            before_search_ms=int(s.get("svito_plus_1_ms", 0)),
            after_search_ms=int(s.get("svito_plus_2_ms", 20)),
            before_buy_ms=int(s.get("svito_plus_3_ms", 0)),
            idle_between_cycles_ms=int(s.get("svito_plus_4_ms", 1200)),
            page_open_ms=int(s.get("svito_plus_5_ms", 800)),
        )


@dataclass
class Match:
    parsed: ParsedItem
    db_item: DbItem


def _sleep_ms_interruptible(
    ms: int,
    is_running: Callable[[], bool],
    hold_at: Optional[tuple[int, int]] = None,
) -> None:
    # hold_at: если задано — каждые ~15мс возвращаем курсор на эту точку
    # через SetCursorPos. Агрессивное удержание по запросу заказчика:
    # пользователь физически не может отвести мышь от цели клика.
    if ms <= 0:
        if hold_at is not None and not game_input.is_alt_pressed():
            game_input.set_cursor_pos(hold_at)
        return
    deadline = time.time() + ms / 1000.0
    tick = 0.015 if hold_at is not None else 0.05
    while time.time() < deadline:
        if not is_running():
            return
        if hold_at is not None and not game_input.is_alt_pressed():
            game_input.set_cursor_pos(hold_at)
        time.sleep(min(tick, max(0.0, deadline - time.time())))


def _find_matches(items: list[ParsedItem], db_items: list[DbItem]) -> list[Match]:
    # WRatio внутри подбирает лучший из ratio/partial_ratio/token_sort/token_set —
    # устойчивее к случаям "Обезбол" (в базе) vs "Обезболивающее" (на витрине).
    # Пишем в DEBUG-лог топ-кандидата с его скором для каждого валидного товара,
    # чтобы диагностировать "почему не купил" без догадок.
    log = get_logger()
    matches: list[Match] = []
    for it in items:
        if not it.is_valid:
            log.debug(f"[MATCH] card={it.card_index} skip: invalid (title={it.title!r} price={it.price})")
            continue
        cand = _canonical(it.title)
        best_score = 0.0
        best_db: Optional[DbItem] = None
        for db_item in db_items:
            score = fuzz.WRatio(cand, _canonical(db_item.title))
            if score > best_score:
                best_score = score
                best_db = db_item

        if best_db is None:
            log.debug(f"[MATCH] card={it.card_index} {it.title!r}: база пустая")
            continue

        price_ok = it.price is not None and it.price <= best_db.limit_price
        name_ok = best_score >= FUZZY_MATCH_THRESHOLD

        if name_ok and price_ok:
            matches.append(Match(parsed=it, db_item=best_db))
            log.debug(
                f"[MATCH] card={it.card_index} MATCH {it.title!r} -> "
                f"{best_db.title!r} score={best_score:.0f}% price={it.price}<=limit={best_db.limit_price}"
            )
        else:
            reason = []
            if not name_ok:
                reason.append(f"score={best_score:.0f}%<{FUZZY_MATCH_THRESHOLD}%")
            if not price_ok and it.price is not None:
                reason.append(f"price={it.price}>limit={best_db.limit_price}")
            log.debug(
                f"[MATCH] card={it.card_index} skip {it.title!r} -> "
                f"top={best_db.title!r} ({', '.join(reason) or '—'})"
            )

    return matches


def _wait_and_find(
    cap,
    template: str,
    region: tuple[int, int, int, int],
    is_running: Callable[[], bool],
    timeout: float = 2.0,
    hold_at: Optional[tuple[int, int]] = None,
) -> Optional[tuple[int, int]]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not is_running():
            return None
        if hold_at is not None and not game_input.is_alt_pressed():
            game_input.set_cursor_pos(hold_at)
        frame = cap.grab(region)
        found = matcher.find(frame, template)
        if found is not None:
            fx, fy, fw, fh = found
            rx, ry = region[0], region[1]
            return rx + fx + fw // 2, ry + fy + fh // 2
        time.sleep(0.05)
    return None


def _wait_for_buy_result(
    cap,
    is_running: Callable[[], bool],
    timeout: float = 3.0,
    hold_at: Optional[tuple[int, int]] = None,
) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not is_running():
            return "unknown"
        if hold_at is not None and not game_input.is_alt_pressed():
            game_input.set_cursor_pos(hold_at)
        frame = cap.grab(coords.NOTIFICATION_REGION)
        if matcher.exists(frame, "success_marker.png"):
            return "ok"
        if matcher.exists(frame, "error_no_money.png"):
            return "no_money"
        if matcher.exists(frame, "error_item_gone.png"):
            return "item_gone"
        time.sleep(0.05)
    return "unknown"


def _buy_point_with_template(cap, card_index: int) -> tuple[int, int]:
    # если шаблон доступен, ищем стрелку в рамке карточки — это страхует
    # от сдвига сетки на пару пикселей при лагах маркетплейса; иначе — хардкод.
    fallback = coords.card_buy_point(card_index)
    if not matcher.has_template("btn_buy_card.png"):
        return fallback
    ox, oy = coords.card_origin(card_index)
    cw, ch = coords.CARD_SIZE
    card_region = (ox, oy, cw, ch)
    frame = cap.grab(card_region)
    found = matcher.find(frame, "btn_buy_card.png")
    if found is None:
        return fallback
    fx, fy, fw, fh = found
    return ox + fx + fw // 2, oy + fy + fh // 2


class _TestRunnable(QRunnable):
    def __init__(self, signals: ScanSignals) -> None:
        super().__init__()
        self._signals = signals
        self.setAutoDelete(True)

    def run(self) -> None:
        try:
            game_input.click(coords.SEARCH_BUTTON)
            time.sleep(0.3)
            items = parser.scan_marketplace()
            self._signals.finished.emit(items)
        except Exception as err:
            self._signals.failed.emit(str(err))


class AutoBuyer(QObject):
    log_message = pyqtSignal(str, str)
    purchased = pyqtSignal(str, int)
    state_changed = pyqtSignal(str)
    test_result = pyqtSignal(list)
    test_failed = pyqtSignal(str)

    def __init__(self, db: ItemDatabase, timings_provider) -> None:
        super().__init__()
        self._db = db
        self._get_timings = timings_provider
        self._thread: Optional[QThread] = None
        self._worker: Optional[_Worker] = None
        self._test_signals: Optional[ScanSignals] = None

    @property
    def is_enabled(self) -> bool:
        return self._worker is not None and self._worker.running

    def start(self) -> bool:
        if self.is_enabled:
            return False
        self._thread = QThread()
        self._worker = _Worker(self._db, self._get_timings)
        self._worker.moveToThread(self._thread)
        self._worker.log_message.connect(self.log_message.emit)
        self._worker.purchased.connect(self.purchased.emit)
        # QueuedConnection обязателен: без него _on_stopped выполнится в фоновом
        # потоке и self._thread.wait() встанет в дедлок (поток ждёт сам себя).
        self._worker.stopped.connect(self._on_stopped, Qt.ConnectionType.QueuedConnection)
        self._thread.started.connect(self._worker.run)
        self._thread.start()
        self.state_changed.emit("running")
        self.log_message.emit(MSG_AUTO_ACTIVATED, LOG_INFO)
        return True

    def stop(self) -> None:
        if self._worker is not None:
            self._worker.running = False

    def shutdown(self, timeout_ms: int = 3000) -> None:
        # синхронная остановка для closeEvent: QueuedConnection уже не отработает,
        # т.к. event loop в процессе завершения
        if self._worker is None or self._thread is None:
            return
        self._worker.running = False
        self._thread.quit()
        if not self._thread.wait(timeout_ms):
            self._thread.terminate()
            self._thread.wait(500)
        self._thread = None
        self._worker = None

    def request_test_cycle(self) -> None:
        signals = ScanSignals()
        # держим ссылку, иначе сборщик убьёт signals до прихода результата
        self._test_signals = signals
        signals.finished.connect(self._on_test_finished)
        signals.failed.connect(self._on_test_failed)
        QThreadPool.globalInstance().start(_TestRunnable(signals))

    def _on_test_finished(self, items: list) -> None:
        self.test_result.emit(items)
        self._test_signals = None

    def _on_test_failed(self, err: str) -> None:
        self.test_failed.emit(err)
        self._test_signals = None

    def _on_stopped(self) -> None:
        had_error = self._worker._had_error if self._worker is not None else False
        if self._thread is not None:
            self._thread.quit()
            if self._thread.wait(2000):
                self._thread = None
                self._worker = None
            else:
                self.log_message.emit(
                    "AutoBuyer: поток не завершился за 2с, принудительная остановка",
                    LOG_ERROR,
                )
                self._thread.terminate()
                self._thread.wait(500)
                self._thread = None
                self._worker = None
                had_error = True
        self.state_changed.emit("error" if had_error else "stopped")
        self.log_message.emit(MSG_AUTO_DEACTIVATED, LOG_INFO)


class _Worker(QObject):
    log_message = pyqtSignal(str, str)
    purchased = pyqtSignal(str, int)
    stopped = pyqtSignal()

    def __init__(self, db: ItemDatabase, timings_provider) -> None:
        super().__init__()
        self._db = db
        self._get_timings = timings_provider
        self.running = True
        self._had_error = False

    def _is_running(self) -> bool:
        return self.running

    def run(self) -> None:
        cap = get_capture()
        search_pt = coords.SEARCH_BUTTON
        try:
            while self.running:
                t = self._get_timings()

                _sleep_ms_interruptible(t.before_search_ms, self._is_running, hold_at=search_pt)
                if not self.running:
                    break

                try:
                    game_input.click(search_pt)
                except Exception as err:
                    self.log_message.emit(MSG_UNEXPECTED_ERROR.format(err=err), LOG_ERROR)
                    _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
                    continue

                _sleep_ms_interruptible(t.after_search_ms, self._is_running, hold_at=search_pt)
                if not self.running:
                    break

                if matcher.has_template("logo_marketplace.png"):
                    full = cap.grab(coords.MARKETPLACE_REGION)
                    if not matcher.exists(full, "logo_marketplace.png"):
                        self.log_message.emit(MSG_MARKETPLACE_NOT_OPEN, LOG_WARN)
                        _sleep_ms_interruptible(
                            max(t.idle_between_cycles_ms, 5000), self._is_running, hold_at=search_pt
                        )
                        continue

                items = parser.scan_marketplace()
                if parser.ocr_failure_rate(items) > 0.5:
                    self.log_message.emit(MSG_OCR_FAIL, LOG_ERROR)
                    _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
                    continue

                matches = _find_matches(items, self._db.all())

                if matches:
                    hit = matches[0]
                    buy_point = _buy_point_with_template(cap, hit.parsed.card_index)
                    _sleep_ms_interruptible(t.before_buy_ms, self._is_running, hold_at=buy_point)
                    if not self.running:
                        break

                    try:
                        game_input.click(buy_point)
                    except Exception as err:
                        self.log_message.emit(MSG_UNEXPECTED_ERROR.format(err=err), LOG_ERROR)
                        _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
                        continue

                    _sleep_ms_interruptible(t.page_open_ms, self._is_running, hold_at=coords.BUY_ITEM_BUTTON)
                    if not self.running:
                        break
                    try:
                        game_input.click(coords.BUY_ITEM_BUTTON)
                    except Exception as err:
                        self.log_message.emit(MSG_UNEXPECTED_ERROR.format(err=err), LOG_ERROR)
                        _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
                        continue

                    confirm_pos = _wait_and_find(
                        cap, "confirm_buy.png", coords.MARKETPLACE_REGION, self._is_running,
                        hold_at=coords.BUY_ITEM_BUTTON,
                    )
                    if confirm_pos is None:
                        if self.running:
                            self.log_message.emit(MSG_CONFIRM_DIALOG_NOT_SHOWN, LOG_ERROR)
                        _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
                        continue
                    game_input.click(confirm_pos)

                    result = _wait_for_buy_result(cap, self._is_running, hold_at=confirm_pos)
                    price = hit.parsed.price or 0
                    if result == "ok":
                        self.purchased.emit(hit.db_item.title, price)
                        self.log_message.emit(
                            MSG_PURCHASE.format(
                                title=hit.db_item.title, price=format_price(price)
                            ),
                            "BUY",
                        )
                    elif result == "no_money":
                        self.log_message.emit(MSG_ERROR_NO_MONEY, LOG_WARN)
                    elif result == "item_gone":
                        self.log_message.emit(MSG_ERROR_ITEM_GONE, LOG_WARN)
                    else:
                        # ни success, ни error не распознали — покупкой не считаем
                        self.log_message.emit(MSG_UNKNOWN_RESULT, LOG_WARN)
                    _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
                else:
                    _sleep_ms_interruptible(t.idle_between_cycles_ms, self._is_running, hold_at=search_pt)
        except Exception as err:
            self._had_error = True
            self.log_message.emit(
                MSG_UNEXPECTED_ERROR.format(err=f"{err}\n{traceback.format_exc()}"),
                LOG_ERROR,
            )
        finally:
            self.running = False
            self.stopped.emit()
