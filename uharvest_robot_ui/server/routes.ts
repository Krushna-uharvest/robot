import type { Express } from "express";
import { createServer, type Server } from "http";
import { storage } from "./storage";
import { z } from "zod";

// Robot API configuration
const ROBOT_HOST = process.env.ROBOT_HOST || process.env.ROBOT_API_HOST || '0.0.0.0:8000';

//192.168.0.131
const ROBOT_BASE_URL = `http://${ROBOT_HOST}`;

// Demo navigation simulation state
let demoNavigationState = {
  isNavigating: false,
  startTime: 0,
  targetPoint: '',
  totalDistance: 0
};

// Validation schemas
const navigationCommandSchema = z.object({
  point: z.string().min(1),
});

const speedControlSchema = z.object({
  speed: z.number().min(0.3).max(1.0),
});

// Robot API client functions
async function fetchFromRobot(endpoint: string) {
  const response = await fetch(`${ROBOT_BASE_URL}${endpoint}`);
  if (!response.ok) {
    throw new Error(`Robot API error: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

async function postToRobot(endpoint: string, data: any) {
  const response = await fetch(`${ROBOT_BASE_URL}${endpoint}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });
  
  if (!response.ok) {
    throw new Error(`Robot API error: ${response.status} ${response.statusText}`);
  }
  
  return response.json();
}

