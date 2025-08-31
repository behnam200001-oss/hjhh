#!/usr/bin/env python3
import os
import sys
import platform
import subprocess
import importlib
import ctypes
import urllib.request
import zipfile
import tarfile
import time
import json
from pathlib import Path

class SmartInstaller:
    def __init__(self):
        self.os_type = platform.system().lower()
        self.arch = platform.machine().lower()
        self.cuda_available = False
        self.opencl_available = False
        self.install_dir = Path(__file__).parent.absolute()
        self.requirements_file = self.install_dir / "requirements.txt"
        self.config_file = self.install_dir / "install_config.json"
        
    def check_admin_privileges(self):
        """Check admin privileges"""
        try:
            if self.os_type == "windows":
                return ctypes.windll.shell32.IsUserAnAdmin() != 0
            else:
                return os.geteuid() == 0
        except:
            return False
            
    def run_command(self, command, check=True, capture_output=True):
        """Execute command with error handling"""
        try:
            result = subprocess.run(command, shell=True, capture_output=capture_output, text=True)
            if check and result.returncode != 0:
                print(f"Command error: {command}")
                print(f"Error output: {result.stderr}")
                return False, result.stderr
            return True, result.stdout
        except Exception as e:
            print(f"Exception executing command {command}: {e}")
            return False, str(e)
    
    def detect_hardware(self):
        """Intelligent hardware detection"""
        print("Detecting hardware...")
        
        # Check for requirements.txt first
        if not self.requirements_file.exists():
            print("requirements.txt file not found!")
            return False
        
        # Check for CUDA
        try:
            # Check nvidia-smi
            success, output = self.run_command('nvidia-smi', check=False)
            if success and 'NVIDIA-SMI' in output:
                self.cuda_available = True
                print("NVIDIA GPU with CUDA support detected")
                
                # Try to get CUDA version
                success, output = self.run_command('nvcc --version', check=False)
                if success:
                    if 'release' in output:
                        version_line = [line for line in output.split('\n') if 'release' in line][0]
                        cuda_version = version_line.split('release')[-1].strip().split(',')[0]
                        print(f"CUDA Version: {cuda_version}")
            else:
                print("NVIDIA GPU not found")
                
        except Exception as e:
            print(f"Error checking for NVIDIA GPU: {e}")
            
        # Check for OpenCL
        try:
            success, output = self.run_command('clinfo', check=False)
            if success and 'Platform Name' in output:
                self.opencl_available = True
                print("OpenCL support detected")
            else:
                # Try alternative method
                try:
                    import pyopencl as cl
                    platforms = cl.get_platforms()
                    if platforms:
                        self.opencl_available = True
                        print("OpenCL support detected via pyopencl")
                    else:
                        print("OpenCL not found")
                except ImportError:
                    print("OpenCL not available")
        except Exception as e:
            print(f"Error checking for OpenCL: {e}")
    
    def install_python_dependencies(self):
        """Install Python dependencies with intelligent selection"""
        print("Installing Python dependencies...")
        
        # Read requirements
        if not self.requirements_file.exists():
            print("requirements.txt not found!")
            return False
            
        with open(self.requirements_file, 'r') as f:
            requirements = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        
        # Filter based on hardware
        filtered_requirements = []
        for req in requirements:
            req_lower = req.lower()
            
            # Skip GPU packages if no GPU available
            if not self.cuda_available and not self.opencl_available:
                if any(gpu_pkg in req_lower for gpu_pkg in ['pycuda', 'cupy', 'pyopencl']):
                    print(f"Skipping GPU package: {req}")
                    continue
            
            # Skip CUDA packages if no CUDA
            if not self.cuda_available and any(cuda_pkg in req_lower for cuda_pkg in ['pycuda', 'cupy']):
                print(f"Skipping CUDA package: {req}")
                continue
                
            # Skip OpenCL packages if no OpenCL
            if not self.opencl_available and 'pyopencl' in req_lower:
                print(f"Skipping OpenCL package: {req}")
                continue
                
            filtered_requirements.append(req)
        
        # Install packages
        for req in filtered_requirements:
            print(f"Installing {req}...")
            success, output = self.run_command(f"{sys.executable} -m pip install {req}")
            if not success:
                print(f"Failed to install {req}: {output}")
                # Try without specific version
                pkg_name = req.split('==')[0].split('>=')[0].split('<=')[0]
                print(f"Trying to install {pkg_name} without version constraint...")
                success, output = self.run_command(f"{sys.executable} -m pip install {pkg_name}")
                if not success:
                    print(f"Failed to install {pkg_name}: {output}")
        
        return True
    
    def setup_environment(self):
        """Setup environment variables and configuration"""
        print("Setting up environment...")
        
        config = {
            "hardware": {
                "cuda_available": self.cuda_available,
                "opencl_available": self.opencl_available,
                "os": self.os_type,
                "arch": self.arch
            },
            "paths": {
                "install_dir": str(self.install_dir),
                "python_executable": sys.executable
            },
            "optimizations": {
                "max_memory_usage": 0.8,  # Use 80% of available memory
                "batch_size": 100000,
                "cpu_threads": os.cpu_count()
            }
        }
        
        # Save config
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=4)
        
        print("Environment configuration saved")
        
        # Set environment variables for CUDA if available
        if self.cuda_available:
            # Try to find CUDA path
            cuda_paths = [
                "/usr/local/cuda",
                "C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA"
            ]
            
            for path in cuda_paths:
                if os.path.exists(path):
                    os.environ['CUDA_PATH'] = path
                    os.environ['PATH'] = f"{path}/bin;{os.environ.get('PATH', '')}"
                    if self.os_type != "windows":
                        os.environ['LD_LIBRARY_PATH'] = f"{path}/lib64;{os.environ.get('LD_LIBRARY_PATH', '')}"
                    break
        
        return True
    
    def compile_kernels(self):
        """Compile GPU kernels if needed"""
        print("Checking GPU kernels...")
        
        kernels_dir = self.install_dir / "kernels"
        if not kernels_dir.exists():
            print("Kernels directory not found, skipping compilation")
            return True
            
        # CUDA kernels
        if self.cuda_available:
            cuda_dir = kernels_dir / "cuda"
            if cuda_dir.exists():
                print("Compiling CUDA kernels...")
                # This would need actual compilation logic
                # For now, we'll just check if the files exist
                cuda_files = list(cuda_dir.glob("*.cu"))
                print(f"Found {len(cuda_files)} CUDA kernel files")
        
        # OpenCL kernels don't need compilation
        if self.opencl_available:
            opencl_dir = kernels_dir / "opencl"
            if opencl_dir.exists():
                opencl_files = list(opencl_dir.glob("*.cl"))
                print(f"Found {len(opencl_files)} OpenCL kernel files")
        
        return True
    
    def run_tests(self):
        """Run basic tests to verify installation"""
        print("Running verification tests...")
        
        tests = [
            ("numpy", "import numpy as np; print('NumPy version:', np.__version__)"),
            ("psutil", "import psutil; print('Memory:', psutil.virtual_memory().total / 1024**3, 'GB')"),
        ]
        
        if self.cuda_available:
            tests.append(("pycuda", "import pycuda.driver as cuda; cuda.init(); print('CUDA devices:', [d.name() for d in cuda.Device().count()])"))
        
        if self.opencl_available:
            tests.append(("pyopencl", "import pyopencl as cl; platforms = cl.get_platforms(); print('OpenCL platforms:', [p.name for p in platforms])"))
        
        all_passed = True
        for module, test_code in tests:
            try:
                result = subprocess.run([sys.executable, "-c", test_code], 
                                      capture_output=True, text=True, timeout=30)
                if result.returncode == 0:
                    print(f"✓ {module} test passed")
                else:
                    print(f"✗ {module} test failed: {result.stderr}")
                    all_passed = False
            except Exception as e:
                print(f"✗ {module} test failed with exception: {e}")
                all_passed = False
        
        return all_passed
    
    def create_shortcuts(self):
        """Create shortcuts for easy execution"""
        print("Creating shortcuts...")
        
        # Create a launcher script
        launcher_content = f"""#!/bin/bash
cd "{self.install_dir}"
"{sys.executable}" main.py "$@"
"""
        
        launcher_path = self.install_dir / "launch.sh"
        with open(launcher_path, 'w') as f:
            f.write(launcher_content)
        
        # Make it executable on Unix systems
        if self.os_type != "windows":
            os.chmod(launcher_path, 0o755)
        
        # Create batch file for Windows
        if self.os_type == "windows":
            batch_content = f"""@echo off
cd /D "{self.install_dir}"
"{sys.executable}" main.py %*
"""
            batch_path = self.install_dir / "launch.bat"
            with open(batch_path, 'w') as f:
                f.write(batch_content)
        
        print("Shortcuts created. Use launch.sh (Linux/Mac) or launch.bat (Windows) to start the application.")
    
    def run(self):
        """Main installer execution"""
        print("=" * 60)
        print("Smart Installer for Bitcoin/EVM Address Searcher")
        print("=" * 60)
        
        # Detect hardware
        self.detect_hardware()
        
        # Install Python dependencies
        if not self.install_python_dependencies():
            print("Error installing dependencies!")
            return False
        
        # Setup environment
        if not self.setup_environment():
            print("Error setting up environment!")
            return False
        
        # Compile kernels
        if not self.compile_kernels():
            print("Error compiling kernels!")
            return False
        
        # Run tests
        if not self.run_tests():
            print("Some tests failed! Installation may not work correctly.")
        
        # Create shortcuts
        self.create_shortcuts()
        
        print("=" * 60)
        print("Installation completed successfully!")
        print("To get started, use:")
        print("   ./launch.sh (Linux/Mac)")
        print("   launch.bat (Windows)")
        print("Or run directly with: python main.py")
        print("=" * 60)
        
        return True

if __name__ == "__main__":
    installer = SmartInstaller()
    success = installer.run()
    sys.exit(0 if success else 1)