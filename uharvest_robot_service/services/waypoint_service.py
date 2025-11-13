from typing import List, Dict, Any
import asyncio

class WaypointService:
    """Service for managing robot waypoints according to uharvest specifications"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_waypoints(self) -> List[Dict[str, Any]]:
        """
        Get all available waypoints from the robot system.
        
        Returns:
            List of waypoint dictionaries with name, type, and pose
        """
        try:
            waypoints = await self.ros_interface.get_waypoints()
            return waypoints
        except Exception as e:
            raise Exception(f"Failed to get waypoints: {str(e)}")
    
    async def add_waypoint(self, name: str, waypoint_type: str, x: float, y: float, theta: float) -> bool:
        """
        Add a new waypoint to the system.
        
        Args:
            name: Waypoint name (e.g., "product_point", "1", "2", etc.)
            waypoint_type: Type of waypoint (delivery, production, charging, recycling)
            x: X coordinate
            y: Y coordinate  
            theta: Orientation in radians
            
        Returns:
            Success status
        """
        try:
            # Map API name and type to ROS ID and type
            ros_id, ros_type = self.ros_interface.node.map_api_to_ros(name, waypoint_type)
            
            # Append waypoint using ROS interface
            if self.ros_interface.node:
                self.ros_interface.node.append_waypoint(ros_id, ros_type, x, y, theta)
            
            return True
        except Exception as e:
            raise Exception(f"Failed to add waypoint: {str(e)}")
    
    async def update_waypoint(self, name: str, x: float, y: float, theta: float) -> bool:
        """
        Update an existing waypoint.
        
        Args:
            name: Waypoint name to update
            x: New X coordinate
            y: New Y coordinate
            theta: New orientation
            
        Returns:
            Success status
        """
        try:
            # For updating, we need to delete and re-add the waypoint
            # First get the current waypoint to preserve its type
            current_waypoints = await self.get_waypoints()
            target_waypoint = None
            
            for waypoint in current_waypoints:
                if waypoint["name"] == name:
                    target_waypoint = waypoint
                    break
            
            if target_waypoint:
                # Delete the old waypoint
                success = await self.delete_waypoint(name)
                if success:
                    # Add the updated waypoint
                    return await self.add_waypoint(name, target_waypoint["type"], x, y, theta)
                else:
                    return False
            else:
                return False
        except Exception as e:
            raise Exception(f"Failed to update waypoint: {str(e)}")
    
    async def delete_waypoint(self, name: str) -> bool:
        """
        Delete a waypoint by name.
        
        Args:
            name: Waypoint name to delete
            
        Returns:
            Success status
        """
        try:
            # Get current waypoints to find the type for mapping
            current_waypoints = await self.get_waypoints()
            target_waypoint = None
            
            for waypoint in current_waypoints:
                if waypoint["name"] == name:
                    target_waypoint = waypoint
                    break
            
            if target_waypoint:
                # Map API name and type to ROS ID
                ros_id, _ = self.ros_interface.node.map_api_to_ros(name, target_waypoint["type"])
                
                # Delete waypoint using ROS interface
                if self.ros_interface.node:
                    self.ros_interface.node.delete_waypoint_by_id(ros_id)
                return True
            else:
                return False
        except Exception as e:
            raise Exception(f"Failed to delete waypoint: {str(e)}")
    
    async def navigate_to_waypoint(self, waypoint_name: str) -> bool:
        """
        Navigate to a waypoint by name.
        
        Args:
            waypoint_name: Name of waypoint to navigate to
            
        Returns:
            Success status
        """
        try:
            # Get current waypoints to find the type for mapping
            current_waypoints = await self.get_waypoints()
            target_waypoint = None
            
            for waypoint in current_waypoints:
                if waypoint["name"] == waypoint_name:
                    target_waypoint = waypoint
                    break
            
            if target_waypoint:
                # Map API name and type to ROS ID
                ros_id, _ = self.ros_interface.node.map_api_to_ros(waypoint_name, target_waypoint["type"])
                
                # Navigate to waypoint using ROS interface
                if self.ros_interface.node:
                    self.ros_interface.node.goto_waypoint_by_id(ros_id)
                return True
            else:
                return False
        except Exception as e:
            raise Exception(f"Failed to navigate to waypoint: {str(e)}")