async function postToRobotWithNoBody(endpoint: string, data?: any) {
  const response = await fetch(`${ROBOT_BASE_URL}${endpoint}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  
  if (!response.ok) {
    throw new Error(`Robot API error: ${response.status} ${response.statusText}`);
  }
  
  return response.json();
}


export async function registerRoutes(app: Express): Promise<Server> {
  
  // Get robot waypoints
  app.get("/api/robot/waypoints", async (req, res) => {
    try {
      const waypointsData = await fetchFromRobot('/api/v1/robot/waypoints');
      
      // Cache waypoints in storage for future reference
      if (waypointsData.waypoints) {
        for (const waypoint of waypointsData.waypoints) {
          await storage.createWaypoint({
            name: waypoint.name,
            type: waypoint.type,
            positionX: waypoint.pose.x.toString(),
            positionY: waypoint.pose.y.toString(),
            theta: waypoint.pose.theta.toString(),
          }).catch(() => {
            // Update if already exists
            storage.updateWaypoint(waypoint.name, {
              type: waypoint.type,
              positionX: waypoint.pose.x.toString(),
              positionY: waypoint.pose.y.toString(),
              theta: waypoint.pose.theta.toString(),
            });
          });
        }
      }
      
      res.json(waypointsData);
    } catch (error) {
      console.error('Robot not connected, using demo data');

      // Demo data that matches the API specification from your requirements
      const demoWaypoints = {
        waypoints: [
          { name: "1", type: "delivery", pose: { x: -1.97, y: -0.83, theta: -0.14 } },
          { name: "2", type: "delivery", pose: { x: -2.45, y: -1.20, theta: 0.25 } },
          { name: "3", type: "delivery", pose: { x: -1.50, y: -1.95, theta: 1.57 } },
          { name: "product_point", type: "production", pose: { x: -3.75, y: -0.27, theta: 0.06 } },
          { name: "charging_pile", type: "charging", pose: { x: -4.20, y: -1.80, theta: 1.22 } },
          { name: "recycling_point", type: "recycling", pose: { x: -0.45, y: -2.95, theta: -1.45 } }
        ]
      };
      
      res.json(demoWaypoints);
    }
  });

  // Create new waypoint
  app.post("/api/robot/waypoints", async (req, res) => {
    try {
      const waypointData = req.body;
      
      // Validate waypoint data
      const waypointSchema = z.object({
        name: z.string().min(1),
        type: z.enum(['delivery', 'production', 'charging', 'recycling']),
        pose: z.object({
          x: z.number(),
          y: z.number(),
          theta: z.number()
        })
      });
      
      const validatedWaypoint = waypointSchema.parse(waypointData);
      
      // Try to create waypoint on robot
      const result = await postToRobot('/api/v1/robot/waypoints', validatedWaypoint);
      
      // Also save to local storage
      await storage.createWaypoint({
        name: validatedWaypoint.name,
        type: validatedWaypoint.type,
        positionX: validatedWaypoint.pose.x.toString(),
        positionY: validatedWaypoint.pose.y.toString(),
        theta: validatedWaypoint.pose.theta.toString(),
      });
      
      res.json({ success: true, waypoint: validatedWaypoint });
    } catch (error) {
      console.error('Error creating waypoint:', error);
      
      // In demo mode, just save to storage
      try {
        const waypointData = req.body;
        await storage.createWaypoint({
          name: waypointData.name,
          type: waypointData.type,
          positionX: waypointData.pose.x.toString(),
          positionY: waypointData.pose.y.toString(),
          theta: waypointData.pose.theta.toString(),
        });
        
        res.json({ success: true, waypoint: waypointData, demo: true });
      } catch (storageError) {
        console.error('Storage error:', storageError);
        res.status(500).json({ error: 'Failed to create waypoint' });
      }
    }
  });

  // Get navigation status
  app.get("/api/robot/nav-status", async (req, res) => {
    try {
      const navStatus = await fetchFromRobot('/api/v1/robot/nav-status');
      res.json(navStatus);
    } catch (error) {
      console.error('Robot not connected, using demo navigation status');
      
      // Demo navigation simulation
      const currentTime = Date.now();
      let demoNavStatus;
      
      if (demoNavigationState.isNavigating) {
        const timeElapsed = currentTime - demoNavigationState.startTime;
        const simulatedDuration = 3000; // 3 seconds navigation time
        
        if (timeElapsed < simulatedDuration) {
          // Still navigating
          const remainingDistance = Math.max(0, demoNavigationState.totalDistance * (1 - timeElapsed / simulatedDuration));
          demoNavStatus = {
            res: 1, // Navigating
            reason: 0,
            goal: demoNavigationState.targetPoint,
            dist: Math.round(remainingDistance * 10) / 10,
            mileage: Math.round((demoNavigationState.totalDistance - remainingDistance) * 10) / 10
          };
        } else {
          // Navigation completed - show success for a bit then reset
          demoNavStatus = {
            res: 3, // Navigation success
            reason: 0, // Success
            goal: demoNavigationState.targetPoint,
            dist: 0.0,
            mileage: demoNavigationState.totalDistance
          };
          
          // Reset after showing success briefly
          setTimeout(() => {
            demoNavigationState.isNavigating = false;
            demoNavigationState.targetPoint = '';
          }, 2000);
        }
      } else {
        // Not navigating
        demoNavStatus = {
          res: 6, // Not navigating
          reason: 0, // Success
          goal: "",
          dist: 0.0,
          mileage: 0.0
        };
      }
      
      res.json(demoNavStatus);
    }
  });

  // Navigate to point
  app.post("/api/robot/navigate", async (req, res) => {
    try {
      const { point } = navigationCommandSchema.parse(req.body);
      
      // Log navigation start
      const navigationLog = await storage.createNavigationLog({
        targetPoint: point,
        status: 'started',
        endTime: null,
        distance: null,
        duration: null,
      });

      try {
        // Send navigation command to robot
        const result = await postToRobot('/api/v1/robot/goto', { point });
        
        if (result.status === 'success') {
          res.json({ status: 'success', message: `Navigation to ${point} started` });
        } else {
          // Update log with failure
          await storage.updateNavigationLog(navigationLog.id, {
            status: 'failed',
            endTime: new Date(),
          });
          
          res.status(400).json({ 
            error: 'Navigation command failed',
            details: result
          });
        }
      } catch (robotError) {
        console.error('Robot not connected, simulating navigation command');
        
        // Start demo navigation simulation
        demoNavigationState = {
          isNavigating: true,
          startTime: Date.now(),
          targetPoint: point,
          totalDistance: Math.random() * 3 + 1 // Random distance 1-4 meters
        };
        
        // Demo mode - simulate successful navigation command
        res.json({ 
          status: 'success', 
          message: `Demo: Navigation to ${point} started` 
        });
      }
    } catch (error) {
      console.error('Error sending navigation command:', error);
      
      if (error instanceof z.ZodError) {
        res.status(400).json({ 
          error: 'Invalid request data',
          details: error.errors
        });
      } else {
        res.status(500).json({ 
          error: 'Failed to send navigation command',
          message: error instanceof Error ? error.message : 'Unknown error'
        });
      }
    }
  });

  // Navigate to point with URL parameter (POST)
  app.post("/api/v1/robot/goto/:point", async (req, res) => {
    try {
      const point = req.params.point;
      
      // Validate point parameter
      if (!point || point.trim().length === 0) {
        return res.status(400).json({ error: 'Point parameter is required' });
      }

      // Log navigation start
      const navigationLog = await storage.createNavigationLog({
        targetPoint: point,
        status: 'started',
        endTime: null,
        distance: null,
        duration: null,
      });

      try {
        // Send navigation command to robot
        const result = await postToRobot('/cmd/nav_name', { point });
        
        if (result.status === 'success') {
          res.json({ status: 'success', message: `Navigation to ${point} started` });
        } else {
          // Update log with failure
          await storage.updateNavigationLog(navigationLog.id, {
            status: 'failed',
            endTime: new Date(),
          });
          
          res.status(400).json({ 
            error: 'Navigation command failed',
            details: result
          });
        }
      } catch (robotError) {
        console.error('Robot not connected, simulating navigation command');
        
        // Start demo navigation simulation
        demoNavigationState = {
          isNavigating: true,
          startTime: Date.now(),
          targetPoint: point,
          totalDistance: Math.random() * 3 + 1 // Random distance 1-4 meters
        };

        res.json({ status: 'success', message: `Navigation to ${point} started (demo mode)` });
      }
    } catch (error) {
      console.error('Error in navigation:', error);
      res.status(500).json({ error: 'Internal server error' });
    }
  });

  // Emergency stop 
  app.post("/api/robot/emergency-stop", async (req, res) => {
    try {
      // send emergency stop command 
        try {
          // Fallback: try to cancel current navigation
          const result = await postToRobotWithNoBody('/api/v1/cmd/emergency_stop');
          res.json({ 
            status: 'success', 
            message: 'Emergency stop executed via navigation cancel',
            fallback: true
          });
        } catch (fallbackError) {
          console.error('Robot not connected, simulating emergency stop');
          res.json({ 
            status: 'success', 
            message: 'Demo: Emergency stop executed'
          });
        }
    } catch (error) {
      console.error('Error executing emergency stop:', error);
      res.status(500).json({ 
        error: 'Failed to execute emergency stop',
        message: error instanceof Error ? error.message : 'Unknown error'
      });
    }
  });

  // Get navigation logs (for debugging/monitoring)
  app.get("/api/robot/logs", async (req, res) => {
    try {
      const limit = req.query.limit ? parseInt(req.query.limit as string) : 50;
      const logs = await storage.getNavigationLogs(limit);
      res.json(logs);
    } catch (error) {
      console.error('Error fetching navigation logs:', error);
      res.status(500).json({ 
        error: 'Failed to fetch navigation logs',
        message: error instanceof Error ? error.message : 'Unknown error'
      });
    }
  });

  // Set navigation maximum speed
  app.post("/api/robot/set-speed", async (req, res) => {
    try {
      const { speed } = speedControlSchema.parse(req.body);

      try {
        const result = await postToRobot('/cmd/max_speed', { speed });
        res.json(result);
      } catch (robotError) {
        console.error('Robot not connected, simulating speed control');
        res.json({ 
          status: 'success', 
          message: `Demo: Speed set to ${speed} m/s` 
        });
      }
    } catch (error) {
      console.error('Error setting speed:', error);
      
      if (error instanceof z.ZodError) {
        res.status(400).json({ 
          error: 'Invalid speed value',
          details: error.errors
        });
      } else {
        res.status(500).json({ 
          error: 'Failed to set speed',
          message: error instanceof Error ? error.message : 'Unknown error'
        });
      }
    }
  });

  // Get power management status
  app.get('/api/robot/power-status', async (req, res) => {
    try {
      const powerStatus = await fetchFromRobot('/api/v1/robot/power-status');
      res.json(powerStatus);
    } catch (error) {
      console.error('Robot not connected, using demo power status');
      
      // Demo power management data
      const demoPowerStatus = {
        battery: 85, // Demo with 85% battery
        chargeFlag: 2, // 1 Not charging, 2 Charging.
        emergencyButton: 1 // Not pressed (1 is normal state, 0 is pressed)
      };
      
      res.json(demoPowerStatus);
    }
  });

  // Get robot stuck status
  app.get('/api/robot/stuck', async (req, res) => {
    try {
      const stuckStatus = await fetchFromRobot('/api/v1/robot/stuck');
      res.json(stuckStatus);
    } catch (error) {
      console.error('Robot not connected, using demo stuck status');
      
      // Demo stuck status - randomly return true/false for testing
      const demoStuckStatus = {
    shouldplay: Math.random() > 1
       // shouldplay: true // Always simulate stuck for demo purposes
      };
      
      res.json(demoStuckStatus);
    }
  });

  // Charging command
  app.post("/api/robot/charge", async (req, res) => {
    try {
      const command = {
        type: req.body.type,
        point: req.body.point
      };
      
      try {
        const result = await postToRobot('/cmd/charge', command);
        res.json(result);
      } catch (robotError) {
        console.error('Robot not connected, simulating charging command');
        
        // Demo mode - simulate successful charging command
        res.json({ 
          status: 'success', 
          message: `Demo: Charging command executed successfully` 
        });
      }
    } catch (error) {
      console.error('Error sending charging command:', error);
      
      if (error instanceof z.ZodError) {
        res.status(400).json({ 
          error: 'Invalid request data',
          details: error.errors
        });
      } else {
        res.status(500).json({ 
          error: 'Failed to send charging command',
          message: error instanceof Error ? error.message : 'Unknown error'
        });
      }
    }
  });

  // Admin Panel API Routes
  
  // Get robot map data
  app.get("/api/v1/robot/map", async (req, res) => {
    try {
      const mapData = await fetchFromRobot('/api/v1/robot/map');
      res.json(mapData);
    } catch (error) {
      console.error('Robot not connected, returning demo map data');
      
      // Create a simple demo map as base64 PNG (a simple grid pattern)
      const width = 800;
      const height = 480; // Approximate pixel size based on real data
      
      // Simple SVG-based demo map
      const svgMap = `
        <svg width="${width}" height="${height}" xmlns="http://www.w3.org/2000/svg">
          <rect width="100%" height="100%" fill="#f0f0f0"/>
          <!-- Grid lines -->
          ${Array.from({length: Math.floor(width/50)}, (_, i) => 
            `<line x1="${i*50}" y1="0" x2="${i*50}" y2="${height}" stroke="#d0d0d0" stroke-width="1"/>`
          ).join('')}
          ${Array.from({length: Math.floor(height/50)}, (_, i) => 
            `<line x1="0" y1="${i*50}" x2="${width}" y2="${i*50}" stroke="#d0d0d0" stroke-width="1"/>`
          ).join('')}
          <!-- Some demo obstacles -->
          <rect x="200" y="150" width="100" height="20" fill="#404040"/>
          <rect x="500" y="200" width="20" height="150" fill="#404040"/>
          <rect x="300" y="300" width="200" height="30" fill="#404040"/>
          <rect x="100" y="250" width="30" height="100" fill="#404040"/>
          <!-- Center reference point -->
          <circle cx="400" cy="240" r="5" fill="#ff6b6b"/>
        </svg>
      `;
      
      // Convert SVG to base64
      const imageBase64 = `data:image/svg+xml;base64,${Buffer.from(svgMap).toString('base64')}`;
      
      // Return demo map data matching the real format
      res.json({
        image: imageBase64,
        metadata: {
          offsets: { x: 240, y: 0 },
          origin_pose: { x: -4.03, y: -5.96, theta: 0 },
          x_size: 18.350000381469727,
          y_size: 10.949999809265137,
          resolution: 0.02281250033993274
        }
      });
    }
  });

  // Get robot pose
  app.get("/api/v1/robot/pose", async (req, res) => {
    try {
      const poseData = await fetchFromRobot('/api/v1/robot/pose');
      res.json(poseData);
    } catch (error) {
      console.error('Robot not connected, returning demo pose data');
      // Return demo pose data with some movement simulation
      const time = Date.now() / 1000;
      res.json({
        x: Math.sin(time * 0.1) * 2,
        y: Math.cos(time * 0.1) * 2,
        theta: time * 0.05 % (2 * Math.PI)
      });
    }
  });

  // Get lidar scan data
  app.get("/api/v1/robot/scan/data", async (req, res) => {
    try {
      const scanData = await fetchFromRobot('/api/v1/robot/scan/data');
      res.json(scanData);
    } catch (error) {
      console.error('Robot not connected, returning demo scan data');
      // Return demo lidar scan data
      const points = [];
      const numPoints = 360;
      const time = Date.now() / 1000;
      
      for (let i = 0; i < numPoints; i++) {
        const angle = (i / numPoints) * 2 * Math.PI;
        const distance = 3 + Math.sin(angle * 4 + time) * 1;
        points.push({
          x: Math.cos(angle) * distance,
          y: Math.sin(angle) * distance,
          distance: distance
        });
      }
      
      res.json({
        points,
        timestamp: new Date().toISOString(),
        total_points: numPoints
      });
    }
  });

  // Set robot velocity (for joystick control)
  app.post("/api/v1/robot/velocity/set", async (req, res) => {
    try {
      const { linear_x, angular_z } = req.body;
      
      // Validate velocity parameters
      if (typeof linear_x !== 'number' || typeof angular_z !== 'number') {
        return res.status(400).json({ 
          error: 'Invalid velocity parameters',
          message: 'linear_x and angular_z must be numbers'
        });
      }

      // Optional: Add velocity limits for safety
      const maxLinearVel = 1.0; // m/s
      const maxAngularVel = 2.0; // rad/s
      
      const clampedLinearX = Math.max(-maxLinearVel, Math.min(maxLinearVel, linear_x));
      const clampedAngularZ = Math.max(-maxAngularVel, Math.min(maxAngularVel, angular_z));

      try {
        // Send velocity command to robot
        const result = await postToRobot('/api/v1/robot/velocity/set', {
          linear_x: clampedLinearX,
          angular_z: clampedAngularZ
        });
        
        res.json({ 
          status: 'success', 
          message: 'Velocity command sent',
          applied_velocity: { linear_x: clampedLinearX, angular_z: clampedAngularZ }
        });
      } catch (robotError) {
        console.error('Robot not connected, simulating velocity control');
        res.json({ 
          status: 'success', 
          message: `Demo: Velocity set to linear_x=${clampedLinearX.toFixed(2)}, angular_z=${clampedAngularZ.toFixed(2)}`,
          applied_velocity: { linear_x: clampedLinearX, angular_z: clampedAngularZ }
        });
      }
    } catch (error) {
      console.error('Error setting robot velocity:', error);
      res.status(500).json({ 
        error: 'Failed to set robot velocity',
        message: error instanceof Error ? error.message : 'Unknown error'
      });
    }
  });

  // Create HTTP server
  const httpServer = createServer(app);
  return httpServer;
}
