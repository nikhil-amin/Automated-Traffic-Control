# Automated-Traffic-Control

A college project (2019) that sets traffic light green times from how busy a road looks on video. Each of the four lanes has its own camera or video. For every lane it measures how much of a marked road area is covered, turns that into a green time of 15 to 60 seconds, and shows the signals counting down in a desktop window.

It is built with Python, OpenCV for the image work and PyQt5 for the window.

## Where the readings come from

- **Every lane is measured from its own video source**: a webcam, a video file, or that lane's built-in synthetic demo scene. All four go through the same measurement, and no reading is made up.
- By default each lane uses its own camera: lane 1 camera 0, lane 2 camera 1, lane 3 camera 2 and lane 4 camera 3. Any lane whose camera isn't connected shows its demo scene instead, so the program works with four cameras, one camera or none at all.
- You can switch any lane between its camera (or video file) and its demo scene while the program runs, by clicking the lane's name under its video. The name is green on a camera or video and orange on the demo scene.
- The demo scenes are drawn by the program (grey road, boxes as cars) and each lane has its own traffic pattern: lane 2 is mostly quiet, lane 3 mostly busy, and lanes 1 and 4 rise and fall at different times. Each scene is labelled "SYNTHETIC DEMO - LANE n" so it can't be mistaken for real footage.
- The measurement counts edges inside the road area, so it reacts to any texture (shadows, road markings), not only to cars. Treat it as a demo of adaptive timing, not a car counter.

## Requirements

- Python 3.12 or newer (tested with Python 3.13 on Linux)
- The packages in `requirements.txt`: numpy, opencv-python-headless and PyQt5

## Setup

```
git clone https://github.com/nikhil-amin/Automated-Traffic-Control.git
cd Automated-Traffic-Control
python -m venv .venv
```

Activate the virtual environment:

- Windows: `.venv\Scripts\activate`
- macOS or Linux: `source .venv/bin/activate`

Then install the packages:

```
pip install -r requirements.txt
```

## Run

From the repository folder:

```
python traffic-capacity-counting/main.py
```

Each lane tries its camera (cameras 0 to 3, one per lane). On a laptop with one webcam, lane 1 shows the webcam and lanes 2 to 4 show their demo scenes, and the window says at the bottom which cameras weren't found. If a camera is unplugged while the program runs, that lane switches to its demo scene.

Some laptops have a second built-in camera, such as a face sign-in camera, that shows up as camera 1. If lane 2 shows a picture you don't want, click its name to switch it to the demo scene, or start with `--lane2 demo`.

To switch a lane, click its name under its video:

- On a camera or video file (green), a click switches it to the demo scene.
- On the demo scene (orange), a click tries the camera or video file again, for example after you plug a camera in. If it still isn't there, the lane stays on the demo scene and the window says so.

Each lane takes its own source with `--source` (or `--lane1`), `--lane2`, `--lane3` and `--lane4`. A source is a camera number (`0`, `1`, ...), a path to a video file, or `demo`.

```
python traffic-capacity-counting/main.py --demo                          # every lane starts on its demo scene
python traffic-capacity-counting/main.py --lane2 north.mp4 --lane3 east.mp4 --lane4 south.mp4
python traffic-capacity-counting/main.py --lane2 demo                     # lane 2 is always its demo scene
python traffic-capacity-counting/main.py --lanes 2                        # run only lanes 1 and 2 (1 to 4, default 4)
```

A lane set to `demo` has nothing to switch to, so clicking its name only explains that.

Video files loop when they reach the end. One camera can feed only one lane, so the program stops with a message if the same camera number is given to two lanes, or if a video file doesn't exist. Run `python traffic-capacity-counting/main.py --help` to see every option.

Any camera or video resolution works. Frames are resized to 640 by 480 before measuring. The road area is a fixed shape, drawn in yellow on each lane's video, and it is the same for every lane. Point each camera, or pick each video, so the road fills that shape. To measure a different road, change `AREA_PTS` in `traffic-capacity-counting/traffic_capacity.py`. Use a video you have the rights to, for example openly licensed traffic footage.

Close the window to stop the program.

## How the timing works

1. Each lane has its own worker thread. It reads that lane's video, measures it about five times a second and keeps only the newest reading: the share of the road area that is covered, in percent.
2. At the start of each cycle the window takes every lane's newest reading and gives each lane a green time: twice its reading in seconds. Anything under 30 seconds becomes 15 seconds, and anything over 60 seconds becomes 60.
3. Lanes go green one after another, counting down each second. When the last lane finishes, a new cycle is planned from fresh readings.

## Files

All code is in `traffic-capacity-counting/`:

- `main.py`: command-line options; starts one video reader per lane and the window
- `traffic_capacity.py`: video sources (camera, file, each lane's synthetic demo scene) and the reader thread
- `pipeline.py`: the capacity measurement
- `traffic_light.py`: the green time rule
- `GUI.py`, `GUI.ui`: the monitor window (Qt Designer layout)
- `image.qrc`, `image_rc.py`: images used by the window

## Tests

```
cd traffic-capacity-counting
python -m unittest
```

## Credits

The capacity measurement in this project started from creotiv's "Traffic capacity counting" example (object_detection_projects on GitHub, 2017). The webcam input, traffic light timing, threading and GUI were built on top of it for this project.
