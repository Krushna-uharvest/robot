from typing import Dict, Any
import asyncio

class CommandService:
    """Service for handling robot commands"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
        
        # Valid navigation commands
        self.valid_nav_commands = [
            "pause", "resume", "cancel_current", "cancel_all"
        ]
    
    async def cancel_goal(self) -> bool:
        """
        Cancel the current navigation goal.
        
        Returns:
            Success status
        """
        try:
            await self.ros_interface.cancel_goal()
            return True
        except Exception as e:
            raise Exception(f"Failed to cancel goal: {str(e)}")
    
    async def cancel_all_goals(self) -> bool:
        """
        Cancel all queued navigation goals.
        
        Returns:
            Success status
        """
        try:
            if self.ros_interface.node:
                self.ros_interface.node.send_navigation_command("cancel_all")
            return True
        except Exception as e:
            raise Exception(f"Failed to cancel all goals: {str(e)}")
    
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
    
    async def send_navigation_command(self, command: str) -> bool:
        """
        Send a navigation command to the robot.
        
        Args:
            command: Command string (pause, resume, cancel_current, cancel_all)
            
        Returns:
            Success status
        """
        try:
            if command not in self.valid_nav_commands:
                raise ValueError(f"Invalid command. Valid commands: {self.valid_nav_commands}")
            
            if self.ros_interface.node:
                self.ros_interface.node.send_navigation_command(command)
            return True
        except Exception as e:
            raise Exception(f"Failed to send navigation command: {str(e)}")
    
    async def emergency_stop(self) -> bool:
        """
        Trigger emergency stop.
        
        Returns:
            Success status
        """
        try:
            # Emergency stop would typically:
            # 1. Stop all motion immediately
            # 2. Cancel all navigation goals
            # 3. Set emergency flag
            
            await self.cancel_all_goals()
            
            # Set velocity to zero
            if self.ros_interface.node:
                self.ros_interface.node.set_velocity(0.0, 0.0)
            
            return True
        except Exception as e:
            raise Exception(f"Failed to execute emergency stop: {str(e)}")
    
    async def reset_system(self) -> bool:
        """
        Reset robot system to initial state.
        
        Returns:
            Success status
        """
        try:
            # System reset would typically:
            # 1. Cancel all goals
            # 2. Reset navigation state
            # 3. Clear error flags
            
            await self.cancel_all_goals()
            
            # Reset navigation status
            self.ros_interface.latest_nav_status = {
                "res": 6,  # Normal status
                "reason": 0,
                "goal": "",
                "dist": 0.0,
                "mileage": 0.0
            }
            
            return True
        except Exception as e:
            raise Exception(f"Failed to reset system: {str(e)}")
    
    async def get_command_status(self) -> Dict[str, Any]:
        """
        Get status of recent commands.
        
        Returns:
            Command status information
        """
        try:
            nav_status = await self.ros_interface.get_nav_status()
            
            return {
                "last_command": "none",  # Would track last executed command
                "command_success": True,
                "navigation_active": nav_status.get("res") == 1,
                "system_ready": not self.ros_interface.latest_emergency
            }
        except Exception as e:
            raise Exception(f"Failed to get command status: {str(e)}")
