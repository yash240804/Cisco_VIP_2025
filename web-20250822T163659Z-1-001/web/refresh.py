#!/usr/bin/env python3
"""
Simple script to refresh the web interface
"""

import os
import sys
import subprocess

def main():
    """Refresh the web interface by rebuilding topology and analysis"""
    
    print("🔄 Refreshing Network Topology Web Interface...")
    
    # Change to project root
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(project_root)
    
    try:
        # Rebuild topology
        print("📊 Rebuilding topology...")
        result = subprocess.run([
            'python', 'src/cli.py', 'build', 
            '--conf', 'Conf', 
            '--endpoints', 'endpoints/endpoints.csv'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Topology rebuilt successfully")
        else:
            print(f"❌ Topology rebuild failed: {result.stderr}")
            return
        
        # Run analysis
        print("🔍 Running analysis...")
        result = subprocess.run([
            'python', 'src/cli.py', 'analyze', 
            '--endpoints', 'endpoints/endpoints.csv'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Analysis completed successfully")
        else:
            print(f"❌ Analysis failed: {result.stderr}")
            return
        
        print("🎉 Web interface refreshed successfully!")
        print("📊 Open http://localhost:8080 in your browser")
        print("🔄 Click 'Refresh Topology' in the web interface to see updates")
        
    except Exception as e:
        print(f"❌ Error refreshing interface: {e}")

if __name__ == "__main__":
    main()
