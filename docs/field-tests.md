# Field tests summary

Summary of the tests run with the real iRobot Create 3 and the laptop mounted on it. The scripts are in [`field_tests/`](../field_tests/). Status labels: **validated** means tested on the real robot; **implemented** means the code exists and was tested only in part.

## Test area

- Real test circuit of about 4.1 m by 3.0 m, with three zones: a dinosaur room, a second room (Da Vinci) and a main room that joins them.
- Charging base at (−36, 68) cm, robot exit at (17, 68) cm, cylindrical column at (103, 80) cm with a 16 cm radius.
- The floor plan was measured by hand and corrected with the robot's bumper collisions over several passes.

## Results

| Test | Result | Status |
|---|---|---|
| Connection and battery | Robot connects over Bluetooth Low Energy | Validated |
| Infrared sensors | Distances read as expected; the sensors pick up ambient light noise in the second room (16–28 cm of error, so the obstacle threshold is 12 cm without the laptop and 14 cm with it) | Validated |
| Odometry and turns | A 360° turn with about 0.1° of error | Validated |
| Docking | 3 of 3 attempts from 2 m; attempts start from a waiting point 90 cm from the base | Validated |
| Camera object detection | About 10 cm of error at 1.5 m and 2 m | Validated |
| Reference round | Memorises each artwork by position and size | Validated |
| New object detection | Detects objects that were not in the reference | Validated |
| Missing artwork detection | Detects reference artworks that are no longer there | Validated |
| Full loop without the laptop | Completes the circuit without collisions | Validated |
| Full round with the laptop | Two rounds without collisions, both ending with docking | Validated |
| Intruder chase | Chase by segments with the 60 cm limit per segment | Implemented, tested on the real robot |
| Alerts and report | Photos, coordinates and round summary | Implemented |

## Known issues

- **Ambient light:** sunlight and bright lamps change the infrared readings near the second room.
- **Dark floor:** dark objects can be read as floor, which hides them. The fix excludes very dark tones from the floor model.
- **Camera and Bluetooth:** in one test the webcam stopped delivering frames and the Bluetooth connection dropped, interrupting the round. The cause is not confirmed and has not been reproduced.
- **Battery:** the laptop's battery limits how long a round with the camera can run.
- **Laptop position:** moving the webcam cover changes the camera's angle, so the height and tilt calibration must be repeated.

## Reproducing

1. Put the robot on its base with the laptop mounted and charged.
2. Check that no other application is connected to the robot over Bluetooth.
3. Run the memorisation round and one patrol round: `python main.py --visor`.
4. Change the artworks' positions, then run more rounds with the stored reference: `python main.py --solo-rondas --rondas 3`.
5. Read the alerts in Telegram and in the 3D viewer.
