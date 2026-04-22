# 🦾 OpenManipulator-X ROS 2 Humble Workspace

> **A professional, industry-standard ROS 2 integration workspace for the ROBOTIS OpenManipulator-X 4-DOF Robotic Arm.**

This repository contains the complete ecosystem required to operate, simulate, and teach the OpenManipulator-X using modern ROS 2 paradigms. It leverages the U2D2 hardware adapter, `ros2_control` frameworks, MoveIt 2 motion planning, and custom advanced teaching modules.

---

## 📑 Core Documentation Index
Please refer to the following specialized documentation files for deep-dives into specific areas:
1. **[RUNBOOK.md](./RUNBOOK.md)**: The comprehensive operations manual (Setup, Build, Launch, Architecture).
2. **[COMMON_ERRORS.md](./COMMON_ERRORS.md)**: Troubleshooting guide for hardware and software faults.
3. **[Problem1_Kinesthetic_Teaching.md](./Problem1_Kinesthetic_Teaching.md)**: Detailed documentation on the custom Lead-Through Programming module.

---

## 🏗️ Workspace Architecture

The workspace is modularized into several logical layers separating hardware communication, kinematics, and user applications:

*   **Hardware Interface Layer**: 
    *   `DynamixelSDK`: Core C++ libraries for RS-485 serial communication.
    *   `dynamixel_hardware_interface`: The `ros2_control` Resource Manager plugin that bridges abstract ROS commands to physical servo registers.
*   **Robot Description Layer**:
    *   `open_manipulator_x_description`: Contains the URDF, Xacro macros, collision meshes, and joint limits.
*   **Motion Planning Layer**:
    *   `open_manipulator_x_moveit_config`: Defines the SRDF, kinematics solvers (KDL), and MoveIt 2 pipelines.
*   **Application Layer**:
    *   `open_manipulator_x_teaching`: Custom module for kinesthetic recording and playback.
    *   `open_manipulator_x_gui` & `_teleop`: Standard user interfaces for manual control.

---

## 🚀 Quick Start (Production Hardware)

If your environment is already built and the physical arm is powered, use the following sequence to initialize the system.

### 1. Environmental Setup
It is critical to isolate your ROS network to prevent "Zombie Nodes" from crashing the hardware interface.
```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=42
```

### 2. Hardware Bringup (Terminal 1)
Locate your U2D2 port (`ls /dev/ttyUSB*`) and launch the base drivers.
```bash
ros2 launch open_manipulator_x_bringup hardware.launch.py port_name:=/dev/ttyUSB0 start_rviz:=false
```

### 3. Motion Planning Pipeline (Terminal 2)
Initialize the MoveIt 2 `move_group` server to handle inverse kinematics and collision checking.
```bash
ros2 launch open_manipulator_x_moveit_config move_group.launch.py use_sim:=false
```

### 4. Visualization & Control (Terminal 3)
Launch RViz to graphically interact with the robot.
```bash
ros2 launch open_manipulator_x_moveit_config moveit_rviz.launch.py
```

---

## 🛑 Emergency Stop & Clean Shutdown

To gracefully shut down the system and release the hardware ports:
1. Press `Ctrl+C` in all active terminals.
2. If the motors remain stiff or nodes refuse to die, execute the "Nuclear Cleanup" command:
   ```bash
   pkill -9 -f ros && pkill -9 -f rviz && pkill -9 -f move_group && pkill -9 -f control
   ```

---
*Maintained by: Autonomous Lab* | *Last Updated: April 2026*
