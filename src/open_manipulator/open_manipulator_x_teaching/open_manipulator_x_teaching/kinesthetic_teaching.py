#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor

from sensor_msgs.msg import JointState
from std_srvs.srv import SetBool
from control_msgs.action import FollowJointTrajectory, GripperCommand
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

import threading
import time
import math
import sys
import tty
import termios

class KinestheticTeachingNode(Node):
    def __init__(self):
        super().__init__('kinesthetic_teaching_node')
        
        self.callback_group = ReentrantCallbackGroup()
        
        # Constants
        self.target_joints = ['joint1', 'joint2', 'joint3', 'joint4']
        self.gripper_joint = 'gripper_left_joint'
        self.record_rate_hz = 10.0
        self.dt = 1.0 / self.record_rate_hz
        
        # State variables
        self.recording = False
        self.recorded_trajectory = []
        self.recorded_gripper_trajectory = []
        self.current_joint_positions = None
        self.current_gripper_position = None
        self.is_torque_on = True
        
        # ROS 2 Interfaces
        self.get_logger().info("Initializing ROS 2 Interfaces...")
        
        self.joint_state_sub = self.create_subscription(
            JointState,
            '/joint_states',
            self.joint_state_callback,
            10,
            callback_group=self.callback_group
        )
        
        self.torque_client = self.create_client(
            SetBool, 
            'dynamixel_hardware_interface/set_dxl_torque',
            callback_group=self.callback_group
        )
        
        self.trajectory_client = ActionClient(
            self, 
            FollowJointTrajectory, 
            '/arm_controller/follow_joint_trajectory',
            callback_group=self.callback_group
        )
        
        self.gripper_client = ActionClient(
            self,
            GripperCommand,
            '/gripper_controller/gripper_cmd',
            callback_group=self.callback_group
        )
        
        # Wait for services/actions
        while not self.torque_client.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('Waiting for torque service...')
            
        while not self.trajectory_client.wait_for_server(timeout_sec=1.0):
            self.get_logger().info('Waiting for trajectory action server...')
            
        while not self.gripper_client.wait_for_server(timeout_sec=1.0):
            self.get_logger().info('Waiting for gripper action server...')
            
        self.get_logger().info("Initialization Complete.")
        self.print_menu()
        
        # Start input thread
        self.input_thread = threading.Thread(target=self.keyboard_loop, daemon=True)
        self.input_thread.start()

    def print_menu(self):
        print("\n" + "="*50)
        print("🤖 OpenManipulator-X Kinesthetic Teaching Mode")
        print("="*50)
        print(" [r] : START Recording (Torque OFF)")
        print(" [s] : STOP Recording (Torque ON)")
        print(" [p] : PLAY Recorded Trajectory")
        print(" [c] : CLEAR Recorded Trajectory")
        print(" [q] : QUIT")
        print("="*50 + "\n")

    def getch(self):
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(sys.stdin.fileno())
            ch = sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        return ch

    def keyboard_loop(self):
        while rclpy.ok():
            key = self.getch()
            if key == 'r':
                self.start_recording()
            elif key == 's':
                self.stop_recording()
            elif key == 'p':
                self.play_trajectory()
            elif key == 'c':
                self.recorded_trajectory.clear()
                self.recorded_gripper_trajectory.clear()
                self.get_logger().info("Trajectory cleared.")
            elif key == 'q':
                self.get_logger().info("Quitting...")
                # Ensure torque is ON before quitting for safety
                if not self.is_torque_on:
                    self.set_torque(True)
                rclpy.shutdown()
                break

    def joint_state_callback(self, msg):
        # Extract only the arm joints in the correct order
        positions = []
        for joint_name in self.target_joints:
            try:
                idx = msg.name.index(joint_name)
                positions.append(msg.position[idx])
            except ValueError:
                return # Joint not found, ignore message
        self.current_joint_positions = positions
        
        # Extract gripper joint
        try:
            idx = msg.name.index(self.gripper_joint)
            self.current_gripper_position = msg.position[idx]
        except ValueError:
            pass

    def set_torque(self, enable: bool):
        req = SetBool.Request()
        req.data = enable
        future = self.torque_client.call_async(req)
        # We don't block here to keep terminal responsive
        self.is_torque_on = enable
        state_str = "ON (Locked)" if enable else "OFF (Free)"
        self.get_logger().info(f"Torque set to: {state_str}")

    def start_recording(self):
        if self.recording:
            self.get_logger().warn("Already recording!")
            return
            
        self.recorded_trajectory.clear()
        self.recorded_gripper_trajectory.clear()
        self.set_torque(False) # Free the motors
        self.recording = True
        self.get_logger().info("🔴 RECORDING STARTED. Move the robot arm...")
        
        # Start a thread to sample positions
        self.record_thread = threading.Thread(target=self.record_loop, daemon=True)
        self.record_thread.start()

    def record_loop(self):
        rate = self.create_rate(self.record_rate_hz)
        while self.recording and rclpy.ok():
            if self.current_joint_positions is not None and self.current_gripper_position is not None:
                self.recorded_trajectory.append(self.current_joint_positions)
                self.recorded_gripper_trajectory.append(self.current_gripper_position)
            rate.sleep()

    def stop_recording(self):
        if not self.recording:
            self.get_logger().warn("Not currently recording.")
            return
            
        self.recording = False
        self.record_thread.join()
        self.set_torque(True) # Lock the motors
        self.get_logger().info(f"⏹️ RECORDING STOPPED. Saved {len(self.recorded_trajectory)} points.")

    def smooth_trajectory(self, trajectory, window_size=5):
        """Applies a simple moving average filter to smooth hand jitter"""
        if len(trajectory) < window_size:
            return trajectory
            
        smoothed = []
        half_window = window_size // 2
        
        for i in range(len(trajectory)):
            start_idx = max(0, i - half_window)
            end_idx = min(len(trajectory), i + half_window + 1)
            
            # Extract window and average each joint
            window = trajectory[start_idx:end_idx]
            avg_point = [sum(col)/len(col) for col in zip(*window)]
            smoothed.append(avg_point)
            
        return smoothed

    def calculate_velocities(self, trajectory):
        """Calculates velocities using finite difference"""
        velocities = []
        for i in range(len(trajectory)):
            if i == 0 or i == len(trajectory) - 1:
                # Start and end with zero velocity
                velocities.append([0.0]*len(self.target_joints))
            else:
                prev_pt = trajectory[i-1]
                next_pt = trajectory[i+1]
                vel = [(n - p) / (2.0 * self.dt) for n, p in zip(next_pt, prev_pt)]
                velocities.append(vel)
        return velocities

    def play_gripper_loop(self, gripper_traj):
        last_sent_pos = None
        for pos in gripper_traj:
            if last_sent_pos is None or abs(pos - last_sent_pos) > 0.005:
                goal_msg = GripperCommand.Goal()
                goal_msg.command.position = pos
                goal_msg.command.max_effort = -1.0
                self.gripper_client.send_goal_async(goal_msg)
                last_sent_pos = pos
            time.sleep(self.dt)

    def play_trajectory(self):
        if self.recording:
            self.get_logger().warn("Cannot play while recording! Stop first.")
            return
            
        if not self.recorded_trajectory:
            self.get_logger().warn("No trajectory recorded. Record one first!")
            return
            
        if not self.is_torque_on:
            self.get_logger().warn("Torque is OFF! Turning it ON before playback.")
            self.set_torque(True)
            time.sleep(1.0)
            
        self.get_logger().info("▶️ PREPARING PLAYBACK...")
        
        # 1. Smooth the trajectory
        smoothed_pos = self.smooth_trajectory(self.recorded_trajectory, window_size=5)
        
        # 2. Calculate velocities
        velocities = self.calculate_velocities(smoothed_pos)
        
        # --- SAFE HOMING PHASE ---
        self.get_logger().info("Moving safely to start position...")
        
        # Home gripper
        grip_home = GripperCommand.Goal()
        grip_home.command.position = self.recorded_gripper_trajectory[0]
        grip_home.command.max_effort = -1.0
        self.gripper_client.send_goal_async(grip_home)
        
        start_msg = FollowJointTrajectory.Goal()
        start_msg.trajectory.joint_names = self.target_joints
        
        start_point = JointTrajectoryPoint()
        start_point.positions = smoothed_pos[0]
        start_point.velocities = [0.0] * len(self.target_joints)
        start_point.time_from_start.sec = 3  # 3 seconds to move safely
        start_point.time_from_start.nanosec = 0
        
        start_msg.trajectory.points.append(start_point)
        
        # Send homing goal and wait
        future = self.trajectory_client.send_goal_async(start_msg)
        while not future.done():
            time.sleep(0.1)
        goal_handle = future.result()
        if not goal_handle.accepted:
            self.get_logger().error('Homing rejected by controller!')
            return
            
        result_future = goal_handle.get_result_async()
        while not result_future.done():
            time.sleep(0.1)
            
        self.get_logger().info("Reached start position. Starting playback...")
        time.sleep(0.5) # Small pause
        
        # Start gripper playback thread
        gripper_thread = threading.Thread(target=self.play_gripper_loop, args=(self.recorded_gripper_trajectory,), daemon=True)
        gripper_thread.start()
        
        # --- PLAYBACK PHASE ---
        play_msg = FollowJointTrajectory.Goal()
        play_msg.trajectory.joint_names = self.target_joints
        
        accumulated_time = 0.0
        
        for i in range(len(smoothed_pos)):
            pt = JointTrajectoryPoint()
            pt.positions = smoothed_pos[i]
            pt.velocities = velocities[i]
            
            accumulated_time += self.dt
            pt.time_from_start.sec = int(accumulated_time)
            pt.time_from_start.nanosec = int((accumulated_time - int(accumulated_time)) * 1e9)
            
            play_msg.trajectory.points.append(pt)
            
        # Send playback goal
        future = self.trajectory_client.send_goal_async(play_msg)
        while not future.done():
            time.sleep(0.1)
        goal_handle = future.result()
        if not goal_handle.accepted:
            self.get_logger().error('Playback rejected by controller!')
            return
            
        result_future = goal_handle.get_result_async()
        while not result_future.done():
            time.sleep(0.1)
            
        self.get_logger().info("✅ PLAYBACK COMPLETE.")

def main(args=None):
    rclpy.init(args=args)
    node = KinestheticTeachingNode()
    
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
