# Professional Documentation: Kinesthetic Teaching (Record and Playback)

## 1. Overview
Kinesthetic Teaching (also known as Lead-Through Programming) is an advanced industrial robotics feature that allows non-programmers to teach a robot complex tasks. Instead of writing code, the human operator physically holds the robot arm, disables its motor torque, and guides it through a desired motion. The system records these physical movements and can flawlessly play them back on command.

This implementation for the OpenManipulator-X supports **dual-stream recording**, meaning it simultaneously tracks the 4-DOF arm movements and the 1-DOF gripper actions, replaying them in perfect synchronization.

---

## 2. System Requirements & Dependencies
To run this module, the following ROS 2 packages and interfaces are required:
*   `rclpy` (ROS 2 Python Client Library)
*   `sensor_msgs` (For `/joint_states` monitoring)
*   `control_msgs` (For `FollowJointTrajectory` and `GripperCommand` actions)
*   `trajectory_msgs` (For compiling playback paths)
*   `std_srvs` (For `SetBool` torque toggling)

---

## 3. Setup and Execution

### Step 1: Launch the Hardware Interface
The physical robot must be connected and communicating with the PC.
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=42

# Ensure you are targeting the correct USB port
ros2 launch open_manipulator_x_bringup hardware.launch.py port_name:=/dev/ttyUSB0 start_rviz:=false
```

### Step 2: Run the Kinesthetic Teaching Node
Open a **new terminal window** and start the interactive python script:
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=42

ros2 run open_manipulator_x_teaching kinesthetic_teaching
```

---

## 4. User Operations Manual

The script runs an interactive, zero-latency keyboard listener. Press the following keys to control the robot:

| Key | Action | Description |
| :--- | :--- | :--- |
| **`r`** | **RECORD** | Disables motor torque. The arm goes "limp". Physically guide the arm and manually open/close the gripper to teach the task. |
| **`s`** | **STOP** | Re-enables torque. The arm instantly freezes in place. The recording is finalized and saved in RAM. |
| **`p`** | **PLAY** | Initiates playback. The robot will first *safely home* to the exact starting position of the recording, then execute the path. |
| **`c`** | **CLEAR** | Erases the current recording from memory. |
| **`q`** | **QUIT** | Safely locks the arm (if limp) and terminates the program. |

---

## 5. System Architecture & Data Flow

The system operates on a **Multi-Threaded Event Loop** to ensure user inputs do not block vital ROS network communications.

### Component Interaction Flow:
1.  **Hardware -> Node**: The robot continuously publishes to `/joint_states` at 100Hz.
2.  **State Extraction**: The node filters this stream, extracting exact radians for `joint1` to `joint4` and `gripper_left_joint`.
3.  **Memory Storage**: When recording is active, a background thread samples this filtered data at a fixed **10Hz** rate and pushes it to an array.
4.  **Playback Dispatch**: Upon playback, the raw array is mathematically processed. The Arm data is sent to the `/arm_controller` Action Server, while a parallel thread monitors timing and sends asynchronous commands to the `/gripper_controller` Action Server.

---

## 6. Core Technical Implementations (The "Science")

To meet industry standards, raw data recording is not enough. The following algorithms are implemented to guarantee smooth, safe, and professional playback:

### A. Trajectory Smoothing (Moving Average Filter)
Human hands naturally shake, which creates micro-tremors in the recorded data. If played back raw, the robot motors will vibrate violently.
*   **The Fix**: The code passes the raw data through a 5-point moving average filter, mathematically smoothing out the human jitter before the controller ever sees it.

### B. Velocity Kinematics (Finite Difference)
Providing a controller with only position data results in jerky, stepping motions.
*   **The Fix**: The node uses Finite Difference Calculus (`Velocity = (Next_Position - Previous_Position) / (2 * Time_Delta)`) to calculate exactly how fast the hand was moving at every fraction of a second. The hardware's `spline` interpolator uses these velocities to blend the path fluidly.

### C. Safe Homing (Collision Avoidance)
The "Start Position Delta" is a major safety hazard. If a user records a path on a desk, but the robot is resting on the floor when `Play` is pressed, the arm will attempt to teleport to the desk at maximum speed, causing a crash.
*   **The Fix**: The script injects a "Homing Phase". It calculates a slow, 3-second trajectory from the *current* physical position to the *first recorded point*. The actual playback only begins once the arm safely arrives at the starting line.

### D. Concurrency (Threading)
Because ROS 2 relies on an event loop (`rclpy.spin`), blocking it to wait for keyboard input `input()` would freeze the robot.
*   **The Fix**: The Python `threading` and `termios/tty` libraries are used to spawn a daemon thread that captures raw keystrokes instantly without blocking the ROS 2 callbacks. Furthermore, gripper playback runs on its own thread so it does not block the arm's trajectory execution.

---

## 7. Current Limitations & Future Scope

While highly functional, this implementation can be expanded for production environments:
1.  **Volatile Memory**: Currently, recordings are stored in RAM. **Future Scope**: Implement CSV or YAML file exporting to save taught paths permanently.
2.  **Fixed Sampling Rate**: The recording happens at a hardcoded 10Hz. **Future Scope**: Allow dynamic sampling rates passed as ROS 2 parameters.
3.  **Obstacle Avoidance**: The Safe Homing phase uses direct joint-space interpolation. **Future Scope**: Integrate MoveIt2's collision checking during the homing phase to avoid external obstacles.
