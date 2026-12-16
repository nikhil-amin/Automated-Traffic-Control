# Automated-Traffic-Control

A college project (2019) that sets traffic light green times from how busy a road looks on video. It measures how much of a marked road area is covered in lane 1's video, turns that into a green time of 15 to 60 seconds, and shows the signals counting down in a desktop window.

It is built with Python, OpenCV for the image work and PyQt5 for the window.

## What is real and what is simulated

- **Lane 1** is measured from video: a webcam, a video file, or the built-in synthetic demo.
- **Lanes 2 to 4** have no camera. Their readings are random numbers between 2% and 51%, marked "(simulated)" in the window and in the console.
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

This uses webcam 0. If no camera is found, the window says so and plays the synthetic demo video instead.

Other options:

```
python traffic-capacity-counting/main.py --source demo               # synthetic demo, no camera needed
python traffic-capacity-counting/main.py --source path/to/road.mp4   # your own video file (loops)
python traffic-capacity-counting/main.py --source 1                  # another camera
python traffic-capacity-counting/main.py --lanes 2                   # 1 to 4 lanes (default 4)
```

Any camera or video resolution works. Frames are resized to 640 by 480 before measuring. The road area is a fixed shape, drawn in yellow on the video. To measure a different road, change `AREA_PTS` in `traffic-capacity-counting/traffic_capacity.py`. Use a video you have the rights to, for example openly licensed traffic footage.

Close the window to stop the program.

## How the timing works

1. A worker thread reads lane 1's video and keeps only the newest reading, the share of the road area that is covered, in percent.
2. At the start of each cycle the window takes that reading, adds simulated readings for the other lanes, and gives each lane a green time: twice its reading in seconds. Anything under 30 seconds becomes 15 seconds, and anything over 60 seconds becomes 60.
3. Lanes go green one after another, counting down each second. When the last lane finishes, a new cycle is planned from fresh readings.

## Files

All code is in `traffic-capacity-counting/`:

- `main.py`: command-line options; starts the video reader and the window
- `traffic_capacity.py`: video sources (camera, file, synthetic demo) and the reader thread
- `pipeline.py`: the capacity measurement
- `traffic_light.py`: the green time rule and simulated lanes
- `GUI.py`, `GUI.ui`: the monitor window (Qt Designer layout)
- `image.qrc`, `image_rc.py`: images used by the window

## Tests

```
cd traffic-capacity-counting
python -m unittest
```

## Credits

The capacity measurement in this project started from creotiv's "Traffic capacity counting" example (object_detection_projects on GitHub, 2017). The webcam input, traffic light timing, threading and GUI were built on top of it for this project.
