#!/usr/bin/env python3
"""
UHarvest Robot API Server
Main entry point for the robot API service
"""

import uvicorn
import logging
import sys
import signal
import asyncio
from config import Config

# Configure logging
logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL.upper()),
    format=Config.LOG_FORMAT
)

logger = logging.getLogger(__name__)

def signal_handler(sig, frame):
    """Handle shutdown signals gracefully"""
    logger.info("Received shutdown signal, stopping server...")
    sys.exit(0)

def main():
    """Main entry point"""
    try:
        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        logger.info(f"Starting {Config.API_TITLE} v{Config.API_VERSION}")
        logger.info(f"Server will run on {Config.HOST}:{Config.PORT}")
        
        # Get server configuration
        server_config = Config.get_server_config()
        
        # Run the server
        uvicorn.run(
            "main:app",
            host=server_config["host"],
            port=server_config["port"],
            reload=server_config["reload"],
            log_level=Config.LOG_LEVEL.lower(),
            access_log=True
        )
        
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Failed to start server: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
