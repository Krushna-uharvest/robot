import rclpy
from rclpy.node import Node
from rclpy.executors import MultiThreadedExecutor
import threading
import asyncio
from typing import Dict, Any, List, Optional
import time
import json
import re
from math import cos, sin

from std_msgs.msg import Float32MultiArray, Int32, Bool, String, Empty , Float32
from uharvest_msgs.msg import WaypointList , Waypoint, MapDisplayMetaData
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import CompressedImage

class RosInterface:
   
    
    def __init__(self):
        self.node = None
        self.executor = None
        self.ros_thread = None
        self.is_initialized = False
        
        
        self.latest_battery = 100
        self.latest_charging = False
        self.latest_emergency = False
        self.latest_distance = 0.0
        self.latest_velocity = None
        # Navigation status will be initialized when first status message is received
        # Default to normal status until we get real data from /robot/status topic
        self.latest_nav_status = None
        
        # Waypoints data from ROS topics
        self.waypoints_list = []
        self.waypoints_received = False
        
        # Map data from ROS topics
        self.latest_map_image = None
        self.latest_map_metadata = None
        self.map_image_received = False
        self.map_metadata_received = False
        
        # LiDAR scan data
        self.latest_lidar_points = []
        self.lidar_data_received = False
        
        # Robot pose data
        self.latest_pose = {"x": 0.0, "y": 0.0, "theta": 0.0}
        self.pose_data_received = False
        
        # Robot stuck status
        self.is_robot_stuck = False
        self.stuck_data_received = False

    async def initialize(self):
        """Initialize ROS node and start spinning"""
        try:
            rclpy.init()
            self.node = RobotApiNode(self)
            
            # Create executor and start spinning in separate thread
            self.executor = MultiThreadedExecutor()
            self.executor.add_node(self.node)
            
            self.ros_thread = threading.Thread(target=self._spin_ros, daemon=True)
            self.ros_thread.start()
            
            self.is_initialized = True
            print("ROS interface initialized successfully")
            
        except Exception as e:
            print(f"Failed to initialize ROS interface: {e}")
            raise e

    def _spin_ros(self):
        """Spin ROS executor in separate thread"""
        try:
            self.executor.spin()
        except Exception as e:
            print(f"ROS spinning error: {e}")

    async def shutdown(self):
        """Shutdown ROS interface"""
        if self.executor:
            self.executor.shutdown()
        if self.node:
            self.node.destroy_node()
        if self.is_initialized:
            rclpy.shutdown()
        self.is_initialized = False

    def is_alive(self) -> bool:
        """Check if ROS interface is alive"""
        return self.is_initialized and self.ros_thread and self.ros_thread.is_alive()

    async def get_waypoints(self) -> List[Dict[str, Any]]:
        """Get robot waypoints from ROS topics"""
        # Request waypoints from ROS topic
        if self.node:
            self.node.request_waypoints_list()
            # Wait a bit for response (with timeout)
            timeout = 2.0  # seconds
            start_time = time.time()
            while not self.waypoints_received and (time.time() - start_time) < timeout:
                await asyncio.sleep(0.1)
        
        return self.waypoints_list

    async def get_power_status(self) -> Dict[str, int]:
        """Get robot power status"""
        # Convert charging boolean to chargeFlag format
        charge_flag = 2 if self.latest_charging else 0  # 2 = charging at station, 0 = not charging
        emergency_button = 0 if self.latest_emergency else 1  # 0 = pressed, 1 = released
        
        return {
            "battery": self.latest_battery,
            "chargeFlag": charge_flag,
            "emergencyButton": emergency_button
        }

    async def get_nav_status(self) -> Dict[str, Any]:
        """Get robot navigation status from real-time ROS topic data"""
        # If no status received yet, return default normal status
        if self.latest_nav_status is None:
            return {
                "res": 6,  # Normal status
                "reason": 0,
                "goal": "",
                "dist": 0.0,
                "mileage": 0.0
            }
        return self.latest_nav_status

    async def cancel_goal(self):
        """Cancel current navigation goal"""
        if self.node:
            self.node.send_navigation_command("cancel_current")

    async def set_max_speed(self, speed: float):
        """Set maximum robot speed"""
        if self.node:
            self.node.set_velocity(speed, 0.0)  # Set linear velocity, 0 angular

    async def set_navigation_goal(self, x: float, y: float, theta: float):
        """Set navigation goal with coordinates"""
        if self.node:
            self.node.set_navigation_goal(x, y, theta)

    async def get_map(self) -> Dict[str, Any]:
        """Get robot map image and metadata"""
        # Reset flags before requesting
        self.map_image_received = False
        self.map_metadata_received = False
        self.latest_map_image = None
        self.latest_map_metadata = None
        
        # Request map data from ROS topic
        if self.node:
            self.node.request_map()
            # Wait for both image and metadata (with timeout)
            timeout = 10.0  # seconds
            start_time = time.time()
            while (not self.map_image_received or not self.map_metadata_received) and (time.time() - start_time) < timeout:
                await asyncio.sleep(0.1)
        
        # Return map data if received, otherwise empty
        if self.map_image_received and self.map_metadata_received:
            import base64
            
            # Convert image data to base64
            image_base64 = base64.b64encode(bytes(self.latest_map_image.data)).decode('utf-8')
            
            return {
                "image": image_base64,
                "metadata": self.latest_map_metadata
            }
        else:
            return {
                "image": "",
                "metadata": {}
            }

    async def get_lidar_data(self) -> Dict[str, Any]:
        """Get real-time LiDAR scan data as Cartesian coordinates"""
        from datetime import datetime
        
        # Wait for data with timeout
        timeout = 2.0  # 2 seconds
        start_time = time.time()
        
        while not self.lidar_data_received and (time.time() - start_time) < timeout:
            await asyncio.sleep(0.1)
            
        response = {
            "points": self.latest_lidar_points,
            "timestamp": datetime.now().isoformat(),
            "total_points": len(self.latest_lidar_points)
        }
        
        return response

    async def get_pose(self) -> Dict[str, Any]:
        """Get robot's current pose in map frame"""
        # Since pose data is continuously published, just return the latest data
        # Wait a bit to ensure we have recent data
        timeout = 2.0  # 2 seconds
        start_time = time.time()
        
        while not self.pose_data_received and (time.time() - start_time) < timeout:
            await asyncio.sleep(0.1)
        
        return self.latest_pose

    async def get_stuck_status(self) -> Dict[str, bool]:
        """Get robot's stuck status"""
        # Stuck data is published intermittently (only when state changes)
        # If we've received at least one message, return the latest status
        # If no data received yet, wait briefly for initial data
        if not self.stuck_data_received:
            timeout = 2.0  # 2 seconds
            start_time = time.time()
            
            while not self.stuck_data_received and (time.time() - start_time) < timeout:
                await asyncio.sleep(0.1)
        
        # Return the last known status (or False if no data received)
        return {"shouldplay": self.is_robot_stuck}

    async def send_callbell(self, value: int):
        """Send callbell command"""
        if self.node:
            self.node.send_callbell_command(value)

