from typing import Dict, Any, Optional
import asyncio

class VelocityService:
    """Service for managing robot velocity and speed control"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
        
        # Speed limits
        self.min_speed = 0.3  # m/s
        self.max_speed = 1.0  # m/s
        self.current_max_speed = 1.0  # Current maximum speed setting
    
    async def set_max_speed(self, speed: float) -> bool:
        """
        Set maximum robot speed.
        
        Args:
            speed: Maximum speed in m/s (must be between 0.3 and 1.0)
            
        Returns:
            Success status
        """
        try:
            if not (self.min_speed <= speed <= self.max_speed):
                raise ValueError(f"Speed must be between {self.min_speed} and {self.max_speed} m/s")
            
            self.current_max_speed = speed
            
            # Set the velocity using ROS interface
            await self.ros_interface.set_max_speed(speed)
            
            return True
        except Exception as e:
            raise Exception(f"Failed to set max speed: {str(e)}")
    
    async def get_max_speed(self) -> float:
        """
        Get current maximum speed setting.
        
        Returns:
            Maximum speed in m/s
        """
        return self.current_max_speed
    
    async def set_velocity(self, linear_x: float, angular_z: float) -> bool:
        """
        Set robot velocity directly.
        
        Args:
            linear_x: Linear velocity in m/s
            angular_z: Angular velocity in rad/s
            
        Returns:
            Success status
        """
        try:
            # Clamp linear velocity to max speed
            if abs(linear_x) > self.current_max_speed:
                linear_x = self.current_max_speed if linear_x > 0 else -self.current_max_speed
            
            if self.ros_interface.node:
                self.ros_interface.node.set_velocity(linear_x, angular_z)
            
            return True
        except Exception as e:
            raise Exception(f"Failed to set velocity: {str(e)}")
    
    async def get_current_velocity(self) -> Dict[str, float]:
        """
        Get current robot velocity.
        
        Returns:
            Dictionary with linear and angular velocity
        """
        try:
            if self.ros_interface.latest_velocity:
                return {
                    "linear_x": self.ros_interface.latest_velocity["linear"],
                    "angular_z": self.ros_interface.latest_velocity["angular"]
                }
            else:
                return {"linear_x": 0.0, "angular_z": 0.0}
        except Exception as e:
            raise Exception(f"Failed to get current velocity: {str(e)}")
    
    async def stop_robot(self) -> bool:
        """
        Stop robot immediately by setting velocity to zero.
        
        Returns:
            Success status
        """
        try:
            await self.set_velocity(0.0, 0.0)
            return True
        except Exception as e:
            raise Exception(f"Failed to stop robot: {str(e)}")
    
    async def move_forward(self, speed: Optional[float] = None) -> bool:
        """
        Move robot forward at specified speed.
        
        Args:
            speed: Forward speed in m/s (uses max speed if not specified)
            
        Returns:
            Success status
        """
        try:
            if speed is None:
                speed = self.current_max_speed
            
            await self.set_velocity(speed, 0.0)
            return True
        except Exception as e:
            raise Exception(f"Failed to move forward: {str(e)}")
    
    async def move_backward(self, speed: Optional[float] = None) -> bool:
        """
        Move robot backward at specified speed.
        
        Args:
            speed: Backward speed in m/s (uses max speed if not specified)
            
        Returns:
            Success status
        """
        try:
            if speed is None:
                speed = self.current_max_speed
            
            await self.set_velocity(-speed, 0.0)
            return True
        except Exception as e:
            raise Exception(f"Failed to move backward: {str(e)}")
    
    async def rotate_left(self, angular_speed: float = 0.5) -> bool:
        """
        Rotate robot left at specified angular speed.
        
        Args:
            angular_speed: Angular speed in rad/s
            
        Returns:
            Success status
        """
        try:
            await self.set_velocity(0.0, angular_speed)
            return True
        except Exception as e:
            raise Exception(f"Failed to rotate left: {str(e)}")
    
    async def rotate_right(self, angular_speed: float = 0.5) -> bool:
        """
        Rotate robot right at specified angular speed.
        
        Args:
            angular_speed: Angular speed in rad/s
            
        Returns:
            Success status
        """
        try:
            await self.set_velocity(0.0, -angular_speed)
            return True
        except Exception as e:
            raise Exception(f"Failed to rotate right: {str(e)}")
    
    def validate_speed(self, speed: float) -> bool:
        """
        Validate if speed is within acceptable limits.
        
        Args:
            speed: Speed value to validate
            
        Returns:
            True if valid, False otherwise
        """
        return self.min_speed <= abs(speed) <= self.max_speed
    
    def get_speed_limits(self) -> Dict[str, float]:
        """
        Get speed limits for the robot.
        
        Returns:
            Dictionary with min_speed, max_speed, and current_max_speed
        """
        return {
            "min_speed": self.min_speed,
            "max_speed": self.max_speed,
            "current_max_speed": self.current_max_speed
        }
