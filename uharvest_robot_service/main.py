from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
from datetime import datetime

# Import ROS interface and services
from ros.ros_interface import RosInterface
from services.waypoint_service import WaypointService
from services.power_service import PowerService
from services.navigation_service import NavigationService
from services.command_service import CommandService
from services.velocity_service import VelocityService
from services.map_service import MapService
from services.lidar_service import LidarService
from services.pose_service import PoseService
from services.stuck_service import StuckService
from services.callbell_service import CallbellService

# Import controllers
from controllers.waypoint_controller import WaypointController
from controllers.power_controller import PowerController
from controllers.navigation_controller import NavigationController
from controllers.command_controller import CommandController
from controllers.velocity_controller import VelocityController
from controllers.map_controller import MapController
from controllers.lidar_controller import LidarController
from controllers.pose_controller import PoseController
from controllers.stuck_controller import StuckController
from controllers.callbell_controller import CallbellController

# Import models
from models.schemas import HealthResponse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="UHarvest Robot API",
    version="1.0.0",
    description="REST API for UHarvest Robot Control System",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables for services and controllers
ros_interface = None
services = {}
controllers = {}

@app.on_event("startup")
async def startup_event():
    """Initialize ROS interface and services on startup"""
    global ros_interface, services, controllers
    
    try:
        logger.info("Starting UHarvest Robot API...")
        
        # Initialize ROS interface
        ros_interface = RosInterface()
        await ros_interface.initialize()
        
        # Initialize services
        services = {
            'waypoint': WaypointService(ros_interface),
            'power': PowerService(ros_interface),
            'navigation': NavigationService(ros_interface),
            'command': CommandService(ros_interface),
            'velocity': VelocityService(ros_interface),
            'map': MapService(ros_interface),
            'lidar': LidarService(ros_interface),
            'pose': PoseService(ros_interface),
            'stuck': StuckService(ros_interface),
            'callbell': CallbellService(ros_interface)
        }
        
        # Initialize controllers
        controllers = {
            'waypoint': WaypointController(services['waypoint']),
            'power': PowerController(services['power']),
            'navigation': NavigationController(services['navigation']),
            'command': CommandController(services['command']),
            'velocity': VelocityController(services['velocity']),
            'map': MapController(services['map']),
            'lidar': LidarController(services['lidar']),
            'pose': PoseController(services['pose']),
            'stuck': StuckController(services['stuck']),
            'callbell': CallbellController(services['callbell'])
        }
        
        # Include routers
        for controller in controllers.values():
            app.include_router(controller.router)
        
        logger.info("UHarvest Robot API started successfully")
        
    except Exception as e:
        logger.error(f"Failed to start API: {e}")
        raise e

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up ROS interface on shutdown"""
    global ros_interface
    
    try:
        logger.info("Shutting down UHarvest Robot API...")
        if ros_interface:
            await ros_interface.shutdown()
        logger.info("UHarvest Robot API shutdown complete")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        ros_status = ros_interface.is_alive() if ros_interface else False
        return HealthResponse(
            status="healthy" if ros_status else "degraded",
            ros_status=ros_status,
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            ros_status=False,
            timestamp=datetime.now().isoformat()
        )

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "name": "UHarvest Robot API",
        "version": "1.0.0",
        "description": "REST API for UHarvest Robot Control System",
        "docs_url": "/docs",
        "health_url": "/health"
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
