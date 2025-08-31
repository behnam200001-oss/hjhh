#!/usr/bin/env python3
import argparse
import time
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent))

from core.searcher_factory import SearcherFactory
from core.address_db import AddressDatabase
from utils.hardware_detection import HardwareDetector
from utils.performance import ResourceManager

def main():
    parser = argparse.ArgumentParser(description='High-performance Bitcoin and EVM address search')
    
    # Search mode options
    parser.add_argument('--mode', type=str, choices=['auto', 'cpu', 'gpu', 'hybrid'], default='auto',
                        help='Execution mode (auto/cpu/gpu/hybrid)')
    parser.add_argument('--bitcoin', action='store_true', default=True, 
                        help='Search for Bitcoin addresses')
    parser.add_argument('--evm', action='store_true', default=True, 
                        help='Search for EVM addresses')
    parser.add_argument('--search-type', type=str, choices=['all', 'p2pkh', 'p2sh', 'p2wpkh', 'p2wsh', 'p2tr', 'evm'], 
                        default='all', help='Specific address types to search for')
    
    # Key generation options
    key_group = parser.add_mutually_exclusive_group()
    key_group.add_argument('--random', action='store_true', default=True, 
                          help='Use random key generation (default)')
    key_group.add_argument('--incremental', action='store_true', 
                          help='Use incremental key generation')
    
    # Range options for incremental search
    parser.add_argument('--start-key', type=str, default='1', 
                        help='Starting key in hex format for incremental search')
    parser.add_argument('--end-key', type=str, 
                        help='Ending key in hex format for incremental search')
    parser.add_argument('--step', type=int, default=1, 
                        help='Step size for key generation')
    
    # Performance options
    parser.add_argument('--batch-size', type=int, default=100000, 
                        help='Batch size for processing')
    parser.add_argument('--max-memory', type=float, 
                        help='Maximum memory usage in GB')
    parser.add_argument('--threads', type=int, 
                        help='Number of CPU threads to use (0 for auto)')
    
    # File options
    parser.add_argument('--address-file', type=str, default='addresses.txt', 
                        help='File containing target addresses')
    parser.add_argument('--output-file', type=str, default='found.txt', 
                        help='File to save found addresses')
    parser.add_argument('--report-interval', type=int, default=5, 
                        help='Progress report interval in seconds')
    parser.add_argument('--disable-progress', action='store_true', 
                        help='Disable progress bar')
    
    args = parser.parse_args()
    
    # Detect hardware and setup resource management
    detector = HardwareDetector()
    hardware_info = detector.detect()
    resource_manager = ResourceManager(hardware_info, args)
    
    print("Hardware information detected:")
    print(f"   CPU: {hardware_info['cpu']['name']} ({hardware_info['cpu']['cores']} cores)")
    print(f"   RAM: {hardware_info['memory']['total']} GB")
    
    if hardware_info['gpu']['cuda']['available']:
        for i, gpu in enumerate(hardware_info['gpu']['cuda']['devices']):
            print(f"   GPU {i}: {gpu['name']} (CUDA)")
    elif hardware_info['gpu']['opencl']['available']:
        for i, gpu in enumerate(hardware_info['gpu']['opencl']['devices']):
            print(f"   GPU {i}: {gpu['name']} (OpenCL)")
    else:
        print("   GPU: None detected")
    
    # Load addresses with specific types
    print("Loading target addresses...")
    address_db = AddressDatabase(
        args.address_file, 
        search_types=args.search_type,
        bitcoin_search=args.bitcoin,
        evm_search=args.evm
    )
    address_count = address_db.get_count()
    print(f"{address_count} addresses loaded")
    
    # Create searcher based on mode and hardware
    searcher = SearcherFactory.create_searcher(args, address_db, hardware_info, resource_manager)
    
    # Setup reporting
    reporter = searcher.setup_reporting(args.report_interval, args.disable_progress)
    
    try:
        # Start search
        print("Starting search...")
        start_time = time.time()
        
        found_count = searcher.search()
        
        elapsed = time.time() - start_time
        print(f"Search completed! {found_count} addresses found in {elapsed:.2f} seconds")
        
    except KeyboardInterrupt:
        print("\nSearch interrupted by user")
    except Exception as e:
        print(f"Error during search: {e}")
        import traceback
        traceback.print_exc()
    finally:
        searcher.cleanup()
    
if __name__ == "__main__":
    main()