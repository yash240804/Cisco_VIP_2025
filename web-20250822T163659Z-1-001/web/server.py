#!/usr/bin/env python3
"""
Simple web server for Network Topology Generator
Serves the web interface and handles API requests
"""

import http.server
import socketserver
import json
import os
import sys
import subprocess
from urllib.parse import urlparse, parse_qs
import threading
import time

# Add parent directory to path to import project modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TopologyHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # Parse URL
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        
        # API endpoints
        if path.startswith('/api/'):
            self.handle_api(parsed_url)
            return
        
        # Serve static files
        if path == '/':
            path = '/index.html'
        
        # Set correct content type
        if path.endswith('.html'):
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
        elif path.endswith('.json'):
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
        elif path.endswith('.png'):
            self.send_response(200)
            self.send_header('Content-type', 'image/png')
            self.end_headers()
        else:
            # Default to text/plain
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
        
        # Serve the file
        try:
            file_path = os.path.join(os.getcwd(), path.lstrip('/'))
            if os.path.exists(file_path):
                with open(file_path, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404, "File not found")
        except Exception as e:
            self.send_error(500, str(e))
    
    def handle_api(self, parsed_url):
        """Handle API requests"""
        path = parsed_url.path
        query = parse_qs(parsed_url.query)
        
        if path == '/api/topology':
            self.handle_topology_api()
        elif path == '/api/analysis':
            self.handle_analysis_api()
        elif path == '/api/simulation':
            self.handle_simulation_api(query)
        else:
            self.send_error(404, "API endpoint not found")
    
    def handle_topology_api(self):
        """Handle topology-related API requests"""
        try:
            # Check if topology files exist
            topology_file = '../out/topology.json'
            topology_image = '../out/topology.png'
            
            response = {
                'exists': os.path.exists(topology_file),
                'image_exists': os.path.exists(topology_image),
                'last_modified': None
            }
            
            if response['exists']:
                response['last_modified'] = os.path.getmtime(topology_file)
                
                # Load topology data
                with open(topology_file, 'r') as f:
                    topology_data = json.load(f)
                
                response['devices'] = len(topology_data.get('devices', {}))
                response['links'] = len(topology_data.get('links', []))
                response['endpoints'] = len([d for d in topology_data.get('devices', {}).values() 
                                           if d.get('type') == 'pc'])
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            self.send_error(500, str(e))
    
    def handle_analysis_api(self):
        """Handle analysis-related API requests"""
        try:
            response = {}
            
            # Load validation results
            validation_file = '../out/report_validations.json'
            if os.path.exists(validation_file):
                with open(validation_file, 'r') as f:
                    validation_data = json.load(f)
                response['validation'] = validation_data
            
            # Load capacity results
            capacity_file = '../out/report_capacity.json'
            if os.path.exists(capacity_file):
                with open(capacity_file, 'r') as f:
                    capacity_data = json.load(f)
                response['capacity'] = capacity_data
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            self.send_error(500, str(e))
    
    def handle_simulation_api(self, query):
        """Handle simulation API requests"""
        try:
            action = query.get('action', ['status'])[0]
            
            if action == 'run':
                # Run simulation
                scenario = query.get('scenario', ['day1'])[0]
                duration = query.get('duration', ['15'])[0]
                fail_link = query.get('fail_link', [''])[0]
                
                # Build command
                cmd = ['python', '../src/cli.py', 'simulate', '--scenario', scenario, '--until', duration]
                if fail_link:
                    cmd.extend(['--fail', fail_link])
                
                # Run simulation in background
                def run_sim():
                    try:
                        result = subprocess.run(cmd, capture_output=True, text=True, cwd='..')
                        print(f"Simulation completed: {result.stdout}")
                    except Exception as e:
                        print(f"Simulation error: {e}")
                
                thread = threading.Thread(target=run_sim)
                thread.start()
                
                response = {'status': 'started', 'message': 'Simulation started'}
            else:
                # Return simulation status
                response = {'status': 'ready'}
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            self.send_error(500, str(e))
    
    def log_message(self, format, *args):
        """Custom logging"""
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {format % args}")

def main():
    """Main function to start the web server"""
    PORT = 8080
    
    # Change to web directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    # Create handler
    handler = TopologyHandler
    
    try:
        with socketserver.TCPServer(("", PORT), handler) as httpd:
            print(f"🌐 Network Topology Web Server")
            print(f"📡 Server running at http://localhost:{PORT}")
            print(f"📁 Serving files from: {os.getcwd()}")
            print(f"🔄 Press Ctrl+C to stop the server")
            print(f"📊 Open http://localhost:{PORT} in your browser")
            print("-" * 50)
            
            # Start server
            httpd.serve_forever()
            
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}")

if __name__ == "__main__":
    main()
