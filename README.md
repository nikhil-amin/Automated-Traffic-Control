# Automated-Traffic-Control

A college project (2019) that sets traffic light green times from how busy a road looks on video. Each of the four lanes has its own camera or video. For every lane it measures how much of a marked road area is covered, turns that into a green time of 15 to 60 seconds, and shows the signals counting down in a desktop window.

It is built with Python, OpenCV for the image work and PyQt5 for the window.

## Where the readings come from

- **Every lane is measured from its own video source**: a webcam, a video file, or that lane's built-in synthetic demo scene. All four go through the same measurement, and no reading is made up.
- By default lane 1 uses webcam 0 and lanes 2 to 4 use their demo scenes. The demo scenes are drawn by the program (grey road, boxes as cars) and each lane has its own traffic pattern: lane 2 is mostly quiet, lane 3 mostly busy, and lanes 1 and 4 rise and fall at different times. Each scene is labelled "SYNTHETIC DEMO - LANE n" so it can't be mistaken for real footage.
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

This measures lane 1 from webcam 0 and lanes 2 to 4 from their demo scenes. If the webcam can't be opened, lane 1 switches to its own demo scene and the window says so at the bottom.

Each lane takes its own source with `--source` (or `--lane1`), `--lane2`, `--lane3` and `--lane4`. A source is a camera number (`0`, `1`, ...), a path to a video file, or `demo`.

```
python traffic-capacity-counting/main.py --source demo                    # all four lanes from demo scenes, no camera needed
python traffic-capacity-counting/main.py --lane2 north.mp4 --lane3 east.mp4 --lane4 south.mp4
python traffic-capacity-counting/main.py --source 0 --lane2 1             # two cameras: lanes 1 and 2
python traffic-capacity-counting/main.py --lanes 2                        # run only lanes 1 and 2 (1 to 4, default 4)
```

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
