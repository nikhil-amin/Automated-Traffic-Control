"""Reads lane 1's video and measures how full its road area is.

The video can come from a webcam, a video file, or a built-in synthetic
demo. If no camera can be opened, the reader switches to the synthetic
demo and says so, instead of freezing.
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
    The number of cars rises and falls over about a minute, so lane 1's
    reading changes from cycle to cycle.
    """

    def __init__(self, fps=DEFAULT_FPS):
        self.fps = fps
        self.frame_number = 0
        self.far = np.array([392.0, 78.0])    # middle of the road's far end
        self.near = np.array([515.0, 418.0])  # middle of the road's near end

    def isOpened(self):
        return True

    def read(self):
        t = self.frame_number / self.fps
        self.frame_number += 1

        frame = np.full(SHAPE + (3,), (60, 110, 60), dtype=np.uint8)  # grass
        cv2.fillPoly(frame, [AREA_PTS], (120, 120, 120))  # road

        # Between 1 and 15 cars, changing slowly over a 60 second period
        cars = int(round(8 + 7 * math.sin(2 * math.pi * t / 60.0)))
        for i in range(cars):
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

        cv2.putText(frame, "SYNTHETIC DEMO", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        return True, frame

    def get(self, prop):
        if prop == cv2.CAP_PROP_FPS:
            return self.fps
        return 0

    def release(self):
        pass


def open_source(source):
    """Opens a source. Returns (capture, label), or (None, reason) if it fails."""
    if source == DEMO_SOURCE:
        return SyntheticSource(), "Lane 1: synthetic demo"

    if isinstance(source, int):
        cap = cv2.VideoCapture(source)
        if cap is None or not cap.isOpened():
            return None, "No camera found at index {}".format(source)
        cap.set(cv2.CAP_PROP_FPS, 24)
        return cap, "Lane 1: camera {}".format(source)

    if not os.path.isfile(source):
        return None, "Video file not found: {}".format(source)
    cap = cv2.VideoCapture(source)
    if cap is None or not cap.isOpened():
        return None, "Could not open video file: {}".format(source)
    return cap, "Lane 1: {}".format(os.path.basename(source))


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
    """Worker thread: reads frames and keeps the latest capacity and frame."""

    def __init__(self, source, stop_event=None):
        super(CapacityReader, self).__init__(name="capacity-reader", daemon=True)
        self.source = source
        self.stop_event = stop_event or threading.Event()
        self.capacity = Latest(0.0)        # latest lane 1 capacity, in percent
        self.frame = Latest(None)          # latest frame, with the road area outlined
        self.source_label = Latest("Lane 1: opening video...")
        self.message = Latest("")          # problems worth showing in the window
        self.pipeline = PipelineRunner(pipeline=[
            CapacityCounter(area_mask=make_area_mask())
        ])

    def stop(self):
        self.stop_event.set()

    def _switch_to_demo(self, reason):
        message = "{}. Showing the synthetic demo video instead.".format(reason)
        print("[Video] " + message)
        self.message.set(message)
        self.source_label.set("Lane 1: synthetic demo")
        return SyntheticSource()

    def measure(self, frame, frame_number):
        """Capacity of the road area in percent (0 to 100)."""
        self.pipeline.set_context({
            'frame': frame,
            'frame_number': frame_number,
        })
        context = self.pipeline.run()
        return round(float(context['capacity']) * 100, 2)

    def run(self):
        cap, label = open_source(self.source)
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
                        cap = self._switch_to_demo("The video stopped sending frames")
                        is_file, throttle, fps, failures = False, True, DEFAULT_FPS, 0
                    else:
                        time.sleep(0.05)
                    continue
                failures = 0
                frame_number += 1

                capacity = self.measure(frame, frame_number)
                self.capacity.set(capacity)

                shown = cv2.resize(frame, (SHAPE[1], SHAPE[0]), interpolation=cv2.INTER_AREA)
                cv2.polylines(shown, [AREA_PTS], True, (0, 255, 255), 2)
                self.frame.set(shown)

                now = time.monotonic()
                if now - last_print >= 1.0:
                    last_print = now
                    print("[{}] \t Frame: {} \t Lane 1 capacity: {}%".format(
                        datetime.datetime.now().strftime('%d-%m-%Y %I:%M:%S %p'), frame_number, capacity))

                if throttle:
                    delay = 1.0 / fps - (time.monotonic() - started)
                    if delay > 0:
                        self.stop_event.wait(delay)
        except Exception as e:  # keep the window alive and say what went wrong
            print("[Video] Error while reading video:", e)
            self.message.set("Video error: {}".format(e))
        finally:
            cap.release()
