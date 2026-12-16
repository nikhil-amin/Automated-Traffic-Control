"""Reads one lane's video and measures how full its road area is.

Each lane gets its own CapacityReader, running in its own thread. The video
can come from a webcam, a video file, or a built-in synthetic demo scene.
If a camera can't be opened, that lane switches to its synthetic demo and
says so, instead of freezing.
"""
import datetime
import math
import os
import threading
import time

import cv2
import numpy as np

from pipeline import (
    PipelineRunner,
    CapacityCounter
)

cv2.ocl.setUseOpenCL(False)

SHAPE = (480, 640)  # HxW that the road area below is drawn for
AREA_PTS = np.array([[390, 416], [343, 73], [441, 83], [640, 336], [640, 420]])

DEMO_SOURCE = "demo"
DEFAULT_FPS = 25.0
CAMERA_READ_RETRIES = 30  # failed reads in a row before giving up on a camera
MEASURE_INTERVAL_S = 0.2  # measure about 5 times a second; frames still show at full speed
PRINT_INTERVAL_S = 5.0  # how often each lane prints its reading to the console

# Traffic pattern of each lane's synthetic demo scene, so the lanes differ:
# (average cars, swing in cars, seconds per busy/quiet wave, wave start)
DEMO_TRAFFIC = {
    1: (8, 7, 60.0, 0.00),   # swings between quiet and very busy
    2: (4, 3, 45.0, 0.25),   # mostly quiet
    3: (12, 3, 75.0, 0.50),  # mostly busy
    4: (7, 6, 50.0, 0.75),   # middling, out of step with lane 1
}


def make_area_mask():
    """White inside the road area, black outside, at SHAPE size."""
    base = np.zeros(SHAPE + (3,), dtype='uint8')
    return cv2.fillPoly(base, [AREA_PTS], (255, 255, 255))[:, :, 0]


def parse_source(text):
    """'demo', a camera number like '0', or a path to a video file."""
    text = str(text).strip()
    if text.lower() == DEMO_SOURCE:
        return DEMO_SOURCE
    if text.isdigit():
        return int(text)
    return text


