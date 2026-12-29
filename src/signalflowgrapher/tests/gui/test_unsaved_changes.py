from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from signalflowgrapher.gui.main_window import MainWindow
from signalflowgrapher.tests.gui.harness import Harness


Button = QMessageBox.StandardButton


class TestUnsavedChanges(TestCase):
    def setUp(self):
        self.h = Harness()
        self.window = MainWindow(self.h.field, QWidget(), self.h.controller,
                                 self.h.io, self.h.command_handler)
        self.h.double_click(100, 100)

    def tearDown(self):
        self.h.command_handler.reset()
        self.window.close()
        self.h.close()

    def choose(self, answer):
        return patch.object(QMessageBox, "question", return_value=answer)

    def test_save_before_new(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "graph.sfg")
            with self.choose(Button.Save), \
                    patch.object(QFileDialog, "getSaveFileName",
                                 return_value=(path, "")):
                self.window._ui.action_new.trigger()
            self.assertEqual(len(self.h.nodes), 0)
            self.h.io.load_graph(path)
            self.assertEqual(len(self.h.nodes), 1)

    def test_cancel_save_as_stops_open(self):
        with self.choose(Button.Save), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=("", "")), \
                patch.object(QFileDialog, "getOpenFileName") as choose:
            self.window._ui.action_open.trigger()
        choose.assert_not_called()
        self.assertTrue(self.h.command_handler.can_undo.get())

    def test_failed_save_stops_close(self):
        event = QCloseEvent()
        with self.choose(Button.Save), \
                patch.object(QFileDialog, "getSaveFileName",
                             return_value=("graph.sfg", "")), \
                patch.object(self.h.io, "save_graph", side_effect=OSError), \
                patch.object(QMessageBox, "critical") as error:
            self.window.closeEvent(event)
        error.assert_called_once()
        self.assertFalse(event.isAccepted())
        self.assertTrue(self.h.command_handler.can_undo.get())

    def test_cancel_and_discard(self):
        for answer in (Button.Cancel, Button.Discard):
            event = QCloseEvent()
            with self.choose(answer), \
                    patch.object(self.h.io, "save_graph") as save:
                self.window.closeEvent(event)
            save.assert_not_called()
            self.assertEqual(event.isAccepted(), answer == Button.Discard)
