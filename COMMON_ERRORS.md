# ⚠️ Common Errors & Troubleshooting Guide

This document acts as the first line of defense for diagnosing and resolving both hardware communication failures and software execution anomalies within the OpenManipulator-X workspace.

---

## 1. MoveIt Planning Failure: "Invalid Start State"

*   **Severity:** Medium
*   **Symptom:** The "Execute" button in RViz is greyed out. Terminal logs throw `[ompl]: Skipping invalid start state (invalid bounds)` and `Motion planning start tree could not be initialized!`.
*   **Root Cause:** The physical robot has been manually moved outside the strictly defined software safety limits specified in its URDF file. Because the starting position is deemed "illegal", MoveIt refuses to compute a path.
*   **Resolution Strategy:**
    1.  **Software Override:** We have widened the limits in `open_manipulator_x.urdf.xacro` (Joint 2 to `2.0` and Joint 3 to `-2.0`) to accommodate minor physical deviations.
    2.  **Hardware Intervention:** If the error persists, the arm is drastically out of bounds. Manually disable torque, move the arm to a safe, upright default posture, and restart the software.

---

## 2. Hardware Freeze: "SYNC_READ_FAIL"

*   **Severity:** High (Critical Communication Loss)
*   **Symptom:** The terminal is flooded with `[dynamixel_hardware_interface]: Communication Fail --> SYNC_READ_FAIL`. The robot in RViz collapses, and the physical arm stops responding to all commands.
*   **Root Cause:** The RS-485 serial communication bus between the U2D2 adapter and the daisy-chained Dynamixel motors has suffered a physical layer interruption.
*   **Resolution Strategy:**
    1.  **Power Verification:** Ensure the 12V SMPS power supply is firmly plugged into the wall and the robot.
    2.  **Bus Inspection:** Inspect the white 3-pin daisy-chain cables connecting each motor. A single loose connector will drop the entire bus.
    3.  **Adapter Reset:** Unplug the U2D2 USB adapter from the host PC, wait 3 seconds, and replug it. Run `ls /dev/ttyUSB*` to find the new port.

---

## 3. Launch Crash: "Controller Already Active" (Zombie Nodes)

*   **Severity:** High (Launch Blocker)
*   **Symptom:** Relaunching the hardware terminal immediately fails with `Controller already active` or `Could not configure`.
*   **Root Cause:** Orphaned processes (Zombie Nodes) from a previous, improperly closed session are still broadcasting on the ROS 2 DDS network. The new session detects them and refuses to start to prevent conflicting commands.
*   **Resolution Strategy:**
    Execute the Nuclear Cleanup command to forcefully sanitize the host machine of any lingering ROS-related processes:
    ```bash
    pkill -9 -f ros && pkill -9 -f rviz && pkill -9 -f move_group && pkill -9 -f control
    ```

---

## 4. Startup Failure: "Torque is enabled, cannot proceed"

*   **Severity:** Medium (Launch Blocker)
*   **Symptom:** The hardware launch command crashes immediately with a `std::runtime_error` stating that motor torque is already enabled.
*   **Root Cause:** The system was restarted without power-cycling the physical robot. The motors retained their active torque state, which conflicts with the hardware driver's default initialization safety checks.
*   **Resolution Strategy:**
    *   **Automated Fix:** The configuration file `open_manipulator_x_system.ros2_control.xacro` has been permanently patched with `<param name="disable_torque_at_init">true</param>`.
    *   **Manual Override:** If testing on an unpatched branch, simply unplug the 12V power supply for 5 seconds to wipe the motor's RAM, plug it back in, and launch.

---

## 5. MoveIt Execution Abort: "Catastrophic Failure"

*   **Severity:** Low (Algorithmic Limit)
*   **Symptom:** You click "Plan & Execute" in RViz. The arm does not move, and the log outputs `MoveGroupInterface::move() failed or timeout reached` followed by `Catastrophic failure`.
*   **Root Cause:** A generic catch-all error thrown by MoveIt when it cannot calculate a valid, collision-free trajectory from Point A to Point B within the default timeout.
*   **Resolution Strategy:**
    1.  Ensure the goal state is physically reachable without the arm colliding into its own base or the table.
    2.  Check if Error #1 ("Invalid Start State") is secretly blocking the planner.

---
*Maintained by: Autonomous Lab* | *Last Updated: April 2026*
