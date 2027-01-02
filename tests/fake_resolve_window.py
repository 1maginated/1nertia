"""A window built like Resolve's, as far as docking looks at it.

The class and object names are the ones Resolve Studio 21 reports. Commands come
in on stdin, one per line; each is answered with the state as one line of JSON.
Places are in physical pixels.
"""
import json
import os
import sys
import threading
import time

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow, QMenu, QPushButton, QSplitter,
                               QStackedWidget, QToolTip, QVBoxLayout, QWidget)

LATE_RAISES = []                 # ms after it was activated at which Resolve raises itself again


def _activation(window, event):
    if event.type() == QEvent.Type.ActivationChange and window.isActiveWindow():
        for ms in LATE_RAISES:
            QTimer.singleShot(ms, window.raise_)
    QMainWindow.changeEvent(window, event)


MainWindow = type("UiMainWindowImp", (QMainWindow,), {"changeEvent": _activation})
FusionPage = type("UiFusionPanelImp", (QWidget,), {})
Button = type("UiIconTextButton", (QPushButton,), {})
Splitter = type("Fusion::MultiSplitter", (QSplitter,), {})
PANELS = {"left": ("MediaPool", type("Fusion::MediaPoolView", (QWidget,), {})),
          "right": ("Metadata", type("Fusion::MetadataView", (QWidget,), {}))}


class Resolve(QObject):
    command = Signal(str)

    def __init__(self):
        super().__init__()
        self.win = MainWindow()
        self.win.setWindowTitle("Stand-in for Resolve")
        self.win.setStyleSheet("background:#28282e;color:#ccc")
        self.pages = QStackedWidget()
        self.win.setCentralWidget(self.pages)
        self.edit = QLabel("Edit page", alignment=Qt.AlignmentFlag.AlignCenter)
        self.pages.addWidget(self.edit)
        self.build()
        self.win.setGeometry(60, 60, 900, 560)
        self.win.show()
        self.menu = self.other = None
        self.command.connect(self.run)

    def build(self):
        self.fusion = FusionPage()
        self.buttons, self.panels = {}, {}
        bar, self.splitter = QHBoxLayout(), Splitter(Qt.Orientation.Horizontal)
        for side, (name, kind) in PANELS.items():
            button = Button(name, checkable=True, objectName="btnFusionToggle" + name)
            panel = kind()
            panel.setStyleSheet("background:#2f6f4f")
            panel.hide()
            button.toggled.connect(panel.setVisible)
            bar.addWidget(button)
            self.buttons[side], self.panels[side] = button, panel
        self.splitter.addWidget(self.panels["left"])
        self.splitter.addWidget(QLabel("Viewer", alignment=Qt.AlignmentFlag.AlignCenter))
        self.splitter.addWidget(self.panels["right"])
        self.splitter.setSizes([320, 400, 330])
        box = QVBoxLayout(self.fusion)
        box.addLayout(bar)
        box.addWidget(self.splitter, 1)
        self.pages.addWidget(self.fusion)
        self.pages.setCurrentWidget(self.fusion)

    def run(self, line):
        what, *args = line.split()
        if what == "page":
            self.pages.setCurrentWidget(self.edit if args[0] == "edit" else self.fusion)
        elif what == "toggle":
            self.buttons[args[0]].click()
        elif what == "sizes":
            self.splitter.setSizes([int(a) for a in args])
        elif what == "move":
            self.win.move(int(args[0]), int(args[1]))
        elif what == "busy":
            print("{}", flush=True)
            time.sleep(float(args[0]))
            return
        elif what == "rebuild":
            old, on = self.fusion, {side: b.isChecked() for side, b in self.buttons.items()}
            self.pages.removeWidget(old)
            old.deleteLater()
            self.build()
            for side, checked in on.items():
                self.buttons[side].setChecked(checked)
        elif what == "menu":
            self.menu = QMenu(self.win)
            for text in ("New", "Open", "Save"):
                self.menu.addAction(text)
            panel = self.panels[args[0]]
            self.menu.popup(panel.mapToGlobal(QPoint(20, 20)))
        elif what == "nomenu":
            self.menu.close()
        elif what == "tip":                      # what hovering a button does
            QToolTip.showText(self.fusion.mapToGlobal(QPoint(40, 60)), "A tooltip", self.fusion)
        elif what == "notip":
            QToolTip.hideText()
        elif what == "floater":                  # a tooltip of Resolve's own making
            self.other = QLabel("Hint", self.win, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
            self.other.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.other.move(self.fusion.mapToGlobal(QPoint(40, 60)))
            self.other.show()
            self.other.raise_()
        elif what == "nofloater":
            self.other.close()
        elif what == "raise":
            self.win.raise_()
        elif what == "late":
            LATE_RAISES[:] = [int(a) for a in args]
        elif what == "blink":                    # a layout pass that takes the panel away for a moment
            panel = self.panels[args[0]]
            panel.hide()
            QTimer.singleShot(int(args[1]), panel.show)
        elif what == "minimize":
            self.win.showMinimized()
        elif what == "restore":
            self.win.showNormal()
        elif what == "front":
            self.win.activateWindow()
        elif what == "quit":
            QApplication.quit()
        self.answer()

    def answer(self):
        state = {"hwnd": int(self.win.winId()), "menu": int(self.menu.winId()) if self.menu else 0}
        for side, panel in self.panels.items():
            scale, at = panel.devicePixelRatioF(), panel.mapTo(self.win, QPoint())
            state[side] = {"on": self.buttons[side].isChecked(),
                           "at": [round(at.x() * scale), round(at.y() * scale)],
                           "size": [round(panel.width() * scale), round(panel.height() * scale)]}
        print(json.dumps(state), flush=True)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    resolve = Resolve()

    def read():
        for line in sys.stdin:
            resolve.command.emit(line.strip())
        os._exit(0)

    threading.Thread(target=read, daemon=True).start()
    sys.exit(app.exec())
