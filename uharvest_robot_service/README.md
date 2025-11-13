# UHarvest Robot API Service

A REST API service for controlling and monitoring the UHarvest robot system using ROS2.

## Features

This API provides the following endpoints:

### 1. Waypoints Management
- `GET /api/v1/robot/waypoints` - Get all available waypoints
- `POST /api/v1/robot/waypoints` - Create a new waypoint  
- `PUT /api/v1/robot/waypoints/{name}` - Update existing waypoint
- `DELETE /api/v1/robot/waypoints/{name}` - Delete waypoint

### 2. Power Status
- `GET /api/v1/robot/power-status` - Get battery, charging, and emergency status
- `GET /api/v1/robot/power/battery` - Get battery level only
- `GET /api/v1/robot/power/charging` - Get charging status only
- `GET /api/v1/robot/power/emergency` - Get emergency status only

### 3. Navigation Status
- `GET /api/v1/robot/nav-status` - Get current navigation status
- `POST /api/v1/robot/navigation/goal` - Set navigation goal
- `POST /api/v1/robot/navigation/command` - Send navigation commands
- `GET /api/v1/robot/navigation/current-goal` - Get current goal info

### 4. Robot Commands  
- `POST /api/v1/cmd/cancel_goal` - Cancel current navigation goal
- `POST /api/v1/cmd/cancel_all_goals` - Cancel all goals
- `POST /api/v1/cmd/pause` - Pause navigation
- `POST /api/v1/cmd/resume` - Resume navigation
- `POST /api/v1/cmd/emergency_stop` - Emergency stop
- `POST /api/v1/cmd/reset` - Reset system

### 5. Velocity Control
- `POST /api/v1/cmd/max_speed` - Set maximum speed (0.3-1.0 m/s)
- `GET /api/v1/robot/velocity/max` - Get max speed setting
- `POST /api/v1/robot/velocity/set` - Set velocity directly
- `GET /api/v1/robot/velocity/get` - Get current velocity
- `POST /api/v1/robot/motion/stop` - Stop robot
- `POST /api/v1/robot/motion/forward` - Move forward
- `POST /api/v1/robot/motion/backward` - Move backward
- `POST /api/v1/robot/motion/rotate_left` - Rotate left
- `POST /api/v1/robot/motion/rotate_right` - Rotate right

### 6. System Health
- `GET /health` - Health check endpoint
- `GET /` - API information

## Project Structure

```
uharvest_robot_service/
├── main.py                 # FastAPI application entry point
├── run.py                  # Server startup script
├── config.py              # Configuration settings
├── requirements.txt       # Python dependencies
├── README.md              # This file
├── ros/                   # ROS2 integration
│   ├── __init__.py
│   └── ros_interface.py   # ROS node and topic handling
├── services/              # Business logic services
│   ├── __init__.py
│   ├── waypoint_service.py
│   ├── power_service.py
│   ├── navigation_service.py
│   ├── command_service.py
│   └── velocity_service.py
├── controllers/           # API endpoint controllers
│   ├── __init__.py
│   ├── waypoint_controller.py
│   ├── power_controller.py
│   ├── navigation_controller.py
│   ├── command_controller.py
│   └── velocity_controller.py
└── models/               # Data models and schemas
    ├── __init__.py
    └── schemas.py
```

## Installation

### Prerequisites
- ROS2 (Humble or later)
- Python 3.8+
- pip

### Setup

1. **Clone or extract the project:**
   ```bash
   cd c:\Work\uharvest_robot_service
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Source ROS2 environment:**
   ```bash
   # On Windows with ROS2 installed
   call C:\dev\ros2_humble\local_setup.bat
   
   # On Linux 
   source /opt/ros/humble/setup.bash
   ```

## Usage

### Starting the API Server

**Method 1: Using the run script (recommended)**
```bash
python run.py
```

**Method 2: Using uvicorn directly**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Method 3: Using Python module**
```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### Accessing the API

- **API Documentation (Swagger):** http://localhost:8000/docs
- **Alternative Documentation (ReDoc):** http://localhost:8000/redoc  
- **Health Check:** http://localhost:8000/health
- **API Root:** http://localhost:8000/