class SyntheticSource(object):
    """Draws a simple, clearly artificial road scene with moving boxes as cars.

    It lets the app run from a fresh clone with no camera and no video file.
    Each lane has its own traffic pattern (see DEMO_TRAFFIC): the number of
    cars rises and falls over time, so each lane's reading changes from
    cycle to cycle and differs from the other lanes.
    """

    def __init__(self, lane=1, fps=DEFAULT_FPS):
        self.lane = lane
        self.fps = fps
        self.frame_number = 0
        self.average, self.swing, self.period, self.phase = DEMO_TRAFFIC.get(lane, DEMO_TRAFFIC[1])
        self.far = np.array([392.0, 78.0])    # middle of the road's far end
        self.near = np.array([515.0, 418.0])  # middle of the road's near end

    def isOpened(self):
        return True

    def cars_at(self, t):
        """How many cars are on the road t seconds into the demo (1 to 15)."""
        wave = math.sin(2 * math.pi * (t / self.period + self.phase))
        return max(1, min(15, int(round(self.average + self.swing * wave))))

    def read(self):
        t = self.frame_number / self.fps
        self.frame_number += 1

        frame = np.full(SHAPE + (3,), (60, 110, 60), dtype=np.uint8)  # grass
        cv2.fillPoly(frame, [AREA_PTS], (120, 120, 120))  # road

        for i in range(self.cars_at(t)):
            progress = (t * 0.06 + i / 15.0) % 1.0  # 0 = far end, 1 = near end
            centre = self.far + (self.near - self.far) * progress
            side = -1 if i % 2 else 1
            centre = centre + np.array([side * (15 + 45 * progress), 0])
            half_w = int(10 + 30 * progress)
            half_h = int(6 + 18 * progress)
            x, y = int(centre[0]), int(centre[1])
            cv2.rectangle(frame, (x - half_w, y - half_h), (x + half_w, y + half_h), (40, 40, 160), -1)
            cv2.rectangle(frame, (x - half_w // 2, y - half_h // 2), (x + half_w // 2, y), (200, 200, 200), -1)
            cv2.rectangle(frame, (x - half_w, y + half_h // 2), (x + half_w, y + half_h), (20, 20, 20), -1)

        cv2.putText(frame, "SYNTHETIC DEMO - LANE {}".format(self.lane), (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        return True, frame

    def get(self, prop):
        if prop == cv2.CAP_PROP_FPS:
            return self.fps
        return 0

    def release(self):
        pass


def open_source(source, lane=1):
    """Opens a lane's source. Returns (capture, label), or (None, reason) if it fails."""
    if source == DEMO_SOURCE:
        return SyntheticSource(lane), "Lane {}: synthetic demo".format(lane)

    if isinstance(source, int):
        cap = cv2.VideoCapture(source)
        if cap is None or not cap.isOpened():
            return None, "Lane {}: no camera found at index {}".format(lane, source)
        cap.set(cv2.CAP_PROP_FPS, 24)
        return cap, "Lane {}: camera {}".format(lane, source)

    if not os.path.isfile(source):
        return None, "Lane {}: video file not found: {}".format(lane, source)
    cap = cv2.VideoCapture(source)
    if cap is None or not cap.isOpened():
        return None, "Lane {}: could not open video file: {}".format(lane, source)
    return cap, "Lane {}: {}".format(lane, os.path.basename(source))


class Latest(object):
    """Holds only the newest value, so nothing piles up in memory."""

    def __init__(self, value=None):
        self._lock = threading.Lock()
        self._value = value

    def set(self, value):
        with self._lock:
            self._value = value

    def get(self):
        with self._lock:
            return self._value


class CapacityReader(threading.Thread):
    """Worker thread for one lane: reads frames and keeps the latest capacity and frame."""

    def __init__(self, source, stop_event=None, lane=1):
        super(CapacityReader, self).__init__(name="capacity-reader-lane-{}".format(lane), daemon=True)
        self.source = source
        self.lane = lane
        self.stop_event = stop_event or threading.Event()
        self.capacity = Latest(None)       # latest capacity in percent, None until the first reading
        self.frame = Latest(None)          # latest frame, with the road area outlined
        self.source_label = Latest("Lane {}: opening video...".format(lane))
        self.message = Latest("")          # problems worth showing in the window
        self.pipeline = PipelineRunner(pipeline=[
            CapacityCounter(area_mask=make_area_mask())
        ])

    def stop(self):
        self.stop_event.set()

    def _switch_to_demo(self, reason):
        message = "{}. Showing lane {}'s synthetic demo video instead.".format(reason, self.lane)
        print("[Video] " + message)
        self.message.set(message)
        self.source_label.set("Lane {}: synthetic demo".format(self.lane))
        return SyntheticSource(self.lane)

    def measure(self, frame, frame_number):
        """Capacity of the road area in percent (0 to 100)."""
        self.pipeline.set_context({
            'frame': frame,
            'frame_number': frame_number,
        })
        context = self.pipeline.run()
        return round(float(context['capacity']) * 100, 2)

    def run(self):
        cap, label = open_source(self.source, self.lane)
        if cap is None:
            cap = self._switch_to_demo(label)
        else:
            self.source_label.set(label)
            print("[Video] " + label)

        is_file = isinstance(self.source, str) and self.source != DEMO_SOURCE
        fps = cap.get(cv2.CAP_PROP_FPS) or DEFAULT_FPS
        if fps <= 0 or fps > 120:
            fps = DEFAULT_FPS
        # Cameras set their own pace; files and the demo are slowed to real time
        throttle = isinstance(cap, SyntheticSource) or is_file
        frame_number = -1
        failures = 0
        last_print = 0.0
        last_measure = None

        try:
            while not self.stop_event.is_set():
                started = time.monotonic()
                ok, frame = cap.read()

                if (not ok or frame is None) and is_file:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop the video
                    ok, frame = cap.read()

                if not ok or frame is None:
                    failures += 1
                    if failures >= CAMERA_READ_RETRIES:
                        cap.release()
                        cap = self._switch_to_demo("Lane {}'s video stopped sending frames".format(self.lane))
                        is_file, throttle, fps, failures = False, True, DEFAULT_FPS, 0
                    else:
                        time.sleep(0.05)
                    continue
                failures = 0
                frame_number += 1

                # Four lanes measured at full frame rate would keep a whole
                # CPU core busy, and the timing only needs a fresh reading
                # at the start of each cycle, so measure a few times a second.
                now = time.monotonic()
                if last_measure is None or now - last_measure >= MEASURE_INTERVAL_S:
                    last_measure = now
                    self.capacity.set(self.measure(frame, frame_number))

                shown = cv2.resize(frame, (SHAPE[1], SHAPE[0]), interpolation=cv2.INTER_AREA)
                cv2.polylines(shown, [AREA_PTS], True, (0, 255, 255), 2)
                self.frame.set(shown)

                if now - last_print >= PRINT_INTERVAL_S:
                    last_print = now
                    print("[{}] \t Lane {} \t Frame: {} \t Capacity: {}%".format(
                        datetime.datetime.now().strftime('%d-%m-%Y %I:%M:%S %p'),
                        self.lane, frame_number, self.capacity.get()))

                if throttle:
                    delay = 1.0 / fps - (time.monotonic() - started)
                    if delay > 0:
                        self.stop_event.wait(delay)
        except Exception as e:  # keep the window alive and say what went wrong
            print("[Video] Lane {}: error while reading video: {}".format(self.lane, e))
            self.message.set("Lane {} video error: {}".format(self.lane, e))
        finally:
            cap.release()
