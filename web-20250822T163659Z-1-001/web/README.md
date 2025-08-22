# 🌐 Network Topology Web Interface

A beautiful, interactive web interface for the Network Topology Generator & Analyzer project.

## 🚀 Features

- **📊 Real-time Network Overview** - View device counts, links, and utilization
- **🔍 Interactive Analysis** - Validation, capacity, and simulation results
- **🎮 Simulation Controls** - Run Day-1 and Day-2 scenarios with link failures
- **📈 Visual Topology** - Display network topology with device roles
- **⚠️ Issue Detection** - Highlight configuration problems and recommendations

## 🛠️ Installation & Setup

### Prerequisites
- Python 3.7+
- Network topology project files in parent directory

### Quick Start

1. **Navigate to web directory:**
   ```bash
   cd web
   ```

2. **Start the web server:**
   ```bash
   python server.py
   ```

3. **Open your browser:**
   ```
   http://localhost:8080
   ```

## 📋 Usage Guide

### 1. Network Overview
- View real-time statistics about your network
- See device counts, link counts, and endpoint information
- Monitor maximum link utilization

### 2. Topology Visualization
- **Refresh Topology**: Update the topology image
- **Download PNG**: Save the topology diagram
- **Run Analysis**: Execute validation and capacity analysis
- **Start Simulation**: Launch network simulation

### 3. Analysis Results

#### Validation Tab
- **Critical Issues**: Missing gateways, configuration errors
- **Warnings**: Missing switches, network loops
- **Recommendations**: Protocol suggestions, optimization tips

#### Capacity Tab
- **Link Utilization**: Real-time traffic analysis
- **Load Balancing**: ECMP opportunities and recommendations
- **Traffic Flows**: Endpoint-to-endpoint communication patterns

#### Simulation Tab
- **Scenario Selection**: Day-1 (boot) or Day-2 (failure) scenarios
- **Duration Control**: Set simulation time (1-300 seconds)
- **Link Failure**: Specify which link to fail (optional)
- **Real-time Logs**: View simulation progress and results

## 🎯 Web Interface Components

### Dashboard Cards
- **Network Overview**: Device statistics and utilization
- **Issues Found**: Critical problems and warnings count

### Interactive Controls
- **Topology Management**: Refresh and download options
- **Analysis Engine**: Run comprehensive network analysis
- **Simulation Interface**: Control network simulation parameters

### Results Display
- **Tabbed Interface**: Organized by validation, capacity, and simulation
- **Color-coded Issues**: Critical (red), warnings (yellow), info (blue)
- **Real-time Updates**: Live simulation logs and status

## 🔧 API Endpoints

The web server provides REST API endpoints:

- `GET /api/topology` - Get topology information
- `GET /api/analysis` - Get analysis results
- `GET /api/simulation?action=run&scenario=day1&duration=15` - Run simulation

## 📁 File Structure

```
web/
├── index.html          # Main web interface
├── server.py           # Python web server
├── README.md           # This file
└── assets/             # Static assets (if any)
```

## 🎨 Customization

### Styling
- Modern gradient background
- Responsive design for mobile devices
- Color-coded status indicators
- Professional card-based layout

### JavaScript Functions
- `refreshTopology()` - Update topology image
- `runAnalysis()` - Execute analysis
- `runSimulation()` - Start simulation
- `switchTab()` - Navigate between tabs

## 🚨 Troubleshooting

### Common Issues

1. **"No Topology Found"**
   - Run `python src/cli.py build --conf Conf` first
   - Ensure topology files exist in `../out/`

2. **Server Won't Start**
   - Check if port 8080 is available
   - Ensure Python 3.7+ is installed

3. **Images Not Loading**
   - Verify file paths are correct
   - Check browser console for errors

### Error Messages
- **404 File Not Found**: Check file paths and permissions
- **500 Server Error**: Check Python dependencies and file access
- **Connection Refused**: Ensure server is running on correct port

## 🔄 Integration with CLI

The web interface integrates seamlessly with the command-line tools:

```bash
# Build topology (required for web interface)
python src/cli.py build --conf Conf --endpoints endpoints/endpoints.csv

# Run analysis (updates web interface data)
python src/cli.py analyze --endpoints endpoints/endpoints.csv

# Run simulation (can be triggered from web interface)
python src/cli.py simulate --scenario day1 --until 15 --fail R2:FastEthernet0/1
```

## 📊 Browser Compatibility

- ✅ Chrome 80+
- ✅ Firefox 75+
- ✅ Safari 13+
- ✅ Edge 80+
- ✅ Mobile browsers (responsive design)

## 🎉 Success!

Your web interface is now ready! Open `http://localhost:8080` to start exploring your network topology with a beautiful, interactive interface.

---

**Happy Networking! 🌐✨**
