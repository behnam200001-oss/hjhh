import multiprocessing
import numpy as np
from .base_searcher import BaseSearcher
from utils.crypto_utils import generate_all_addresses

class CPUSearcher(BaseSearcher):
    def __init__(self, args, address_db, hardware_info, resource_manager):
        super().__init__(args, address_db, hardware_info, resource_manager)
        self.setup()
        
    def setup(self):
        """Setup CPU environment"""
        print("Setting up CPU...")
        
        # Use available cores with limit
        self.threads = min(multiprocessing.cpu_count(), 16)
        if self.args.threads:
            self.threads = min(self.threads, self.args.threads)
            
        print(f"Using {self.threads} processing cores")
        
        # Create pool for parallel processing
        self.pool = multiprocessing.Pool(self.threads)
    
    def process_batch_cpu(self, private_keys_batch):
        """Process a batch of keys on CPU"""
        results = []
        
        for private_key in private_keys_batch:
            # Generate all possible addresses
            addresses = generate_all_addresses(private_key)
            
            # Check if any address exists in database
            for addr_type, address in addresses.items():
                if address:
                    hash_bytes = self.address_db._address_to_hash(address, addr_type)
                    if hash_bytes and self.address_db.check_hash(hash_bytes) != -1:
                        results.append((private_key, addr_type, address))
                        break  # Stop after first match
        
        return results
    
    def search(self):
        """Execute search on CPU"""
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
                
                # Process key batch
                results = self.process_batch_cpu(private_keys_batch)
                
                # Save results
                for private_key, addr_type, address in results:
                    self.save_found_address(private_key, addr_type, address)
                    found_count += 1
                
                # Update progress
                if self.reporter:
                    self.reporter.update(batch_size, len(results))
                
                # Check for resource constraints
                resource_usage = self.resource_manager.monitor_resources()
                if resource_usage['memory_usage'] > 0.9:  # 90% memory usage
                    print("Warning: High memory usage, reducing batch size")
                    batch_size = max(1000, batch_size // 2)
                
        except StopIteration:
            pass
        
        return found_count
    
    def cleanup(self):
        """Clean up CPU resources"""
        if hasattr(self, 'pool'):
            self.pool.close()
            self.pool.join()