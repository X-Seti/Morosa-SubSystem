#!/usr/bin/env python3
#this belongs in apps/gui/workshop_window.py - Version: 1
# X-Seti - December 25 2026 - Morosa - Workshop window: COL Workshop's frameless window for Morosa's tools

"""
WorkshopWindowMixin gives a Morosa tool window (the board view, the board browser) the same frame as
COL Workshop and the other workshops: no system frame, the shared titlebar (apps/methods/titlebar_func.py:
Menu, Settings, title, Info, Theme, minimise / maximise / close, or Workbench gadgets when App Settings
has the Amiga titlebar on), accent corner handles to resize from, drag the titlebar to move, double-click
it to maximise, and the global App Settings theme (apps/utils/app_settings_system.py).

A window calls self._workshop_init(title) first, then self._workshop_frame(body) with its own content.
Hooks it can give: _titlebar_menu(menu), _titlebar_actions(layout), _show_workshop_settings(), _show_about().
"""

##Methods list -
##class WorkshopWindowMixin: -
# _workshop_init
# _workshop_frame
# _get_icon_color
# _apply_theme
# _launch_theme_settings
# _show_workshop_settings
# _titlebar_menu
# _toggle_maximize
# _is_on_draggable_area
# _get_resize_corner
# _handle_corner_resize
# _update_cursor
# paintEvent
# mouse events

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QPushButton, QToolButton, QVBoxLayout, QMessageBox

from apps.methods.corner_handles import paint_corner_handles
from apps.methods.titlebar_func import TitlebarMixin


