#!/usr/bin/env python3
"""
Quick test script to verify hospital world loads correctly
"""
import subprocess
import time
import sys

def test_world_load():
    """Test if hospital world can be loaded by gzserver"""
    world_file = "aws-robomaker-hospital-world/worlds/hospital.world"
    
    print("Testing hospital world file...")
    print(f"World file: {world_file}")
    
    # Test SDF validation
    result = subprocess.run(
        ['gz', 'sdf', '-k', world_file],
        capture_output=True,
        text=True,
        timeout=10
    )
    
    if 'Check complete' in result.stdout:
        print("✅ SDF validation passed")
    else:
        print("❌ SDF validation failed")
        print(result.stderr)
        return False
    
    # Count actors
    with open(world_file, 'r') as f:
        content = f.read()
        actor_count = content.count('<actor name=')
        print(f"✅ Found {actor_count} actors in world file")
    
    # Check for problematic elements
    if '<link name=' in content and '<actor' in content:
        # Check if links are inside actors (bad)
        import xml.etree.ElementTree as ET
        tree = ET.parse(world_file)
        root = tree.getroot()
        world = root.find('world')
        actors_with_links = 0
        for actor in world.findall('actor'):
            if actor.find('link') is not None:
                actors_with_links += 1
        
        if actors_with_links > 0:
            print(f"❌ Found {actors_with_links} actors with link elements (should be 0)")
            return False
        else:
            print("✅ No actors have link elements (correct)")
    
    print("\n✅ World file looks good!")
    return True

if __name__ == '__main__':
    success = test_world_load()
    sys.exit(0 if success else 1)