### Example API Calls

**Get waypoints:**
```bash
curl -X GET "http://localhost:8000/api/v1/robot/waypoints"
```

**Get power status:**
```bash
curl -X GET "http://localhost:8000/api/v1/robot/power-status"
```

**Cancel current goal:**
```bash
curl -X POST "http://localhost:8000/api/v1/cmd/cancel_goal"
```

**Set max speed:**
```bash
curl -X POST "http://localhost:8000/api/v1/cmd/max_speed" \
  -H "Content-Type: application/json" \
  -d '{"speed": 0.5}'
```

## Configuration

Environment variables can be set to customize the behavior:

```bash
# Server settings
export API_HOST=0.0.0.0
export API_PORT=8000
export DEBUG=false

# ROS settings  
export ROS_DOMAIN_ID=0
export ROS_NAMESPACE=""

# Robot parameters
export ROBOT_NAME=uharvest_robot
export MIN_SPEED=0.3
export MAX_SPEED=1.0

# Logging
export LOG_LEVEL=INFO
```

## ROS2 Topics

The API interfaces with these ROS2 topics:

### Motion & System Topics
- `/robot/velocity/set` - Send target velocities
- `/robot/velocity/get` - Current velocity from odometry  
- `/robot/system_status` - System status information
- `/robot/power/battery` - Battery level (0-100%)
- `/robot/power/charging` - Charging status
- `/robot/power/emergency` - Emergency stop status
- `/robot/navigation/distance` - Distance traveled

### Navigation & Pose Topics  
- `/robot/navigation/goal/set` - Set navigation goal
- `/robot/navigation/goal_queue` - Queued goals list
- `/robot/navigation/goal/get` - Current active goal
- `/robot/navigation/command` - Navigation commands
- `/robot/pose/get` - Robot pose in map frame

### Waypoint Topics
- `/waypoints/list/set` - Set complete waypoint list (format: `[id,name,desc,[x,y,theta]],...`)
- `/waypoints/list/get` - Request current waypoint list
- `/waypoints/list` - Receive waypoint list from robot
- `/waypoints/add` - Add waypoint by ID to navigation queue

### Waypoint Topic Commands

**1. Set waypoints:**
```bash
ros2 topic pub /waypoints/list/set std_msgs/msg/String "{data: '[1,Home,start,[0,0,0]],[2,PickUp,pickup,[1.2,3.4,1.57]]'}"
```

**2. Get waypoints:**
```bash
ros2 topic pub /waypoints/list/get std_msgs/msg/Empty "{}"
```

**3. Listen for waypoints:**
```bash
ros2 topic echo /waypoints/list std_msgs/msg/String
```

**4. Add waypoint by ID to navigation:**
```bash
ros2 topic pub /waypoints/add std_msgs/msg/Int32 "{data: 2}"
```

### Waypoint Format
Waypoints use the format: `[id,name,description,[x,y,theta]]`
- `id`: Numeric waypoint identifier
- `name`: Waypoint name (e.g., "Home", "PickUp")  
- `description`: Waypoint description/type (e.g., "start", "pickup", "action", "charging")
- `[x,y,theta]`: Coordinates (x, y in meters, theta in radians)

## Development

### Adding New Endpoints

1. **Create service in `services/`** - Business logic
2. **Create controller in `controllers/`** - API endpoints  
3. **Add models in `models/schemas.py`** - Request/response models
4. **Register controller in `main.py`** - Include router

### Testing

The API includes comprehensive error handling and logging. Check the console output for debugging information.

### Mock Data

Currently uses mock waypoint data as specified in requirements. Real waypoint integration with ROS topics can be implemented in `waypoint_service.py`.

## Troubleshooting

**Common Issues:**

1. **Import errors for ROS packages:** Make sure ROS2 environment is sourced
2. **Port already in use:** Change the port in config or kill existing process
3. **ROS node fails to start:** Check ROS2 installation and topic availability
4. **API timeouts:** Increase timeout values in `config.py`

**Logs:**
Check console output for detailed error messages and debugging information.

## License

Signed by UHarvest Offcials.
