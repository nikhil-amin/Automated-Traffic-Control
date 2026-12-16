"""The monitor window. It runs on the main thread and never waits on the video."""
import os

import cv2
from PyQt5 import uic, QtWidgets, QtCore, QtGui

import image_rc  # noqa: F401  (registers the images used in GUI.ui)
from traffic_light import MAX_LANES, plan_cycle

HERE = os.path.dirname(os.path.abspath(__file__))
Ui_MainWindow, QtBaseClass = uic.loadUiType(os.path.join(HERE, 'GUI.ui'))  # Loading GUI layout

FRAME_INTERVAL_MS = 40  # how often the camera pictures are refreshed
FIRST_READING_WAIT_S = 5  # longest wait for every lane's first reading before the first cycle
DEMO_LABEL_COLOUR = "rgb(255, 140, 0)"  # lane name colour while a lane shows its demo scene
SWITCH_HINT = "Click a lane's name to switch it between its camera or video and its demo scene."


def to_qimage(frame, max_width, max_height):
    """An OpenCV (BGR) frame scaled to fit max_width x max_height, as a QImage."""
    img_height, img_width = frame.shape[:2]
    scale = min(float(max_width) / img_width, float(max_height) / img_height)
    if scale <= 0:
        scale = 1
    img = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    height, width, bpc = img.shape
    return QtGui.QImage(img.data, width, height, bpc * width, QtGui.QImage.Format_RGB888).copy()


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

    def __init__(self, readers):
        super(MyApp, self).__init__()
        self.readers = readers  # one CapacityReader per lane, in lane order
        self.number_of_lanes = len(readers)
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        # One row of widgets per lane, in lane order
        self.capacity_boxes = [self.ui.lineEdit_c1, self.ui.lineEdit_c2, self.ui.lineEdit_c3, self.ui.lineEdit_c4]
        self.timer_boxes = [self.ui.lineEdit_t1, self.ui.lineEdit_t2, self.ui.lineEdit_t3, self.ui.lineEdit_t4]
        self.status_boxes = [self.ui.lineEdit_s1, self.ui.lineEdit_s2, self.ui.lineEdit_s3, self.ui.lineEdit_s4]
        self.camera_labels = [self.ui.pushButton_start, self.ui.pushButton_start_4,
                              self.ui.pushButton_start_3, self.ui.pushButton_start_2]

        # Each lane's video picture. Lane 1 draws into its own widget; lanes
        # 2 to 4 replace the "no video" picture in their corner of the window.
        self.ImgWidget = OwnImageWidget(self.ui.ImgWidget)
        self.video_size = (self.ui.ImgWidget.frameSize().width(), self.ui.ImgWidget.frameSize().height())
        self.video_labels = [None, self.ui.label_14, self.ui.label_15, self.ui.label_13]
        for label in self.video_labels[1:]:
            label.setAlignment(QtCore.Qt.AlignCenter)

        # Lane names in use are buttons that switch the lane between its own
        # source and its demo scene: green on a camera or video, orange on the
        # demo. Unused lanes keep the red label.
        self.live_style = self.camera_labels[0].styleSheet()
        self.demo_style = self.live_style.replace("rgb(0, 255, 0)", DEMO_LABEL_COLOUR)
        self.shown_on_demo = [None] * MAX_LANES
        for lane in range(self.number_of_lanes):
            button = self.camera_labels[lane]
            button.setToolTip("Switch lane {} between its camera or video and its demo scene".format(lane + 1))
            button.setCursor(QtCore.Qt.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, lane=lane: self.toggle_lane(lane))
        self.statusBar().showMessage(SWITCH_HINT)
        for lane in range(self.number_of_lanes, MAX_LANES):
            self.camera_labels[lane].setText("Lane {}: not used".format(lane + 1))
            self.capacity_boxes[lane].setText("-NA-")
            self.timer_boxes[lane].setText("0")
            self.status_boxes[lane].setText("-")

        # Countdown state for the current cycle. The first cycle starts once
        # every lane has a reading, so it isn't planned from empty values.
        self.times = []
        self.current_lane = 0
        self.time_left = 0
        self.waited = 0
        for lane in range(self.number_of_lanes):
            self.status_boxes[lane].setText("Waiting")

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.timeOut)
        self.timer.start(1000)

        # Created once; it only reads the newest frames and never blocks
        self._updateTimer = QtCore.QTimer(self)
        self._updateTimer.timeout.connect(self.update_frame)
        self._updateTimer.start(FRAME_INTERVAL_MS)

    def toggle_lane(self, lane):
        """Switches one lane between its own source and its demo scene."""
        reader = self.readers[lane]
        reader.message.set("")  # so the result of this switch is shown even if it repeats
        reader._shown_message = None
        target = reader.toggle()
        if reader.has_live_source:
            what = "its demo scene" if target == "demo" else "its camera or video"
            self.statusBar().showMessage("Lane {}: switching to {}...".format(lane + 1, what))

    def readings(self):
        """The newest measured reading of each lane, in percent."""
        return [reader.capacity.get() for reader in self.readers]

    def start_cycle(self):
        """Plans green times for every lane from each lane's newest reading."""
        capacities, self.times = plan_cycle(self.readings())
        for lane, (capacity, seconds) in enumerate(zip(capacities, self.times)):
            self.capacity_boxes[lane].setText(str(capacity))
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
            waiting = any(reading is None for reading in self.readings())
            if waiting and self.waited < FIRST_READING_WAIT_S:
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
        for lane, reader in enumerate(self.readers):
            self.camera_labels[lane].setText(reader.source_label.get())
            on_demo = reader.on_demo()
            if on_demo != self.shown_on_demo[lane]:
                self.shown_on_demo[lane] = on_demo
                self.camera_labels[lane].setStyleSheet(self.demo_style if on_demo else self.live_style)

            message = reader.message.get()
            if message and message != getattr(reader, "_shown_message", None):
                reader._shown_message = message
                if reader.on_demo() and reader.has_live_source and message.endswith("instead."):
                    message += " Click the lane's name to try again."
                self.statusBar().showMessage(message)

            frame = reader.frame.get()
            if frame is None:
                continue
            if lane == 0:
                self.ImgWidget.setImage(to_qimage(frame, *self.video_size))
            else:
                label = self.video_labels[lane]
                label.setPixmap(QtGui.QPixmap.fromImage(to_qimage(frame, label.width(), label.height())))

    def closeEvent(self, event):
        for reader in self.readers:
            reader.stop()
        super(MyApp, self).closeEvent(event)


def GUI(readers, argv):
    """Runs the window on the calling (main) thread until it is closed."""
    app = QtWidgets.QApplication(argv)
    window = MyApp(readers)
    window.show()
    return app.exec_()
