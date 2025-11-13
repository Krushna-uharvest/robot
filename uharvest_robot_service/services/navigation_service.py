from typing import Dict, Any
import asyncio

class NavigationService:
    """Service for managing robot navigation"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_nav_status(self) -> Dict[str, Any]:
        """
        Get robot navigation status from ROS interface.
        
        The status is automatically updated in real-time from /robot/status topic.
        
        Returns:
            Dictionary with res, reason, goal, dist, mileage
            
        Format:
            - res: navigation phase (1=start, 3=result, 6=normal)
            - reason: result code (0=success/normal, 1=failed for res=3)
            - goal: name of current navigation target
            - dist: distance to target point (kept as 0.0 as requested)
            - mileage: distance traveled during this navigation
        """
        try:
            nav_status = await self.ros_interface.get_nav_status()
            return nav_status
        except Exception as e:
            raise Exception(f"Failed to get navigation status: {str(e)}")
    
    async def start_navigation(self, goal_name: str) -> bool:
        """
        Start navigation to a specific waypoint by name.
        
        Args:
            goal_name: Name of the target waypoint
            
        Returns:
            Success status
            
        Note: Navigation status will be automatically updated via /robot/status topic
        """
        try:
            # Look up the waypoint by name
            waypoints = await self.ros_interface.get_waypoints()
            target_waypoint = None
            
            for waypoint in waypoints:
                if waypoint["name"] == goal_name:
                    target_waypoint = waypoint
                    break
            
            if target_waypoint:
                # Navigate to the waypoint coordinates
                await self.ros_interface.set_navigation_goal(
                    target_waypoint["pose"]["x"],
                    target_waypoint["pose"]["y"],
                    target_waypoint["pose"]["theta"]
                )
                return True
            else:
                # Waypoint not found
                return False
                
        except Exception as e:
            raise Exception(f"Failed to start navigation: {str(e)}")

    async def start_navigation_to_coordinates(self, x: float, y: float, theta: float, goal_name: str = "") -> bool:
        """
        Start navigation to specific coordinates.
        
        Args:
            x: X coordinate
            y: Y coordinate
            theta: Orientation in radians
            goal_name: Optional name for the goal (not used in navigation status)
            
        Returns:
            Success status
            
        Note: Navigation status will be automatically updated via /robot/status topic
        """
        try:
            # Set navigation goal with coordinates
            await self.ros_interface.set_navigation_goal(x, y, theta)
            return True
        except Exception as e:
            raise Exception(f"Failed to start navigation to coordinates: {str(e)}")
    
    async def cancel_navigation(self) -> bool:
        """
        Cancel current navigation.
        
        Returns:
            Success status
            
        Note: Navigation status will be automatically updated via /robot/status topic
        """
        try:
            await self.ros_interface.cancel_goal()
            return True
        except Exception as e:
            raise Exception(f"Failed to cancel navigation: {str(e)}")
    
    async def pause_navigation(self) -> bool:
        """
        Pause current navigation.
        
        Returns:
            Success status
        """
        try:
            if self.ros_interface.node:
                self.ros_interface.node.send_navigation_command("pause")
            return True
        except Exception as e:
            raise Exception(f"Failed to pause navigation: {str(e)}")
    
    async def resume_navigation(self) -> bool:
        """
        Resume paused navigation.
        
        Returns:
            Success status
        """
        try:
            if self.ros_interface.node:
                self.ros_interface.node.send_navigation_command("resume")
            return True
        except Exception as e:
            raise Exception(f"Failed to resume navigation: {str(e)}")
    
    async def get_current_goal(self) -> Dict[str, Any]:
        """
        Get information about the current navigation goal.
        
        Returns:
            Current goal information based on real-time navigation status
        """
        try:
            nav_status = await self.get_nav_status()
            return {
                "goal_name": nav_status.get("goal", ""),
                "distance_to_goal": nav_status.get("dist", 0.0),
                "is_active": nav_status.get("res") == 1,  # Active when res=1 (navigating)
                "status": "navigating" if nav_status.get("res") == 1 else 
                         "completed" if nav_status.get("res") == 3 else "idle"
            }
        except Exception as e:
            raise Exception(f"Failed to get current goal: {str(e)}")
