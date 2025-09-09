#!/usr/bin/env python3
"""
Script to register Containerlab cEOS devices to Consul
Service name: veos-gnmic
Health check: TCP on port 6030
"""

import requests
import json
import time
import sys
import logging
from typing import Dict, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Consul configuration
CONSUL_ADDRESS = "http://127.0.0.1:8500"
SERVICE_NAME = "veos-gnmic"
HEALTH_CHECK_PORT = 6030

# cEOS devices from topology
CEOS_DEVICES = [
    {"name": "spine1", "ip": "172.100.100.2"},
    {"name": "spine2", "ip": "172.100.100.3"},
    {"name": "spine3", "ip": "172.100.100.8"},
    {"name": "spine4", "ip": "172.100.100.9"},
    {"name": "spine5", "ip": "172.100.100.12"},
    {"name": "spine6", "ip": "172.100.100.13"},
    {"name": "spine7", "ip": "172.100.100.14"},
    {"name": "spine8", "ip": "172.100.100.15"},
    {"name": "leaf1-a", "ip": "172.100.100.4"},
    {"name": "leaf1-b", "ip": "172.100.100.5"},
    {"name": "leaf2-a", "ip": "172.100.100.16"},
    {"name": "leaf2-b", "ip": "172.100.100.17"},
]

def check_consul_connectivity() -> bool:
    """Check if Consul is accessible"""
    try:
        response = requests.get(f"{CONSUL_ADDRESS}/v1/status/leader", timeout=5)
        return response.status_code == 200
    except requests.exceptions.RequestException as e:
        logger.error(f"Error connecting to Consul at {CONSUL_ADDRESS}: {e}")
        return False

def register_service(device: Dict[str, str]) -> bool:
    """Register a single cEOS device to Consul"""
    service_id = f"{SERVICE_NAME}-{device['name']}"
    
    service_data = {
        "id": f"{SERVICE_NAME}-{device['name']}",
        "name": SERVICE_NAME,
        "address": device['ip'],
        "port": HEALTH_CHECK_PORT,
        "tags": [
            f"device={device['name']}",
            "type=ceos",
            "protocol=gnmi"
        ],
        "meta": {
            "device_name": device['name'],
            "device_type": "ceos"
        },
        "checks": [
            {
                "name": f"TCP check on {device['name']}",
                "tcp": f"{device['ip']}:{HEALTH_CHECK_PORT}",
                "interval": "10s",
                "timeout": "5s",
                "deregistercriticalserviceafter": "30s"
            }
        ]
    }
    
    # Debug: Log the JSON being sent
    logger.info(f"Registering {device['name']} ({device['ip']})")
    logger.debug(f"JSON payload: {json.dumps(service_data, indent=2)}")
    
    try:
        response = requests.put(
            f"{CONSUL_ADDRESS}/v1/agent/service/register",
            json=service_data,
            timeout=10
        )
        
        logger.debug(f"Response status: {response.status_code}")
        logger.debug(f"Response headers: {dict(response.headers)}")
        logger.debug(f"Response body: {response.text}")
        
        if response.status_code == 200:
            logger.info(f"Successfully registered {device['name']} ({device['ip']})")
            return True
        else:
            logger.error(f"Failed to register {device['name']}: {response.status_code} - {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Error registering {device['name']}: {e}")
        return False

def deregister_service(device: Dict[str, str]) -> bool:
    """Deregister a single cEOS device from Consul"""
    service_id = f"{SERVICE_NAME}-{device['name']}"
    
    try:
        response = requests.put(
            f"{CONSUL_ADDRESS}/v1/agent/service/deregister/{service_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            logger.info(f"Successfully deregistered {device['name']}")
            return True
        else:
            logger.error(f"Failed to deregister {device['name']}: {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Error deregistering {device['name']}: {e}")
        return False

def test_simple_registration() -> bool:
    """Test with a minimal service registration"""
    logger.info("Testing simple service registration...")
    
    simple_service = {
        "name": "test-service",
        "address": "127.0.0.1",
        "port": 8080
    }
    
    logger.debug(f"Simple JSON payload: {json.dumps(simple_service, indent=2)}")
    
    try:
        response = requests.put(
            f"{CONSUL_ADDRESS}/v1/agent/service/register",
            json=simple_service,
            timeout=10
        )
        
        logger.debug(f"Response status: {response.status_code}")
        logger.debug(f"Response body: {response.text}")
        
        if response.status_code == 200:
            logger.info("Simple registration successful")
            # Clean up test service
            requests.put(f"{CONSUL_ADDRESS}/v1/agent/service/deregister/test-service")
            return True
        else:
            logger.error(f"Simple registration failed: {response.status_code} - {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Error in simple registration: {e}")
        return False

def list_registered_services() -> List[Dict]:
    """List all registered veos-gnmic services"""
    try:
        response = requests.get(f"{CONSUL_ADDRESS}/v1/catalog/service/{SERVICE_NAME}", timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Failed to get services: {response.status_code}")
            return []
    except requests.exceptions.RequestException as e:
        logger.error(f"Error getting services: {e}")
        return []

def main():
    """Main function"""
    logger.info("Containerlab cEOS to Consul Registration Script")
    logger.info("=" * 50)
    
    # Check Consul connectivity
    logger.info("Checking Consul connectivity...")
    if not check_consul_connectivity():
        logger.error("Cannot connect to Consul. Please ensure Consul is running.")
        sys.exit(1)
    logger.info("Consul is accessible")
    
    # Parse command line arguments
    if len(sys.argv) < 2:
        logger.error("Usage: python3 register_ceos_to_consul.py [register|deregister|list]")
        sys.exit(1)
    
    action = sys.argv[1].lower()
    
    if action == "register":
        # First test with a simple registration
        if not test_simple_registration():
            logger.error("Simple registration failed. Stopping.")
            sys.exit(1)
        
        logger.info(f"Registering {len(CEOS_DEVICES)} cEOS devices to Consul...")
        success_count = 0
        
        for device in CEOS_DEVICES:
            if register_service(device):
                success_count += 1
            time.sleep(0.5)  # Small delay between registrations
        
        logger.info(f"Registration complete: {success_count}/{len(CEOS_DEVICES)} devices registered")
        
    elif action == "deregister":
        logger.info(f"Deregistering {len(CEOS_DEVICES)} cEOS devices from Consul...")
        success_count = 0
        
        for device in CEOS_DEVICES:
            if deregister_service(device):
                success_count += 1
            time.sleep(0.5)  # Small delay between deregistrations
        
        logger.info(f"Deregistration complete: {success_count}/{len(CEOS_DEVICES)} devices deregistered")
        
    elif action == "list":
        logger.info(f"Listing registered {SERVICE_NAME} services...")
        services = list_registered_services()
        
        if services:
            logger.info(f"Found {len(services)} registered services:")
            for service in services:
                logger.info(f"  - {service.get('ServiceName', 'Unknown')} ({service.get('ServiceAddress', 'Unknown')})")
        else:
            logger.info("No registered services found")
            
    else:
        logger.error("Invalid action. Use: register, deregister, or list")
        sys.exit(1)

if __name__ == "__main__":
    main()
