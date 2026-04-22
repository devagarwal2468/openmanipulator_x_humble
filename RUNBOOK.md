# 📖 Operations Runbook: OpenManipulator-X

**Platform:** ROS 2 Humble Hawksbill | **OS:** Ubuntu 22.04 LTS | **Hardware:** ROBOTIS U2D2

---

## 1. System Requirements & Provisioning

Before operating the robot, ensure the host machine meets the necessary software and hardware configurations.

| Component | Specification / Requirement |
| :--- | :--- |
| **Operating System** | Ubuntu 22.04 LTS (Jammy Jellyfish) |
| **Middleware** | ROS 2 Humble |
| **Build System** | `colcon` (with `python3-colcon-common-extensions`) |
| **Hardware Bridge** | ROBOTIS U2D2 Adapter (FTDI FT232H, VID:PID `0403:6014`) |
| **Serial Configuration**| 1,000,000 bps Baud Rate |

**Required ROS 2 Apt Packages:**
```bash
sudo apt install ros-humble-ros2-control ros-humble-ros2-controllers \
                 ros-humble-joint-state-broadcaster \
                 ros-humble-joint-trajectory-controller \
                 ros-humble-position-controllers -y
```

---

## 2. Hardware Interface & Port Management

The U2D2 adapter communicates via USB-to-TTL. Linux assigns dynamic port names which must be verified before every launch.

### Port Verification Procedure
1.  Plug in the U2D2 adapter and power on the 12V supply to the arm.
2.  Verify OS detection: `lsusb | grep 0403:6014`
3.  Identify the dynamic port: `ls /dev/ttyUSB*` (Usually `ttyUSB0` or `ttyUSB1`).
4.  Verify read/write permissions: `stat -c "%a" /dev/ttyUSB0` (Must be `666`).
    *   *Fix permissions:* `sudo chmod 666 /dev/ttyUSB0`

---

## 3. Workspace Build Procedure

To compile the `ros2_control` plugins, custom interfaces, and MoveIt configurations from source:

```bash
# 1. Source base ROS 2 installation
source /opt/ros/humble/setup.bash

# 2. Navigate to workspace root
cd ~/devintern/openmanipulator_ws

# 3. Resolve dependencies automatically
rosdep install --from-paths src --ignore-src -r -y

# 4. Compile all packages with symlinks for fast Python iteration
colcon build --symlink-install

# 5. Source the newly built overlay
source install/setup.bash
```

---

## 4. Architectural Modifications & Bug Fixes

### The "Torque Initialization" Crash
**Issue:** If the ROS 2 hardware node crashes, the Dynamixel motors retain their torque-enabled state physically. Upon relaunching, the `dynamixel_hardware_interface` expects torque to be OFF during initialization and throws a fatal `std::runtime_error`.
**Resolution:** A hard override was injected into the `ros2_control` xacro configuration to force a torque reset upon startup.
*   **File:** `open_manipulator_x_system.ros2_control.xacro`
*   **Implementation:** `<param name="disable_torque_at_init">true</param>`

### ROS Domain Collisions (Zombie Nodes)
**Issue:** Stale DDS network packets or orphaned nodes from previous sessions frequently cause "Controller already active" errors, completely halting hardware bringup.
**Resolution:** Strict enforcement of Network Namespacing. All terminals interacting with the robot must run `export ROS_DOMAIN_ID=42`.

---

## 5. Operations: Standard Bringup Sequence

This is the standard operating procedure for launching the robot for physical interaction.

### Terminal 1: Hardware Driver
```bash
source /opt/ros/humble/setup.bash && source install/setup.bash
export ROS_DOMAIN_ID=42
ros2 launch open_manipulator_x_bringup hardware.launch.py port_name:=/dev/ttyUSB0 start_rviz:=false
```

### Terminal 2: Motion Planning (MoveIt 2)
```bash
source /opt/ros/humble/setup.bash && source install/setup.bash
export ROS_DOMAIN_ID=42
ros2 launch open_manipulator_x_moveit_config move_group.launch.py use_sim:=false
```

### Terminal 3: Visualization & User Interface
```bash
source /opt/ros/humble/setup.bash && source install/setup.bash
export ROS_DOMAIN_ID=42
ros2 launch open_manipulator_x_moveit_config moveit_rviz.launch.py
```

---

## 6. System Verification Checklists

Once the system is up, verify health using the following ROS 2 CLI tools (ensure `ROS_DOMAIN_ID=42` is set):

✅ **Controller Health:** `ros2 control list_controllers`
*   `joint_state_broadcaster` should be `active`
*   `arm_controller` should be `active`
*   `gripper_controller` should be `active`

✅ **Hardware Topics:** `ros2 topic list`
*   `/joint_states` (Contains real-time encoder feedback)
*   `/arm_controller/joint_trajectory` (Accepts `JointTrajectory` messages)
*   `/gripper_controller/gripper_cmd` (Action server for the end-effector)

---

## 7. Alternative Launch Topologies

Depending on the engineering phase, hardware may not be available. Use these alternative launches:

### Pure Simulation (Gazebo)
Boots a complete physics simulation of the arm.
`ros2 launch open_manipulator_x_bringup gazebo.launch.py`

### Fake Hardware (Mocking)
Boots the full MoveIt 2 pipeline using a dummy hardware interface (perfect for CI/CD or algorithmic testing).
`ros2 launch open_manipulator_x_bringup fake.launch.py start_rviz:=true`

---

## 8. Graceful Shutdown & Disaster Recovery

### Standard Shutdown
Press `Ctrl+C` in all terminals. Wait for the `[ros2_control_node]: process has finished cleanly` log output.

### Disaster Recovery (The "Nuclear" Cleanup)
If the hardware node hangs, or if you suspect Zombie Nodes are polluting the DDS network, execute the nuclear cleanup script. This forcefully terminates all ROS, RViz, and Controller processes on the host.
```bash
pkill -9 -f ros && pkill -9 -f rviz && pkill -9 -f move_group && pkill -9 -f control
```
*Wait 3 seconds for the DDS discovery cache to clear before relaunching.*
