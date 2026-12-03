"""Interactive karaoke subtitle overlay, blur-to-test translation line, word popover and study controls."""
from __future__ import annotations

import html
from urllib.parse import quote

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor, QDesktopServices, QFont, QFontMetrics, QLinearGradient, QPainter,
    QPainterPath, QPen, QTextOption,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QGraphicsBlurEffect, QHBoxLayout,
    QLabel, QPushButton, QSlider, QSizePolicy, QTextBrowser, QVBoxLayout, QWidget,
)

from . import components as ui
from .linguistics import WordToken


GENDER_COLORS = {
    "m": QColor("#68b5ff"),  # masculine (der / le / el)
    "f": QColor("#f472b6"),  # feminine (die / la)
    "n": QColor("#4ade80"),  # neuter (das)
}

GENDER_HEX = {
    "m": "#68b5ff",
    "f": "#f472b6",
    "n": "#4ade80",
}


class KaraokeSubtitleWidget(QWidget):
    """Custom-painted word-tile / calm subtitle renderer with furigana, romaji, gender colors and karaoke."""

    wordClicked = Signal(object, QPoint)
    contextRequested = Signal(object, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.tokens: list[WordToken] = []
        self.position_ms: int = 0
        self.subtitle_style: str = "Tiles"  # "Tiles" | "Calm"
        self.karaoke_mode: str = "Word"  # "Word" | "Sweep" | "Off"
        self.show_readings: bool = True
        self.show_romanization: bool = True
        self.color_noun_gender: bool = True
        self.word_font = QFont()
        self.word_font.setPixelSize(28)
        self.word_font.setBold(True)
        self.text_color = QColor("#ffffff")
        self.stroke_color = QColor("#000000")
        self.stroke_width = 0
        self.known_checker = None  # callable(token) -> bool

        self._layouts: list[dict] = []
        self._hover_index: int = -1
        self._selected_index: int = -1
        self._max_width: int = 800
        self._content_width: int = 0
        self._content_height: int = 0

    def set_tokens(self, tokens: list[WordToken]):
        self.tokens = list(tokens)
        self._hover_index = -1
        self._selected_index = -1
        self._relayout()
        self.update()

    def set_position(self, position_ms: int):
        if self.position_ms != position_ms:
            self.position_ms = position_ms
            if self.tokens and self.karaoke_mode != "Off":
                self.update()

    def set_selected_token(self, index: int):
        if self._selected_index != index:
            self._selected_index = index
            self.update()

    def clear_selection(self):
        self.set_selected_token(-1)

    def configure(
        self,
        *,
        word_font: QFont,
        text_color: str,
        subtitle_style: str,
        karaoke_mode: str,
        show_readings: bool,
        show_romanization: bool,
        color_noun_gender: bool,
        stroke_color: str = "#000000",
        stroke_width: int = 0,
    ):
        self.word_font = QFont(word_font)
        self.text_color = QColor(text_color) if QColor(text_color).isValid() else QColor("#ffffff")
        self.subtitle_style = subtitle_style
        self.karaoke_mode = karaoke_mode
        self.show_readings = show_readings
        self.show_romanization = show_romanization
        self.color_noun_gender = color_noun_gender
        self.stroke_color = QColor(stroke_color)
        self.stroke_width = stroke_width
        self._relayout()
        self.update()

    def set_max_width(self, width: int):
        clamped = max(160, int(width))
        if clamped != self._max_width:
            self._max_width = clamped
            self._relayout()
            self.update()

    def _furi_font(self) -> QFont:
        f = QFont(self.word_font)
        f.setBold(False)
        f.setPixelSize(max(10, round(self.word_font.pixelSize() * 0.42)))
        return f

    def _romaji_font(self) -> QFont:
        f = QFont(self.word_font)
        f.setBold(False)
        f.setPixelSize(max(10, round(self.word_font.pixelSize() * 0.41)))
        return f

    def _relayout(self):
        self._layouts = []
        if not self.tokens:
            self._content_width = 0
            self._content_height = 0
            self.setFixedSize(1, 0)
            return

        w_fm = QFontMetrics(self.word_font)
        f_fm = QFontMetrics(self._furi_font())
        r_fm = QFontMetrics(self._romaji_font())

        has_any_furi = self.show_readings and any(
            not t.is_punctuation and any(r for _, r in t.furigana_segments) for t in self.tokens
        )
        has_any_rom = self.show_romanization and any(
            not t.is_punctuation and bool(t.romanization) for t in self.tokens
        )

        furi_h = (f_fm.height() + 2) if has_any_furi else 0
        word_h = w_fm.height()
        rom_h = (r_fm.height() + 2) if has_any_rom else 0

        pad_x = 9 if self.subtitle_style == "Tiles" else 6
        pad_top = 4 if has_any_furi else 6
        pad_bot = 5 if has_any_rom else 6
        gap_x = 5 if self.subtitle_style == "Tiles" else 4
        row_gap = 6
        tile_h = pad_top + furi_h + word_h + rom_h + pad_bot

        # Measure each token
        measured = []
        for idx, tok in enumerate(self.tokens):
            if tok.is_punctuation:
                w = max(8, w_fm.horizontalAdvance(tok.text) + 4)
                measured.append(dict(index=idx, token=tok, width=w, seg_widths=[]))
                continue
            seg_widths = []
            word_w = 0
            for base, furi in tok.furigana_segments:
                bw = w_fm.horizontalAdvance(base)
                fw = f_fm.horizontalAdvance(furi) if (self.show_readings and furi) else 0
                sw = max(bw, fw)
                seg_widths.append((base, furi, sw, bw))
                word_w += sw
            rom_w = r_fm.horizontalAdvance(tok.romanization) if (self.show_romanization and tok.romanization) else 0
            inner_w = max(word_w, rom_w, 14)
            total_w = inner_w + pad_x * 2
            measured.append(dict(index=idx, token=tok, width=total_w, word_w=word_w, seg_widths=seg_widths))

        # Wrap into centered rows
        rows: list[list[dict]] = []
        current_row: list[dict] = []
        current_w = 0
        limit = max(180, self._max_width)
        for item in measured:
            step = item["width"] + (gap_x if current_row else 0)
            if current_row and current_w + step > limit:
                rows.append(current_row)
                current_row = [item]
                current_w = item["width"]
            else:
                current_row.append(item)
                current_w += step
        if current_row:
            rows.append(current_row)

        max_row_w = max(
            (sum(i["width"] for i in row) + gap_x * max(0, len(row) - 1) for row in rows),
            default=0,
        )
        canvas_w = max(max_row_w, 1)
        y = 0
        for row in rows:
            row_w = sum(i["width"] for i in row) + gap_x * max(0, len(row) - 1)
            x = (canvas_w - row_w) / 2.0
            for item in row:
                rect = QRectF(x, y, item["width"], tile_h)
                item["rect"] = rect
                item["furi_y"] = y + pad_top
                item["furi_h"] = furi_h
                item["word_y"] = y + pad_top + furi_h
                item["word_h"] = word_h
                item["rom_y"] = y + pad_top + furi_h + word_h
                item["rom_h"] = rom_h
                item["pad_x"] = pad_x
                self._layouts.append(item)
                x += item["width"] + gap_x
            y += tile_h + row_gap

        self._content_width = int(max_row_w + 4)
        self._content_height = max(0, int(y - row_gap)) if rows else 0
        self.setFixedSize(max(1, self._content_width), self._content_height)

    def sizeHint(self):
        return QSize(max(1, self._content_width), self._content_height)

    def _karaoke_state(self, token: WordToken) -> tuple[bool, float]:
        """Return (is_active, sweep_progress in 0..1) for the current playback position."""
        if self.karaoke_mode == "Off" or token.is_punctuation:
            return False, 0.0
        if token.start_ms <= self.position_ms < token.end_ms:
            span = max(1, token.end_ms - token.start_ms)
            progress = max(0.0, min(1.0, (self.position_ms - token.start_ms) / span))
            return True, progress
        return False, 0.0

    def paintEvent(self, _event):
        if not self._layouts:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        furi_font = self._furi_font()
        rom_font = self._romaji_font()
        radius = 8.0

        for item in self._layouts:
            idx = item["index"]
            tok: WordToken = item["token"]
            rect: QRectF = item["rect"]

            if tok.is_punctuation:
                painter.setFont(self.word_font)
                painter.setPen(QColor(225, 232, 242, 235))
                word_rect = QRectF(rect.x(), item["word_y"], rect.width(), item["word_h"])
                painter.drawText(word_rect, Qt.AlignmentFlag.AlignCenter, tok.text)
                continue

            active, sweep = self._karaoke_state(tok)
            hovered = idx == self._hover_index
            selected = idx == self._selected_index
            is_known = bool(self.known_checker and self.known_checker(tok))

            chip_path = QPainterPath()
            chip_path.addRoundedRect(rect, radius, radius)

            # 1. Tile / Calm chip background
            if self.subtitle_style == "Tiles":
                if active and self.karaoke_mode == "Word":
                    grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                    grad.setColorAt(0.0, QColor(68, 152, 158, 195))
                    grad.setColorAt(1.0, QColor(48, 118, 126, 185))
                    painter.fillPath(chip_path, grad)
                elif hovered:
                    painter.fillPath(chip_path, QColor(42, 56, 76, 215))
                elif tok.gender and self.color_noun_gender:
                    gc = GENDER_COLORS[tok.gender]
                    painter.fillPath(chip_path, QColor(gc.red(), gc.green(), gc.blue(), 38))
                else:
                    painter.fillPath(chip_path, QColor(14, 19, 28, 192))
            else:
                # Calm style: no heavy individual boxes; soft highlight on active or hover
                if active and self.karaoke_mode == "Word":
                    grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                    grad.setColorAt(0.0, QColor(66, 148, 154, 168))
                    grad.setColorAt(1.0, QColor(46, 112, 120, 155))
                    painter.fillPath(chip_path, grad)
                elif hovered or selected:
                    painter.fillPath(chip_path, QColor(42, 60, 78, 148))

            # 2. Sweep karaoke fill (smooth left-to-right progress sweep inside rounded pill)
            if active and self.karaoke_mode == "Sweep":
                painter.save()
                painter.setClipPath(chip_path)
                # Subtle full pill halo in calm mode so the word boundary is visible
                painter.fillRect(rect, QColor(52, 128, 136, 68))
                fill_w = max(4.0, rect.width() * sweep)
                sweep_rect = QRectF(rect.x(), rect.y(), fill_w, rect.height())
                grad = QLinearGradient(sweep_rect.topLeft(), sweep_rect.topRight())
                grad.setColorAt(0.0, QColor(52, 130, 138, 170))
                grad.setColorAt(0.88, QColor(74, 166, 172, 208))
                grad.setColorAt(1.0, QColor(126, 224, 224, 232))
                painter.fillRect(sweep_rect, grad)
                if 0.04 < sweep < 0.98:
                    painter.fillRect(QRectF(rect.x() + fill_w - 1.5, rect.y() + 2, 1.8, rect.height() - 4), QColor(186, 248, 246, 210))
                painter.restore()

            # 3. Crisp hairline borders (selected > hovered > active > gender > normal tile)
            if selected:
                painter.setPen(QPen(QColor("#67e8f9"), 1.9))
                painter.drawPath(chip_path)
            elif hovered:
                painter.setPen(QPen(QColor(133, 189, 255, 145), 1.2))
                painter.drawPath(chip_path)
            elif active and self.karaoke_mode != "Off":
                if self.color_noun_gender and tok.gender in GENDER_COLORS:
                    gc = GENDER_COLORS[tok.gender]
                    painter.setPen(QPen(QColor(gc.red(), gc.green(), gc.blue(), 145), 1.2))
                else:
                    painter.setPen(QPen(QColor(115, 225, 222, 115), 1.1))
                painter.drawPath(chip_path)
            elif self.subtitle_style == "Tiles":
                if self.color_noun_gender and tok.gender in GENDER_COLORS:
                    gc = GENDER_COLORS[tok.gender]
                    painter.setPen(QPen(QColor(gc.red(), gc.green(), gc.blue(), 82), 1.0))
                else:
                    painter.setPen(QPen(QColor(255, 255, 255, 18), 1.0))
                painter.drawPath(chip_path)

            # 4. Known-word subtle bottom indicator bar
            if is_known and not selected:
                bar_w = min(22.0, rect.width() * 0.45)
                bar_x = rect.center().x() - bar_w / 2.0
                painter.fillRect(QRectF(bar_x, rect.bottom() - 2.5, bar_w, 2.0), QColor(94, 234, 212, 165))

            # 5. Text color (gender-aware for German/French/Spanish nouns!)
            if self.color_noun_gender and tok.gender in GENDER_COLORS:
                word_color = GENDER_COLORS[tok.gender]
            else:
                word_color = self.text_color

            # 6. Furigana + Main word segments aligned cleanly
            seg_widths = item["seg_widths"]
            total_word_w = item["word_w"]
            cur_x = rect.center().x() - total_word_w / 2.0
            for base, furi, sw, _bw in seg_widths:
                if self.show_readings and furi and item["furi_h"] > 0:
                    painter.setFont(furi_font)
                    furi_color = QColor("#d9f4f6") if active else QColor(206, 218, 232, 220)
                    painter.setPen(furi_color)
                    furi_rect = QRectF(cur_x - 4, item["furi_y"], sw + 8, item["furi_h"])
                    painter.drawText(furi_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, furi)

                painter.setFont(self.word_font)
                word_rect = QRectF(cur_x, item["word_y"], sw, item["word_h"])
                if self.subtitle_style == "Calm" or self.stroke_width > 0:
                    # Subtle crisp drop shadow for readability over bright scenes
                    painter.setPen(QColor(0, 0, 0, 170))
                    painter.drawText(word_rect.translated(0, 1.5), Qt.AlignmentFlag.AlignCenter, base)
                painter.setPen(word_color)
                painter.drawText(word_rect, Qt.AlignmentFlag.AlignCenter, base)
                cur_x += sw

            # 7. Romanization / transliteration below word
            if self.show_romanization and tok.romanization and item["rom_h"] > 0:
                painter.setFont(rom_font)
                rom_color = QColor("#d4f4f7") if active else QColor(174, 192, 210, 215)
                painter.setPen(rom_color)
                rom_rect = QRectF(rect.x() + 2, item["rom_y"], rect.width() - 4, item["rom_h"])
                painter.drawText(rom_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, tok.romanization)

        painter.end()

    def _hit_index(self, pos: QPointF) -> int:
        for item in self._layouts:
            if not item["token"].is_punctuation and item["rect"].contains(pos):
                return item["index"]
        return -1

    def mouseMoveEvent(self, event):
        idx = self._hit_index(event.position())
        if idx != self._hover_index:
            self._hover_index = idx
            self.setCursor(Qt.CursorShape.PointingHandCursor if idx >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hover_index != -1:
            self._hover_index = -1
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        idx = self._hit_index(event.position())
        if event.button() == Qt.MouseButton.LeftButton and idx >= 0:
            self._selected_index = idx
            self.update()
            item = next(i for i in self._layouts if i["index"] == idx)
            anchor = self.mapToGlobal(QPoint(round(item["rect"].center().x()), round(item["rect"].top())))
            self.wordClicked.emit(item["token"], anchor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton:
            tok = self.tokens[idx] if idx >= 0 else None
            self.contextRequested.emit(tok, self.mapToGlobal(event.position().toPoint()))
            event.accept()
            return
        super().mouseReleaseEvent(event)


class TranslationLineWidget(QLabel):
    """Native/translation subtitle line with optional blur-to-test and hover-to-reveal."""

    clicked = Signal(str, QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._blur_enabled = False
        self._peeking = False
        self._plain_text = ""
        self._blur_cache_key = None
        self._blur_pixmap = None
        # Track blur active state cleanly (avoiding QGraphicsEffect quirks inside QGraphicsProxyWidget)
        self._blur = QGraphicsBlurEffect(self)
        self._blur.setBlurRadius(10.0)
        self._blur.setEnabled(False)

    def set_blur_enabled(self, enabled: bool):
        self._blur_enabled = bool(enabled)
        self._update_blur()

    def _update_blur(self):
        active = self._blur_enabled and not self._peeking and bool(self._plain_text)
        self._blur.setEnabled(active)
        self._blur_cache_key = None
        self._blur_pixmap = None
        self.setToolTip("Hover or click to reveal translation" if active else "")
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._blur_enabled else Qt.CursorShape.ArrowCursor)
        self.update()

    def plain_text(self) -> str:
        return self._plain_text

    def set_content(self, plain_text: str, markup: str = ""):
        self._plain_text = plain_text
        if markup and any(tag in markup for tag in ("<b>", "<i>", "<u>", "<s>", "<span")):
            self.setTextFormat(Qt.TextFormat.RichText)
            self.setText(markup)
        else:
            self.setTextFormat(Qt.TextFormat.PlainText)
            self.setText(plain_text)
        self.setVisible(bool(plain_text))
        self._update_blur()

    def paintEvent(self, event):
        if not self._blur.isEnabled() or not self._plain_text or self.width() <= 2 or self.height() <= 2:
            super().paintEvent(event)
            return
        key = (self._plain_text, self.width(), self.height(), self.font().pixelSize())
        if self._blur_cache_key != key or self._blur_pixmap is None:
            from PIL import Image, ImageFilter
            from PySide6.QtGui import QImage, QPixmap

            pad = 12
            w, h = self.width(), self.height()
            img = QImage(w + pad * 2, h + pad * 2, QImage.Format.Format_RGBA8888)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            blur_font = QFont(self.font())
            blur_font.setWeight(QFont.Weight.Bold)
            p.setFont(blur_font)
            p.setPen(QColor(245, 250, 255, 255))
            rect = QRectF(pad + 6, pad, max(10, w - 12), h)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._plain_text)
            p.drawText(rect.translated(0.8, 0), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._plain_text)
            p.end()
            raw = bytes(img.constBits())
            pil_img = Image.frombytes("RGBA", (img.width(), img.height()), raw)
            blurred = pil_img.filter(ImageFilter.GaussianBlur(radius=4.8))
            out = blurred.tobytes("raw", "RGBA")
            qimg = QImage(out, blurred.width, blurred.height, blurred.width * 4, QImage.Format.Format_RGBA8888).copy()
            self._blur_pixmap = QPixmap.fromImage(qimg)
            self._blur_cache_key = key

        painter = QPainter(self)
        painter.drawPixmap(-12, -12, self._blur_pixmap)
        painter.end()

    def enterEvent(self, event):
        if self._blur_enabled:
            self._peeking = True
            self._update_blur()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._blur_enabled and self._peeking:
            self._peeking = False
            self._update_blur()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._blur_enabled:
                self._peeking = not self._peeking
                self._update_blur()
                event.accept()
                return
            if self._plain_text:
                self.clicked.emit(self._plain_text, self.mapToGlobal(event.position().toPoint()))
        super().mouseReleaseEvent(event)


class StudySubtitleOverlay(QWidget):
    """Unified rounded translucent subtitle backdrop hosting interactive word tiles + translation line."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

        self._bg_color = QColor("#090e17")
        self._bg_opacity = 93
        self._box_style = "Card"  # "Card" | "Solid" | "Minimal"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 14, 24, 16)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.karaoke = KaraokeSubtitleWidget(self)
        self.translation = TranslationLineWidget(self)
        layout.addWidget(self.karaoke, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.translation, 0, Qt.AlignmentFlag.AlignHCenter)

    def configure_backdrop(self, color: str, opacity: int, box_style: str, spacing: int):
        self._bg_color = QColor(color) if QColor(color).isValid() else QColor("#090e17")
        self._bg_opacity = max(0, min(100, int(opacity)))
        self._box_style = box_style or "Card"
        self.layout().setSpacing(max(8, int(spacing)))
        self.update()

    def configure_translation(self, font: QFont, color: str, blur_enabled: bool):
        self.translation.setFont(font)
        col = color if QColor(color).isValid() else "#eef4ff"
        self.translation.setStyleSheet(f"color: {col}; background: transparent; padding: 2px 6px;")
        self.translation.set_blur_enabled(blur_enabled)

    def has_content(self) -> bool:
        return bool(self.karaoke.tokens) or bool(self.translation._plain_text)

    def fit_width(self, max_width: int):
        inner_max = max(180, int(max_width))
        self.karaoke.set_max_width(inner_max)
        kw = self.karaoke.width() if self.karaoke.tokens else 0
        if self.translation._plain_text:
            fm = QFontMetrics(self.translation.font())
            lines = self.translation._plain_text.splitlines() or [self.translation._plain_text]
            natural_w = max((fm.horizontalAdvance(line) for line in lines), default=0) + 32
            tw = min(inner_max, max(kw, natural_w))
            from PySide6.QtCore import QRect
            bounds = fm.boundingRect(
                QRect(0, 0, max(120, tw - 16), 10000),
                Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter,
                self.translation._plain_text,
            )
            th = max(fm.height() + 12, bounds.height() + 14)
            self.translation.setFixedSize(tw, th)
        else:
            self.translation.setFixedSize(1, 0)
        self.adjustSize()

    def paintEvent(self, _event):
        if not self.has_content() or self._box_style == "Minimal":
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        alpha = round(self._bg_opacity * 2.55)
        if self._box_style == "Card":
            alpha = min(225, round(alpha * 0.80))
        bg = QColor(self._bg_color.red(), self._bg_color.green(), self._bg_color.blue(), alpha)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 16.0, 16.0)
        painter.fillPath(path, bg)
        if alpha > 20:
            painter.setPen(QPen(QColor(255, 255, 255, 26), 1.0))
            painter.drawPath(path)
        painter.end()


class WordPopover(QDialog):
    """Draggable study popover: pronunciation (Say / Slowly), gloss, dictionary, I know this, Anki, AI."""

    sayRequested = Signal(bool)  # slow=False / True
    knownToggled = Signal(bool)
    ankiRequested = Signal()
    aiRequested = Signal()

    def __init__(
        self,
        parent,
        *,
        word: str,
        target_language_name: str,
        token: WordToken | None = None,
        known: bool = False,
        saved_anki: bool = False,
        search_url: str = "https://www.google.com/search?q={word}",
        emoji: str = "",
    ):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(False)
        self.setWindowTitle("Word lookup")
        self.setMinimumWidth(352)
        self.setMaximumWidth(428)

        self._drag_origin: QPoint | None = None
        self._word = word
        self._search_url = search_url

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 6, 8, 10)

        self.card = QFrame(self)
        self.card.setObjectName("WordPopoverCard")
        self.card.setStyleSheet(
            "QFrame#WordPopoverCard { background: rgba(15, 22, 32, 248); border: 1px solid #32445d; border-radius: 15px; }"
            "QFrame#PopoverDivider { background: rgba(65, 84, 110, 120); max-height: 1px; }"
            "QPushButton[pill='true'] { background: rgba(38, 50, 68, 225); color: #e4eefb; border: 1px solid rgba(110, 134, 166, 85); border-radius: 13px; padding: 4px 13px; font-size: 12px; font-weight: 550; }"
            "QPushButton[pill='true']:hover { background: rgba(52, 68, 92, 245); border-color: rgba(133, 189, 255, 140); }"
            "QPushButton[pill='true']:checked { background: rgba(38, 96, 106, 185); border: 1px solid #5eead4; color: #e8fffc; }"
            "QPushButton#ToggleDict { background: transparent; border: none; color: #9db3ce; text-align: left; padding: 3px 0; font-size: 12px; font-weight: 500; }"
            "QPushButton#ToggleDict:hover { color: #e2eefc; }"
            "QPushButton#PopoverClose { background: transparent; border: none; border-radius: 11px; color: #8ca2bc; font-size: 15px; padding: 0; }"
            "QPushButton#PopoverClose:hover { background: rgba(255, 255, 255, 18); color: #f4f8ff; }"
        )
        outer.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(18, 11, 16, 15)
        layout.setSpacing(8)

        # Top drag handle + close
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        grip = QLabel("⋮⋮")
        grip.setStyleSheet("color: #5b6e87; font-size: 12px; letter-spacing: 1px;")
        grip.setToolTip("Drag to move")
        top_bar.addWidget(grip)
        top_bar.addStretch()
        close_btn = QPushButton("×")
        close_btn.setObjectName("PopoverClose")
        close_btn.setFixedSize(22, 22)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Close")
        close_btn.clicked.connect(self.close)
        top_bar.addWidget(close_btn)
        layout.addLayout(top_bar)

        # Word header row (Word + optional gender badge + optional emoji accent)
        header = QHBoxLayout()
        header.setSpacing(8)
        word_col = QHBoxLayout()
        word_col.setSpacing(8)
        self.word_label = QLabel(word)
        self.word_label.setTextFormat(Qt.TextFormat.PlainText)
        self.word_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        word_color = GENDER_HEX.get(token.gender, "#f5f9ff") if token else "#f5f9ff"
        self.word_label.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {word_color};")
        word_col.addWidget(self.word_label)

        if token and token.article:
            badge = QLabel(token.article)
            badge_col = GENDER_HEX.get(token.gender, "#85bdff")
            badge.setStyleSheet(
                f"font-size: 12px; font-weight: 700; color: {badge_col}; "
                f"background: rgba(255, 255, 255, 16); border: 1px solid {badge_col}; "
                "border-radius: 9px; padding: 1px 9px;"
            )
            word_col.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addLayout(word_col)
        header.addStretch()

        self.emoji_label = QLabel(emoji)
        self.emoji_label.setStyleSheet("font-size: 26px;")
        self.emoji_label.setVisible(bool(emoji))
        header.addWidget(self.emoji_label)
        layout.addLayout(header)

        # Reading & Audio row: "bōru   [Say] [Slowly]"
        audio_row = QHBoxLayout()
        audio_row.setSpacing(7)
        reading_parts = []
        if token:
            if token.reading and token.reading != word:
                reading_parts.append(token.reading)
            if token.romanization and token.romanization != word:
                reading_parts.append(token.romanization)
        self.reading_label = QLabel(" · ".join(reading_parts) or target_language_name)
        self.reading_label.setStyleSheet("color: #97afc9; font-size: 13px;")
        audio_row.addWidget(self.reading_label)

        self.say_button = QPushButton("Say")
        self.say_button.setProperty("pill", True)
        self.say_button.setIcon(ui.glyph("sound"))
        self.say_button.setIconSize(QSize(13, 13))
        self.say_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.say_button.clicked.connect(lambda: self.sayRequested.emit(False))
        audio_row.addWidget(self.say_button)

        self.slow_button = QPushButton("Slowly")
        self.slow_button.setProperty("pill", True)
        self.slow_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slow_button.clicked.connect(lambda: self.sayRequested.emit(True))
        audio_row.addWidget(self.slow_button)
        audio_row.addStretch()
        layout.addLayout(audio_row)

        # Main gloss QTextBrowser (kept as first QTextBrowser child for compatibility & selection!)
        self.result_browser = QTextBrowser()
        self.result_browser.setObjectName("LookupResult")
        self.result_browser.setFrameShape(QFrame.Shape.NoFrame)
        self.result_browser.setAccessibleName("Translation")
        self.result_browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.result_browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.result_browser.setStyleSheet("background: transparent; color: #ffffff; font-size: 18px; font-weight: 650; padding: 0;")
        self.result_browser.setPlainText("Translating…")
        self.result_browser.setMaximumHeight(54)
        self.result_browser.document().contentsChanged.connect(self._fit_result_height)
        layout.addWidget(self.result_browser)

        # Contextual line meaning ("In this line: ...")
        self.context_label = QLabel("")
        self.context_label.setWordWrap(True)
        self.context_label.setStyleSheet("color: #79cbe0; font-size: 13px; font-weight: 500;")
        self.context_label.hide()
        layout.addWidget(self.context_label)

        # Collapsible Dictionary meaning section
        self.dict_toggle = QPushButton("▸ Dictionary meaning")
        self.dict_toggle.setObjectName("ToggleDict")
        self.dict_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dict_toggle.clicked.connect(self._toggle_dictionary)
        layout.addWidget(self.dict_toggle)

        self.dict_body = QLabel("")
        self.dict_body.setWordWrap(True)
        self.dict_body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.dict_body.setStyleSheet(
            "color: #c7d7ea; font-size: 12px; background: rgba(25, 34, 48, 175); "
            "border-radius: 8px; padding: 7px 10px;"
        )
        self.dict_body.hide()
        layout.addWidget(self.dict_body)

        # POS / linguistic note line
        self.note_label = QLabel("")
        self.note_label.setWordWrap(True)
        self.note_label.setStyleSheet("color: #8fa5bf; font-size: 12px;")
        self.note_label.hide()
        layout.addWidget(self.note_label)
        if token and token.pos:
            note = f"{token.pos} · {token.article} {word}" if token.article else token.pos
            self.note_label.setText(note)
            self.note_label.show()

        divider = QFrame()
        divider.setObjectName("PopoverDivider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)

        # Primary study action row: "✓ I know this" + "+ Anki"
        study_row = QHBoxLayout()
        study_row.setSpacing(8)
        self.known_button = QPushButton("✓ I know this" if known else "I know this")
        self.known_button.setProperty("pill", True)
        self.known_button.setCheckable(True)
        self.known_button.setChecked(known)
        self.known_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.known_button.toggled.connect(self._on_known_toggled)
        study_row.addWidget(self.known_button)

        self.anki_button = QPushButton("✓ In Anki" if saved_anki else "+ Anki")
        self.anki_button.setProperty("pill", True)
        self.anki_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.anki_button.clicked.connect(self.ankiRequested.emit)
        study_row.addWidget(self.anki_button)
        study_row.addStretch()
        layout.addLayout(study_row)

        # Secondary action row: "Explain with AI" + Copy / Search / Retry
        ai_row = QHBoxLayout()
        ai_row.setSpacing(8)
        self.ai_button = QPushButton("Explain with AI")
        self.ai_button.setProperty("pill", True)
        self.ai_button.setIcon(ui.glyph("style"))
        self.ai_button.setIconSize(QSize(13, 13))
        self.ai_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ai_button.clicked.connect(self.aiRequested.emit)
        ai_row.addWidget(self.ai_button)
        ai_row.addStretch()

        self.copy_button = ui.Button("Copy", self._copy_word, kind="quiet")
        self.copy_button.setStyleSheet("font-size: 12px; color: #9db2cc;")
        ai_row.addWidget(self.copy_button)

        self.search_button = ui.Button("Search", self._open_search, kind="quiet")
        self.search_button.setStyleSheet("font-size: 12px; color: #9db2cc;")
        ai_row.addWidget(self.search_button)

        self.retry_button = ui.Button("Try again", kind="quiet")
        self.retry_button.hide()
        ai_row.addWidget(self.retry_button)
        layout.addLayout(ai_row)

        # Expandable AI Explanation panel
        self.ai_label = QLabel("")
        self.ai_label.setWordWrap(True)
        self.ai_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.ai_label.setStyleSheet(
            "background: rgba(24, 35, 50, 230); border: 1px solid #304560; "
            "border-left: 3px solid #5eead4; border-radius: 9px; "
            "color: #dce9f8; font-size: 12px; padding: 9px 11px;"
        )
        self.ai_label.hide()
        layout.addWidget(self.ai_label)

        self._fit_result_height()

    def paintEvent(self, _event):
        # Soft floating elevation shadow behind the rounded card
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.card.geometry())
        for spread, alpha in ((6, 26), (4, 42), (2, 65)):
            shadow_path = QPainterPath()
            shadow_path.addRoundedRect(r.adjusted(-spread, -spread + 2, spread, spread + 3), 17.0, 17.0)
            painter.fillPath(shadow_path, QColor(0, 0, 0, alpha))
        painter.end()

    def _fit_result_height(self):
        doc = self.result_browser.document()
        doc.setTextWidth(max(240, self.width() - 56))
        h = int(doc.size().height()) + 6
        self.result_browser.setFixedHeight(max(26, min(90, h)))
        self.adjustSize()

    def _on_known_toggled(self, checked: bool):
        self.known_button.setText("✓ I know this" if checked else "I know this")
        self.knownToggled.emit(checked)

    def _toggle_dictionary(self):
        visible = not self.dict_body.isVisible()
        self.dict_body.setVisible(visible)
        self.dict_toggle.setText(("▾ " if visible else "▸ ") + "Dictionary meaning")
        self.adjustSize()

    def _copy_word(self):
        QApplication.clipboard().setText(self._word)
        self.copy_button.setText("Copied")

    def _open_search(self):
        QDesktopServices.openUrl(self._search_url.replace("{word}", quote(self._word, safe="")))

    def set_translation(self, text: str):
        self.result_browser.setPlainText(text)
        if text and text not in ("Translating…", "Translation unavailable."):
            self.context_label.setText(f"In this line: {text}")
            self.context_label.show()
        self._fit_result_height()

    def set_dictionary_info(self, info: dict):
        readings = []
        if info.get("reading") and info["reading"] != self._word:
            readings.append(info["reading"])
        if info.get("romanization") and info["romanization"] != self._word:
            readings.append(info["romanization"])
        if readings:
            self.reading_label.setText(" · ".join(readings))
        if info.get("emoji"):
            self.emoji_label.setText(info["emoji"])
            self.emoji_label.show()
        if info.get("context_meaning") and not self.context_label.text():
            self.context_label.setText(f"In this line: {info['context_meaning']}")
            self.context_label.show()
        if info.get("note"):
            self.note_label.setText(info["note"])
            self.note_label.show()
        entries = info.get("entries") or []
        if entries:
            lines = [f"<b>{html.escape(pos)}</b>: {html.escape('; '.join(defs))}" for pos, defs in entries[:4]]
            self.dict_body.setTextFormat(Qt.TextFormat.RichText)
            self.dict_body.setText("<br>".join(lines))
        elif info.get("note"):
            self.dict_body.setTextFormat(Qt.TextFormat.PlainText)
            self.dict_body.setText(info["note"])
        self.adjustSize()

    def set_anki_status(self, label: str, saved: bool = True):
        self.anki_button.setText(label)
        if saved:
            self.anki_button.setStyleSheet(
                "background: rgba(38, 96, 106, 185); border: 1px solid #5eead4; color: #e8fffc; "
                "border-radius: 13px; padding: 4px 13px; font-size: 12px; font-weight: 550;"
            )

    def set_ai_explanation(self, text: str):
        self.ai_label.setText(text)
        self.ai_label.show()
        self.adjustSize()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_origin = None
        super().mouseReleaseEvent(event)


class StudyStyleDialog(QDialog):
    """Quick interactive Study & Appearance controls dialog with grouped cards and live preview."""

    changed = Signal()
    exportAnkiRequested = Signal()

    def __init__(self, settings, vocab_store, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.vocab_store = vocab_store
        self.setWindowTitle("Study appearance")
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.resize(412, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        ui.dialog_header(self, "Study & style", layout)

        s = settings.data

        # Card 1: Subtitle style & Karaoke mode
        style_card, style_lay = self._card()
        style_lay.addWidget(self._section_label("SUBTITLE STYLE"))
        self.style_buttons = self._choice_row(
            ["Tiles", "Calm", "Classic"],
            s["subtitle_style"],
            lambda val: self._set("subtitle_style", val),
            style_lay,
        )
        style_lay.addSpacing(4)
        style_lay.addWidget(self._section_label("KARAOKE HIGHLIGHTING"))
        self.karaoke_buttons = self._choice_row(
            ["Word", "Sweep", "Off"],
            s["karaoke_mode"],
            lambda val: self._set("karaoke_mode", val),
            style_lay,
        )
        layout.addWidget(style_card)

        # Card 2: Language aids
        aids_card, aids_lay = self._card()
        aids_lay.addWidget(self._section_label("LANGUAGE AIDS"))
        self.readings_cb = QCheckBox("Readings above words (furigana)")
        self.readings_cb.setChecked(s["show_readings"])
        self.readings_cb.toggled.connect(lambda v: self._set("show_readings", v))
        aids_lay.addWidget(self.readings_cb)

        self.romaji_cb = QCheckBox("Romanization below words")
        self.romaji_cb.setChecked(s["show_romanization"])
        self.romaji_cb.toggled.connect(lambda v: self._set("show_romanization", v))
        aids_lay.addWidget(self.romaji_cb)

        self.gender_cb = QCheckBox("Color nouns by gender (DE / FR / ES)")
        self.gender_cb.setChecked(s["color_noun_gender"])
        self.gender_cb.toggled.connect(lambda v: self._set("color_noun_gender", v))
        aids_lay.addWidget(self.gender_cb)

        legend = QLabel(
            '<span style="color:#68b5ff;font-weight:600">● der</span> &nbsp; '
            '<span style="color:#f472b6;font-weight:600">● die</span> &nbsp; '
            '<span style="color:#4ade80;font-weight:600">● das</span>'
        )
        legend.setStyleSheet("font-size: 11px; padding-left: 26px; padding-bottom: 2px;")
        aids_lay.addWidget(legend)

        self.blur_cb = QCheckBox("Blur translation to test yourself (B)")
        self.blur_cb.setChecked(s["blur_translation"])
        self.blur_cb.toggled.connect(lambda v: self._set("blur_translation", v))
        aids_lay.addWidget(self.blur_cb)
        layout.addWidget(aids_card)

        # Card 3: Text size & Background
        size_card, size_lay = self._card()
        size_lay.addWidget(self._section_label("TEXT SIZE & BACKGROUND"))
        self.size_slider = self._slider_row(
            "Study text", 14, 56, s["secondary_size"], "px",
            lambda v: self._set("secondary_size", v), size_lay,
        )
        self.trans_slider = self._slider_row(
            "Translation", 12, 44, s["font_size"], "px",
            lambda v: self._set("font_size", v), size_lay,
        )
        self.opacity_slider = self._slider_row(
            "Background", 0, 100, s["subtitle_opacity"], "%",
            lambda v: self._set("subtitle_opacity", v), size_lay,
        )
        size_lay.addSpacing(2)
        self.box_buttons = self._choice_row(
            ["Card", "Solid", "Minimal"],
            s["subtitle_box_style"],
            lambda val: self._set("subtitle_box_style", val),
            size_lay,
        )
        layout.addWidget(size_card)

        # Footer: Vocabulary & Anki deck export
        foot = QHBoxLayout()
        foot.setContentsMargins(2, 2, 2, 0)
        self.stats_label = QLabel("")
        self.stats_label.setObjectName("Muted")
        self.stats_label.setStyleSheet("font-size: 12px;")
        foot.addWidget(self.stats_label, 1)
        self.export_anki_btn = ui.Button("Export Anki…", self.exportAnkiRequested.emit)
        foot.addWidget(self.export_anki_btn)
        layout.addLayout(foot)
        self.refresh_from_settings()

    def _card(self) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame(self)
        frame.setObjectName("StyleCard")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 11, 14, 12)
        lay.setSpacing(6)
        return frame, lay

    def _section_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("MicroHeading")
        return label

    def _choice_row(self, options: list[str], current: str, callback, parent_layout) -> dict[str, QPushButton]:
        row = QHBoxLayout()
        row.setSpacing(6)
        buttons: dict[str, QPushButton] = {}

        def select(choice):
            for name, btn in buttons.items():
                btn.blockSignals(True)
                btn.setChecked(name == choice)
                btn.blockSignals(False)
            callback(choice)

        for opt in options:
            btn = ui.Button(opt)
            btn.setProperty("segmented", True)
            btn.setCheckable(True)
            btn.setChecked(opt == current)
            btn.clicked.connect(lambda _=False, o=opt: select(o))
            row.addWidget(btn, 1)
            buttons[opt] = btn
        parent_layout.addLayout(row)
        return buttons

    def _slider_row(self, label_text: str, low: int, high: int, value: int, suffix: str, callback, parent_layout):
        row = QHBoxLayout()
        row.setSpacing(10)
        lbl = QLabel(label_text)
        lbl.setFixedWidth(84)
        lbl.setStyleSheet("font-size: 12px; color: #b7c6d9;")
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(low, high)
        slider.setValue(value)
        val_lbl = QLabel(f"{value}{suffix}")
        val_lbl.setFixedWidth(40)
        val_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        val_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #d6e4f7;")

        def on_change(v):
            val_lbl.setText(f"{v}{suffix}")
            callback(v)

        slider.valueChanged.connect(on_change)
        row.addWidget(lbl)
        row.addWidget(slider, 1)
        row.addWidget(val_lbl)
        parent_layout.addLayout(row)
        return slider

    def _set(self, key: str, value):
        self.settings.data[key] = value
        self.changed.emit()

    def refresh_from_settings(self):
        s = self.settings.data
        for name, btn in self.style_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(name == s["subtitle_style"])
            btn.blockSignals(False)
        for name, btn in self.karaoke_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(name == s["karaoke_mode"])
            btn.blockSignals(False)
        for name, btn in self.box_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(name == s["subtitle_box_style"])
            btn.blockSignals(False)
        for widget, val in (
            (self.readings_cb, s["show_readings"]),
            (self.romaji_cb, s["show_romanization"]),
            (self.gender_cb, s["color_noun_gender"]),
            (self.blur_cb, s["blur_translation"]),
            (self.size_slider, s["secondary_size"]),
            (self.trans_slider, s["font_size"]),
            (self.opacity_slider, s["subtitle_opacity"]),
        ):
            widget.blockSignals(True)
            if isinstance(widget, QCheckBox):
                widget.setChecked(val)
            else:
                widget.setValue(val)
            widget.blockSignals(False)
        known = self.vocab_store.known_count()
        cards = self.vocab_store.card_count()
        self.stats_label.setText(f"{known} known words · {cards} Anki cards")
        self.export_anki_btn.setEnabled(cards > 0)
