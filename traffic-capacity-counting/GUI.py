"""The monitor window. It runs on the main thread and never waits on the video."""
import os

import cv2
from PyQt5 import uic, QtWidgets, QtCore, QtGui

import image_rc  # noqa: F401  (registers the images used in GUI.ui)
from traffic_light import MAX_LANES, plan_cycle

HERE = os.path.dirname(os.path.abspath(__file__))
Ui_MainWindow, QtBaseClass = uic.loadUiType(os.path.join(HERE, 'GUI.ui'))  # Loading GUI layout

FRAME_INTERVAL_MS = 40  # how often the camera picture is refreshed
FIRST_READING_WAIT_S = 5  # longest wait for lane 1's first reading before the first cycle


class OwnImageWidget(QtWidgets.QWidget):

    def __init__(self, parent=None):
        super(OwnImageWidget, self).__init__(parent)
        self.image = None

    def setImage(self, image):
        self.image = image
        sz = image.size()
        self.setMinimumSize(sz)
        self.update()

    def paintEvent(self, event):
        qp = QtGui.QPainter()
        qp.begin(self)
        if self.image:
            qp.drawImage(QtCore.QPoint(0, 0), self.image)
        qp.end()


class MyApp(QtWidgets.QMainWindow):

    def __init__(self, reader, number_of_lanes):
        super(MyApp, self).__init__()
        self.reader = reader
        self.number_of_lanes = number_of_lanes
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        # One row of widgets per lane, in lane order
        self.capacity_boxes = [self.ui.lineEdit_c1, self.ui.lineEdit_c2, self.ui.lineEdit_c3, self.ui.lineEdit_c4]
        self.timer_boxes = [self.ui.lineEdit_t1, self.ui.lineEdit_t2, self.ui.lineEdit_t3, self.ui.lineEdit_t4]
        self.status_boxes = [self.ui.lineEdit_s1, self.ui.lineEdit_s2, self.ui.lineEdit_s3, self.ui.lineEdit_s4]
        self.camera_labels = [self.ui.pushButton_start, self.ui.pushButton_start_4,
                              self.ui.pushButton_start_3, self.ui.pushButton_start_2]

        for lane in range(1, MAX_LANES):
            if lane < number_of_lanes:
                self.camera_labels[lane].setText("Lane {}: simulated reading".format(lane + 1))
            else:
                self.camera_labels[lane].setText("Lane {}: not used".format(lane + 1))
        for lane in range(number_of_lanes, MAX_LANES):
            self.capacity_boxes[lane].setText("-NA-")
            self.timer_boxes[lane].setText("0")
            self.status_boxes[lane].setText("-")

        self.window_width = self.ui.ImgWidget.frameSize().width()
        self.window_height = self.ui.ImgWidget.frameSize().height()
        self.ImgWidget = OwnImageWidget(self.ui.ImgWidget)

        # Countdown state for the current cycle. The first cycle starts once
        # lane 1 has a reading, so it isn't planned from an empty value.
        self.times = []
        self.current_lane = 0
        self.time_left = 0
        self.waited = 0
        for lane in range(number_of_lanes):
            self.status_boxes[lane].setText("Waiting")

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.timeOut)
        self.timer.start(1000)

        # Created once; it only reads the newest frame and never blocks
        self._updateTimer = QtCore.QTimer(self)
        self._updateTimer.timeout.connect(self.update_frame)
        self._updateTimer.start(FRAME_INTERVAL_MS)

    def start_cycle(self):
        """Plans green times for every lane from the newest readings."""
        capacities, self.times = plan_cycle(self.reader.capacity.get() or 0.0, self.number_of_lanes)
        for lane, (capacity, seconds) in enumerate(zip(capacities, self.times)):
            text = str(capacity) if lane == 0 else "{} (simulated)".format(capacity)
            self.capacity_boxes[lane].setText(text)
            self.timer_boxes[lane].setText(str(seconds))
        self.current_lane = 0
        self.time_left = self.times[0]
        self.show_lights()

    def show_lights(self):
        for lane in range(self.number_of_lanes):
            self.status_boxes[lane].setText("Green" if lane == self.current_lane else "Red")
        self.timer_boxes[self.current_lane].setText(str(self.time_left))

    # timer countdowns, once a second
    def timeOut(self):
        if not self.times:
            if self.reader.frame.get() is None and self.waited < FIRST_READING_WAIT_S:
                self.waited += 1
                return
            self.start_cycle()
            return

        self.time_left -= 1
        if self.time_left <= 0:
            self.timer_boxes[self.current_lane].setText("0")
            self.current_lane += 1
            if self.current_lane >= self.number_of_lanes:
                self.start_cycle()
                return
            self.time_left = self.times[self.current_lane]
        self.show_lights()

    # Camera display
    def update_frame(self):
        self.ui.pushButton_start.setText(self.reader.source_label.get())
        message = self.reader.message.get()
        if message and self.statusBar().currentMessage() != message:
            self.statusBar().showMessage(message)

        img = self.reader.frame.get()
        if img is None:
            return

        img_height, img_width, img_colors = img.shape
        scale_w = float(self.window_width) / float(img_width)
        scale_h = float(self.window_height) / float(img_height)
        scale = min([scale_w, scale_h])

        if scale == 0:
            scale = 1

        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        height, width, bpc = img.shape
        bpl = bpc * width
        image = QtGui.QImage(img.data, width, height, bpl, QtGui.QImage.Format_RGB888).copy()
        self.ImgWidget.setImage(image)

    def closeEvent(self, event):
        self.reader.stop()
        super(MyApp, self).closeEvent(event)


def GUI(reader, number_of_lanes, argv):
    """Runs the window on the calling (main) thread until it is closed."""
    app = QtWidgets.QApplication(argv)
    window = MyApp(reader, number_of_lanes)
    window.show()
    return app.exec_()
