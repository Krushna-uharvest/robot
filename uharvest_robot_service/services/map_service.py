from typing import Dict, Any

class MapService:
    """Service for managing robot map data"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_map(self) -> Dict[str, Any]:
        """
        Get robot map image and metadata.
        
        Returns:
            Dictionary with base64-encoded image and metadata
        """
        try:
            map_data = await self.ros_interface.get_map()
            return map_data
        except Exception as e:
            raise Exception(f"Failed to get map data: {str(e)}")
