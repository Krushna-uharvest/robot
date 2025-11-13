import os
from typing import Dict, Any

class Config:
    """Configuration settings for the robot API"""
    
    # API Settings
    API_TITLE = "UHarvest Robot API"
    API_VERSION = "1.0.0"
    API_DESCRIPTION = "REST API for UHarvest Robot Control System"
    
    # Server Settings
    HOST = os.getenv("API_HOST", "0.0.0.0")
    PORT = int(os.getenv("API_PORT", "8000"))
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"
    RELOAD = os.getenv("RELOAD", "false").lower() == "true"
    
    # ROS Settings
    ROS_DOMAIN_ID = int(os.getenv("ROS_DOMAIN_ID", "0"))
    ROS_NAMESPACE = os.getenv("ROS_NAMESPACE", "")
    
    # Robot Parameters
    ROBOT_NAME = os.getenv("ROBOT_NAME", "uharvest_robot")
    WHEEL_RADIUS = float(os.getenv("WHEEL_RADIUS", "0.05"))  # meters
    WHEELBASE = float(os.getenv("WHEELBASE", "0.44"))  # meters
    COUNTS_PER_REV = int(os.getenv("COUNTS_PER_REV", "66500"))
    
    # Speed Limits
    MIN_SPEED = float(os.getenv("MIN_SPEED", "0.3"))  # m/s
    MAX_SPEED = float(os.getenv("MAX_SPEED", "1.0"))   # m/s
    MAX_ANGULAR_SPEED = float(os.getenv("MAX_ANGULAR_SPEED", "2.0"))  # rad/s
    
    # Timeout Settings
    ROS_TIMEOUT = float(os.getenv("ROS_TIMEOUT", "5.0"))  # seconds
    API_TIMEOUT = float(os.getenv("API_TIMEOUT", "30.0"))  # seconds
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # CORS Settings
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
    CORS_METHODS = ["GET", "POST", "PUT", "DELETE"]
    CORS_HEADERS = ["*"]
    
    # Topic Names (configurable)
    TOPICS = {
        # Motion & System Topics
        "velocity_set": "/robot/velocity/set",
        "velocity_get": "/robot/velocity/get", 
        "system_status": "/robot/system_status",
        "battery": "/robot/power/battery",
        "charging": "/robot/power/charging",
        "emergency": "/robot/power/emergency",
        "distance": "/robot/navigation/distance",
        
        # Navigation & Pose Topics
        "goal_set": "/robot/navigation/goal/set",
        "goal_queue": "/robot/navigation/goal_queue",
        "goal_get": "/robot/navigation/goal/get",
        "goal_queue_get": "/robot/navigation/goal_queue/get",
        "nav_command": "/robot/navigation/command",
        "pose_get": "/robot/pose/get",
        
        # Standard ROS Topics
        "cmd_vel": "/cmd_vel",
        "odom": "/odom",
        "encoder_ticks": "/encoder_ticks",
        "reset_ticks": "/reset_ticks",
        "motor_rps": "/motor_rps",
        
        # Waypoint Topics
        "waypoints_list": "/waypoints/list",
        "waypoints_set": "/waypoints/list/set",
        "waypoints_get": "/waypoints/list/get",
        "waypoint_add": "/waypoints/add"
    }
    
    @classmethod
    def get_ros_config(cls) -> Dict[str, Any]:
        """Get ROS-specific configuration"""
        return {
            "domain_id": cls.ROS_DOMAIN_ID,
            "namespace": cls.ROS_NAMESPACE,
            "timeout": cls.ROS_TIMEOUT,
            "topics": cls.TOPICS
        }
    
    @classmethod
    def get_robot_config(cls) -> Dict[str, Any]:
        """Get robot-specific configuration"""
        return {
            "name": cls.ROBOT_NAME,
            "wheel_radius": cls.WHEEL_RADIUS,
            "wheelbase": cls.WHEELBASE,
            "counts_per_rev": cls.COUNTS_PER_REV,
            "min_speed": cls.MIN_SPEED,
            "max_speed": cls.MAX_SPEED,
            "max_angular_speed": cls.MAX_ANGULAR_SPEED
        }
    
    @classmethod
    def get_server_config(cls) -> Dict[str, Any]:
        """Get server configuration"""
        return {
            "host": cls.HOST,
            "port": cls.PORT,
            "debug": cls.DEBUG,
            "reload": cls.RELOAD
        }
