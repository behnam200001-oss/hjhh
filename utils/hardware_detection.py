import platform
import subprocess
import re
import psutil
import GPUtil
import cpuinfo
from typing import Dict, Any, List

class HardwareDetector:
    def detect(self) -> Dict[str, Any]:
        """Comprehensive hardware detection with improved accuracy"""
        hardware_info = {
            'cpu': self._detect_cpu(),
            'memory': self._detect_memory(),
            'gpu': self._detect_gpu(),
            'os': self._detect_os(),
            'cuda': self._detect_cuda(),
            'opencl': self._detect_opencl()
        }
        
        return hardware_info
    
    def _detect_cpu(self) -> Dict[str, Any]:
        """Detect CPU specifications with improved accuracy"""
        try:
            info = cpuinfo.get_cpu_info()
            
            return {
                'name': info.get('brand_raw', 'Unknown CPU'),
                'cores': psutil.cpu_count(logical=False) or 1,
                'threads': psutil.cpu_count(logical=True) or 1,
                'arch': info.get('arch', 'Unknown'),
                'bits': info.get('bits', 64),
                'hz': info.get('hz_actual', [0, 0])[0],
                'flags': info.get('flags', [])
            }
        except:
            return {
                'name': 'Unknown CPU',
                'cores': 1,
                'threads': 1,
                'arch': 'Unknown',
                'bits': 64,
                'hz': 0,
                'flags': []
            }
    
    def _detect_memory(self) -> Dict[str, Any]:
        """Detect RAM memory with improved accuracy"""
        try:
            mem = psutil.virtual_memory()
            
            return {
                'total': round(mem.total / (1024 ** 3), 2),
                'available': round(mem.available / (1024 ** 3), 2),
                'used': round(mem.used / (1024 ** 3), 2),
                'percent': mem.percent
            }
        except:
            return {
                'total': 0,
                'available': 0,
                'used': 0,
                'percent': 0
            }
    
    def _detect_gpu(self) -> Dict[str, Any]:
        """Detect graphics cards with improved accuracy"""
        gpu_info = {
            'cuda': {'available': False, 'devices': []},
            'opencl': {'available': False, 'devices': []},
            'other': {'available': False, 'devices': []}
        }
        
        # Detect NVIDIA CUDA GPUs
        try:
            gpus = GPUtil.getGPUs()
            for gpu in gpus:
                if gpu.name and 'nvidia' in gpu.name.lower():
                    gpu_info['cuda']['devices'].append({
                        'id': gpu.id,
                        'name': gpu.name,
                        'memory_total': gpu.memoryTotal,
                        'memory_free': gpu.memoryFree,
                        'memory_used': gpu.memoryUsed,
                        'driver': gpu.driver,
                        'temperature': gpu.temperature
                    })
            
            if gpu_info['cuda']['devices']:
                gpu_info['cuda']['available'] = True
                
        except Exception as e:
            pass
        
        # Detect other GPUs (AMD, Intel, etc.)
        try:
            # Try to use various methods to detect GPUs
            if platform.system() == "Windows":
                # Windows WMI query
                try:
                    import wmi
                    c = wmi.WMI()
                    for gpu in c.Win32_VideoController():
                        if gpu.Name and 'nvidia' not in gpu.Name.lower():
                            gpu_info['other']['devices'].append({
                                'name': gpu.Name,
                                'driver_version': gpu.DriverVersion,
                                'adapter_ram': gpu.AdapterRAM
                            })
                except:
                    pass
            else:
                # Linux lspci command
                try:
                    result = subprocess.run(['lspci'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    if result.returncode == 0:
                        lines = result.stdout.split('\n')
                        for line in lines:
                            if 'vga' in line.lower() or 'display' in line.lower():
                                if 'nvidia' not in line.lower():
                                    gpu_info['other']['devices'].append({
                                        'name': line.strip(),
                                        'driver': 'Unknown'
                                    })
                except:
                    pass
            
            if gpu_info['other']['devices']:
                gpu_info['other']['available'] = True
                
        except Exception as e:
            pass
        
        return gpu_info
    
    def _detect_cuda(self) -> Dict[str, Any]:
        """Detect CUDA installation and version"""
        cuda_info = {
            'available': False,
            'version': None,
            'path': None
        }
        
        try:
            # Check common CUDA paths
            cuda_paths = [
                '/usr/local/cuda',
                'C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA'
            ]
            
            # Check environment variables
            cuda_path = os.environ.get('CUDA_PATH', '')
            if cuda_path and os.path.exists(cuda_path):
                cuda_paths.insert(0, cuda_path)
            
            for path in cuda_paths:
                if os.path.exists(path):
                    # Check version
                    version_file = os.path.join(path, 'version.txt')
                    if os.path.exists(version_file):
                        with open(version_file, 'r') as f:
                            content = f.read()
                            version_match = re.search(r'CUDA Version (\d+\.\d+)', content)
                            if version_match:
                                cuda_info['version'] = version_match.group(1)
                                cuda_info['path'] = path
                                cuda_info['available'] = True
                                break
            
            # Try nvcc command
            try:
                result = subprocess.run(['nvcc', '--version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if result.returncode == 0:
                    version_match = re.search(r'release (\d+\.\d+)', result.stdout)
                    if version_match:
                        cuda_info['version'] = version_match.group(1)
                        cuda_info['available'] = True
            except:
                pass
                
        except Exception as e:
            pass
        
        return cuda_info
    
    def _detect_opencl(self) -> Dict[str, Any]:
        """Detect OpenCL installation"""
        opencl_info = {
            'available': False,
            'platforms': []
        }
        
        try:
            import pyopencl as cl
            platforms = cl.get_platforms()
            for platform in platforms:
                platform_info = {
                    'name': platform.name,
                    'vendor': platform.vendor,
                    'version': platform.version,
                    'devices': []
                }
                
                devices = platform.get_devices()
                for device in devices:
                    device_info = {
                        'name': device.name,
                        'type': str(device.type),
                        'vendor': device.vendor,
                        'max_clock_frequency': device.max_clock_frequency,
                        'max_compute_units': device.max_compute_units,
                        'global_mem_size': device.global_mem_size,
                        'local_mem_size': device.local_mem_size
                    }
                    platform_info['devices'].append(device_info)
                
                opencl_info['platforms'].append(platform_info)
            
            if opencl_info['platforms']:
                opencl_info['available'] = True
                
        except Exception as e:
            pass
        
        return opencl_info
    
    def _detect_os(self) -> Dict[str, Any]:
        """Detect operating system with additional details"""
        try:
            return {
                'system': platform.system(),
                'release': platform.release(),
                'version': platform.version(),
                'machine': platform.machine(),
                'processor': platform.processor(),
                'python_version': platform.python_version()
            }
        except:
            return {
                'system': 'Unknown',
                'release': 'Unknown',
                'version': 'Unknown',
                'machine': 'Unknown',
                'processor': 'Unknown',
                'python_version': 'Unknown'
            }