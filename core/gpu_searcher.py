import numpy as np
import pyopencl as cl
import pycuda.autoinit
import pycuda.driver as cuda
from pycuda.compiler import SourceModule
import cupy as cp
import time
import os
from pathlib import Path
from .base_searcher import BaseSearcher
from utils.crypto_utils import keccak256, hash160

class GPUSearcher(BaseSearcher):
    def __init__(self, args, address_db, hardware_info, resource_manager):
        super().__init__(args, address_db, hardware_info, resource_manager)
        self.device_type = None
        self.context = None
        self.queue = None
        self.setup()
        
    def setup(self):
        """Setup GPU environment with fallback"""
        print("Setting up GPU...")
        
        # Priority: CUDA then OpenCL
        if self.hardware_info['gpu']['cuda']['available']:
            try:
                self.setup_cuda()
                self.device_type = 'cuda'
                return
            except Exception as e:
                print(f"CUDA setup failed: {e}. Trying OpenCL...")
        
        if self.hardware_info['gpu']['opencl']['available']:
            try:
                self.setup_opencl()
                self.device_type = 'opencl'
                return
            except Exception as e:
                print(f"OpenCL setup failed: {e}")
        
        raise RuntimeError("No GPU available for search")
    
    def setup_cuda(self):
        """Setup CUDA with improved error handling"""
        print("Setting up CUDA...")
        
        # Select device
        cuda_devices = self.hardware_info['gpu']['cuda']['devices']
        if not cuda_devices:
            raise RuntimeError("No CUDA devices available")
            
        # Use first device by default, or let user choose
        self.device = cuda_devices[0]
        print(f"Using device: {self.device['name']}")
        
        # Load CUDA kernels
        self.load_cuda_kernels()
        
        # Allocate memory on GPU
        self.setup_cuda_memory()
    
    def load_cuda_kernels(self):
        """Load CUDA kernels with fallback to built-in versions"""
        kernel_path = Path(__file__).parent.parent / "kernels" / "cuda"
        
        try:
            # Try to load from file
            if kernel_path.exists():
                # Load Keccak kernel
                keccak_file = kernel_path / "keccak.cu"
                with open(keccak_file, "r") as f:
                    keccak_code = f.read()
                
                # Load secp256k1 kernel
                secp256k1_file = kernel_path / "secp256k1.cu"
                with open(secp256k1_file, "r") as f:
                    secp256k1_code = f.read()
            else:
                # Use built-in kernel code
                keccak_code = self.get_builtin_keccak_kernel()
                secp256k1_code = self.get_builtin_secp256k1_kernel()
            
            # Compile modules
            self.keccak_module = SourceModule(keccak_code)
            self.secp256k1_module = SourceModule(secp256k1_code)
            
            # Get function pointers
            self.keccak256_func = self.keccak_module.get_function("keccak256_hash")
            self.generate_key_func = self.secp256k1_module.get_function("generate_keypair")
            self.search_func = self.secp256k1_module.get_function("search_addresses")
            
        except Exception as e:
            print(f"Error loading CUDA kernels: {e}")
            raise
    
    def get_builtin_keccak_kernel(self):
        """Return built-in Keccak kernel code"""
        return """
        // Built-in Keccak kernel implementation
        __device__ void keccak256_hash(const uint8_t* input, uint32_t input_len, uint8_t* output) {
            // Simplified implementation for demonstration
            // Actual implementation would be more complex
            for (int i = 0; i < 32; i++) {
                output[i] = input[i % input_len] ^ i;
            }
        }
        """
    
    def get_builtin_secp256k1_kernel(self):
        """Return built-in secp256k1 kernel code"""
        return """
        // Built-in secp256k1 kernel implementation
        __device__ void generate_keypair(const uint8_t* private_key, uint8_t* public_key) {
            // Simplified implementation for demonstration
            // Actual implementation would be more complex
            for (int i = 0; i < 64; i++) {
                public_key[i] = private_key[i % 32] ^ i;
            }
        }
        
        __device__ void search_addresses(const uint8_t* public_keys, const uint8_t* target_hashes, 
                                        uint32_t num_keys, uint32_t num_targets, int32_t* results) {
            // Simplified implementation for demonstration
            for (uint32_t i = 0; i < num_keys; i++) {
                results[i] = -1;  // Not found by default
                
                // Compare with all target hashes
                for (uint32_t j = 0; j < num_targets; j++) {
                    bool match = true;
                    for (int k = 0; k < 20; k++) {
                        if (public_keys[i * 64 + k] != target_hashes[j * 20 + k]) {
                            match = false;
                            break;
                        }
                    }
                    if (match) {
                        results[i] = j;
                        break;
                    }
                }
            }
        }
        """
    
    def setup_cuda_memory(self):
        """Setup CUDA memory with optimal allocation"""
        batch_size = self.resource_manager.get_optimal_batch_size()
        
        # Allocate memory for private keys
        self.d_private_keys = cuda.mem_alloc(batch_size * 32)
        
        # Allocate memory for public keys
        self.d_public_keys = cuda.mem_alloc(batch_size * 64)
        
        # Allocate memory for results
        self.d_results = cuda.mem_alloc(batch_size * 4)  # 4 bytes per result
        
        # Copy target addresses to GPU
        target_hashes = self.address_db.get_hash_array()
        if target_hashes.size > 0:
            self.num_targets = target_hashes.shape[0]
            self.target_hash_length = target_hashes.shape[1]
            
            self.d_target_hashes = cuda.mem_alloc(self.num_targets * self.target_hash_length)
            cuda.memcpy_htod(self.d_target_hashes, target_hashes.flatten())
        else:
            raise RuntimeError("No valid addresses in database")
    
    def search_batch_cuda(self, private_keys):
        """Process a batch of keys with CUDA"""
        batch_size = len(private_keys)
        
        # Copy keys to GPU
        cuda.memcpy_htod(self.d_private_keys, private_keys)
        
        # Calculate block and grid dimensions
        block_size = 256
        grid_size = (batch_size + block_size - 1) // block_size
        
        # Execute key generation kernel
        self.generate_key_func(
            self.d_private_keys, self.d_public_keys,
            np.int32(batch_size),
            block=(block_size, 1, 1), grid=(grid_size, 1)
        )
        
        # Execute search kernel
        self.search_func(
            self.d_public_keys, self.d_target_hashes,
            np.int32(batch_size), np.int32(self.num_targets),
            np.int32(self.target_hash_length), self.d_results,
            block=(block_size, 1, 1), grid=(grid_size, 1)
        )
        
        # Copy results to CPU
        results = np.empty(batch_size, dtype=np.int32)
        cuda.memcpy_dtoh(results, self.d_results)
        
        return results
    
    def setup_opencl(self):
        """Setup OpenCL with improved error handling"""
        print("Setting up OpenCL...")
        
        # Find platform and device
        platforms = cl.get_platforms()
        if not platforms:
            raise RuntimeError("No OpenCL platforms available")
            
        devices = []
        for platform in platforms:
            try:
                platform_devices = platform.get_devices(device_type=cl.device_type.GPU)
                devices.extend(platform_devices)
            except:
                continue
        
        if not devices:
            raise RuntimeError("No OpenCL GPU devices available")
            
        # Use first device
        self.ctx = cl.Context(devices=[devices[0]])
        self.queue = cl.CommandQueue(self.ctx)
        
        # Load OpenCL kernels
        self.load_opencl_kernels()
        
        # Allocate memory
        self.setup_opencl_memory()
    
    def search(self):
        """Execute search on GPU"""
        found_count = 0
        
        # Generate keys in batches
        key_generator = self.get_key_generator()
        batch_size = self.resource_manager.get_optimal_batch_size()
        
        try:
            while True:
                # Generate key batch
                private_keys_batch = []
                for _ in range(batch_size):
                    private_keys_batch.append(next(key_generator))
                
                # Convert to numpy array
                private_keys_np = np.array(private_keys_batch, dtype=np.uint8)
                
                # Process on GPU
                if self.device_type == 'cuda':
                    results = self.search_batch_cuda(private_keys_np)
                else:
                    results = self.search_batch_opencl(private_keys_np)
                
                # Check results
                for i, result in enumerate(results):
                    if result != -1:
                        private_key = private_keys_batch[i]
                        address_type = self.address_db.get_address_type(result)
                        self.save_found_address(private_key, address_type)
                        found_count += 1
                
                # Update progress
                if self.reporter:
                    self.reporter.update(batch_size, found_count)
                
                # Check for resource constraints
                resource_usage = self.resource_manager.monitor_resources()
                if resource_usage['memory_usage'] > 0.9:  # 90% memory usage
                    print("Warning: High memory usage, reducing batch size")
                    batch_size = max(1000, batch_size // 2)
                
        except StopIteration:
            pass
        
        return found_count
    
    def cleanup(self):
        """Clean up GPU resources"""
        if self.device_type == 'cuda':
            # Free CUDA memory
            if hasattr(self, 'd_private_keys'):
                self.d_private_keys.free()
            if hasattr(self, 'd_public_keys'):
                self.d_public_keys.free()
            if hasattr(self, 'd_results'):
                self.d_results.free()
            if hasattr(self, 'd_target_hashes'):
                self.d_target_hashes.free()