class RobotApiNode(Node):
    """ROS2 Node for robot API communication"""
    
    def __init__(self, interface: RosInterface):
        super().__init__('robot_api_node')
        self.interface = interface
        
        # Publishers
        self.velocity_pub = self.create_publisher(Twist, '/robot/velocity/set', 10)
        self.nav_command_pub = self.create_publisher(String, '/robot/navigation/command', 10)
        self.goal_queue_trigger_pub = self.create_publisher(Empty, '/robot/navigation/goal_queue/get', 10)
        self.nav_goal_pub = self.create_publisher(Float32MultiArray, '/robot/navigation/goal/set', 10)
        
        # Waypoint publishers
        self.waypoints_get_pub = self.create_publisher(Empty, '/robot/waypoints/list/get', 10)
        self.waypoints_append_pub = self.create_publisher(Waypoint, '/robot/waypoints/list/append', 10)
        self.waypoints_delete_pub = self.create_publisher(Int32, '/robot/waypoints/list/delete', 10)
        self.waypoints_goto_pub = self.create_publisher(Int32, '/robot/waypoints/goto', 10)
        
        # Map publishers
        self.map_get_pub = self.create_publisher(Empty, '/robot/map/get', 10)
        
        # Callbell publisher
        self.callbell_pub = self.create_publisher(Int32, '/callbell', 10)        
        
        # Subscribers for power status
        self.battery_sub = self.create_subscription(
            Int32, '/robot/power/battery',
            self.battery_callback, 10)
        
        self.charging_sub = self.create_subscription(
            Bool, '/robot/power/charging',
            self.charging_callback, 10)
            
        self.emergency_sub = self.create_subscription(
            Bool, '/robot/power/emergency', 
            self.emergency_callback, 10)
        
        # Subscribers for navigation
        self.distance_sub = self.create_subscription(
            Float32, '/robot/navigation/distance',
            self.distance_callback, 10)
            
        self.velocity_sub = self.create_subscription(
            Twist, '/robot/velocity/get',
            self.velocity_callback, 10)
        
        # Goal queue subscriber 
        self.goal_queue_sub = self.create_subscription(
            Float32MultiArray, '/robot/navigation/goal_queue',
            self.goal_queue_callback, 10)
        
        # Waypoint subscribers
        self.waypoints_list_sub = self.create_subscription(
            WaypointList, '/robot/waypoints/list',
            self.waypoints_list_callback, 10)
        
        # Map subscribers
        self.map_image_sub = self.create_subscription(
            CompressedImage, '/robot/map',
            self.map_image_callback, 10)
        
        self.map_metadata_sub = self.create_subscription(
            MapDisplayMetaData, '/robot/map_meta_data',
            self.map_metadata_callback, 10)
        
        # LiDAR subscriber
        self.lidar_sub = self.create_subscription(
            Float32MultiArray, '/downsampled_lidar',
            self.lidar_callback, 10)
        
        # Pose subscriber
        self.pose_sub = self.create_subscription(
            Float32MultiArray, '/robot/pose/get',
            self.pose_callback, 10)
        
        # Stuck status subscriber
        self.stuck_sub = self.create_subscription(
            Int32, '/robot/stuck',
            self.stuck_callback, 10)
        
        # Navigation status tracking
        self.current_waypoint_id = ""
        self.current_goal_count = 0
        self.initial_distance = 0.0
        self.mileage_distance = 0.0
        
        # Status subscriber for navigation tracking
        self.status_sub = self.create_subscription(
            String, '/robot/status',
            self.status_callback, 10)
        
        # Initialize navigation status to normal state until first status message
        self.interface.latest_nav_status = {
            "res": 6,  # Normal status
            "reason": 0,
            "goal": "",
            "dist": 0.0,
            "mileage": 0.0
        }
        
        self.get_logger().info('Robot API Node initialized')

    def battery_callback(self, msg):
        """Callback for battery status"""
        self.interface.latest_battery = msg.data

    def charging_callback(self, msg):
        """Callback for charging status"""
        self.interface.latest_charging = msg.data

    def emergency_callback(self, msg):
        """Callback for emergency status"""
        self.interface.latest_emergency = msg.data

    def distance_callback(self, msg):
        """Callback for distance traveled"""
        # Update total distance
        self.interface.latest_distance = msg.data
        
        # Calculate mileage (distance since current goal started)
        if not hasattr(self, 'goal_start_distance'):
            self.goal_start_distance = msg.data
        
        # Mileage is distance traveled since current goal started
        self.mileage_distance = msg.data - self.goal_start_distance

    def velocity_callback(self, msg):
        """Callback for current velocity"""
        self.interface.latest_velocity = {
            "linear": msg.linear.x,
            "angular": msg.angular.z
        }

    def goal_queue_callback(self, msg):
        """Callback for goal queue updates - simplified since status comes from /robot/status"""
        # This callback can be used for additional goal queue monitoring if needed
        # Main navigation status is now handled by status_callback
        pass

    def waypoints_list_callback(self, msg):
        """Callback for waypoints list using uharvest_msgs/WaypointList"""
        try:
            self.get_logger().info(f'Received WaypointList with {len(msg.waypoints)} waypoints')
            
            # Parse uharvest waypoints directly from the message
            parsed_waypoints = []
            
            for wp in msg.waypoints:
                # Map ROS ID and type to API name and type
                api_name, api_type = self.map_ros_to_api(wp.id, wp.type)
                
                # Convert uharvest Waypoint message to our internal format
                waypoint = {
                    "name": api_name,
                    "type": api_type,
                    "pose": {
                        "x": wp.x,
                        "y": wp.y,
                        "theta": wp.theta
                    }
                }
                parsed_waypoints.append(waypoint)
                
            # Update the interface waypoints list
            self.interface.waypoints_list = parsed_waypoints
            self.interface.waypoints_received = True
            
            self.get_logger().info(f'Successfully processed {len(parsed_waypoints)} waypoints')
            
        except Exception as e:
            self.get_logger().error(f'Failed to parse waypoints: {e}')
            # Set empty list and mark as received to avoid timeout
            self.interface.waypoints_list = []
            self.interface.waypoints_received = True
            # Set empty list and mark as received to avoid timeout
            self.interface.waypoints_list = []
            self.interface.waypoints_received = True

    def _convert_uharvest_name_to_api(self, uharvest_name: str) -> str:
        """Convert uharvest waypoint name to API format"""
        # Map special uharvest names to API names
        name_mapping = {
            'product_point': 'production',
            'charging_pile': 'charging', 
            'recycling_point': 'recycling'
        }
        return name_mapping.get(uharvest_name, uharvest_name)
    
    def _convert_api_name_to_uharvest(self, api_name: str) -> str:
        """Convert API waypoint name to uharvest format"""
        # Reverse mapping for special names
        reverse_mapping = {
            'production': 'product_point',
            'charging': 'charging_pile',
            'recycling': 'recycling_point'
        }
        return reverse_mapping.get(api_name, api_name)
    
    def _convert_uharvest_type_to_api(self, uharvest_type: int) -> str:
        """Convert uharvest waypoint type (int) to API type (string)"""
        type_mapping = {
            0: 'delivery',
            1: 'production', 
            2: 'charging',
            3: 'recycling',
            4: 'parking'
        }
        return type_mapping.get(uharvest_type, 'delivery')
    
    def _convert_api_type_to_uharvest(self, api_type: str) -> int:
        """Convert API waypoint type (string) to uharvest type (int)"""
        reverse_mapping = {
            'delivery': 0,
            'production': 1,
            'charging': 2, 
            'recycling': 3,
            'parking': 4
        }
        return reverse_mapping.get(api_type, 0)

    def parse_waypoints_string(self, waypoints_str: str) -> List[Dict[str, Any]]:
        """Parse waypoints string into list of waypoint dictionaries"""
        waypoints = []
        
        if not waypoints_str:
            return waypoints
            
        try:
            # Split by "]," to get individual waypoints
            waypoint_parts = waypoints_str.split('],')
            
            for part in waypoint_parts:
                if not part.strip():
                    continue
                    
                # Clean up the part
                part = part.strip()
                if not part.startswith('['):
                    part = '[' + part
                if not part.endswith(']'):
                    part = part + ']'
                
                # Parse the waypoint: [id,name,desc,[x,y,theta]]
                # Remove outer brackets
                inner = part[1:-1]
                
                # Find the coordinate part [x,y,theta]
                coord_start = inner.rfind('[')
                coord_end = inner.rfind(']')
                
                if coord_start != -1 and coord_end != -1:
                    # Extract coordinates
                    coords_str = inner[coord_start+1:coord_end]
                    coords = [float(x.strip()) for x in coords_str.split(',')]
                    
                    # Extract id, name, desc
                    prefix = inner[:coord_start-1]  # Remove trailing comma
                    parts = [p.strip() for p in prefix.split(',')]
                    
                    if len(parts) >= 3 and len(coords) >= 3:
                        waypoint_id = parts[0]
                        name = parts[1]
                        desc = parts[2]  # This is the description/type
                        
                        # Map description to standard types
                        waypoint_type = self.map_description_to_type(desc)
                        
                        waypoint = {
                            "name": name,
                            "type": waypoint_type,
                            "pose": {
                                "x": coords[0],
                                "y": coords[1], 
                                "theta": coords[2]
                            }
                        }
                        waypoints.append(waypoint)
        
        except Exception as e:
            self.get_logger().error(f'Error parsing waypoints: {e}')
            
        return waypoints

    def parse_uharvest_waypoints(self, waypoints_data) -> List[Dict[str, Any]]:
        """Parse uharvest waypoints format into API format"""
        waypoints = []
        
        try:
            for wp_data in waypoints_data:
                ros_id = wp_data.get('id', 0)
                ros_type = wp_data.get('type', 0)
                x = wp_data.get('x', 0.0)
                y = wp_data.get('y', 0.0)
                theta = wp_data.get('theta', 0.0)
                
                # Map ROS ID and type to API name and type
                api_name, api_type = self.map_ros_to_api(ros_id, ros_type)
                
                waypoint = {
                    "name": api_name,
                    "type": api_type,
                    "pose": {
                        "x": x,
                        "y": y,
                        "theta": theta
                    }
                }
                waypoints.append(waypoint)
                
        except Exception as e:
            self.get_logger().error(f'Error parsing uharvest waypoints: {e}')
            
        return waypoints

    def map_ros_to_api(self, ros_id: int, ros_type: int) -> tuple:
        """Map ROS ID and type to API name and type"""
        # Type mapping: 1=Production, 2=Recycling, 3=Charging, 4+=Delivery
        if ros_type == 1:  # Production
            return "product_point", "production"
        elif ros_type == 2:  # Recycling
            return "recycling_point", "recycling"
        elif ros_type == 3:  # Charging
            return "charging_pile", "charging"
        else:  # Delivery (type 4+)
            # For delivery points, use the ID offset by 3 (since delivery starts at ROS ID 4)
            delivery_number = ros_id - 3
            return str(delivery_number), "delivery"

    def map_api_to_ros(self, api_name: str, api_type: str) -> tuple:
        """Map API name and type to ROS ID and type"""
        # Fixed waypoints
        if api_name == "product_point":
            return 1, 1  # ID=1, Type=1 (Production)
        elif api_name == "recycling_point":
            return 2, 2  # ID=2, Type=2 (Recycling)
        elif api_name == "charging_pile":
            return 3, 3  # ID=3, Type=3 (Charging)
        else:
            # Delivery waypoints (numeric names)
            try:
                delivery_number = int(api_name)
                ros_id = delivery_number + 3  # Delivery starts at ROS ID 4
                return ros_id, 4  # Type=4+ for delivery
            except ValueError:
                # Default to delivery if name is not numeric
                return 4, 4  # Default delivery point

    def map_description_to_type(self, desc: str) -> str:
        """Map waypoint description to standard API type"""
        desc_lower = desc.lower()
        
        # Map common descriptions to standard types
        if 'start' in desc_lower or 'home' in desc_lower:
            return 'parking'
        elif 'pickup' in desc_lower or 'pick' in desc_lower:
            return 'production'
        elif 'action' in desc_lower:
            return 'delivery'
        elif 'charging' in desc_lower or 'charge' in desc_lower:
            return 'charging'
        elif 'recycle' in desc_lower or 'recycling' in desc_lower:
            return 'recycling'
        elif 'delivery' in desc_lower or 'deliver' in desc_lower:
            return 'delivery'
        elif 'production' in desc_lower or 'product' in desc_lower:
            return 'production'
        else:
            # Default type, or use the description as-is if it's a valid type
            valid_types = ['delivery', 'production', 'charging', 'recycling', 'parking']
            return desc_lower if desc_lower in valid_types else 'delivery'

    def send_navigation_command(self, command: str):
        """Send navigation command"""
        msg = String()
        msg.data = command
        self.nav_command_pub.publish(msg)
        self.get_logger().info(f'Sent navigation command: {command}')

    def set_velocity(self, linear: float, angular: float):
        """Set robot velocity"""
        msg = Twist()
        msg.linear.x = linear
        msg.angular.z = angular
        self.velocity_pub.publish(msg)
        self.get_logger().info(f'Set velocity: linear={linear}, angular={angular}')

    def set_navigation_goal(self, x: float, y: float, theta: float):
        """Set navigation goal with coordinates"""
        msg = Float32MultiArray()
        msg.data = [x, y, theta]
        self.nav_goal_pub.publish(msg)
        self.get_logger().info(f'Set navigation goal: x={x}, y={y}, theta={theta}')

    def trigger_goal_queue_update(self):
        """Trigger goal queue republish"""
        msg = Empty()
        self.goal_queue_trigger_pub.publish(msg)

    def request_waypoints_list(self):
        """Request waypoints list from ROS topic"""
        msg = Empty()
        self.waypoints_get_pub.publish(msg)
        self.get_logger().info('Requested waypoints list')

    def request_map(self):
        """Request map data from ROS topic"""
        msg = Empty()
        self.map_get_pub.publish(msg)
        self.get_logger().info('Requested map data')

    def append_waypoint(self, ros_id: int, ros_type: int, x: float, y: float, theta: float):
        """Append a waypoint to the list using uharvest_msgs/Waypoint"""
        
        # Create Waypoint message with simple structure
        waypoint_msg = Waypoint()
        waypoint_msg.id = ros_id
        waypoint_msg.type = ros_type
        waypoint_msg.x = x
        waypoint_msg.y = y
        waypoint_msg.theta = theta
        
        # Publish the waypoint
        self.waypoints_append_pub.publish(waypoint_msg)
        self.get_logger().info(f'Appended waypoint: id={ros_id}, type={ros_type}, x={x}, y={y}, theta={theta}')

    def delete_waypoint_by_id(self, ros_id: int):
        """Delete waypoint by ROS ID"""
        msg = Int32()
        msg.data = ros_id
        self.waypoints_delete_pub.publish(msg)
        self.get_logger().info(f'Deleted waypoint with ID: {ros_id}')

    def goto_waypoint_by_id(self, ros_id: int):
        """Navigate to waypoint by ROS ID"""
        msg = Int32()
        msg.data = ros_id
        self.waypoints_goto_pub.publish(msg)
        self.get_logger().info(f'Navigating to waypoint with ID: {ros_id}')

    def send_callbell_command(self, value: int):
        """Send callbell command"""
        msg = Int32()
        msg.data = value
        self.callbell_pub.publish(msg)
        self.get_logger().info(f'Sent callbell command: {value}')        

    def status_callback(self, msg):
        """Callback for robot status messages to track navigation state"""
        try:
            status_text = msg.data
            self.get_logger().info(f'Received status: {status_text}')
            
            # Parse different status message types
            if "Enqueued waypoint" in status_text:
                # Extract waypoint ID and type: "INFO: Enqueued waypoint 1 (type 1)"
                waypoint_match = re.search(r'waypoint (\d+)', status_text)
                type_match = re.search(r'type (\d+)', status_text)
                
                if waypoint_match and type_match:
                    ros_waypoint_id = int(waypoint_match.group(1))
                    ros_waypoint_type = int(type_match.group(1))
                    
                    # Use mapping to get API name
                    api_name, api_type = self.map_ros_to_api(ros_waypoint_id, ros_waypoint_type)
                    self.current_waypoint_id = api_name
                    
                    # Reset mileage for new goal - start counting from current position
                    self.goal_start_distance = self.interface.latest_distance
                    self.mileage_distance = 0.0  # Start at 0 for new goal
                    
                    # Update nav status to start of navigation
                    self.interface.latest_nav_status = {
                        "res": 1,  # Start navigating
                        "reason": 0,
                        "goal": api_name,
                        "dist": 0.0,  # Keep as 0 as requested
                        "mileage": 0.0  # Start at 0 for new goal
                    }
                    
            elif "Sending goal" in status_text:
                # Extract waypoint info: "INFO: Sending goal waypoint_id=4, waypoint_type=4"
                waypoint_id_match = re.search(r'waypoint_id=(\d+)', status_text)
                waypoint_type_match = re.search(r'waypoint_type=(\d+)', status_text)
                
                if waypoint_id_match and waypoint_type_match:
                    ros_waypoint_id = int(waypoint_id_match.group(1))
                    ros_waypoint_type = int(waypoint_type_match.group(1))
                    
                    # Use mapping to get API name
                    api_name, api_type = self.map_ros_to_api(ros_waypoint_id, ros_waypoint_type)
                    self.current_waypoint_id = api_name
                    
                    # Update nav status - still navigating
                    self.interface.latest_nav_status = {
                        "res": 1,  # Start navigating  
                        "reason": 0,
                        "goal": api_name,
                        "dist": 0.0,
                        "mileage": self.mileage_distance
                    }
                    
            elif "succeeded" in status_text:
                # Goal succeeded: "INFO: Goal succeeded, waypoint_id=4, waypoint_type=4"
                waypoint_id_match = re.search(r'waypoint_id=(\d+)', status_text)
                waypoint_type_match = re.search(r'waypoint_type=(\d+)', status_text)
                
                if waypoint_id_match and waypoint_type_match:
                    ros_waypoint_id = int(waypoint_id_match.group(1))
                    ros_waypoint_type = int(waypoint_type_match.group(1))
                    
                    # Use mapping to get API name
                    api_name, api_type = self.map_ros_to_api(ros_waypoint_id, ros_waypoint_type)
                    
                    # Update nav status - navigation result (success)
                    # Keep final mileage for this goal
                    self.interface.latest_nav_status = {
                        "res": 3,  # Navigation result
                        "reason": 0,  # Success
                        "goal": api_name,
                        "dist": 0.0,
                        "mileage": self.mileage_distance
                    }
                    
            elif "failed" in status_text:
                # Goal failed: "INFO: Goal failed, waypoint_id=4, waypoint_type=4"
                waypoint_id_match = re.search(r'waypoint_id=(\d+)', status_text)
                waypoint_type_match = re.search(r'waypoint_type=(\d+)', status_text)
                
                if waypoint_id_match and waypoint_type_match:
                    ros_waypoint_id = int(waypoint_id_match.group(1))
                    ros_waypoint_type = int(waypoint_type_match.group(1))
                    
                    # Use mapping to get API name
                    api_name, api_type = self.map_ros_to_api(ros_waypoint_id, ros_waypoint_type)
                    
                    # Update nav status - navigation result (failed)
                    self.interface.latest_nav_status = {
                        "res": 3,  # Navigation result
                        "reason": 1,  # Failed
                        "goal": api_name,
                        "dist": 0.0,
                        "mileage": self.mileage_distance
                    }
                    
        except Exception as e:
            self.get_logger().error(f'Error parsing status message: {e}')

    def reset_to_normal_status(self):
        """Reset navigation status to normal (no navigation)"""
        self.interface.latest_nav_status = {
            "res": 6,  # Normal status
            "reason": 0,
            "goal": "",
            "dist": 0.0,
            "mileage": self.mileage_distance
        }

    def map_image_callback(self, msg):
        """Callback for compressed map image"""
        try:
            self.get_logger().info(f'Received map image with format: {msg.format}')
            self.interface.latest_map_image = msg
            self.interface.map_image_received = True
        except Exception as e:
            self.get_logger().error(f'Failed to process map image: {e}')
            self.interface.map_image_received = True  # Set to true to avoid timeout

    def map_metadata_callback(self, msg):
        """Callback for map metadata"""
        try:
            self.get_logger().info('Received map metadata')
            # Convert metadata to dictionary format
            metadata = {
                "offsets": {
                    "x": msg.offsets.x,
                    "y": msg.offsets.y
                },
                "origin_pose": {
                    "x": msg.origin_pose.x,
                    "y": msg.origin_pose.y,
                    "theta": msg.origin_pose.theta
                },
                "x_size": msg.x_size,
                "y_size": msg.y_size,
                "resolution": msg.resolution
            }
            self.interface.latest_map_metadata = metadata
            self.interface.map_metadata_received = True
        except Exception as e:
            self.get_logger().error(f'Failed to process map metadata: {e}')
            self.interface.map_metadata_received = True  # Set to true to avoid timeout

    def lidar_callback(self, msg):
        """Callback for LiDAR scan data"""
        try:
            #self.get_logger().info(f'Received LiDAR data with {len(msg.data)} points')
            points = []
            
            # Convert polar coordinates to Cartesian
            # LiDAR data comes as distance values, with angle determined by index
            for i, distance in enumerate(msg.data):
                if distance != float('inf') and distance > 0:  # Filter out invalid readings
                    # Calculate angle based on index (assuming 360 degrees coverage)
                    angle = (i / len(msg.data)) * 2 * 3.14159  # Convert to radians
                    
                    # Convert to Cartesian coordinates
                    x = distance * cos(angle)
                    y = distance * sin(angle)
                    
                    points.append({"x": x, "y": y, "distance": distance})
            
            self.interface.latest_lidar_points = points
            self.interface.lidar_data_received = True
            # self.get_logger().info(f'Processed {len(points)} valid LiDAR points')
            
        except Exception as e:
            self.get_logger().error(f'Failed to process LiDAR data: {e}')
            self.interface.lidar_data_received = True  # Set to true to avoid timeout

    def pose_callback(self, msg):
        """Callback for robot pose data"""
        try:
            if len(msg.data) >= 3:
              #  self.get_logger().info(f'Received pose: x={msg.data[0]}, y={msg.data[1]}, theta={msg.data[2]}')
                self.interface.latest_pose = {
                    "x": float(msg.data[0]),
                    "y": float(msg.data[1]),
                    "theta": float(msg.data[2])
                }
                self.interface.pose_data_received = True
            else:
                self.get_logger().warning(f'Invalid pose data: expected 3 values, got {len(msg.data)}')
                self.interface.pose_data_received = True  # Set to true to avoid timeout
        except Exception as e:
            self.get_logger().error(f'Failed to process pose data: {e}')
            self.interface.pose_data_received = True  # Set to true to avoid timeout

    def stuck_callback(self, msg):
        """Callback for robot stuck status"""
        try:
            # Convert 0/1 to False/True
            self.interface.is_robot_stuck = bool(msg.data)
            self.interface.stuck_data_received = True
            self.get_logger().info(f'Received stuck status: {msg.data} -> {self.interface.is_robot_stuck}')
        except Exception as e:
            self.get_logger().error(f'Failed to process stuck data: {e}')
            self.interface.stuck_data_received = True  # Set to true to avoid timeout