class WorkshopWindowMixin(TitlebarMixin):  #vers 1
    """Frameless COL Workshop style window with the shared titlebar and App Settings theme."""

    BORDER = 6                                      # the frame round the content: corners resize from here

    def _workshop_init(self, title: str) -> None:  #vers 1
        """Fonts, App Settings, frameless flags and resize state. Call before building the content."""
        from apps.methods.edge_cursor import install_edge_cursor_reset
        install_edge_cursor_reset()                 # the resize arrow never sticks
        self.App_name = title
        self.setWindowTitle(title)
        self.main_window = None
        self.standalone_mode = True
        self.button_display_mode = 'both'
        self.title_font = QFont("Arial", 14)
        self.button_font = QFont("Arial", 10)
        try:
            from apps.utils.app_settings_system import AppSettings
            self.app_settings = AppSettings()
        except Exception as e:
            print(f"[{title}] App Settings not loaded: {e}")
            self.app_settings = None
        if hasattr(self.app_settings, 'theme_changed'):
            self.app_settings.theme_changed.connect(self._refresh_titlebar_icons)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.dragging = self.resizing = False
        self.drag_position = self.initial_geometry = None
        self.resize_corner = self.hover_corner = None
        self.corner_size = 20
        self.setMouseTracking(True)

    def _workshop_frame(self, body) -> None:  #vers 1
        """Titlebar on top of the window's content, a thin frame round both, then the theme."""
        lo = QVBoxLayout(self)
        lo.setContentsMargins(self.BORDER, self.BORDER, self.BORDER, self.BORDER)
        lo.setSpacing(4)
        lo.addWidget(self._create_toolbar())
        lo.addWidget(body, 1)
        self._apply_theme()

    def _get_icon_color(self):  #vers 1
        """Icons in the theme's text colour."""
        try:
            return (self.app_settings.get_theme_colors() or {}).get('text_primary', '#cccccc')
        except Exception:
            return '#cccccc'

    def _apply_theme(self) -> None:  #vers 1
        """The global App Settings theme: the application stylesheet, then panel effects on this window."""
        a = getattr(self, 'app_settings', None)
        if not a:
            return
        try:
            from PyQt6.QtWidgets import QApplication
            ss = a.get_stylesheet() if hasattr(a, 'get_stylesheet') else ""
            if ss:
                QApplication.instance().setStyleSheet(ss)
            self.setStyleSheet("")
            from apps.utils.app_settings_system import apply_panel_effects
            apply_panel_effects(self, a)
        except Exception as e:
            print(f"[{self.App_name}] theme: {e}")

    def _launch_theme_settings(self) -> None:  #vers 1
        """App Settings: themes, colours, fonts, titlebar and gadget styles, shared by every tool."""
        try:
            from apps.utils.app_settings_system import AppSettings, SettingsDialog
            if self.app_settings is None:
                self.app_settings = AppSettings()
            dlg = SettingsDialog(self.app_settings, self)
            dlg.themeChanged.connect(lambda _t: (self._apply_theme(), self._refresh_titlebar_icons()))
            if dlg.exec():
                self._apply_theme()
                self._refresh_titlebar_icons()
        except Exception as e:
            QMessageBox.warning(self, "App Settings", f"Could not open App Settings:\n{e}")

    def _show_workshop_settings(self) -> None:  #vers 1
        """Hook: the tool's own settings; App Settings when it has none."""
        self._launch_theme_settings()

    def _titlebar_menu(self, menu) -> None:  #vers 1
        """Hook: the Menu drop-down."""
        menu.addAction("App Settings ...", self._launch_theme_settings)
        menu.addSeparator()
        menu.addAction("Close", self.close)

    def _toggle_maximize(self) -> None:  #vers 1
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _is_on_draggable_area(self, pos) -> bool:  #vers 1
        """A titlebar point (titlebar coordinates) that is not on a button."""
        tb = getattr(self, 'titlebar', None)
        if tb is None or not tb.rect().contains(pos):
            return False
        for w in tb.findChildren((QPushButton, QToolButton)):
            if w.isVisible() and w.geometry().contains(pos):
                return False
        return True

    def _get_resize_corner(self, pos):  #vers 1
        if self.isMaximized() or not self.standalone_mode or not self.isWindow():
            return None
        s, w, h = self.corner_size, self.width(), self.height()
        if pos.x() < s and pos.y() < s:
            return "top-left"
        if pos.x() > w - s and pos.y() < s:
            return "top-right"
        if pos.x() < s and pos.y() > h - s:
            return "bottom-left"
        if pos.x() > w - s and pos.y() > h - s:
            return "bottom-right"
        return None

    def _handle_corner_resize(self, gpos) -> None:  #vers 1
        d = gpos - self.drag_position
        g = self.initial_geometry
        mw, mh = self.minimumWidth() or 500, self.minimumHeight() or 360
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        if "left" in self.resize_corner:
            x, w = g.x() + d.x(), g.width() - d.x()
        else:
            w = g.width() + d.x()
        if "top" in self.resize_corner:
            y, h = g.y() + d.y(), g.height() - d.y()
        else:
            h = g.height() + d.y()
        if w >= mw and h >= mh:
            self.setGeometry(x, y, w, h)

    def _update_cursor(self, corner) -> None:  #vers 1
        shape = {"top-left": Qt.CursorShape.SizeFDiagCursor, "bottom-right": Qt.CursorShape.SizeFDiagCursor,
                 "top-right": Qt.CursorShape.SizeBDiagCursor, "bottom-left": Qt.CursorShape.SizeBDiagCursor}
        self.setCursor(shape.get(corner, Qt.CursorShape.ArrowCursor))

    def paintEvent(self, e) -> None:  #vers 1
        """Corner handles, COL style (methods/corner_handles.py)."""
        super().paintEvent(e)
        paint_corner_handles(self)

    def mousePressEvent(self, e) -> None:  #vers 1
        if e.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(e)
        pos = e.position().toPoint()
        self.resize_corner = self._get_resize_corner(pos)
        if self.resize_corner:
            self.resizing = True
            self.drag_position = e.globalPosition().toPoint()
            self.initial_geometry = self.geometry()
            e.accept()
            return
        tb = getattr(self, 'titlebar', None) if self.standalone_mode else None
        if tb is not None and tb.geometry().contains(pos) and self._is_on_draggable_area(tb.mapFromParent(pos)):
            h = self.windowHandle()
            if h:
                h.startSystemMove()                 # the compositor moves it (Wayland too)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e) -> None:  #vers 1
        if e.buttons() == Qt.MouseButton.LeftButton and self.resizing and self.resize_corner:
            self._handle_corner_resize(e.globalPosition().toPoint())
            e.accept()
            return
        if not e.buttons():
            corner = self._get_resize_corner(e.position().toPoint())
            if corner != self.hover_corner:
                self.hover_corner = corner
                self.update()
            self._update_cursor(corner)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e) -> None:  #vers 1
        if e.button() == Qt.MouseButton.LeftButton:
            self.dragging = self.resizing = False
            self.resize_corner = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e) -> None:  #vers 1
        tb = getattr(self, 'titlebar', None)
        pos = e.position().toPoint()
        if (e.button() == Qt.MouseButton.LeftButton and tb is not None and tb.geometry().contains(pos)
                and self._is_on_draggable_area(tb.mapFromParent(pos))):
            self._toggle_maximize()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)
